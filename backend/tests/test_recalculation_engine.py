from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import pytest
from sqlalchemy import text

from app.models.loan import DayCountMethod, InterestPeriod, InterestType, Loan, LoanDirection, LoanStatus
from app.models.loan_fee import FeeStatus, LoanFee
from app.models.payment import Payment, PaymentMethod
from app.models.person import Person
from app.schemas.loan import LoanCreate, LoanPrecloseRequest, LoanUpdate
from app.schemas.loan_fee import LoanFeeCreate
from app.schemas.payment import PaymentCreate
from app.services import loan_fee_service, loan_service, payment_service
from app.services.recalculation_service import recalculate_loan_state
from app.utils.finance import calculate_emi, get_30_360_days, smart_annualize_rate


def _make_loan(db, **kwargs) -> Loan:
    person = Person(full_name="Test Borrower")
    db.add(person)
    db.flush()

    defaults = dict(
        person_id=person.id,
        direction=LoanDirection.lent,
        principal=Decimal("100000.00"),
        currency="INR",
        interest_rate=Decimal("12.0000"),
        interest_type=InterestType.simple,
        interest_period=InterestPeriod.yearly,
        day_count_method=DayCountMethod.bank_30_360,
        date_issued=date(2026, 1, 1),
        balance_due=Decimal("100000.00"),
        status=LoanStatus.active,
    )
    defaults.update(kwargs)
    loan = Loan(**defaults)
    db.add(loan)
    db.flush()
    return loan


def _reload_loan(db, loan_id):
    return db.execute(text("SELECT * FROM loans WHERE id = :id"), {"id": str(loan_id)}).mappings().first()


def test_emi_formula_12_and_24_months():
    apr = smart_annualize_rate(Decimal("12"), "yearly")
    assert calculate_emi(Decimal("100000"), apr, 12) == Decimal("8884.88")
    assert calculate_emi(Decimal("100000"), apr, 24) == Decimal("4707.35")


def test_simple_30_360_one_month_interest(db):
    loan = _make_loan(db, date_issued=date(2026, 1, 1))
    recalculate_loan_state(db, str(loan.id), commit=False, as_of=date(2026, 2, 1))
    row = _reload_loan(db, loan.id)
    assert Decimal(str(row["total_interest"])) == Decimal("1000.00")
    assert Decimal(str(row["balance_due"])) == Decimal("101000.00")
    assert row["status"] == "active"


def test_dated_late_fee_does_not_rewrite_earlier_payment(db):
    loan = _make_loan(db, date_issued=date(2026, 1, 1))
    p1 = Payment(loan_id=loan.id, amount=Decimal("11000.00"), payment_date=date(2026, 2, 1), method=PaymentMethod.upi)
    f_late = LoanFee(
        loan_id=loan.id,
        fee_name="Late Payment Penalty",
        amount=Decimal("500.00"),
        tax_rate=Decimal("18.00"),
        status=FeeStatus.pending,
        created_at=datetime(2026, 2, 15, 12, 0, tzinfo=timezone.utc),
    )
    db.add_all([p1, f_late])
    db.flush()

    recalculate_loan_state(db, str(loan.id), commit=False, as_of=date(2026, 2, 15))

    p1_row = db.execute(text("SELECT * FROM payments WHERE id = :id"), {"id": str(p1.id)}).mappings().first()
    f_row = db.execute(text("SELECT * FROM loan_fees WHERE id = :id"), {"id": str(f_late.id)}).mappings().first()

    # p1 cleared 1000 interest + 10000 principal untouched by the later fee
    assert Decimal(str(p1_row["interest_component"])) == Decimal("1000.00")
    assert Decimal(str(p1_row["principal_component"])) == Decimal("10000.00")
    assert f_row["status"] == "pending"
    assert Decimal(str(f_row["tax_amount"])) == Decimal("90.00")


def test_tds_persisted_and_total_paid_equals_cash(db):
    loan = _make_loan(db, date_issued=date(2026, 1, 1))
    p1 = Payment(
        loan_id=loan.id,
        amount=Decimal("10000.00"),
        payment_date=date(2026, 2, 1),
        tax_rate=Decimal("10.00"),
        method=PaymentMethod.bank_transfer,
    )
    db.add(p1)
    db.flush()

    recalculate_loan_state(db, str(loan.id), commit=False, as_of=date(2026, 2, 1))

    p1_row = db.execute(text("SELECT * FROM payments WHERE id = :id"), {"id": str(p1.id)}).mappings().first()
    loan_row = _reload_loan(db, loan.id)

    assert Decimal(str(p1_row["interest_component"])) == Decimal("1000.00")
    assert Decimal(str(p1_row["tax_amount"])) == Decimal("100.00")
    assert Decimal(str(p1_row["principal_component"])) == Decimal("9100.00")
    assert Decimal(str(loan_row["total_paid"])) == Decimal("10000.00")
    assert Decimal(str(loan_row["balance_due"])) == Decimal("90900.00")


def test_settled_loan_reopens_when_payment_deleted(db):
    loan = _make_loan(db, date_issued=date(2026, 1, 1))
    p1 = Payment(loan_id=loan.id, amount=Decimal("101000.00"), payment_date=date(2026, 2, 1), method=PaymentMethod.upi)
    db.add(p1)
    db.flush()

    recalculate_loan_state(db, str(loan.id), commit=False, as_of=date(2026, 2, 1))
    assert _reload_loan(db, loan.id)["status"] == "settled"

    db.execute(text("DELETE FROM payments WHERE id = :id"), {"id": str(p1.id)})
    recalculate_loan_state(db, str(loan.id), commit=False, as_of=date(2026, 2, 1))
    reopened = _reload_loan(db, loan.id)
    assert reopened["status"] == "active"
    assert Decimal(str(reopened["balance_due"])) == Decimal("101000.00")


def test_overdue_status_and_writeoff_freezes_at_closed_at(db):
    loan = _make_loan(db, date_issued=date(2026, 1, 1), due_date=date(2026, 2, 1))
    recalculate_loan_state(db, str(loan.id), commit=False, as_of=date(2026, 2, 10))
    assert _reload_loan(db, loan.id)["status"] == "overdue"

    # Mark defaulted with closed_at = 2026-02-01; interest must freeze at 1000.00 even on 2026-04-01
    db.execute(
        text("UPDATE loans SET status = 'defaulted', closed_at = :c WHERE id = :id"),
        {"c": date(2026, 2, 1), "id": str(loan.id)},
    )
    recalculate_loan_state(db, str(loan.id), commit=False, as_of=date(2026, 4, 1))
    frozen = _reload_loan(db, loan.id)
    assert frozen["status"] == "defaulted"
    assert Decimal(str(frozen["total_interest"])) == Decimal("1000.00")
    assert Decimal(str(frozen["balance_due"])) == Decimal("101000.00")


def test_30_360_us_end_of_february_rules():
    assert get_30_360_days(date(2026, 2, 28), date(2026, 3, 31)) == 30
    assert get_30_360_days(date(2026, 2, 28), date(2027, 2, 28)) == 360
    assert get_30_360_days(date(2024, 2, 29), date(2025, 2, 28)) == 360
    assert get_30_360_days(date(2026, 2, 28), date(2026, 3, 1)) == 1
    assert get_30_360_days(date(2026, 1, 31), date(2026, 3, 31)) == 60


def test_compound_interest_monthly_rests_for_yearly_apr(db):
    # 12% p.a. (yearly APR) compound with 30/360 uses monthly rests:
    # Jan: 100,000 * 1% = 1,000.00 -> capitalizes Feb 1 to 101,000.00
    # Feb: 101,000 * 1% = 1,010.00 -> total interest = 2,010.00
    loan = _make_loan(
        db,
        interest_type=InterestType.compound,
        interest_period=InterestPeriod.yearly,
        day_count_method=DayCountMethod.bank_30_360,
        date_issued=date(2026, 1, 1),
    )
    recalculate_loan_state(db, str(loan.id), commit=False, as_of=date(2026, 2, 1))
    m1 = _reload_loan(db, loan.id)
    assert Decimal(str(m1["total_interest"])) == Decimal("1000.00")

    recalculate_loan_state(db, str(loan.id), commit=False, as_of=date(2026, 3, 1))
    m2 = _reload_loan(db, loan.id)
    assert Decimal(str(m2["total_interest"])) == Decimal("2010.00")


def test_automatic_fee_waterfall_and_manual_fee_payment(db):
    loan = _make_loan(db, date_issued=date(2026, 1, 1), interest_rate=Decimal("0"))
    fee = LoanFee(
        loan_id=loan.id,
        fee_name="Processing Fee",
        amount=Decimal("500.00"),
        tax_rate=Decimal("18.00"),  # total fee = 590.00
        status=FeeStatus.pending,
        created_at=datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc),
    )
    db.add(fee)
    db.flush()

    # Manual payment explicitly clearing the 590 fee + 410 principal
    p_manual = Payment(
        loan_id=loan.id,
        amount=Decimal("1000.00"),
        payment_date=date(2026, 1, 10),
        method=PaymentMethod.bank_transfer,
        is_manual=True,
        principal_component=Decimal("410.00"),
        interest_component=Decimal("0.00"),
        fee_component=Decimal("590.00"),
        tax_amount=Decimal("0.00"),
    )
    db.add(p_manual)
    db.flush()

    recalculate_loan_state(db, str(loan.id), commit=False, as_of=date(2026, 1, 15))

    f_row = db.execute(text("SELECT status, tax_amount FROM loan_fees WHERE id = :id"), {"id": str(fee.id)}).mappings().first()
    l_row = _reload_loan(db, loan.id)
    assert f_row["status"] == "paid"
    assert Decimal(str(f_row["tax_amount"])) == Decimal("90.00")
    assert Decimal(str(l_row["balance_due"])) == Decimal("99590.00")


def test_preclose_quote_and_atomic_execution(db):
    loan = _make_loan(db, date_issued=date(2026, 1, 1))
    quote = loan_service.get_preclose_quote(
        db, loan.id, settlement_date=date(2026, 2, 1),
        penalty=Decimal("1000.00"), tax_rate=Decimal("18.00"),
    )
    assert Decimal(quote["balance_as_of"]) == Decimal("101000.00")
    assert Decimal(quote["penalty_tax"]) == Decimal("180.00")
    assert Decimal(quote["final_payoff"]) == Decimal("102180.00")

    summary = loan_service.preclose(
        db,
        loan.id,
        LoanPrecloseRequest(
            settlement_date=date(2026, 2, 1),
            penalty=Decimal("1000.00"),
            tax_rate=Decimal("18.00"),
            method=PaymentMethod.bank_transfer,
        ),
    )
    assert summary["status"] == "settled"
    assert Decimal(str(summary["balance_due"])) == Decimal("0.00")
    fee_statuses = db.execute(
        text("SELECT status FROM loan_fees WHERE loan_id = :id"), {"id": str(loan.id)}
    ).scalars().all()
    assert fee_statuses == ["paid"]


def test_currency_locked_after_payment_exists(db):
    loan = _make_loan(db, date_issued=date(2026, 1, 1), currency="INR")
    # Allowed before any payments or fees
    loan_service.update(db, loan.id, LoanUpdate(currency="EUR"))
    assert _reload_loan(db, loan.id)["currency"].strip() == "EUR"

    # Add a payment -> subsequent currency change must fail with 422
    db.add(Payment(loan_id=loan.id, amount=Decimal("1000.00"), payment_date=date(2026, 1, 5), method=PaymentMethod.upi))
    db.flush()

    with pytest.raises(Exception) as exc:
        loan_service.update(db, loan.id, LoanUpdate(currency="USD"))
    assert getattr(exc.value, "status_code", None) == 422


def test_create_loan_respects_supplied_emi_amount(db):
    person = Person(full_name="Custom EMI Borrower")
    db.add(person)
    db.flush()

    # Custom EMI without tenure must be preserved
    custom = loan_service.create(
        db,
        LoanCreate(
            person_id=person.id,
            direction=LoanDirection.borrowed,
            principal=Decimal("50000.00"),
            interest_rate=Decimal("10.00"),
            date_issued=date(2026, 1, 1),
            emi_amount=Decimal("4500.00"),
        ),
    )
    assert Decimal(str(custom.emi_amount)) == Decimal("4500.00")

    # Omitted EMI with tenure still auto-computes
    auto = loan_service.create(
        db,
        LoanCreate(
            person_id=person.id,
            direction=LoanDirection.borrowed,
            principal=Decimal("100000.00"),
            interest_rate=Decimal("12.00"),
            interest_period=InterestPeriod.yearly,
            tenure_months=12,
            date_issued=date(2026, 1, 1),
        ),
    )
    assert Decimal(str(auto.emi_amount)) == Decimal("8884.88")


def test_compound_interest_does_not_capitalize_mid_month_on_payment(db):
    # Jan 1-16 (15d): 500.00 accrued; 100.00 payment leaves 400.00 unpaid in-period
    # Jan 16-Feb 1 (15d): still accrues on 100,000 (500.00, NOT 502.00)
    # Feb 1: unpaid 900.00 capitalizes -> Feb accrues on 100,900 = 1,009.00 (total 2,009.00)
    loan = _make_loan(
        db,
        interest_type=InterestType.compound,
        interest_period=InterestPeriod.yearly,
        day_count_method=DayCountMethod.bank_30_360,
        date_issued=date(2026, 1, 1),
    )
    p1 = Payment(
        loan_id=loan.id,
        amount=Decimal("100.00"),
        payment_date=date(2026, 1, 16),
        method=PaymentMethod.upi,
    )
    db.add(p1)
    db.flush()

    recalculate_loan_state(db, str(loan.id), commit=False, as_of=date(2026, 2, 1))
    assert Decimal(str(_reload_loan(db, loan.id)["total_interest"])) == Decimal("1000.00")

    recalculate_loan_state(db, str(loan.id), commit=False, as_of=date(2026, 3, 1))
    assert Decimal(str(_reload_loan(db, loan.id)["total_interest"])) == Decimal("2009.00")


def test_future_dated_payment_fee_and_preclose_rejected_but_quote_allowed(db):
    loan = _make_loan(db, date_issued=date(2026, 1, 1))
    tomorrow = date.today() + timedelta(days=1)

    with pytest.raises(Exception) as pay_exc:
        payment_service.create(
            db,
            PaymentCreate(
                loan_id=loan.id,
                amount=Decimal("1000.00"),
                payment_date=tomorrow,
                method=PaymentMethod.upi,
            ),
        )
    assert getattr(pay_exc.value, "status_code", None) == 422

    with pytest.raises(Exception) as fee_exc:
        loan_fee_service.create(
            db,
            LoanFeeCreate(
                loan_id=loan.id,
                fee_name="Late Fee",
                amount=Decimal("250.00"),
                created_at=datetime.combine(tomorrow, datetime.min.time(), tzinfo=timezone.utc),
            ),
        )
    assert getattr(fee_exc.value, "status_code", None) == 422

    # Future quote is allowed for planning, but future execution is rejected (#76)
    quote = loan_service.get_preclose_quote(db, loan.id, settlement_date=tomorrow)
    assert Decimal(quote["final_payoff"]) > Decimal("100000.00")

    with pytest.raises(Exception) as preclose_exc:
        loan_service.preclose(
            db,
            loan.id,
            LoanPrecloseRequest(settlement_date=tomorrow, method=PaymentMethod.bank_transfer),
        )
    assert getattr(preclose_exc.value, "status_code", None) == 422
