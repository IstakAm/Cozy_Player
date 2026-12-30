import asyncio
import threading

import pytest

from app.core import security
from app.core.config import settings


@pytest.mark.asyncio
async def test_async_password_hashing():

    password = "SecurePassword123!"

    hashed = await security.hash_password_async(
        password,
    )

    assert hashed != password

    assert await security.verify_password_async(
        password,
        hashed,
    )

    assert not await security.verify_password_async(
        "WrongPassword",
        hashed,
    )


@pytest.mark.asyncio
async def test_password_limiter_is_shared():

    first = security.get_password_limiter()
    second = security.get_password_limiter()

    assert first is second

    assert (
        first.total_tokens
        == settings.PASSWORD_HASH_CONCURRENCY
    )


@pytest.mark.asyncio
async def test_password_hashing_uses_worker_thread(
    monkeypatch,
):
    event_loop_thread = threading.get_ident()

    def fake_hash(password):
        return threading.get_ident()

    monkeypatch.setattr(
        security,
        "hash_password",
        fake_hash,
    )

    worker_thread = await security.hash_password_async(
        "test-password",
    )

    assert worker_thread != event_loop_thread



@pytest.mark.asyncio
async def test_password_operations_are_bounded(
    monkeypatch,
):
    limit = 2

    monkeypatch.setattr(
        settings,
        "PASSWORD_HASH_CONCURRENCY",
        limit,
    )

    loop = asyncio.get_running_loop()
    event_loop_thread = threading.get_ident()

    ready = asyncio.Event()
    release = threading.Event()
    counter_lock = threading.Lock()

    active = 0
    peak = 0

    def fake_operation():
        nonlocal active, peak

        assert (
            threading.get_ident() != event_loop_thread
        )

        with counter_lock:
            active += 1
            peak = max(peak, active)

            if active == limit:
                loop.call_soon_threadsafe(ready.set)

        try:
            if not release.wait(timeout=10):
                raise TimeoutError(
                    "Test operation timed out"
                )

            return True

        finally:
            with counter_lock:
                active -= 1

    def fake_hash(password):
        fake_operation()
        return "fake-hash"

    def fake_verify(password, hashed):
        return fake_operation()

    monkeypatch.setattr(
        security,
        "hash_password",
        fake_hash,
    )

    monkeypatch.setattr(
        security,
        "verify_password",
        fake_verify,
    )

    tasks = [
        asyncio.create_task(
            security.hash_password_async("password")
        )
        for _ in range(4)
    ]

    tasks.extend(
        asyncio.create_task(
            security.verify_password_async(
                "password",
                "hash",
            )
        )
        for _ in range(4)
    )

    try:
        # Wait until both available slots are occupied.
        await asyncio.wait_for(
            ready.wait(),
            timeout=5,
        )

        limiter = security.get_password_limiter()

        assert limiter.total_tokens == limit
        assert limiter.borrowed_tokens == limit

    finally:
        release.set()

        await asyncio.wait_for(
            asyncio.gather(*tasks),
            timeout=10,
        )

    assert peak == limit
    assert active == 0