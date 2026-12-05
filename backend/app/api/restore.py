import json
import os
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.backup import create_backup_snapshot
from app.config import settings
from app.database import get_db
from app.services.recalculation_service import recalculate_loan_state

router = APIRouter()

REQUIRED_TABLES = (
    "persons",
    "loans",
    "payments",
    "loan_fees",
    "attachments",
    "targets",
    "audit_log",
)

DELETE_ORDER = (
    "audit_log",
    "alerts",
    "interest_ledger",
    "targets",
    "attachments",
    "loan_fees",
    "payments",
    "loans",
    "persons",
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _table_columns(db: Session, table_name: str) -> list[str]:
    rows = db.execute(
        text(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = :t"
        ),
        {"t": table_name},
    ).scalars().all()
    return list(rows)


def _insert_rows(
    db: Session,
    table_name: str,
    rows: list[dict],
    valid_cols: list[str],
    conflict_col: str = "id",
) -> int:
    col_set = set(valid_cols)
    now = _now_iso()
    count = 0

    for raw in rows:
        row = dict(raw)

        # Backward compatibility for older schema exports
        if table_name == "loans" and "tenure_months" not in row and "term_months" in row:
            row["tenure_months"] = row["term_months"]
        if table_name == "attachments" and not row.get("file_size_kb"):
            row["file_size_kb"] = 1

        # Fill missing timestamps dynamically at call time (#48)
        for ts_col in ("created_at", "updated_at", "uploaded_at", "changed_at"):
            if ts_col in col_set and (ts_col not in row or row[ts_col] is None):
                row[ts_col] = now

        cols = [c for c in row.keys() if c in col_set]
        if not cols:
            continue

        col_list = ", ".join(cols)
        val_list = ", ".join(f":{c}" for c in cols)
        db.execute(
            text(
                f"INSERT INTO {table_name} ({col_list}) VALUES ({val_list}) "
                f"ON CONFLICT ({conflict_col}) DO NOTHING"
            ),
            {c: row[c] for c in cols},
        )
        count += 1

    return count


@router.post("/from-json")
async def restore_from_json(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    try:
        contents = await file.read()
        data = json.loads(contents)
    except Exception as e:
        return JSONResponse({"status": "error", "error": f"Invalid JSON file: {e}"}, status_code=400)

    if not isinstance(data, dict):
        return JSONResponse({"status": "error", "error": "Backup root must be a JSON object"}, status_code=400)

    # Refuse incomplete / lossy exports (#24)
    missing = [k for k in REQUIRED_TABLES if k not in data or not isinstance(data[k], list)]
    if missing:
        return JSONResponse(
            {
                "status": "error",
                "error": (
                    f"Incomplete backup file — missing required sections: {', '.join(missing)}. "
                    "Refusing to overwrite database."
                ),
            },
            status_code=400,
        )

    # Pre-validate foreign-key references inside payload before mutating DB
    person_ids = {p.get("id") for p in data["persons"] if p.get("id")}
    loan_ids = {l.get("id") for l in data["loans"] if l.get("id")}

    for l in data["loans"]:
        if l.get("person_id") not in person_ids:
            return JSONResponse(
                {"status": "error", "error": f"Loan {l.get('id')} references missing person_id {l.get('person_id')}"},
                status_code=400,
            )
    for p in data["payments"]:
        if p.get("loan_id") not in loan_ids:
            return JSONResponse(
                {"status": "error", "error": f"Payment {p.get('id')} references missing loan_id {p.get('loan_id')}"},
                status_code=400,
            )
    for f in data["loan_fees"]:
        if f.get("loan_id") not in loan_ids:
            return JSONResponse(
                {"status": "error", "error": f"Fee {f.get('id')} references missing loan_id {f.get('loan_id')}"},
                status_code=400,
            )

    # Automatic safety backup before touching current data (#1)
    try:
        pre_backup = create_backup_snapshot(db, prefix="pre_restore")
    except Exception as e:
        return JSONResponse(
            {"status": "error", "error": f"Pre-restore safety backup failed; aborting restore: {e}"},
            status_code=500,
        )

    results = {}
    try:
        # Disable triggers for this transaction ONLY (#3); auto-resets on commit/rollback
        db.execute(text("SET LOCAL session_replication_role = 'replica'"))

        # Clear existing tables inside the same transaction (NO commit yet!)
        for tbl in DELETE_ORDER:
            db.execute(text(f"DELETE FROM {tbl}"))

        # Restore tables dynamically with ALL columns (#2)
        for tbl in ("persons", "loans", "payments", "loan_fees", "attachments", "alerts", "audit_log"):
            rows = data.get(tbl, [])
            if tbl in ("alerts", "audit_log"):
                rows = [r for r in rows if r.get("loan_id") in loan_ids]
            cols = _table_columns(db, tbl)
            cnt = _insert_rows(db, tbl, rows, cols)
            results[tbl] = {"status": "ok", "count": cnt}

        # Restore targets (filter orphaned loan targets)
        valid_targets = [
            t for t in data.get("targets", [])
            if t.get("scope") != "loan" or t.get("loan_id") in loan_ids
        ]
        target_cnt = _insert_rows(db, "targets", valid_targets, _table_columns(db, "targets"))
        results["targets"] = {"status": "ok", "count": target_cnt}

        # Restore app_settings if present
        settings_cnt = 0
        for s in data.get("app_settings", []):
            if s.get("key") is not None:
                db.execute(
                    text(
                        "INSERT INTO app_settings (key, value, updated_at) "
                        "VALUES (:k, :v, NOW()) "
                        "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = NOW()"
                    ),
                    {"k": s["key"], "v": s.get("value")},
                )
                settings_cnt += 1
        results["app_settings"] = {"status": "ok", "count": settings_cnt}

        # Rebuild interest ledger & balances for every restored loan inside the same transaction (#3)
        for lid in loan_ids:
            recalculate_loan_state(db, str(lid), commit=False)

        # Single atomic commit at the very end (#1)
        db.commit()

        return JSONResponse({
            "status": "ok",
            "exported_at": data.get("exported_at", "unknown"),
            "safety_backup": pre_backup["backup_dir"],
            "results": results,
            "summary": {
                "persons": results["persons"]["count"],
                "loans": results["loans"]["count"],
                "payments": results["payments"]["count"],
                "loan_fees": results["loan_fees"]["count"],
                "targets": results["targets"]["count"],
                "audit_logs": results["audit_log"]["count"],
            },
        })
    except Exception as e:
        db.rollback()
        return JSONResponse(
            {
                "status": "error",
                "error": f"Restore failed and was rolled back (existing data untouched): {e}",
                "safety_backup": pre_backup["backup_dir"],
            },
            status_code=500,
        )


@router.get("/backups")
def list_backups():
    backup_root = settings.BACKUP_DIR
    if not os.path.exists(backup_root):
        return []
    backups = []
    for name in sorted(os.listdir(backup_root), reverse=True):
        full = os.path.join(backup_root, name)
        if os.path.isdir(full) and (name.startswith("backup_") or name.startswith("pre_restore_")):
            files = []
            size = 0
            for dp, _, fs in os.walk(full):
                for f in fs:
                    fp = os.path.join(dp, f)
                    sz = os.path.getsize(fp)
                    size += sz
                    files.append({"name": f, "size_kb": round(sz / 1024, 1)})
            backups.append({
                "name": name,
                "created": name.replace("backup_", "").replace("pre_restore_", ""),
                "size_kb": round(size / 1024, 1),
                "files": files,
                "path": full,
            })
    return backups
