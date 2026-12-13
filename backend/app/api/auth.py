import os

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.config import settings
from app.database import get_db
from app.utils.files import ALLOWED_IMAGES, safe_resolve_upload, save_validated_upload
from app.utils.security import create_access_token, get_password_hash, verify_password

router = APIRouter()

RATE_LIMIT_MAX_ATTEMPTS = 5
RATE_LIMIT_WINDOW_SEC = 300


def _client_ip(request: Request) -> str:
    # Trust only X-Real-IP set by Nginx, never client-controllable X-Forwarded-For (#65)
    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip.strip()[:64]
    return (request.client.host if request.client else "unknown")[:64]


def _check_rate_limit(db: Session, ip: str):
    count = db.execute(
        text(
            "SELECT COUNT(*) FROM login_attempts "
            "WHERE ip_address = :ip AND attempted_at > NOW() - (:win * INTERVAL '1 second')"
        ),
        {"ip": ip, "win": RATE_LIMIT_WINDOW_SEC},
    ).scalar()
    if count >= RATE_LIMIT_MAX_ATTEMPTS:
        raise HTTPException(
            status_code=429,
            detail="Too many failed login attempts. Try again in 5 minutes.",
        )


def _record_failure(db: Session, ip: str):
    db.execute(
        text("DELETE FROM login_attempts WHERE attempted_at <= NOW() - (:win * INTERVAL '1 second')"),
        {"win": RATE_LIMIT_WINDOW_SEC},
    )
    db.execute(text("INSERT INTO login_attempts (ip_address) VALUES (:ip)"), {"ip": ip})
    db.commit()


def _clear_failures(db: Session, ip: str):
    db.execute(text("DELETE FROM login_attempts WHERE ip_address = :ip"), {"ip": ip})
    db.commit()


class LoginData(BaseModel):
    username: str
    password: str


class PasswordChange(BaseModel):
    old_password: str
    new_password: str


class UsernameChange(BaseModel):
    new_username: str
    current_password: str


@router.post("/login")
def login(data: LoginData, request: Request, db: Session = Depends(get_db)):
    ip = _client_ip(request)
    _check_rate_limit(db, ip)

    user = db.execute(
        text("SELECT * FROM users WHERE username = :u"),
        {"u": data.username.strip()},
    ).mappings().first()

    if not user or not verify_password(data.password, user["password_hash"]):
        _record_failure(db, ip)
        raise HTTPException(status_code=401, detail="Incorrect username or password")

    _clear_failures(db, ip)
    token = create_access_token(data={"sub": user["username"], "tv": user["token_version"]})
    return {
        "access_token": token,
        "token_type": "bearer",
        "username": user["username"],
        "must_change_password": bool(user.get("must_change_password", False)),
    }


@router.get("/me")
def get_me(user: dict = Depends(get_current_user)):
    return {
        "username": user["username"],
        "has_avatar": bool(user["profile_picture"]),
        "must_change_password": bool(user.get("must_change_password", False)),
    }


@router.post("/change-password")
def change_password(
    data: PasswordChange,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    if len(data.new_password) < 8:
        raise HTTPException(status_code=400, detail="New password must be at least 8 characters")

    db_user = db.execute(
        text("SELECT password_hash, token_version FROM users WHERE id = :id"),
        {"id": user["id"]},
    ).mappings().first()

    if not verify_password(data.old_password, db_user["password_hash"]):
        raise HTTPException(status_code=400, detail="Old password is incorrect")

    if data.new_password == data.old_password:
        raise HTTPException(
            status_code=400,
            detail="New password must be different from the current password",
        )

    new_tv = db_user["token_version"] + 1
    db.execute(
        text(
            "UPDATE users SET password_hash = :hash, token_version = :tv, must_change_password = FALSE "
            "WHERE id = :id"
        ),
        {"hash": get_password_hash(data.new_password), "tv": new_tv, "id": user["id"]},
    )
    db.commit()

    # Issue a fresh token for this session; all previously issued tokens are now revoked
    new_token = create_access_token(data={"sub": user["username"], "tv": new_tv})
    return {"status": "success", "access_token": new_token}


@router.post("/update-username")
def update_username(
    data: UsernameChange,
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    new_name = data.new_username.strip()
    if not new_name:
        raise HTTPException(status_code=400, detail="Username cannot be empty")

    db_user = db.execute(
        text("SELECT password_hash, token_version FROM users WHERE id = :id"),
        {"id": user["id"]},
    ).mappings().first()

    if not verify_password(data.current_password, db_user["password_hash"]):
        raise HTTPException(status_code=400, detail="Current password is incorrect")

    if new_name == user["username"]:
        raise HTTPException(status_code=400, detail="New username must be different from current username")

    existing = db.execute(
        text("SELECT id FROM users WHERE username = :u AND id != :id"),
        {"u": new_name, "id": user["id"]},
    ).mappings().first()
    if existing:
        raise HTTPException(status_code=400, detail="Username is already taken")

    new_tv = db_user["token_version"] + 1
    db.execute(
        text("UPDATE users SET username = :new, token_version = :tv WHERE id = :id"),
        {"new": new_name, "tv": new_tv, "id": user["id"]},
    )
    db.commit()

    new_token = create_access_token(data={"sub": new_name, "tv": new_tv})
    return {"access_token": new_token, "username": new_name}


@router.post("/avatar")
async def upload_avatar(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    try:
        saved = await save_validated_upload(
            file=file,
            base_dir=settings.UPLOAD_DIR,
            subdir_parts=("avatars",),
            allowed_mimes=ALLOWED_IMAGES,
            max_mb=5,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Clean up old avatar file if it exists
    old_pic = user.get("profile_picture")
    if old_pic:
        try:
            old_path = safe_resolve_upload(settings.UPLOAD_DIR, old_pic)
            if os.path.exists(old_path):
                os.remove(old_path)
        except ValueError:
            pass

    db.execute(
        text("UPDATE users SET profile_picture = :path WHERE id = :id"),
        {"path": saved["rel_path"], "id": user["id"]},
    )
    db.commit()
    return {"has_avatar": True}


@router.get("/avatar/me")
def get_my_avatar(user: dict = Depends(get_current_user)):
    rel_path = user.get("profile_picture")
    if not rel_path:
        raise HTTPException(status_code=404, detail="No avatar set")

    try:
        full_path = safe_resolve_upload(settings.UPLOAD_DIR, rel_path)
    except ValueError:
        raise HTTPException(status_code=404, detail="Avatar not found")

    if not os.path.exists(full_path):
        raise HTTPException(status_code=404, detail="Avatar file missing")

    return FileResponse(
        path=full_path,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, max-age=300",
        },
    )
