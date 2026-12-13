import io
import json
import os
import re
import shutil
import subprocess
import zipfile
from datetime import date, datetime
from urllib.parse import unquote, urlparse

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db

router = APIRouter()

BACKUP_NAME_RE = re.compile(r"^(backup|pre_restore)_\d{8}_\d{6}$")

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


def _serial(obj):
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    return str(obj)


def _extract_timestamp(name: str) -> str:
    if name.startswith("backup_"):
        return name[len("backup_"):]
    if name.startswith("pre_restore_"):
        return name[len("pre_restore_"):]
    return name


def _prune_backups(prefix: str, keep: int):
    if not os.path.exists(settings.BACKUP_DIR) or keep <= 0:
        return
    dirs = sorted(
        [
            d for d in os.listdir(settings.BACKUP_DIR)
            if d.startswith(f"{prefix}_") and os.path.isdir(os.path.join(settings.BACKUP_DIR, d))
        ],
        key=lambda d: (_extract_timestamp(d), os.path.getmtime(os.path.join(settings.BACKUP_DIR, d))),
        reverse=True,
    )
    for old_dir in dirs[keep:]:
        shutil.rmtree(os.path.join(settings.BACKUP_DIR, old_dir), ignore_errors=True)


def create_backup_snapshot(db: Session, prefix: str = "backup") -> dict:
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

    backup_size = sum(
        os.path.getsize(os.path.join(dp, f))
        for dp, _, files in os.walk(backup_dir)
        for f in files
    )

    _prune_backups(prefix, settings.MAX_BACKUPS if prefix == "backup" else 5)

    return {
        "status": "ok",
        "timestamp": timestamp,
        "backup_dir": dir_name,
        "full_path": backup_dir,
        "size_kb": round(backup_size / 1024, 1),
        "results": results,
    }


@router.post("/run")
def run_backup(db: Session = Depends(get_db)):
    try:
        return JSONResponse(create_backup_snapshot(db, prefix="backup"))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/list")
def list_backups():
    backup_root = settings.BACKUP_DIR
    if not os.path.exists(backup_root):
        return []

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
            entries.append((
                created,
                os.path.getmtime(full),
                {
                    "name": name,
                    "created": created,
                    "size_kb": round(size / 1024, 1),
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
