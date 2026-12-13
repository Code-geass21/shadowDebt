import calendar
from datetime import date, datetime, timedelta, timezone
import logging
import time

from sqlalchemy import func, text
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.api.backup import run_scheduled_auto_backup
from app.config import settings
from app.database import SessionLocal
from app.models.alert import Alert, AlertType
from app.models.loan import Loan, LoanStatus
from app.models.payment import Payment
from app.services.interest_service import accrue_interest

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

ACCRUAL_ADVISORY_LOCK_ID = 734912346


def add_months(start_date: date, months: int) -> date:
    """Safely jumps forward by X months, handling leap years."""
    month = start_date.month - 1 + months
    year = start_date.year + month // 12
    month = month % 12 + 1
    day = min(start_date.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def _upsert_event_alert(
    db: Session, loan_id, alert_type: AlertType, event_date: date, msg: str
):
    """
    Create or update an alert keyed by its event_date.
    If the user already dismissed this specific event, leave it dismissed permanently (#23).
    """
    existing = (
        db.query(Alert)
        .filter_by(
            loan_id=loan_id,
            alert_type=alert_type,
            trigger_date=event_date,
        )
        .first()
    )

    if existing:
        if not existing.is_dismissed:
            existing.message = msg
        return

    db.add(
        Alert(
            loan_id=loan_id,
            alert_type=alert_type,
            trigger_date=event_date,
            message=msg,
        )
    )


def generate_alerts(db: Session):
    today = date.today()
    now_utc = datetime.now(timezone.utc)

    # 1. Active, Partial, and Overdue loans
    open_loans = (
        db.query(Loan)
        .filter(Loan.status.in_([LoanStatus.active, LoanStatus.partial, LoanStatus.overdue]))
        .all()
    )

    for loan in open_loans:
        # key: AlertType -> (event_date, message)
        pending_alerts: dict[AlertType, tuple[date, str]] = {}

        # --- DYNAMIC EMI ALERTS ---
        if loan.emi_start_date and loan.tenure_months and loan.emi_amount:
            past_emis = []
            future_emis = []
            for i in range(loan.tenure_months):
                emi_date = add_months(loan.emi_start_date, i)
                if emi_date < today:
                    past_emis.append(emi_date)
                else:
                    future_emis.append(emi_date)

            if past_emis:
                expected_total_paid = loan.emi_amount * len(past_emis)
                if loan.total_paid < expected_total_paid:
                    amount_behind = expected_total_paid - loan.total_paid
                    emis_missed = round(float(amount_behind / loan.emi_amount), 1)
                    days_late = (today - past_emis[-1]).days
                    pending_alerts[AlertType.overdue] = (
                        past_emis[-1],
                        f"Account in Arrears! ~{emis_missed} EMIs behind ({amount_behind:.2f} {loan.currency}). Most recent schedule is {days_late} days late.",
                    )

            if future_emis:
                next_emi = future_emis[0]
                days_until = (next_emi - today).days
                if 0 <= days_until <= settings.ALERT_LEAD_DAYS:
                    pending_alerts[AlertType.due_soon] = (
                        next_emi,
                        f"Upcoming EMI due on {next_emi.strftime('%b %d, %Y')} (in {days_until} days)",
                    )

        # --- FINAL DUE DATE ALERTS ---
        if loan.due_date:
            days_until_final = (loan.due_date - today).days
            if (
                0 <= days_until_final <= settings.ALERT_LEAD_DAYS
                and AlertType.due_soon not in pending_alerts
            ):
                pending_alerts[AlertType.due_soon] = (
                    loan.due_date,
                    f"Final loan payoff due in {days_until_final} day(s) ({loan.due_date.strftime('%b %d, %Y')})",
                )
            elif loan.due_date < today and AlertType.overdue not in pending_alerts:
                pending_alerts[AlertType.overdue] = (
                    loan.due_date,
                    f"Loan is overdue by {(today - loan.due_date).days} days",
                )

        # --- PARTIAL PAYMENT REMINDER (at most one active per loan) ---
        if loan.status == LoanStatus.partial:
            last_pay_date = (
                db.query(func.max(Payment.payment_date))
                .filter(Payment.loan_id == loan.id)
                .scalar()
                or loan.date_issued
            )
            pending_alerts[AlertType.partial_reminder] = (
                last_pay_date,
                f"Partial payment made — balance remaining: {loan.balance_due} {loan.currency}",
            )

        # Auto-dismiss stale open-loan alerts whose cause cleared or moved to a newer date (#79)
        for a_type in (AlertType.overdue, AlertType.due_soon, AlertType.partial_reminder):
            q = db.query(Alert).filter(
                Alert.loan_id == loan.id,
                Alert.alert_type == a_type,
                Alert.is_dismissed == False,
            )
            if a_type in pending_alerts:
                ev_date, _ = pending_alerts[a_type]
                q = q.filter(Alert.trigger_date != ev_date)
            q.update(
                {"is_dismissed": True, "dismissed_at": now_utc},
                synchronize_session=False,
            )

        for a_type, (ev_date, msg) in pending_alerts.items():
            _upsert_event_alert(db, loan.id, a_type, ev_date, msg)

    # 2. Auto-dismiss stale alerts on settled, cancelled, and defaulted loans
    settled_ids = [
        row[0] for row in db.query(Loan.id).filter(Loan.status == LoanStatus.settled).all()
    ]
    if settled_ids:
        db.query(Alert).filter(
            Alert.loan_id.in_(settled_ids),
            Alert.is_dismissed == False,
            (
                Alert.alert_type.in_([AlertType.overdue, AlertType.due_soon])
                | (
                    (Alert.alert_type == AlertType.partial_reminder)
                    & (~Alert.message.like("LOAN SETTLED:%"))
                )
            ),
        ).update(
            {"is_dismissed": True, "dismissed_at": now_utc},
            synchronize_session=False,
        )

    inactive_ids = [
        row[0]
        for row in db.query(Loan.id)
        .filter(Loan.status.in_([LoanStatus.cancelled, LoanStatus.defaulted]))
        .all()
    ]
    if inactive_ids:
        db.query(Alert).filter(
            Alert.loan_id.in_(inactive_ids),
            Alert.alert_type.in_([AlertType.overdue, AlertType.due_soon, AlertType.partial_reminder]),
            Alert.is_dismissed == False,
        ).update(
            {"is_dismissed": True, "dismissed_at": now_utc},
            synchronize_session=False,
        )

    db.commit()
    logger.info(f"Alert check complete for {today}")


def _seconds_until_next_run(run_hour: int, now: datetime | None = None) -> float:
    """Compute seconds until the next fixed local run_hour:00:00 (no 24h drift) (#85)."""
    current = now or datetime.now()
    target = current.replace(hour=run_hour, minute=0, second=0, microsecond=0)
    if target <= current:
        target += timedelta(days=1)
    return max(1.0, (target - current).total_seconds())


def run_cycle() -> bool:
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
            logger.info("Skipping worker cycle — another accrual run holds the advisory lock")
            return True

        stats = accrue_interest(db)
        logger.info(f"Interest accrual done: {stats}")
        generate_alerts(db)

        try:
            backup_res = run_scheduled_auto_backup(db, force=False)
            logger.info(f"Daily auto-backup: {backup_res.get('status')}")
        except Exception as be:
            db.rollback()
            logger.exception(f"Daily auto-backup failed: {be}")

        return True
    except Exception as e:
        db.rollback()
        logger.exception(f"Worker error: {e}")
        return False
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


def run():
    run_hour = max(0, min(23, int(settings.WORKER_RUN_HOUR)))
    retry_sec = max(30, int(settings.WORKER_RETRY_SEC))
    logger.info(f"Worker started — daily schedule at {run_hour:02d}:00 local time")

    while True:
        ok = run_cycle()
        if ok:
            sleep_sec = _seconds_until_next_run(run_hour)
            logger.info(f"Next scheduled run in {sleep_sec / 3600:.2f} hours")
            time.sleep(sleep_sec)
        else:
            logger.warning(f"Worker cycle failed — retrying in {retry_sec}s")
            time.sleep(retry_sec)


if __name__ == "__main__":
    run()
