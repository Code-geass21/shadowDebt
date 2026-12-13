import calendar
from datetime import date
from decimal import Decimal, ROUND_HALF_UP


def smart_annualize_rate(entered_rate: Decimal, period: str) -> Decimal:
    """
    Strict conversion: Converts the entered UI rate to an Annual Percentage Rate (APR)
    based EXACTLY on the dropdown period. No guessing.
    """
    rate = Decimal(str(entered_rate))
    period = period.lower() if period else "yearly"

    if period == "monthly":
        return rate * Decimal("12")
    elif period == "weekly":
        return rate * Decimal("52")
    elif period == "daily":
        return rate * Decimal("365")

    return rate


def add_months(start_date: date, months: int) -> date:
    month = start_date.month - 1 + months
    year = start_date.year + month // 12
    month = month % 12 + 1
    day = min(start_date.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def calculate_emi(principal: Decimal, annual_rate: Decimal, months: int) -> Decimal:
    """Calculates the fixed Equated Monthly Installment (EMI)."""
    if months <= 0:
        return Decimal("0.00")
    if annual_rate == 0:
        return (principal / Decimal(months)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    monthly_rate = (annual_rate / Decimal("100")) / Decimal("12")
    compound_factor = (Decimal("1") + monthly_rate) ** months
    emi = principal * monthly_rate * compound_factor / (compound_factor - Decimal("1"))

    return emi.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def generate_emi_schedule(
    principal: Decimal,
    entered_rate: Decimal,
    interest_period: str,
    tenure_months: int,
    start_date: date,
    emi_amount: Decimal | None = None,
    upfront_fees: Decimal = Decimal("0.00"),
) -> dict:
    principal = Decimal(str(principal))
    annual_rate = smart_annualize_rate(Decimal(str(entered_rate)), interest_period)
    emi_base = (
        Decimal(str(emi_amount))
        if emi_amount is not None
        else calculate_emi(principal, annual_rate, tenure_months)
    )
    monthly_rate = (annual_rate / Decimal("100")) / Decimal("12")

    remaining = principal
    rows = []

    for i in range(1, tenure_months + 1):
        due = add_months(start_date, i - 1)
        fee_part = upfront_fees if i == 1 else Decimal("0.00")

        interest_part = (remaining * monthly_rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if i == tenure_months:
            principal_part = remaining
        else:
            principal_part = (emi_base - interest_part).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            if principal_part < 0:
                principal_part = Decimal("0.00")
            if principal_part > remaining:
                principal_part = remaining

        remaining = (remaining - principal_part).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if remaining < 0:
            remaining = Decimal("0.00")

        total_expected = (principal_part + interest_part + fee_part).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        rows.append({
            "installment": i,
            "due_date": due.isoformat(),
            "total_expected": float(total_expected),
            "interest_component": float(interest_part),
            "fees_component": float(fee_part),
            "principal_component": float(principal_part),
            "remaining_principal": float(remaining),
        })

    return {
        "annual_rate": float(annual_rate),
        "emi_amount": float(emi_base),
        "schedule": rows,
    }


def calculate_days_between(start_date: date, end_date: date) -> int:
    """Returns the exact number of days between two dates."""
    return max(0, (end_date - start_date).days)


def _is_last_day_of_feb(d: date) -> bool:
    return d.month == 2 and d.day == calendar.monthrange(d.year, 2)[1]


def get_30_360_days(start_date: date, end_date: date) -> int:
    """
    Returns days between two dates using the standard US/NASD 30/360
    banking convention (including end-of-February EOM handling).
    """
    if end_date <= start_date:
        return 0

    d1, m1, y1 = start_date.day, start_date.month, start_date.year
    d2, m2, y2 = end_date.day, end_date.month, end_date.year

    if _is_last_day_of_feb(start_date) and _is_last_day_of_feb(end_date):
        d2 = 30
    if _is_last_day_of_feb(start_date) or d1 == 31:
        d1 = 30
    if d2 == 31 and d1 == 30:
        d2 = 30

    return max(0, 360 * (y2 - y1) + 30 * (m2 - m1) + (d2 - d1))


def calculate_pro_rata_interest(
    principal: Decimal,
    entered_rate: Decimal,
    days: int,
    period: str = "yearly",
    use_360: bool = False,
) -> Decimal:
    """Calculates exact daily interest using Smart Annualization (Actual/365 or 30/360)."""
    if entered_rate == 0 or days <= 0 or principal <= 0:
        return Decimal("0.00")

    annual_rate = smart_annualize_rate(entered_rate, period)
    divisor = Decimal("360") if use_360 else Decimal("365")
    daily_rate = (annual_rate / Decimal("100")) / divisor
    interest = principal * daily_rate * Decimal(str(days))

    return interest.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate_tax(base_amount: Decimal, tax_rate: Decimal) -> Decimal:
    """Calculates exact tax amount given a base amount and percentage rate."""
    if tax_rate <= 0 or base_amount <= 0:
        return Decimal("0.00")

    tax = base_amount * (Decimal(str(tax_rate)) / Decimal("100"))
    return tax.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
