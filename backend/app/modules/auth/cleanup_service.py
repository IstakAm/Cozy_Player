from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.refresh_token_repository import (
    RefreshTokenRepository,
)


class RefreshTokenCleanupService:

    def __init__(
        self,
        db: AsyncSession,
        repository: RefreshTokenRepository,
    ):
        self.db = db
        self.repository = repository

    async def cleanup(
        self,
        batch_size: int = 100,
        now: datetime | None = None,
    ) -> int:

        if batch_size <= 0:
            raise ValueError("Batch size must be positive")

        cutoff = (
            now
            if now is not None
            else datetime.now(timezone.utc)
        )

        total_deleted = 0

        try:
            while True:
                family_ids = (
                    await self.repository.get_expired_family_ids(
                        cutoff=cutoff,
                        limit=batch_size,
                    )
                )

                # End the read transaction.
                await self.db.commit()

                if not family_ids:
                    return total_deleted

                for family_id in family_ids:

                    await self.repository.lock_family(
                        family_id
                    )

                    deleted = (
                        await self.repository.delete_expired_family(
                            family_id=family_id,
                            cutoff=cutoff,
                        )
                    )

                    await self.db.commit()

                    total_deleted += deleted

        except Exception:
            await self.db.rollback()
            raise