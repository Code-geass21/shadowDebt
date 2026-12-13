from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db

router = APIRouter()

ALLOWED_SETTINGS: dict[str, set[str]] = {
    "theme": {"light", "dark"},
}


class SettingUpdate(BaseModel):
    value: str


@router.get("/")
def get_settings(db: Session = Depends(get_db)):
    rows = db.execute(text("SELECT key, value FROM app_settings")).mappings().all()
    return {r["key"]: r["value"] for r in rows if r["key"] in ALLOWED_SETTINGS}


@router.patch("/{key}")
def update_setting(key: str, payload: SettingUpdate, db: Session = Depends(get_db)):
    if key not in ALLOWED_SETTINGS:
        raise HTTPException(status_code=422, detail=f"Unknown setting key: {key}")

    val = payload.value.strip().lower()
    if val not in ALLOWED_SETTINGS[key]:
        allowed = ", ".join(sorted(ALLOWED_SETTINGS[key]))
        raise HTTPException(status_code=422, detail=f"Invalid value for '{key}'. Allowed: {allowed}")

    db.execute(
        text("""
            INSERT INTO app_settings (key, value, updated_at)
            VALUES (:key, :value, NOW())
            ON CONFLICT (key) DO UPDATE SET value = :value, updated_at = NOW()
        """),
        {"key": key, "value": val},
    )
    db.commit()
    return {"key": key, "value": val}
