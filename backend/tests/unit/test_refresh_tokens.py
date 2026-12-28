
from datetime import datetime, timedelta, timezone
from uuid import UUID

from app.modules.auth.refresh_tokens import (
    generate_refresh_token,
    hash_refresh_token,
    generate_token_family_id,
    get_session_expirations,
    get_next_token_expiration,
)


def test_refresh_tokens_are_unique():
    first = generate_refresh_token()
    second = generate_refresh_token()

    assert first != second


def test_refresh_token_hash_is_deterministic():
    token = generate_refresh_token()

    assert hash_refresh_token(token) == hash_refresh_token(token)


def test_refresh_token_hash_is_64_characters():
    token = generate_refresh_token()

    assert len(hash_refresh_token(token)) == 64


def test_token_family_id_is_uuid():
    family_id = generate_token_family_id()

    assert isinstance(family_id, UUID)


def test_initial_session_expirations():
    now = datetime.now(timezone.utc)

    expires_at, absolute_expires_at = get_session_expirations(now)

    assert expires_at == now + timedelta(days=7)
    assert absolute_expires_at == now + timedelta(days=30)


def test_rotation_preserves_absolute_expiration():
    now = datetime.now(timezone.utc)
    absolute_expires_at = now + timedelta(days=20)

    expires_at = get_next_token_expiration(
        absolute_expires_at,
        now,
    )

    assert expires_at == now + timedelta(days=7)


def test_idle_expiration_cannot_exceed_absolute_expiration():
    now = datetime.now(timezone.utc)
    absolute_expires_at = now + timedelta(days=2)

    expires_at = get_next_token_expiration(
        absolute_expires_at,
        now,
    )

    assert expires_at == absolute_expires_at
