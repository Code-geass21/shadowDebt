from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
import re
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.alerts import get_active_alert_count
from app.config import settings
from app.database import SessionLocal, get_db
from app.services.interest_service import accrue_interest
from app.services.recalculation_service import simulate_loan_as_of
from app.services.trends_service import get_lending_trends
from app.worker import ACCRUAL_ADVISORY_LOCK_ID

router = APIRouter()

MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")


def _dec(val) -> Decimal:
    return Decimal(str(val or 0)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _run_portfolio_accrual_bg():
    db = SessionLocal()
    locked = False
    try:
        locked = bool(
            db.execute(
                text("SELECT pg_try_advisory_lock(:lock_id)"),
                {"lock_id": ACCRUAL_ADVISORY_LOCK_ID},
            ).scalar()
        )
        if not locked:
            return
        accrue_interest(db)
    finally:
        if locked:
            try:
                db.execute(
                    text("SELECT pg_advisory_unlock(:lock_id)"),
                    {"lock_id": ACCRUAL_ADVISORY_LOCK_ID},
                )
                db.commit()
            except Exception:
                pass
        db.close()


def _build_as_of_dashboard(db: Session, month: str) -> dict:
    dt = datetime.strptime(month, "%Y-%m").date()
    month_start = dt.replace(day=1)
    next_month = (
        date(month_start.year + 1, 1, 1)
        if month_start.month == 12
        else date(month_start.year, month_start.month + 1, 1)
    )
    as_of_date = min(next_month - timedelta(days=1), date.today())

    loans = (
        db.execute(
            text("""
                SELECT l.*, p.full_name AS person_name
                FROM loans l
                JOIN persons p ON p.id = l.person_id
                WHERE l.date_issued <= :as_of
                ORDER BY l.date_issued DESC
            """),
            {"as_of": as_of_date},
        )
        .mappings()
        .all()
    )

    payments = (
        db.execute(
            text("""
                SELECT * FROM payments
                WHERE payment_date <= :as_of
                ORDER BY payment_date ASC, created_at ASC
            """),
            {"as_of": as_of_date},
        )
        .mappings()
        .all()
    )

    fees = (
        db.execute(
            text("""
                SELECT * FROM loan_fees
                WHERE status != 'waived'
                ORDER BY created_at ASC
            """)
        )
        .mappings()
        .all()
    )

    pays_by_loan: dict = {}
    for p in payments:
        pays_by_loan.setdefault(p["loan_id"], []).append(dict(p))

    fees_by_loan: dict = {}
    for f in fees:
        fees_by_loan.setdefault(f["loan_id"], []).append(dict(f))

    snapshots = [
        simulate_loan_as_of(
            dict(l),
            pays_by_loan.get(l["id"], []),
            fees_by_loan.get(l["id"], []),
            as_of_date,
        )
        for l in loans
    ]

    open_statuses = {"active", "partial", "overdue"}
    active_lent_count = sum(1 for s in snapshots if s["direction"] == "lent" and s["status"] in open_statuses)
    active_borrowed_count = sum(1 for s in snapshots if s["direction"] == "borrowed" and s["status"] in open_statuses)
    overdue_count = sum(1 for s in snapshots if s["status"] == "overdue")
    settled_count = sum(1 for s in snapshots if s["status"] == "settled")

    buckets: dict[str, dict] = {}
    for s in snapshots:
        cur = s["currency"]
        if cur not in buckets:
            buckets[cur] = {
                "currency": cur,
                "active_lent_count": 0,
                "active_borrowed_count": 0,
                "total_receivable": Decimal("0.00"),
                "total_payable": Decimal("0.00"),
                "expected_monthly_in": Decimal("0.00"),
                "expected_monthly_out": Decimal("0.00"),
                "interest_accrued": Decimal("0.00"),
                "bad_debt": Decimal("0.00"),
            }
        b = buckets[cur]
        if s["status"] in open_statuses:
            if s["direction"] == "lent":
                b["active_lent_count"] += 1
                b["total_receivable"] += s["balance_due"]
                b["interest_accrued"] += s["total_interest"]
                if s["emi_amount"] is not None:
                    b["expected_monthly_in"] += s["emi_amount"]
            else:
                b["active_borrowed_count"] += 1
                b["total_payable"] += s["balance_due"]
                if s["emi_amount"] is not None:
                    b["expected_monthly_out"] += s["emi_amount"]
        elif s["status"] == "defaulted" and s["direction"] == "lent":
            b["bad_debt"] += s["balance_due"]

    sorted_currencies = sorted(
        buckets.keys(),
        key=lambda c: (c != settings.DEFAULT_CURRENCY, c),
    )
    by_currency = []
    for cur in sorted_currencies:
        b = buckets[cur]
        rec = _dec(b["total_receivable"])
        pay = _dec(b["total_payable"])
        exp_in = _dec(b["expected_monthly_in"])
        exp_out = _dec(b["expected_monthly_out"])
        by_currency.append({
            "currency": cur,
            "active_lent_count": b["active_lent_count"],
            "active_borrowed_count": b["active_borrowed_count"],
            "total_receivable": str(rec),
            "total_payable": str(pay),
            "net_principal_balance": str(rec - pay),
            "expected_monthly_in": str(exp_in),
            "expected_monthly_out": str(exp_out),
            "net_monthly_cashflow": str(exp_in - exp_out),
            "interest_accrued": str(_dec(b["interest_accrued"])),
            "bad_debt": str(_dec(b["bad_debt"])),
        })

    if not by_currency:
        by_currency = [
            {
                "currency": settings.DEFAULT_CURRENCY,
                "active_lent_count": 0,
                "active_borrowed_count": 0,
                "total_receivable": "0.00",
                "total_payable": "0.00",
                "net_principal_balance": "0.00",
                "expected_monthly_in": "0.00",
                "expected_monthly_out": "0.00",
                "net_monthly_cashflow": "0.00",
                "interest_accrued": "0.00",
                "bad_debt": "0.00",
            }
        ]

    def _serialize_loan_row(s: dict) -> dict:
        return {
            "id": str(s["id"]),
            "direction": s["direction"],
            "status": s["status"],
            "currency": s["currency"],
            "principal": str(_dec(s["principal"])),
            "balance_due": str(_dec(s["balance_due"])),
            "due_date": s["due_date"].isoformat() if s["due_date"] else None,
            "days_overdue": s["days_overdue"],
            "days_until_due": s["days_until_due"],
            "person_name": s["person_name"],
        }

    overdue = [
        _serialize_loan_row(s)
        for s in sorted(
            (s for s in snapshots if s["status"] == "overdue"),
            key=lambda x: x["days_overdue"] or 0,
            reverse=True,
        )[:5]
    ]
    due_soon = [
        _serialize_loan_row(s)
        for s in sorted(
            (
                s for s in snapshots
                if s["days_until_due"] is not None and 0 <= s["days_until_due"] <= settings.ALERT_LEAD_DAYS
            ),
            key=lambda x: x["days_until_due"],
        )[:5]
    ]
    recent = [_serialize_loan_row(s) for s in snapshots[:5]]

    unread_alerts = int(
        db.execute(
            text("""
                SELECT COUNT(*)
                FROM alerts
                WHERE trigger_date <= :as_of
                  AND (is_dismissed = FALSE OR dismissed_at::date > :as_of)
            """),
            {"as_of": as_of_date},
        ).scalar()
        or 0
    )

    primary = by_currency[0]
    summary = {
        "active_lent_count": active_lent_count,
        "active_borrowed_count": active_borrowed_count,
        "overdue_count": overdue_count,
        "settled_count": settled_count,
        "currency": primary["currency"],
        "total_receivable": primary["total_receivable"],
        "total_payable": primary["total_payable"],
        "expected_monthly_in": primary["expected_monthly_in"],
        "expected_monthly_out": primary["expected_monthly_out"],
        "interest_accrued": primary["interest_accrued"],
    }

    return {
        "summary": summary,
        "by_currency": by_currency,
        "overdue": overdue,
        "due_soon": due_soon,
        "recent_loans": recent,
        "unread_alerts": unread_alerts,
        "bad_debt": primary["bad_debt"],
        "filter_month": month,
        "as_of_date": as_of_date.isoformat(),
    }


@router.get("/")
def get_dashboard(month: Optional[str] = None, db: Session = Depends(get_db)):
    if month:
        if not MONTH_RE.match(month):
            raise HTTPException(status_code=422, detail="month must be in YYYY-MM format")
        return _build_as_of_dashboard(db, month)

    date_filter = ""
    params = {}

    counts_row = (
        db.execute(
            text(f"""
        SELECT
            COUNT(*) FILTER (WHERE direction = 'lent'     AND status NOT IN ('settled','cancelled','defaulted')) AS active_lent_count,
            COUNT(*) FILTER (WHERE direction = 'borrowed' AND status NOT IN ('settled','cancelled','defaulted')) AS active_borrowed_count,
            COUNT(*) FILTER (WHERE status = 'overdue')                                                           AS overdue_count,
            COUNT(*) FILTER (WHERE status = 'settled')                                                           AS settled_count
        FROM loans
        WHERE 1=1 {date_filter}
    """),
            params,
        )
        .mappings()
        .first()
    )

    currency_rows = (
        db.execute(
            text(f"""
        SELECT
            currency,
            COUNT(*) FILTER (WHERE direction = 'lent'     AND status NOT IN ('settled','cancelled','defaulted')) AS active_lent_count,
            COUNT(*) FILTER (WHERE direction = 'borrowed' AND status NOT IN ('settled','cancelled','defaulted')) AS active_borrowed_count,
            COALESCE(SUM(balance_due)    FILTER (WHERE direction = 'lent'     AND status NOT IN ('settled','cancelled','defaulted')), 0) AS total_receivable,
            COALESCE(SUM(balance_due)    FILTER (WHERE direction = 'borrowed' AND status NOT IN ('settled','cancelled','defaulted')), 0) AS total_payable,
            COALESCE(SUM(emi_amount)     FILTER (WHERE direction = 'lent'     AND status NOT IN ('settled','cancelled','defaulted')), 0) AS expected_monthly_in,
            COALESCE(SUM(emi_amount)     FILTER (WHERE direction = 'borrowed' AND status NOT IN ('settled','cancelled','defaulted')), 0) AS expected_monthly_out,
            COALESCE(SUM(total_interest) FILTER (WHERE direction = 'lent'     AND status NOT IN ('settled','cancelled','defaulted')), 0) AS interest_accrued,
            COALESCE(SUM(balance_due)    FILTER (WHERE direction = 'lent'     AND status = 'defaulted'), 0) AS bad_debt
        FROM loans
        WHERE 1=1 {date_filter}
        GROUP BY currency
        ORDER BY (currency = :default_curr) DESC, currency ASC
    """),
            {**params, "default_curr": settings.DEFAULT_CURRENCY},
        )
        .mappings()
        .all()
    )

    by_currency = []
    for r in currency_rows:
        receivable = _dec(r["total_receivable"])
        payable = _dec(r["total_payable"])
        exp_in = _dec(r["expected_monthly_in"])
        exp_out = _dec(r["expected_monthly_out"])
        by_currency.append({
            "currency": r["currency"].strip(),
            "active_lent_count": int(r["active_lent_count"]),
            "active_borrowed_count": int(r["active_borrowed_count"]),
            "total_receivable": str(receivable),
            "total_payable": str(payable),
            "net_principal_balance": str(receivable - payable),
            "expected_monthly_in": str(exp_in),
            "expected_monthly_out": str(exp_out),
            "net_monthly_cashflow": str(exp_in - exp_out),
            "interest_accrued": str(_dec(r["interest_accrued"])),
            "bad_debt": str(_dec(r["bad_debt"])),
        })

    if not by_currency:
        by_currency = [
            {
                "currency": settings.DEFAULT_CURRENCY,
                "active_lent_count": 0,
                "active_borrowed_count": 0,
                "total_receivable": "0.00",
                "total_payable": "0.00",
                "net_principal_balance": "0.00",
                "expected_monthly_in": "0.00",
                "expected_monthly_out": "0.00",
                "net_monthly_cashflow": "0.00",
                "interest_accrued": "0.00",
                "bad_debt": "0.00",
            }
        ]

    overdue = (
        db.execute(
            text(f"""
        SELECT id, direction, status, currency, principal, balance_due, due_date, days_overdue, person_name
        FROM v_loan_summary
        WHERE status = 'overdue' {date_filter}
        ORDER BY days_overdue DESC LIMIT 5
    """),
            params,
        )
        .mappings()
        .all()
    )

    due_soon = (
        db.execute(
            text(f"""
        SELECT id, direction, status, currency, principal, balance_due, due_date, days_until_due, person_name
        FROM v_loan_summary
        WHERE days_until_due <= :lead_days AND days_until_due IS NOT NULL {date_filter}
        ORDER BY days_until_due ASC LIMIT 5
    """),
            {**params, "lead_days": settings.ALERT_LEAD_DAYS},
        )
        .mappings()
        .all()
    )

    recent = (
        db.execute(
            text(f"""
        SELECT id, direction, status, currency, principal, balance_due, due_date, person_name
        FROM v_loan_summary
        WHERE 1=1 {date_filter}
        ORDER BY date_issued DESC LIMIT 5
    """),
            params,
        )
        .mappings()
        .all()
    )

    unread_alerts = get_active_alert_count(db)

    # Keep primary currency summary for backward compatibility while exposing full per-currency breakdown
    primary = by_currency[0]
    summary = {
        "active_lent_count": int(counts_row["active_lent_count"]) if counts_row else 0,
        "active_borrowed_count": int(counts_row["active_borrowed_count"]) if counts_row else 0,
        "overdue_count": int(counts_row["overdue_count"]) if counts_row else 0,
        "settled_count": int(counts_row["settled_count"]) if counts_row else 0,
        "currency": primary["currency"],
        "total_receivable": primary["total_receivable"],
        "total_payable": primary["total_payable"],
        "expected_monthly_in": primary["expected_monthly_in"],
        "expected_monthly_out": primary["expected_monthly_out"],
        "interest_accrued": primary["interest_accrued"],
    }

    return {
        "summary": summary,
        "by_currency": by_currency,
        "overdue": [dict(r) for r in overdue],
        "due_soon": [dict(r) for r in due_soon],
        "recent_loans": [dict(r) for r in recent],
        "unread_alerts": unread_alerts,
        "bad_debt": primary["bad_debt"],
        "filter_month": month,
    }


@router.get("/trends")
def lending_trends(
    months: int = Query(18, ge=1, le=60),
    currency: Optional[str] = Query(None, min_length=3, max_length=3),
    db: Session = Depends(get_db),
):
    return get_lending_trends(db, months=months, currency=currency.upper() if currency else None)


@router.post("/accrue-interest")
def trigger_interest_accrual(
    background_tasks: BackgroundTasks,
    loan_id: Optional[UUID] = Query(None),
    db: Session = Depends(get_db),
):
    if loan_id is not None:
        stats = accrue_interest(db, loan_id=str(loan_id))
        return {"status": "ok", "stats": stats}

    background_tasks.add_task(_run_portfolio_accrual_bg)
    return JSONResponse(
        status_code=202,
        content={"status": "accepted", "detail": "Portfolio interest accrual queued in background."},
    )
