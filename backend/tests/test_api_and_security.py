from datetime import date, datetime, timedelta
from decimal import Decimal
import io
import json
import os
import subprocess
import uuid

from sqlalchemy import text

from app.api import backup as backup_api
from app.api import restore as restore_api
from app.config import settings
from app.models.alert import Alert, AlertType
from app.models.attachment import Attachment, AttachmentParent, FileType
from app.models.loan import Loan, LoanDirection, LoanStatus
from app.models.payment import Payment, PaymentMethod
from app.models.person import Person
from app.services import payment_service
from app.utils.security import get_password_hash
from app.worker import _seconds_until_next_run, generate_alerts


def _create_user_and_token(client, db, username=None, password="TestPassword123!", must_change=False):
    uname = username or f"test_{uuid.uuid4().hex[:8]}"
    db.execute(
        text(
            "INSERT INTO users (username, password_hash, must_change_password, token_version) "
            "VALUES (:u, :h, :m, 1)"
        ),
        {"u": uname, "h": get_password_hash(password), "m": must_change},
    )
    db.flush()
    res = client.post(
        "/auth/login",
        json={"username": uname, "password": password},
        headers={"X-Real-IP": f"10.0.0.{uuid.uuid4().int % 250 + 1}"},
    )
    assert res.status_code == 200
    return uname, res.json()["access_token"]


def test_login_rate_limit_ignores_spoofed_xff(client, db):
    ip = f"198.51.100.{uuid.uuid4().int % 200 + 1}"
    for i in range(5):
        r = client.post(
            "/auth/login",
            json={"username": "nonexistent_user", "password": "wrong"},
            headers={"X-Real-IP": ip, "X-Forwarded-For": f"1.2.3.{i}"},
        )
        assert r.status_code == 401

    r6 = client.post(
        "/auth/login",
        json={"username": "nonexistent_user", "password": "wrong"},
        headers={"X-Real-IP": ip, "X-Forwarded-For": "9.9.9.9"},
    )
    assert r6.status_code == 429


def test_must_change_password_blocks_data_and_revokes_old_token(client, db):
    _, token = _create_user_and_token(client, db, must_change=True)
    headers = {"Authorization": f"Bearer {token}"}

    # Blocked from data routes until password is changed (#73)
    assert client.get("/loans/", headers=headers).status_code == 403
    assert client.get("/auth/me", headers=headers).status_code == 200

    # Changing password clears flag and returns a new token; old token is revoked (#37)
    change = client.post(
        "/auth/change-password",
        json={"old_password": "TestPassword123!", "new_password": "NewStrongPassword456!"},
        headers=headers,
    )
    assert change.status_code == 200
    new_token = change.json()["access_token"]

    assert client.get("/loans/", headers=headers).status_code == 401
    assert client.get("/loans/", headers={"Authorization": f"Bearer {new_token}"}).status_code == 200


def test_settings_whitelist(client, db):
    _, token = _create_user_and_token(client, db)
    headers = {"Authorization": f"Bearer {token}"}

    assert client.patch("/settings/invalid_key", json={"value": "abc"}, headers=headers).status_code == 422
    assert client.patch("/settings/theme", json={"value": "neon"}, headers=headers).status_code == 422
    ok = client.patch("/settings/theme", json={"value": "dark"}, headers=headers)
    assert ok.status_code == 200
    assert ok.json()["value"] == "dark"


def test_unified_unread_alert_count(client, db):
    _, token = _create_user_and_token(client, db)
    headers = {"Authorization": f"Bearer {token}"}

    person = Person(full_name="Alert Test Person")
    db.add(person)
    db.flush()
    loan = Loan(
        person_id=person.id,
        direction=LoanDirection.lent,
        principal=5000,
        currency="INR",
        date_issued=date(2026, 1, 1),
        balance_due=5000,
        status=LoanStatus.active,
    )
    db.add(loan)
    db.flush()

    db.add(Alert(loan_id=loan.id, alert_type=AlertType.due_soon, trigger_date=date(2026, 2, 1), message="Due", is_sent=True, is_dismissed=False))
    db.add(Alert(loan_id=loan.id, alert_type=AlertType.overdue, trigger_date=date(2026, 2, 2), message="Dismissed", is_sent=False, is_dismissed=True))
    db.flush()

    cnt_endpoint = client.get("/alerts/unread-count", headers=headers).json()["count"]
    cnt_dashboard = client.get("/dashboard/", headers=headers).json()["unread_alerts"]
    assert cnt_endpoint == cnt_dashboard


def test_restore_atomic_roundtrip_and_invalid_rejection(client, db, monkeypatch):
    _, token = _create_user_and_token(client, db)
    headers = {"Authorization": f"Bearer {token}"}

    # Avoid writing real files to /app/backups during tests
    monkeypatch.setattr(
        restore_api,
        "create_backup_snapshot",
        lambda _db, prefix="pre_restore": {"backup_dir": "pre_restore_test"},
    )

    # 1. Corrupted FK payload must be rejected with 400 and leave DB untouched
    bad_payload = {
        "persons": [],
        "loans": [{"id": str(uuid.uuid4()), "person_id": str(uuid.uuid4())}],
        "payments": [], "loan_fees": [], "attachments": [], "targets": [], "audit_log": [],
    }
    bad_res = client.post(
        "/restore/from-json",
        files={"file": ("bad.json", io.BytesIO(json.dumps(bad_payload).encode()), "application/json")},
        headers=headers,
    )
    assert bad_res.status_code == 400

    # 2. Valid payload preserves entity_type='institution' and manual splits
    p_id = str(uuid.uuid4())
    l_id = str(uuid.uuid4())
    pay_id = str(uuid.uuid4())
    good_payload = {
        "exported_at": "2026-12-07T00:00:00Z",
        "persons": [{
            "id": p_id, "full_name": "SBI Test Bank", "entity_type": "institution",
            "relationship": "other", "is_archived": False,
        }],
        "loans": [{
            "id": l_id, "person_id": p_id, "direction": "borrowed",
            "institution_type": "institutional", "day_count_method": "bank_30_360",
            "principal": "10000.00", "currency": "INR", "interest_rate": "0.0000",
            "interest_type": "simple", "interest_period": "yearly",
            "date_issued": "2026-01-01", "status": "active",
            "total_paid": "0.00", "total_interest": "0.00", "balance_due": "10000.00",
        }],
        "payments": [{
            "id": pay_id, "loan_id": l_id, "amount": "2000.00",
            "payment_date": "2026-02-01", "method": "bank_transfer",
            "is_manual": True, "principal_component": "1800.00",
            "interest_component": "200.00", "fee_component": "0.00", "tax_amount": "0.00",
        }],
        "loan_fees": [], "attachments": [], "targets": [], "alerts": [], "audit_log": [], "app_settings": [],
    }
    ok_res = client.post(
        "/restore/from-json",
        files={"file": ("good.json", io.BytesIO(json.dumps(good_payload).encode()), "application/json")},
        headers=headers,
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["status"] == "ok"

    restored_person = client.get(f"/persons/{p_id}", headers=headers).json()
    assert restored_person["entity_type"] == "institution"
    restored_pays = client.get(f"/loans/{l_id}/payments", headers=headers).json()
    assert restored_pays[0]["is_manual"] is True
    assert str(restored_pays[0]["principal_component"]) == "1800.00"


def test_stale_open_alerts_auto_dismissed_and_single_partial_reminder(db):
    person = Person(full_name="Alert Cleanup Borrower")
    db.add(person)
    db.flush()

    today = date.today()
    loan = Loan(
        person_id=person.id,
        direction=LoanDirection.lent,
        principal=Decimal("10000.00"),
        currency="INR",
        emi_amount=Decimal("2000.00"),
        tenure_months=5,
        date_issued=today - timedelta(days=70),
        emi_start_date=today - timedelta(days=40),
        balance_due=Decimal("10000.00"),
        total_paid=Decimal("0.00"),
        status=LoanStatus.overdue,
    )
    db.add(loan)
    db.flush()

    # 1. Arrears alert created when unpaid
    generate_alerts(db)
    active_overdue = (
        db.query(Alert)
        .filter_by(loan_id=loan.id, alert_type=AlertType.overdue, is_dismissed=False)
        .all()
    )
    assert len(active_overdue) == 1

    # 2. Catch up arrears -> partial status, overdue alert must auto-dismiss
    p1 = Payment(loan_id=loan.id, amount=Decimal("4000.00"), payment_date=today - timedelta(days=5), method=PaymentMethod.upi)
    db.add(p1)
    loan.total_paid = Decimal("4000.00")
    loan.balance_due = Decimal("6000.00")
    loan.status = LoanStatus.partial
    db.flush()

    generate_alerts(db)
    assert db.query(Alert).filter_by(loan_id=loan.id, alert_type=AlertType.overdue, is_dismissed=False).count() == 0
    assert db.query(Alert).filter_by(loan_id=loan.id, alert_type=AlertType.partial_reminder, is_dismissed=False).count() == 1

    # 3. Second partial payment on a newer date -> older partial_reminder auto-dismissed, still only 1 active
    p2 = Payment(loan_id=loan.id, amount=Decimal("1000.00"), payment_date=today, method=PaymentMethod.upi)
    db.add(p2)
    loan.total_paid = Decimal("5000.00")
    loan.balance_due = Decimal("5000.00")
    db.flush()

    generate_alerts(db)
    active_partials = (
        db.query(Alert)
        .filter_by(loan_id=loan.id, alert_type=AlertType.partial_reminder, is_dismissed=False)
        .all()
    )
    assert len(active_partials) == 1
    assert active_partials[0].trigger_date == today


def test_delete_payment_removes_payment_attachments(db):
    person = Person(full_name="Attach Borrower")
    db.add(person)
    db.flush()
    loan = Loan(
        person_id=person.id,
        direction=LoanDirection.lent,
        principal=Decimal("5000.00"),
        currency="INR",
        date_issued=date(2026, 1, 1),
        balance_due=Decimal("5000.00"),
        status=LoanStatus.active,
    )
    db.add(loan)
    db.flush()
    pay = Payment(
        loan_id=loan.id,
        amount=Decimal("1000.00"),
        payment_date=date(2026, 1, 10),
        method=PaymentMethod.cash,
    )
    db.add(pay)
    db.flush()

    rel_path = os.path.join("payment", str(pay.id), f"{uuid.uuid4()}.pdf")
    abs_path = os.path.join(settings.UPLOAD_DIR, rel_path)
    os.makedirs(os.path.dirname(abs_path), exist_ok=True)
    with open(abs_path, "wb") as f:
        f.write(b"%PDF-1.4 test")

    att = Attachment(
        parent_id=pay.id,
        parent_type=AttachmentParent.payment,
        file_type=FileType.pdf,
        original_name="receipt.pdf",
        file_path=rel_path,
        mime_type="application/pdf",
        file_size_kb=1,
    )
    db.add(att)
    db.flush()

    assert payment_service.delete(db, pay.id) is True
    assert db.query(Attachment).filter_by(id=att.id).first() is None
    assert not os.path.exists(abs_path)


def test_csv_exports_method_value_and_formula_neutralization(client, db):
    _, token = _create_user_and_token(client, db)
    headers = {"Authorization": f"Bearer {token}"}

    person = Person(full_name="=HYPERLINK(\"http://evil\",\"Click\")")
    db.add(person)
    db.flush()
    loan = Loan(
        person_id=person.id,
        direction=LoanDirection.lent,
        principal=Decimal("1000.00"),
        currency="INR",
        date_issued=date(2026, 1, 1),
        balance_due=Decimal("1000.00"),
        status=LoanStatus.active,
        purpose="+SUM(A1:A2)",
    )
    db.add(loan)
    db.flush()
    pay = Payment(
        loan_id=loan.id,
        amount=Decimal("250.00"),
        payment_date=date(2026, 1, 5),
        method=PaymentMethod.cash,
        reference="@ref123",
        notes="=1+1",
    )
    db.add(pay)
    db.flush()

    loans_csv = client.get("/export/loans/csv", headers=headers)
    assert loans_csv.status_code == 200
    assert "'=HYPERLINK" in loans_csv.text
    assert "'+SUM(A1:A2)" in loans_csv.text

    pays_csv = client.get(f"/export/loans/{loan.id}/payments/csv", headers=headers)
    assert pays_csv.status_code == 200
    assert "PaymentMethod." not in pays_csv.text
    assert ",cash," in pays_csv.text
    assert "'@ref123" in pays_csv.text
    assert "'=1+1" in pays_csv.text


def test_worker_fixed_schedule_calculation():
    before = datetime(2026, 12, 13, 5, 30, 0)
    assert _seconds_until_next_run(6, now=before) == 1800.0
    after = datetime(2026, 12, 13, 6, 30, 0)
    assert _seconds_until_next_run(6, now=after) == 23.5 * 3600


def test_password_reuse_rejected_and_username_requires_password(client, db):
    uname, token = _create_user_and_token(client, db, password="InitialPassword123!")
    headers = {"Authorization": f"Bearer {token}"}

    # Same password must be rejected (#83)
    same_pw = client.post(
        "/auth/change-password",
        json={"old_password": "InitialPassword123!", "new_password": "InitialPassword123!"},
        headers=headers,
    )
    assert same_pw.status_code == 400

    # Username change missing password -> 422
    no_pw = client.post(
        "/auth/update-username",
        json={"new_username": f"{uname}_new"},
        headers=headers,
    )
    assert no_pw.status_code == 422

    # Username change with wrong password -> 400
    bad_pw = client.post(
        "/auth/update-username",
        json={"new_username": f"{uname}_new", "current_password": "WrongPassword!"},
        headers=headers,
    )
    assert bad_pw.status_code == 400

    # Username change with valid password -> 200 and revokes old token
    ok = client.post(
        "/auth/update-username",
        json={"new_username": f"{uname}_new", "current_password": "InitialPassword123!"},
        headers=headers,
    )
    assert ok.status_code == 200
    assert ok.json()["username"] == f"{uname}_new"
    assert client.get("/auth/me", headers=headers).status_code == 401
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {ok.json()['access_token']}"}).status_code == 200


def test_dashboard_returns_exact_decimal_strings(client, db):
    _, token = _create_user_and_token(client, db)
    headers = {"Authorization": f"Bearer {token}"}

    p = Person(full_name="Decimal Check")
    db.add(p)
    db.flush()
    db.add_all([
        Loan(person_id=p.id, direction=LoanDirection.lent, principal=Decimal("0.10"), currency="GBP", date_issued=date(2026, 1, 1), balance_due=Decimal("0.10"), status=LoanStatus.active),
        Loan(person_id=p.id, direction=LoanDirection.lent, principal=Decimal("0.20"), currency="GBP", date_issued=date(2026, 1, 1), balance_due=Decimal("0.20"), status=LoanStatus.active),
    ])
    db.flush()

    res = client.get("/dashboard/", headers=headers)
    assert res.status_code == 200
    gbp = next(c for c in res.json()["by_currency"] if c["currency"] == "GBP")
    assert gbp["total_receivable"] == "0.30"
    assert gbp["net_principal_balance"] == "0.30"


def test_dashboard_month_picker_returns_true_as_of_snapshot(client, db):
    _, token = _create_user_and_token(client, db)
    headers = {"Authorization": f"Bearer {token}"}

    person = Person(full_name="Snapshot Borrower")
    db.add(person)
    db.flush()

    # Loan 1: issued Jan 1, 0% interest, settled in March (must still be active as of Feb 28)
    l1 = Loan(
        person_id=person.id,
        direction=LoanDirection.lent,
        principal=Decimal("10000.00"),
        currency="USD",
        interest_rate=Decimal("0"),
        date_issued=date(2026, 1, 1),
        balance_due=Decimal("0.00"),
        total_paid=Decimal("10000.00"),
        status=LoanStatus.settled,
    )
    # Loan 2: issued April 1 (must NOT exist in Feb 28 snapshot)
    l2 = Loan(
        person_id=person.id,
        direction=LoanDirection.lent,
        principal=Decimal("5000.00"),
        currency="USD",
        interest_rate=Decimal("0"),
        date_issued=date(2026, 4, 1),
        balance_due=Decimal("5000.00"),
        status=LoanStatus.active,
    )
    db.add_all([l1, l2])
    db.flush()

    db.add(
        Payment(
            loan_id=l1.id,
            amount=Decimal("10000.00"),
            payment_date=date(2026, 3, 15),
            method=PaymentMethod.bank_transfer,
        )
    )
    db.flush()

    feb = client.get("/dashboard/?month=2026-02", headers=headers)
    assert feb.status_code == 200
    feb_data = feb.json()
    assert feb_data["as_of_date"] == "2026-02-28"
    usd_feb = next(c for c in feb_data["by_currency"] if c["currency"] == "USD")
    assert usd_feb["total_receivable"] == "10000.00"
    assert usd_feb["active_lent_count"] == 1

    mar = client.get("/dashboard/?month=2026-03", headers=headers)
    assert mar.status_code == 200
    usd_mar = next(c for c in mar.json()["by_currency"] if c["currency"] == "USD")
    assert usd_mar["total_receivable"] == "0.00"
    assert usd_mar["active_lent_count"] == 0


def test_backup_list_orders_newest_first_regardless_of_prefix(client, db, tmp_path, monkeypatch):
    _, token = _create_user_and_token(client, db)
    headers = {"Authorization": f"Bearer {token}"}

    (tmp_path / "backup_20261201_100000").mkdir()
    (tmp_path / "pre_restore_20261205_120000").mkdir()
    (tmp_path / "backup_20261213_180000").mkdir()

    monkeypatch.setattr(settings, "BACKUP_DIR", str(tmp_path))

    res = client.get("/backup/list", headers=headers)
    assert res.status_code == 200
    names = [b["name"] for b in res.json()]
    assert names == [
        "backup_20261213_180000",
        "pre_restore_20261205_120000",
        "backup_20261201_100000",
    ]


def test_auto_backup_dual_destination_and_daily_dedup(client, db, tmp_path, monkeypatch):
    _, token = _create_user_and_token(client, db)
    headers = {"Authorization": f"Bearer {token}"}

    primary_dir = tmp_path / "primary"
    secondary_dir = tmp_path / "secondary"
    uploads_dir = tmp_path / "uploads"
    uploads_dir.mkdir()
    (uploads_dir / "sample.txt").write_text("doc", encoding="utf-8")

    monkeypatch.setattr(settings, "BACKUP_DIR", str(primary_dir))
    monkeypatch.setattr(settings, "SECONDARY_BACKUP_DIR", str(secondary_dir))
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(uploads_dir))
    monkeypatch.setattr(
        backup_api.subprocess,
        "run",
        lambda *a, **kw: subprocess.CompletedProcess(a[0], 0, stdout="-- sql dump\n", stderr=""),
    )

    # Reject same path as primary or relative path
    assert client.patch(
        "/backup/auto-config",
        json={"enabled": True, "secondary_path": str(primary_dir)},
        headers=headers,
    ).status_code == 422
    assert client.patch(
        "/backup/auto-config",
        json={"enabled": True, "secondary_path": "relative/path"},
        headers=headers,
    ).status_code == 422

    # Save valid dual-destination config
    cfg = client.patch(
        "/backup/auto-config",
        json={"enabled": True, "secondary_path": str(secondary_dir)},
        headers=headers,
    )
    assert cfg.status_code == 200
    assert cfg.json()["enabled"] is True
    assert cfg.json()["secondary_writable"] is True

    # Scheduled run writes to BOTH primary and secondary
    first = backup_api.run_scheduled_auto_backup(db, force=False)
    assert first["status"] == "ok"
    bname = first["backup_dir"]
    assert (primary_dir / bname).is_dir()
    assert (secondary_dir / bname).is_dir()
    assert (secondary_dir / bname / "uploads" / "sample.txt").read_text() == "doc"

    # Second scheduled call on the same day is skipped automatically
    second = backup_api.run_scheduled_auto_backup(db, force=False)
    assert second["status"] == "skipped"
    assert second["reason"] == "already_ran_today"

    # /backup/list shows it at the top with mirrored=True
    listed = client.get("/backup/list", headers=headers).json()
    assert listed[0]["name"] == bname
    assert listed[0]["kind"] == "auto"
    assert listed[0]["mirrored"] is True
