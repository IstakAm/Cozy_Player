
import hashlib
import secrets

from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

from app.core.config import settings


def generate_refresh_token() -> str:
    return secrets.token_urlsafe(32)


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


def generate_token_family_id() -> UUID:
    return uuid4()


def get_session_expirations(
    now: datetime | None = None,
) -> tuple[datetime, datetime]:
    if now is None:
        now = datetime.now(timezone.utc)

    absolute_expires_at = now + timedelta(
        days=settings.REFRESH_TOKEN_ABSOLUTE_DAYS
    )

    expires_at = min(
        now + timedelta(
            days=settings.REFRESH_TOKEN_IDLE_DAYS
        ),
        absolute_expires_at,
    )

    return expires_at, absolute_expires_at


def get_next_token_expiration(
    absolute_expires_at: datetime,
    now: datetime | None = None,
) -> datetime:
    if now is None:
        now = datetime.now(timezone.utc)

    return min(
        now + timedelta(
            days=settings.REFRESH_TOKEN_IDLE_DAYS
        ),
        absolute_expires_at,
    )
