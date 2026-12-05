from contextlib import asynccontextmanager
import os

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.api import (
    alerts,
    attachments,
    auth,
    backup,
    dashboard,
    export,
    loan_fees,
    loans,
    payments,
    persons,
    restore,
    settings as settings_router,
    targets,
)
from app.api.deps import get_current_user
from app.config import settings
from app.database import SessionLocal
from app.models import Alert, Attachment, AuditLog, InterestLedger, Loan, Payment, Person
from app.utils.security import get_password_hash


def bootstrap_admin_user():
    db = SessionLocal()
    try:
        db.execute(
            text(
                "ALTER TABLE users ADD COLUMN IF NOT EXISTS must_change_password BOOLEAN NOT NULL DEFAULT FALSE"
            )
        )
        db.commit()

        user_count = db.execute(text("SELECT COUNT(*) FROM users")).scalar()
        if user_count == 0:
            if not settings.ADMIN_PASSWORD or len(settings.ADMIN_PASSWORD) < 8:
                raise RuntimeError(
                    "Database has no users. Set ADMIN_PASSWORD (min 8 chars) in .env to bootstrap the admin account."
                )
            db.execute(
                text(
                    "INSERT INTO users (username, password_hash, must_change_password) "
                    "VALUES (:u, :h, TRUE)"
                ),
                {
                    "u": settings.ADMIN_USERNAME.strip(),
                    "h": get_password_hash(settings.ADMIN_PASSWORD),
                },
            )
            db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    bootstrap_admin_user()
    yield


app = FastAPI(
    title="Personal Loan Tracker",
    description="Track loans you lent and borrowed — fully local",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")


@app.get("/health", tags=["system"])
def health_check():
    return {"status": "ok", "currency": settings.DEFAULT_CURRENCY}


# 1. Leave the auth router completely open so users can log in
app.include_router(auth.router, prefix="/auth", tags=["auth"])

# 2. Create the security lock
secure = [Depends(get_current_user)]

# 3. Apply the lock to ALL existing data routes
app.include_router(persons.router,          prefix="/persons",     tags=["persons"],     dependencies=secure)
app.include_router(loans.router,            prefix="/loans",       tags=["loans"],       dependencies=secure)
app.include_router(payments.router,         prefix="/payments",    tags=["payments"],    dependencies=secure)
app.include_router(loan_fees.router,        prefix="/loan-fees",   tags=["loan_fees"],   dependencies=secure)
app.include_router(attachments.router,      prefix="/attachments", tags=["attachments"], dependencies=secure)
app.include_router(alerts.router,           prefix="/alerts",      tags=["alerts"],      dependencies=secure)
app.include_router(dashboard.router,        prefix="/dashboard",   tags=["dashboard"],   dependencies=secure)
app.include_router(export.router,           prefix="/export",      tags=["export"],      dependencies=secure)
app.include_router(targets.router,          prefix="/targets",     tags=["targets"],     dependencies=secure)
app.include_router(backup.router,           prefix="/backup",      tags=["backup"],      dependencies=secure)
app.include_router(restore.router,          prefix="/restore",     tags=["restore"],     dependencies=secure)
app.include_router(settings_router.router,  prefix="/settings",    tags=["settings"],    dependencies=secure)
