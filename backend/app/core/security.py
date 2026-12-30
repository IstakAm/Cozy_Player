
from datetime import datetime, timedelta, timezone
import secrets
import jwt
from pwdlib import PasswordHash

from app.core.config import settings
from anyio import CapacityLimiter, to_thread
from anyio.lowlevel import RunVar

password_hash = PasswordHash.recommended()

DUMMY_PASSWORD_HASH = password_hash.hash(
    secrets.token_urlsafe(32)
)

_password_limiter: RunVar[CapacityLimiter] = RunVar(
    "password_limiter"
)


def get_password_limiter() -> CapacityLimiter:

    limiter = _password_limiter.get(None)

    if limiter is None:
        limiter = CapacityLimiter(
            settings.PASSWORD_HASH_CONCURRENCY,
        )

        _password_limiter.set(limiter)

    return limiter
JWT_ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(
    plain_password: str,
    hashed_password: str,
) -> bool:
    return password_hash.verify(
        plain_password,
        hashed_password,
    )


def create_access_token(subject: str) -> str:
    if not subject:
        raise ValueError("Token subject cannot be empty")
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": subject,
        "exp": expires_at,
        "iat": datetime.now(timezone.utc),
    }

    return jwt.encode(
        payload,
        settings.JWT_SECRET_KEY.get_secret_value(),
        algorithm=JWT_ALGORITHM,
    )


def decode_access_token(token: str) -> dict:
    return jwt.decode(
        token,
        settings.JWT_SECRET_KEY.get_secret_value(),
        algorithms=[JWT_ALGORITHM],
        options={
            "require": ["sub", "iat", "exp"],
        },
    )




async def hash_password_async(
    password: str,
) -> str:

    return await to_thread.run_sync(
        hash_password,
        password,
        limiter=get_password_limiter(),
        abandon_on_cancel=False,
    )


async def verify_password_async(
    plain_password: str,
    hashed_password: str,
) -> bool:

    return await to_thread.run_sync(
        verify_password,
        plain_password,
        hashed_password,
        limiter=get_password_limiter(),
        abandon_on_cancel=False,
    )