import jwt
from fastapi import Depends, HTTPException, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db

ALLOWED_WHILE_PASSWORD_CHANGE_REQUIRED = {
    "/auth/me",
    "/auth/change-password",
    "/auth/avatar/me",
}


def get_current_user(request: Request, db: Session = Depends(get_db)):
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")

    token = auth_header.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")

    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        username: str = payload.get("sub")
        token_version = payload.get("tv")
        if username is None or token_version is None:
            raise HTTPException(status_code=401, detail="Invalid token payload")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Token expired or invalid")

    user = db.execute(
        text(
            "SELECT id, username, profile_picture, token_version, must_change_password "
            "FROM users WHERE username = :u"
        ),
        {"u": username},
    ).mappings().first()

    if not user or user["token_version"] != token_version:
        raise HTTPException(status_code=401, detail="Session revoked or expired")

    if user.get("must_change_password") and request.url.path not in ALLOWED_WHILE_PASSWORD_CHANGE_REQUIRED:
        raise HTTPException(
            status_code=403,
            detail="Password change required before accessing this resource.",
        )

    return dict(user)
