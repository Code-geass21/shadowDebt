import io
import json
import os
import re
import shutil
import subprocess
import zipfile
from datetime import date, datetime
from typing import Optional
from urllib.parse import unquote, urlparse

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db

router = APIRouter()

BACKUP_NAME_RE = re.compile(r"^(backup|auto_backup|pre_restore)_\d{8}_\d{6}$")

BLOCKED_PATH_PREFIXES = (
    "/app/app",
    "/etc",
    "/usr",
    "/bin",
    "/sbin",
    "/lib",
    "/proc",
    "/sys",
    "/dev",
)

TABLES_TO_BACKUP = [
    ("persons", "SELECT * FROM persons ORDER BY full_name"),
    ("loans", "SELECT * FROM loans ORDER BY date_issued DESC"),
    ("loan_fees", "SELECT * FROM loan_fees ORDER BY created_at"),
    ("attachments", "SELECT * FROM attachments ORDER BY uploaded_at"),
    ("payments", "SELECT * FROM payments ORDER BY payment_date"),
    ("interest_ledger", "SELECT * FROM interest_ledger ORDER BY period_start"),
    ("targets", "SELECT * FROM targets"),
    ("alerts", "SELECT * FROM alerts ORDER BY trigger_date DESC"),
    ("audit_log", "SELECT * FROM audit_log ORDER BY changed_at DESC"),
    ("app_settings", "SELECT * FROM app_settings"),
]


class AutoBackupConfigUpdate(BaseModel):
    enabled: bool
    secondary_path: Optional[str] = None


def _serial(obj):
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    return str(obj)


def _extract_timestamp(name: str) -> str:
    for prefix in ("auto_backup_", "pre_restore_", "backup_"):
        if name.startswith(prefix):
            return name[len(prefix):]
    return name


def _backup_kind(name: str) -> str:
    if name.startswith("auto_backup_"):
        return "auto"
    if name.startswith("pre_restore_"):
        return "pre_restore"
    return "manual"


def _prune_backups_in_dir(root_dir: str, prefix: str, keep: int):
    if not root_dir or not os.path.exists(root_dir) or keep <= 0:
        return
    dirs = sorted(
        [
            d for d in os.listdir(root_dir)
            if d.startswith(f"{prefix}_") and os.path.isdir(os.path.join(root_dir, d))
        ],
        key=lambda d: (_extract_timestamp(d), os.path.getmtime(os.path.join(root_dir, d))),
        reverse=True,
    )
    for old_dir in dirs[keep:]:
        shutil.rmtree(os.path.join(root_dir, old_dir), ignore_errors=True)


def _retention_for_prefix(prefix: str) -> int:
    if prefix == "backup":
        return settings.MAX_BACKUPS
    if prefix == "auto_backup":
        return settings.MAX_AUTO_BACKUPS
    return 5


def _validate_secondary_path(raw_path: Optional[str]) -> str:
    path = (raw_path or "").strip()
    if not path:
        return ""
    if not path.startswith("/"):
        raise HTTPException(
            status_code=422,
            detail="Secondary backup path must be an absolute container path (e.g. /app/backups_secondary).",
        )
    resolved = os.path.realpath(path)
    primary_real = os.path.realpath(settings.BACKUP_DIR)

    if resolved == "/" or resolved == "/app":
        raise HTTPException(status_code=422, detail="Cannot use root or /app as secondary backup path.")
    if resolved == primary_real or resolved.startswith(primary_real + os.sep):
        raise HTTPException(
            status_code=422,
            detail="Secondary backup path must be different from the primary backup folder.",
        )
    for blocked in BLOCKED_PATH_PREFIXES:
        if resolved == blocked or resolved.startswith(blocked + os.sep):
            raise HTTPException(status_code=422, detail=f"Path '{resolved}' is not allowed for backups.")
    return resolved


def _check_dir_writable(path: str) -> tuple[bool, Optional[str]]:
    if not path:
        return False, "No secondary path configured"
    try:
        os.makedirs(path, exist_ok=True)
        probe = os.path.join(path, ".shadowdebt_write_test")
        with open(probe, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(probe)
        return True, None
    except Exception as e:
        return False, str(e)


def _set_app_setting(db: Session, key: str, value: str):
    db.execute(
        text("""
            INSERT INTO app_settings (key, value, updated_at)
            VALUES (:k, :v, NOW())
            ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = NOW()
        """),
        {"k": key, "v": value},
    )


def get_auto_backup_config(db: Session) -> dict:
    rows = db.execute(
        text("SELECT key, value FROM app_settings WHERE key LIKE 'auto_backup_%'")
    ).mappings().all()
    kv = {r["key"]: r["value"] for r in rows}

    enabled = str(kv.get("auto_backup_enabled", "false")).lower() == "true"
    secondary_path = kv.get("auto_backup_secondary_path")
    if secondary_path is None:
        secondary_path = settings.SECONDARY_BACKUP_DIR

    writable, write_error = _check_dir_writable(secondary_path) if secondary_path else (False, None)
    return {
        "enabled": enabled,
        "secondary_path": secondary_path,
        "secondary_writable": writable,
        "secondary_error": write_error,
        "schedule_hour": settings.WORKER_RUN_HOUR,
        "last_run_at": kv.get("auto_backup_last_run_at") or None,
        "last_run_date": kv.get("auto_backup_last_run_date") or None,
        "last_status": kv.get("auto_backup_last_status") or None,
        "last_error": kv.get("auto_backup_last_error") or None,
    }


def create_backup_snapshot(
    db: Session,
    prefix: str = "backup",
    mirror_dir: Optional[str] = None,
) -> dict:
    now_local = datetime.now().astimezone()
    timestamp = now_local.strftime("%Y%m%d_%H%M%S")
    dir_name = f"{prefix}_{timestamp}"
    backup_dir = os.path.join(settings.BACKUP_DIR, dir_name)
    os.makedirs(backup_dir, exist_ok=True)

    results = {}

    # 1. Full JSON export — MUST succeed or fail loudly (#42)
    try:
        data = {
            "exported_at": now_local.isoformat(),
            "app_version": "1.1.0",
            "schema_version": 2,
        }
        for table_name, query in TABLES_TO_BACKUP:
            rows = db.execute(text(query)).mappings().all()
            data[table_name] = [dict(r) for r in rows]

        json_filename = f"data_{timestamp}.json"
        json_path = os.path.join(backup_dir, json_filename)
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(data, f, default=_serial, indent=2)

        results["json_export"] = {
            "status": "ok",
            "file": json_filename,
            "records": {t: len(data[t]) for t, _ in TABLES_TO_BACKUP},
        }
    except Exception as e:
        shutil.rmtree(backup_dir, ignore_errors=True)
        raise RuntimeError(f"JSON backup export failed: {e}") from e

    # 2. Copy uploaded files — fail loudly on error (#42)
    try:
        uploads_src = settings.UPLOAD_DIR
        uploads_dst = os.path.join(backup_dir, "uploads")
        if os.path.exists(uploads_src):
            shutil.copytree(uploads_src, uploads_dst)
            file_count = sum(len(files) for _, _, files in os.walk(uploads_dst))
            results["uploads"] = {"status": "ok", "files_copied": file_count}
        else:
            results["uploads"] = {"status": "ok", "files_copied": 0, "note": "No uploads yet"}
    except Exception as e:
        shutil.rmtree(backup_dir, ignore_errors=True)
        raise RuntimeError(f"Uploads backup failed: {e}") from e

    # 3. PostgreSQL SQL dump — MUST succeed (#42)
    try:
        db_dump_path = os.path.join(backup_dir, f"database_{timestamp}.sql")
        parsed = urlparse(settings.DATABASE_URL)
        pg_user = unquote(parsed.username or "")
        pg_pass = unquote(parsed.password or "")
        pg_host = parsed.hostname or "db"
        pg_port = str(parsed.port or 5432)
        pg_db = (parsed.path or "").lstrip("/")

        result = subprocess.run(
            ["pg_dump", "-h", pg_host, "-p", pg_port, "-U", pg_user, "-d", pg_db],
            capture_output=True,
            text=True,
            env={**os.environ, "PGPASSWORD": pg_pass},
            timeout=120,
        )
        if result.returncode != 0 or not result.stdout.strip():
            err_msg = (result.stderr or "pg_dump returned empty output").strip()
            raise RuntimeError(f"pg_dump failed (exit {result.returncode}): {err_msg}")

        with open(db_dump_path, "w", encoding="utf-8") as f:
            f.write(result.stdout)
        results["database_dump"] = {
            "status": "ok",
            "file": f"database_{timestamp}.sql",
            "size_kb": round(os.path.getsize(db_dump_path) / 1024, 1),
        }
    except Exception as e:
        shutil.rmtree(backup_dir, ignore_errors=True)
        raise RuntimeError(f"Database dump failed: {e}") from e

    keep = _retention_for_prefix(prefix)
    _prune_backups_in_dir(settings.BACKUP_DIR, prefix, keep)

    # 4. Optional secondary mirror (keep primary intact even if secondary disk fails)
    if mirror_dir:
        try:
            os.makedirs(mirror_dir, exist_ok=True)
            mirror_target = os.path.join(mirror_dir, dir_name)
            shutil.copytree(backup_dir, mirror_target)
            _prune_backups_in_dir(mirror_dir, prefix, keep)
            results["secondary_mirror"] = {
                "status": "ok",
                "path": mirror_target,
            }
        except Exception as e:
            results["secondary_mirror"] = {
                "status": "error",
                "path": mirror_dir,
                "error": str(e),
            }

    backup_size = sum(
        os.path.getsize(os.path.join(dp, f))
        for dp, _, files in os.walk(backup_dir)
        for f in files
    )

    overall_status = (
        "partial"
        if results.get("secondary_mirror", {}).get("status") == "error"
        else "ok"
    )

    return {
        "status": overall_status,
        "timestamp": timestamp,
        "backup_dir": dir_name,
        "full_path": backup_dir,
        "size_kb": round(backup_size / 1024, 1),
        "results": results,
    }


def run_scheduled_auto_backup(db: Session, force: bool = False) -> dict:
    cfg = get_auto_backup_config(db)
    today_str = date.today().isoformat()

    if not force:
        if not cfg["enabled"]:
            return {"status": "skipped", "reason": "disabled"}
        if cfg["last_run_date"] == today_str and cfg["last_status"] == "ok":
            return {"status": "skipped", "reason": "already_ran_today"}

    now_iso = datetime.now().astimezone().isoformat()
    mirror_dir = cfg["secondary_path"] or None

    try:
        snapshot = create_backup_snapshot(db, prefix="auto_backup", mirror_dir=mirror_dir)
        mirror_res = snapshot["results"].get("secondary_mirror")
        if mirror_res and mirror_res.get("status") == "error":
            status_val = "partial"
            err_val = f"Primary saved, secondary mirror failed: {mirror_res.get('error')}"
        else:
            status_val = "ok"
            err_val = ""

        _set_app_setting(db, "auto_backup_last_run_at", now_iso)
        _set_app_setting(db, "auto_backup_last_run_date", today_str)
        _set_app_setting(db, "auto_backup_last_status", status_val)
        _set_app_setting(db, "auto_backup_last_error", err_val)
        db.commit()
        return snapshot
    except Exception as e:
        db.rollback()
        _set_app_setting(db, "auto_backup_last_run_at", now_iso)
        _set_app_setting(db, "auto_backup_last_run_date", today_str)
        _set_app_setting(db, "auto_backup_last_status", "error")
        _set_app_setting(db, "auto_backup_last_error", str(e))
        db.commit()
        raise


@router.post("/run")
def run_backup(db: Session = Depends(get_db)):
    try:
        return JSONResponse(create_backup_snapshot(db, prefix="backup"))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/auto-config")
def read_auto_backup_config(db: Session = Depends(get_db)):
    return get_auto_backup_config(db)


@router.patch("/auto-config")
def update_auto_backup_config(
    payload: AutoBackupConfigUpdate,
    db: Session = Depends(get_db),
):
    validated_path = _validate_secondary_path(payload.secondary_path)
    if payload.enabled and validated_path:
        writable, err = _check_dir_writable(validated_path)
        if not writable:
            raise HTTPException(
                status_code=422,
                detail=f"Secondary path '{validated_path}' is not writable: {err}",
            )

    _set_app_setting(db, "auto_backup_enabled", "true" if payload.enabled else "false")
    _set_app_setting(db, "auto_backup_secondary_path", validated_path)
    db.commit()
    return get_auto_backup_config(db)


@router.post("/auto-run")
def trigger_auto_backup_now(db: Session = Depends(get_db)):
    try:
        return JSONResponse(run_scheduled_auto_backup(db, force=True))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/list")
def list_backups(db: Session = Depends(get_db)):
    backup_root = settings.BACKUP_DIR
    if not os.path.exists(backup_root):
        return []

    cfg = get_auto_backup_config(db)
    secondary_root = cfg.get("secondary_path") or ""

    entries = []
    for name in os.listdir(backup_root):
        full = os.path.join(backup_root, name)
        if os.path.isdir(full) and BACKUP_NAME_RE.match(name):
            files = []
            size = 0
            for dp, _, fs in os.walk(full):
                for f in fs:
                    fp = os.path.join(dp, f)
                    sz = os.path.getsize(fp)
                    size += sz
                    files.append({"name": f, "size_kb": round(sz / 1024, 1)})
            created = _extract_timestamp(name)
            mirrored = bool(secondary_root and os.path.isdir(os.path.join(secondary_root, name)))
            entries.append((
                created,
                os.path.getmtime(full),
                {
                    "name": name,
                    "kind": _backup_kind(name),
                    "created": created,
                    "size_kb": round(size / 1024, 1),
                    "mirrored": mirrored,
                    "files": files,
                    "path": full,
                },
            ))

    entries.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [item[2] for item in entries]


@router.get("/{backup_name}/download")
def download_backup_zip(backup_name: str):
    if not BACKUP_NAME_RE.match(backup_name):
        raise HTTPException(status_code=400, detail="Invalid backup name")

    root = os.path.realpath(settings.BACKUP_DIR)
    target = os.path.realpath(os.path.join(root, backup_name))
    if not target.startswith(root + os.sep) or not os.path.isdir(target):
        raise HTTPException(status_code=404, detail="Backup not found")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for dp, _, files in os.walk(target):
            for fname in files:
                full_path = os.path.join(dp, fname)
                rel_path = os.path.relpath(full_path, target)
                zf.write(full_path, arcname=rel_path)
    buf.seek(0)

    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename={backup_name}.zip"},
    )
