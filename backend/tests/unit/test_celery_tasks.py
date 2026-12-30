from unittest.mock import AsyncMock

from app.tasks import auth as auth_tasks



def test_cleanup_task_configuration():

    task = auth_tasks.cleanup_refresh_tokens

    assert task.max_retries == 3

    assert task.retry_backoff == 10
    assert task.retry_backoff_max == 60
    assert task.retry_jitter is True

    assert task.acks_late is True
    assert task.reject_on_worker_lost is False


def test_cleanup_retries_temporary_failure(monkeypatch):

    mock_cleanup = AsyncMock(
        side_effect=[
            ConnectionError("Database unavailable"),
            5,
        ]
    )

    monkeypatch.setattr(
        auth_tasks,
        "run_refresh_token_cleanup",
        mock_cleanup,
    )

    result = auth_tasks.cleanup_refresh_tokens.apply(
        throw=False,
    )

    assert result.successful()
    assert result.result == 5
    assert mock_cleanup.await_count == 2


def test_cleanup_retry_limit(monkeypatch):

    mock_cleanup = AsyncMock(
        side_effect=ConnectionError(
            "Database unavailable"
        )
    )

    monkeypatch.setattr(
        auth_tasks,
        "run_refresh_token_cleanup",
        mock_cleanup,
    )

    result = auth_tasks.cleanup_refresh_tokens.apply(
        throw=False,
    )

    assert result.failed()

    assert isinstance(
        result.result,
        ConnectionError,
    )

    assert mock_cleanup.await_count == 4


def test_cleanup_does_not_retry_programming_error(
    monkeypatch,
):

    mock_cleanup = AsyncMock(
        side_effect=ValueError("Invalid implementation")
    )

    monkeypatch.setattr(
        auth_tasks,
        "run_refresh_token_cleanup",
        mock_cleanup,
    )

    result = auth_tasks.cleanup_refresh_tokens.apply(
        throw=False,
    )

    assert result.failed()

    assert isinstance(
        result.result,
        ValueError,
    )

    assert mock_cleanup.await_count == 1

