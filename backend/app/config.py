from typing import Optional
from pydantic import model_validator
from pydantic_settings import BaseSettings

WEAK_SECRET_MARKERS = ("changeme", "your_random_secret", "secret_key_here")


class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str
    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: Optional[str] = None
    UPLOAD_DIR: str = "/app/uploads"
    MAX_UPLOAD_MB: int = 20
    ALERT_LEAD_DAYS: int = 7
    WORKER_RUN_HOUR: int = 6
    WORKER_RETRY_SEC: int = 300
    BACKUP_DIR: str = "/app/backups"
    SECONDARY_BACKUP_DIR: str = "/app/backups_secondary"
    MAX_BACKUPS: int = 20
    MAX_AUTO_BACKUPS: int = 14
    DEFAULT_CURRENCY: str = "INR"
    ENVIRONMENT: str = "production"

    @model_validator(mode="after")
    def validate_production_secrets(self):
        if not (0 <= self.WORKER_RUN_HOUR <= 23):
            self.WORKER_RUN_HOUR = max(0, min(23, self.WORKER_RUN_HOUR))

        if self.ENVIRONMENT.lower() == "production":
            lower_key = self.SECRET_KEY.lower()
            if len(self.SECRET_KEY) < 32 or any(m in lower_key for m in WEAK_SECRET_MARKERS):
                raise ValueError(
                    "SECRET_KEY must be at least 32 random characters and not a default placeholder in production."
                )
        return self

    class Config:
        env_file = ".env"


settings = Settings()
