import calendar
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.utils.finance import (
    add_months,
    calculate_pro_rata_interest,
    calculate_tax,
    get_30_360_days,
    smart_annualize_rate,
)


def _get_next_month_start(current_date: date) -> date:
    _, last_day = calendar.monthrange(current_date.year, current_date.month)
    return date(current_date.year, current_date.month, last_day) + timedelta(days=1)


def _next_compound_boundary(current_date: date, period: str) -> date:
    """
    Calendar-aligned compounding boundaries (#74):
    - daily: next calendar day
    - weekly: next Monday
    - monthly: 1st of next calendar month
    - yearly: January 1st of next calendar year
    Convention is intentionally calendar-aligned (matching standard bank
    month-end / year-end posting) rather than loan-anniversary based.
    """
    if period == "daily":
        return current_date + timedelta(days=1)
    if period == "weekly":
        days_to_next_week = 7 - current_date.weekday()
        return current_date + timedelta(days=days_to_next_week)
    if period == "yearly":
        return date(current_date.year + 1, 1, 1)
    return _get_next_month_start(current_date)


def _to_event_date(val, fallback: date) -> date:
    if val is None:
        return fallback
    if isinstance(val, datetime):
        return val.date()
    return val


def _normalize_ts(val) -> datetime:
    if isinstance(val, datetime):
        return val if val.tzinfo is not None else val.replace(tzinfo=timezone.utc)
    return datetime.min.replace(tzinfo=timezone.utc)


def recalculate_loan_state(
    db: Session,
    loan_id: str,
    commit: bool = True,
    as_of: Optional[date] = None,
):
    # 1. Lock the loan row to prevent API vs worker race conditions (#31)
    loan = (
        db.execute(
            text("SELECT * FROM loans WHERE id = :id FOR UPDATE"),
            {"id": str(loan_id)},
        )
        .mappings()
        .first()
    )
    if not loan:
        return

    # Cancelled loans remain manually wiped at 0
    if loan["status"] == "cancelled":
        db.execute(text("DELETE FROM interest_ledger WHERE loan_id = :id"), {"id": str(loan_id)})
        db.execute(
            text(
                "UPDATE loans SET total_interest = 0, balance_due = 0, updated_at = NOW() WHERE id = :id"
            ),
            {"id": str(loan_id)},
        )
        if commit:
            db.commit()
        return

    # Clear old ledger inside the row lock
    db.execute(text("DELETE FROM interest_ledger WHERE loan_id = :id"), {"id": str(loan_id)})

    payments = (
        db.execute(
            text(
                "SELECT * FROM payments WHERE loan_id = :id ORDER BY payment_date ASC, created_at ASC"
            ),
            {"id": str(loan_id)},
        )
        .mappings()
        .all()
    )

    fees = (
        db.execute(
            text(
                "SELECT * FROM loan_fees WHERE loan_id = :id AND status != 'waived' ORDER BY created_at ASC"
            ),
            {"id": str(loan_id)},
        )
        .mappings()
        .all()
    )

    principal_balance = Decimal(str(loan["principal"]))
    entered_rate = Decimal(str(loan["interest_rate"]))
    interest_period = str(loan["interest_period"] or "yearly")
    interest_type = str(loan.get("interest_type") or "simple")

    # Use the stored day_count_method column (#25)
    day_count_method = str(loan.get("day_count_method") or "actual_365")
    use_360 = day_count_method == "bank_30_360"

    is_defaulted = loan["status"] == "defaulted"
    today = as_of or date.today()
    # Freeze accrual at closed_at for defaulted loans (#19)
    if is_defaulted:
        target_date = loan.get("closed_at") or today
    else:
        target_date = today

    total_interest_accrued = Decimal("0.00")
    total_paid = Decimal("0.00")  # Strictly SUM(payment.amount) (#17)

    # Separate compounded vs in-period unpaid interest so compounding only happens at period boundaries (#30)
    compounded_interest = Decimal("0.00")
    pending_period_interest = Decimal("0.00")

    def total_unpaid_interest() -> Decimal:
        return compounded_interest + pending_period_interest

    def reduce_unpaid_interest(amount: Decimal) -> Decimal:
        nonlocal compounded_interest, pending_period_interest
        rem = amount
        if rem >= compounded_interest:
            rem -= compounded_interest
            compounded_interest = Decimal("0.00")
        else:
            compounded_interest -= rem
            return amount

        if rem >= pending_period_interest:
            cleared_pending = pending_period_interest
            pending_period_interest = Decimal("0.00")
            return amount - (rem - cleared_pending)
        else:
            pending_period_interest -= rem
            return amount

    def accrue_between(start_d: date, end_d: date, current_principal: Decimal):
        nonlocal total_interest_accrued, compounded_interest, pending_period_interest

        if end_d <= start_d or entered_rate <= 0 or current_principal <= 0:
            return

        curr = start_d
        annual_rate = smart_annualize_rate(entered_rate, interest_period)
        divisor = Decimal("360") if use_360 else Decimal("365")

        while curr < end_d:
            next_month = _get_next_month_start(curr)
            next_comp = (
                _next_compound_boundary(curr, interest_period)
                if interest_type == "compound"
                else next_month
            )

            if interest_type == "compound" and interest_period == "daily":
                # Keep monthly rows in interest_ledger while applying exact daily compounding
                chunk_end = min(next_month, end_d)
                days_in_chunk = (
                    get_30_360_days(curr, chunk_end)
                    if use_360
                    else (chunk_end - curr).days
                )
                if days_in_chunk > 0:
                    base = current_principal + compounded_interest
                    daily_rate = (annual_rate / Decimal("100")) / divisor
                    chunk_int = (
                        base * ((Decimal("1") + daily_rate) ** days_in_chunk - Decimal("1"))
                    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

                    if chunk_int > 0:
                        db.execute(
                            text("""
                                INSERT INTO interest_ledger (
                                    loan_id, period_start, period_end,
                                    opening_balance, interest_accrued, closing_balance,
                                    calc_type, rate_applied
                                ) VALUES (
                                    :lid, :start, :end, :open_bal, :interest, :close_bal, :calc, :rate
                                )
                            """),
                            {
                                "lid": str(loan_id),
                                "start": curr,
                                "end": chunk_end - timedelta(days=1),
                                "open_bal": float(base),
                                "interest": float(chunk_int),
                                "close_bal": float(base + chunk_int),
                                "calc": interest_type,
                                "rate": float(entered_rate),
                            },
                        )
                        compounded_interest += chunk_int
                        total_interest_accrued += chunk_int
                curr = chunk_end
                continue

            chunk_end = min(next_month, next_comp, end_d)
            days_in_chunk = (
                get_30_360_days(curr, chunk_end)
                if use_360
                else (chunk_end - curr).days
            )

            if days_in_chunk > 0:
                base = (
                    current_principal + compounded_interest
                    if interest_type == "compound"
                    else current_principal
                )
                chunk_int = calculate_pro_rata_interest(
                    principal=base,
                    entered_rate=entered_rate,
                    days=days_in_chunk,
                    period=interest_period,
                    use_360=use_360,
                )

                if chunk_int > 0:
                    db.execute(
                        text("""
                            INSERT INTO interest_ledger (
                                loan_id, period_start, period_end,
                                opening_balance, interest_accrued, closing_balance,
                                calc_type, rate_applied
                            ) VALUES (
                                :lid, :start, :end, :open_bal, :interest, :close_bal, :calc, :rate
                            )
                        """),
                        {
                            "lid": str(loan_id),
                            "start": curr,
                            "end": chunk_end - timedelta(days=1),
                            "open_bal": float(base),
                            "interest": float(chunk_int),
                            "close_bal": float(base + chunk_int),
                            "calc": interest_type,
                            "rate": float(entered_rate),
                        },
                    )
                    pending_period_interest += chunk_int
                    total_interest_accrued += chunk_int

            # Capitalize ONLY when crossing an actual compounding period boundary (#30)
            if interest_type == "compound" and chunk_end == next_comp:
                compounded_interest += pending_period_interest
                pending_period_interest = Decimal("0.00")

            curr = chunk_end

    # Build unified chronological event stream: dated fees (priority 0) before same-day payments (priority 1) (#16)
    events = []
    min_ts = datetime.min.replace(tzinfo=timezone.utc)

    for f in fees:
        f_date = _to_event_date(f.get("created_at"), loan["date_issued"])
        ts = f.get("created_at") or min_ts
        events.append((f_date, 0, ts, "fee", f))

    for p in payments:
        p_date = p["payment_date"]
        ts = p.get("created_at") or min_ts
        events.append((p_date, 1, ts, "payment", p))

    events.sort(key=lambda e: (e[0], e[1], e[2]))

    last_event_date = loan["date_issued"]
    open_fees = []  # FIFO list of {"row": f, "tax": Decimal, "remaining": Decimal}

    for ev_date, _, _, ev_type, row in events:
        # Cap accrual at target_date defensively (#19, #76)
        accrue_until = min(ev_date, target_date)
        if accrue_until > last_event_date:
            accrue_between(last_event_date, accrue_until, principal_balance)
            last_event_date = accrue_until

        if ev_type == "fee":
            fee_amt = Decimal(str(row["amount"]))
            fee_tax_rate = Decimal(str(row.get("tax_rate") or 0))
            fee_tax = calculate_tax(fee_amt, fee_tax_rate)
            open_fees.append({
                "row": row,
                "tax": fee_tax,
                "remaining": fee_amt + fee_tax,
            })
        else:
            payment = row
            cash_paid = Decimal(str(payment["amount"]))
            total_paid += cash_paid

            if payment.get("is_manual", False):
                # Manual / Bank statement split (#18)
                manual_prin = Decimal(str(payment.get("principal_component") or 0))
                manual_int = Decimal(str(payment.get("interest_component") or 0))
                manual_fee = Decimal(str(payment.get("fee_component") or 0))

                # Apply manual fee_component against pending fees (FIFO)
                fee_left = manual_fee
                for fee_item in open_fees:
                    if fee_left <= 0:
                        break
                    if fee_item["remaining"] <= 0:
                        continue
                    if fee_left >= fee_item["remaining"]:
                        fee_left -= fee_item["remaining"]
                        fee_item["remaining"] = Decimal("0.00")
                    else:
                        fee_item["remaining"] -= fee_left
                        fee_left = Decimal("0.00")

                principal_balance -= manual_prin
                available_int = total_unpaid_interest()
                if manual_int > available_int:
                    # Bank charged more interest than model accrued; recognize the variance instead of discarding it
                    total_interest_accrued += (manual_int - available_int)
                    compounded_interest = Decimal("0.00")
                    pending_period_interest = Decimal("0.00")
                else:
                    reduce_unpaid_interest(manual_int)
            else:
                # Automatic waterfall: Fees (FIFO) -> Interest -> Principal (#16, #17)
                cash_left = cash_paid
                pay_tax_rate = Decimal(str(payment.get("tax_rate") or 0))

                fees_cleared = Decimal("0.00")
                for fee_item in open_fees:
                    if cash_left <= 0:
                        break
                    if fee_item["remaining"] <= 0:
                        continue
                    if cash_left >= fee_item["remaining"]:
                        fees_cleared += fee_item["remaining"]
                        cash_left -= fee_item["remaining"]
                        fee_item["remaining"] = Decimal("0.00")
                    else:
                        fees_cleared += cash_left
                        fee_item["remaining"] -= cash_left
                        cash_left = Decimal("0.00")

                avail_int = total_unpaid_interest()
                if cash_left >= avail_int:
                    interest_cleared = avail_int
                    reduce_unpaid_interest(avail_int)
                    cash_left -= avail_int
                else:
                    interest_cleared = cash_left
                    reduce_unpaid_interest(cash_left)
                    cash_left = Decimal("0.00")

                # Compute & persist TDS on cleared interest (#17)
                tax_amount = calculate_tax(interest_cleared, pay_tax_rate)
                cash_left += tax_amount

                principal_cleared = cash_left if cash_left > 0 else Decimal("0.00")
                if principal_cleared > 0:
                    principal_balance -= principal_cleared

                # Only write back if components actually changed
                old_int = Decimal(str(payment.get("interest_component") or 0))
                old_prin = Decimal(str(payment.get("principal_component") or 0))
                old_fee = Decimal(str(payment.get("fee_component") or 0))
                old_tax = Decimal(str(payment.get("tax_amount") or 0))
                if (
                    old_int != interest_cleared
                    or old_prin != principal_cleared
                    or old_fee != fees_cleared
                    or old_tax != tax_amount
                ):
                    db.execute(
                        text("""
                            UPDATE payments
                            SET interest_component = :int_comp,
                                principal_component = :prin_comp,
                                fee_component = :fee_comp,
                                tax_amount = :tax_amt
                            WHERE id = :pid
                        """),
                        {
                            "int_comp": float(interest_cleared),
                            "prin_comp": float(principal_cleared),
                            "fee_comp": float(fees_cleared),
                            "tax_amt": float(tax_amount),
                            "pid": str(payment["id"]),
                        },
                    )

    # Persist fee status (paid/pending) and stored tax_amount (#16, #17)
    unpaid_fees = Decimal("0.00")
    for fee_item in open_fees:
        f_row = fee_item["row"]
        new_fee_status = "paid" if fee_item["remaining"] <= Decimal("0.00") else "pending"
        unpaid_fees += max(Decimal("0.00"), fee_item["remaining"])

        old_fee_tax = Decimal(str(f_row.get("tax_amount") or 0))
        if f_row["status"] != new_fee_status or old_fee_tax != fee_item["tax"]:
            db.execute(
                text("UPDATE loan_fees SET status = :st, tax_amount = :tx WHERE id = :fid"),
                {
                    "st": new_fee_status,
                    "tx": float(fee_item["tax"]),
                    "fid": str(f_row["id"]),
                },
            )

    # Final interest accrual up to target_date (today or closed_at)
    if target_date > last_event_date:
        accrue_between(last_event_date, target_date, principal_balance)

    balance_due = principal_balance + total_unpaid_interest() + unpaid_fees

    # Compute status dynamically — settled is NEVER sticky (#11), overdue IS set (#12)
    if is_defaulted:
        new_status = "defaulted"
        balance_due = max(Decimal("0.00"), balance_due)
    elif balance_due <= Decimal("0.00"):
        new_status = "settled"
        balance_due = Decimal("0.00")
    else:
        is_overdue = False
        if loan.get("due_date") and loan["due_date"] < today:
            is_overdue = True
        elif (
            loan.get("emi_start_date")
            and loan.get("tenure_months")
            and loan.get("emi_amount")
        ):
            past_emis = sum(
                1
                for i in range(int(loan["tenure_months"]))
                if add_months(loan["emi_start_date"], i) < today
            )
            if past_emis > 0 and total_paid < Decimal(str(loan["emi_amount"])) * past_emis:
                is_overdue = True

        if is_overdue:
            new_status = "overdue"
        elif total_paid > Decimal("0.00"):
            new_status = "partial"
        else:
            new_status = "active"

    db.execute(
        text("""
            UPDATE loans
            SET total_paid = :paid,
                total_interest = :interest,
                balance_due = :balance,
                status = :status,
                updated_at = NOW()
            WHERE id = :id
        """),
        {
            "paid": float(total_paid),
            "interest": float(total_interest_accrued),
            "balance": float(balance_due),
            "status": new_status,
            "id": str(loan_id),
        },
    )

    if new_status != "overdue":
        db.execute(
            text("""
                UPDATE alerts
                SET is_dismissed = TRUE, dismissed_at = NOW()
                WHERE loan_id = :id AND alert_type = 'overdue' AND is_dismissed = FALSE
            """),
            {"id": str(loan_id)},
        )

    if loan["status"] == "settled" and new_status != "settled":
        # Loan was reopened (e.g., settlement payment deleted): dismiss stale settled notice
        db.execute(
            text("""
                UPDATE alerts
                SET is_dismissed = TRUE, dismissed_at = NOW()
                WHERE loan_id = :id
                  AND alert_type = 'partial_reminder'
                  AND message LIKE 'LOAN SETTLED:%'
                  AND is_dismissed = FALSE
            """),
            {"id": str(loan_id)},
        )

    if loan["status"] != "settled" and new_status == "settled":
        db.execute(
            text("""
                UPDATE alerts
                SET is_dismissed = TRUE, dismissed_at = NOW()
                WHERE loan_id = :id
                  AND alert_type IN ('overdue', 'due_soon', 'partial_reminder')
                  AND is_dismissed = FALSE
            """),
            {"id": str(loan_id)},
        )
        db.execute(
            text("""
                INSERT INTO alerts (loan_id, alert_type, trigger_date, message)
                VALUES (:id, 'partial_reminder', :dt, :msg)
                ON CONFLICT (loan_id, alert_type, trigger_date)
                DO UPDATE SET message = EXCLUDED.message, is_dismissed = FALSE, dismissed_at = NULL
            """),
            {
                "id": str(loan_id),
                "dt": today,
                "msg": f"LOAN SETTLED: Balance cleared on {today.strftime('%b %d, %Y')}",
            },
        )

    if commit:
        db.commit()


def simulate_loan_as_of(
    loan: dict,
    payments: list[dict],
    fees: list[dict],
    as_of: date,
) -> dict:
    """
    Pure read-only replay of a loan's state as of `as_of` (no DB writes or locks).
    Uses the same accrual, compounding, fee waterfall, and status rules as
    recalculate_loan_state() so historical Dashboard snapshots stay exact (#21).
    """
    date_issued = loan["date_issued"]
    effective_closed_at = loan.get("closed_at") or _to_event_date(
        loan.get("updated_at"), date_issued
    )

    if loan["status"] == "cancelled" and effective_closed_at <= as_of:
        return {
            "id": loan["id"],
            "direction": loan["direction"],
            "status": "cancelled",
            "currency": str(loan["currency"]).strip(),
            "principal": Decimal(str(loan["principal"])),
            "emi_amount": Decimal(str(loan["emi_amount"])) if loan.get("emi_amount") is not None else None,
            "total_paid": Decimal("0.00"),
            "total_interest": Decimal("0.00"),
            "balance_due": Decimal("0.00"),
            "date_issued": date_issued,
            "due_date": loan.get("due_date"),
            "days_overdue": None,
            "days_until_due": None,
            "person_name": loan.get("person_name"),
        }

    is_defaulted = loan["status"] == "defaulted" and effective_closed_at <= as_of
    target_date = effective_closed_at if is_defaulted else as_of

    principal_balance = Decimal(str(loan["principal"]))
    entered_rate = Decimal(str(loan["interest_rate"]))
    interest_period = str(loan["interest_period"] or "yearly")
    interest_type = str(loan.get("interest_type") or "simple")
    use_360 = str(loan.get("day_count_method") or "actual_365") == "bank_30_360"

    total_interest_accrued = Decimal("0.00")
    total_paid = Decimal("0.00")
    compounded_interest = Decimal("0.00")
    pending_period_interest = Decimal("0.00")

    def total_unpaid_interest() -> Decimal:
        return compounded_interest + pending_period_interest

    def reduce_unpaid_interest(amount: Decimal) -> None:
        nonlocal compounded_interest, pending_period_interest
        rem = amount
        if rem >= compounded_interest:
            rem -= compounded_interest
            compounded_interest = Decimal("0.00")
        else:
            compounded_interest -= rem
            return
        if rem >= pending_period_interest:
            pending_period_interest = Decimal("0.00")
        else:
            pending_period_interest -= rem

    def accrue_between(start_d: date, end_d: date, current_principal: Decimal):
        nonlocal total_interest_accrued, compounded_interest, pending_period_interest
        if end_d <= start_d or entered_rate <= 0 or current_principal <= 0:
            return

        curr = start_d
        annual_rate = smart_annualize_rate(entered_rate, interest_period)
        divisor = Decimal("360") if use_360 else Decimal("365")

        while curr < end_d:
            next_month = _get_next_month_start(curr)
            next_comp = (
                _next_compound_boundary(curr, interest_period)
                if interest_type == "compound"
                else next_month
            )

            if interest_type == "compound" and interest_period == "daily":
                chunk_end = min(next_month, end_d)
                days_in_chunk = (
                    get_30_360_days(curr, chunk_end) if use_360 else (chunk_end - curr).days
                )
                if days_in_chunk > 0:
                    base = current_principal + compounded_interest
                    daily_rate = (annual_rate / Decimal("100")) / divisor
                    chunk_int = (
                        base * ((Decimal("1") + daily_rate) ** days_in_chunk - Decimal("1"))
                    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                    if chunk_int > 0:
                        compounded_interest += chunk_int
                        total_interest_accrued += chunk_int
                curr = chunk_end
                continue

            chunk_end = min(next_month, next_comp, end_d)
            days_in_chunk = (
                get_30_360_days(curr, chunk_end) if use_360 else (chunk_end - curr).days
            )
            if days_in_chunk > 0:
                base = (
                    current_principal + compounded_interest
                    if interest_type == "compound"
                    else current_principal
                )
                chunk_int = calculate_pro_rata_interest(
                    principal=base,
                    entered_rate=entered_rate,
                    days=days_in_chunk,
                    period=interest_period,
                    use_360=use_360,
                )
                if chunk_int > 0:
                    pending_period_interest += chunk_int
                    total_interest_accrued += chunk_int

            if interest_type == "compound" and chunk_end == next_comp:
                compounded_interest += pending_period_interest
                pending_period_interest = Decimal("0.00")

            curr = chunk_end

    events = []
    for f in fees:
        f_date = _to_event_date(f.get("created_at"), date_issued)
        if f_date <= as_of:
            events.append((f_date, 0, _normalize_ts(f.get("created_at")), "fee", f))

    for p in payments:
        p_date = p["payment_date"]
        if p_date <= as_of:
            events.append((p_date, 1, _normalize_ts(p.get("created_at")), "payment", p))

    events.sort(key=lambda e: (e[0], e[1], e[2]))

    last_event_date = date_issued
    open_fees = []

    for ev_date, _, _, ev_type, row in events:
        accrue_until = min(ev_date, target_date)
        if accrue_until > last_event_date:
            accrue_between(last_event_date, accrue_until, principal_balance)
            last_event_date = accrue_until

        if ev_type == "fee":
            fee_amt = Decimal(str(row["amount"]))
            fee_tax = calculate_tax(fee_amt, Decimal(str(row.get("tax_rate") or 0)))
            open_fees.append({"remaining": fee_amt + fee_tax})
        else:
            cash_paid = Decimal(str(row["amount"]))
            total_paid += cash_paid

            if row.get("is_manual", False):
                manual_prin = Decimal(str(row.get("principal_component") or 0))
                manual_int = Decimal(str(row.get("interest_component") or 0))
                fee_left = Decimal(str(row.get("fee_component") or 0))

                for fee_item in open_fees:
                    if fee_left <= 0:
                        break
                    if fee_item["remaining"] <= 0:
                        continue
                    if fee_left >= fee_item["remaining"]:
                        fee_left -= fee_item["remaining"]
                        fee_item["remaining"] = Decimal("0.00")
                    else:
                        fee_item["remaining"] -= fee_left
                        fee_left = Decimal("0.00")

                principal_balance -= manual_prin
                avail_int = total_unpaid_interest()
                if manual_int > avail_int:
                    total_interest_accrued += manual_int - avail_int
                    compounded_interest = Decimal("0.00")
                    pending_period_interest = Decimal("0.00")
                else:
                    reduce_unpaid_interest(manual_int)
            else:
                cash_left = cash_paid
                for fee_item in open_fees:
                    if cash_left <= 0:
                        break
                    if fee_item["remaining"] <= 0:
                        continue
                    if cash_left >= fee_item["remaining"]:
                        cash_left -= fee_item["remaining"]
                        fee_item["remaining"] = Decimal("0.00")
                    else:
                        fee_item["remaining"] -= cash_left
                        cash_left = Decimal("0.00")

                avail_int = total_unpaid_interest()
                if cash_left >= avail_int:
                    interest_cleared = avail_int
                    reduce_unpaid_interest(avail_int)
                    cash_left -= avail_int
                else:
                    interest_cleared = cash_left
                    reduce_unpaid_interest(cash_left)
                    cash_left = Decimal("0.00")

                tax_amount = calculate_tax(interest_cleared, Decimal(str(row.get("tax_rate") or 0)))
                cash_left += tax_amount
                if cash_left > 0:
                    principal_balance -= cash_left

    if target_date > last_event_date:
        accrue_between(last_event_date, target_date, principal_balance)

    unpaid_fees = sum((max(Decimal("0.00"), f["remaining"]) for f in open_fees), Decimal("0.00"))
    balance_due = principal_balance + total_unpaid_interest() + unpaid_fees

    if is_defaulted:
        status = "defaulted"
        balance_due = max(Decimal("0.00"), balance_due)
    elif balance_due <= Decimal("0.00"):
        status = "settled"
        balance_due = Decimal("0.00")
    else:
        is_overdue = False
        if loan.get("due_date") and loan["due_date"] < as_of:
            is_overdue = True
        elif (
            loan.get("emi_start_date")
            and loan.get("tenure_months")
            and loan.get("emi_amount")
        ):
            past_emis = sum(
                1
                for i in range(int(loan["tenure_months"]))
                if add_months(loan["emi_start_date"], i) < as_of
            )
            if past_emis > 0 and total_paid < Decimal(str(loan["emi_amount"])) * past_emis:
                is_overdue = True

        if is_overdue:
            status = "overdue"
        elif total_paid > Decimal("0.00"):
            status = "partial"
        else:
            status = "active"

    due_date = loan.get("due_date")
    is_open = status not in ("settled", "cancelled", "defaulted")
    days_overdue = (as_of - due_date).days if (is_open and due_date and due_date < as_of) else None
    days_until_due = (due_date - as_of).days if (is_open and due_date and due_date >= as_of) else None

    return {
        "id": loan["id"],
        "direction": loan["direction"],
        "status": status,
        "currency": str(loan["currency"]).strip(),
        "principal": Decimal(str(loan["principal"])),
        "emi_amount": Decimal(str(loan["emi_amount"])) if loan.get("emi_amount") is not None else None,
        "total_paid": total_paid.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        "total_interest": total_interest_accrued.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        "balance_due": balance_due.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP),
        "date_issued": date_issued,
        "due_date": due_date,
        "days_overdue": days_overdue,
        "days_until_due": days_until_due,
        "person_name": loan.get("person_name"),
    }
