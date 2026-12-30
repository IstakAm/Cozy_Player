import hashlib

from datetime import datetime
from uuid import UUID
from sqlalchemy import delete, func
from sqlalchemy import BigInteger, bindparam, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import RefreshToken


def family_lock_key(family_id: UUID) -> int:
    digest = hashlib.sha256(
        b"cozy-player:refresh-family:" + family_id.bytes
    ).digest()

    return int.from_bytes(
        digest[:8],
        byteorder="big",
        signed=True,
    )


class RefreshTokenRepository:
    """Handles refresh-token persistence and family locking."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(
        self,
        token: RefreshToken,
    ) -> RefreshToken:

        self.db.add(token)

        await self.db.flush()
        await self.db.refresh(token)

        return token

    async def get_family_id_by_hash(
        self,
        token_hash: str,
    ) -> UUID | None:

        result = await self.db.execute(
            select(RefreshToken.family_id).where(
                RefreshToken.token_hash == token_hash
            )
        )

        return result.scalar_one_or_none()

    async def get_by_hash(
        self,
        token_hash: str,
    ) -> RefreshToken | None:

        result = await self.db.execute(
            select(RefreshToken)
            .where(
                RefreshToken.token_hash == token_hash
            )
            .execution_options(
                populate_existing=True,
            )
        )

        return result.scalar_one_or_none()

    async def lock_family(
        self,
        family_id: UUID,
    ) -> None:

        if self.db.get_bind().dialect.name != "postgresql":
            raise RuntimeError(
                "Refresh-token family locking requires PostgreSQL"
            )

        lock_key = family_lock_key(family_id)

        statement = text(
            "SELECT pg_advisory_xact_lock("
            "CAST(:lock_key AS bigint))"
        ).bindparams(
            bindparam(
                "lock_key",
                type_=BigInteger,
            )
        )

        await self.db.execute(
            statement,
            {"lock_key": lock_key},
        )

    async def mark_rotated(
        self,
        token: RefreshToken,
        replacement_id: UUID,
        now: datetime,
    ) -> None:

        token.revoked_at = now
        token.last_used_at = now
        token.replaced_by_id = replacement_id

        await self.db.flush()

    async def revoke_family(
        self,
        family_id: UUID,
        now: datetime,
    ) -> None:

        await self.db.execute(
            update(RefreshToken)
            .where(
                RefreshToken.family_id == family_id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
            .execution_options(
                synchronize_session="fetch",
            )
        )


    async def get_expired_family_ids(
    self,
    cutoff: datetime,
    limit: int = 100,
) -> list[UUID]:
        

        statement = (
            select(RefreshToken.family_id)
            .group_by(RefreshToken.family_id)
            .having(
                func.max(
                    RefreshToken.absolute_expires_at
                ) <= cutoff
            )
            .order_by(
                func.max(RefreshToken.absolute_expires_at),
                RefreshToken.family_id,
            )
            .limit(limit)
        )

        result = await self.db.execute(statement)

        return list(result.scalars().all())


    async def delete_expired_family(
        self,
        family_id: UUID,
        cutoff: datetime,
    ) -> int:

        # Recheck expiration after the family lock
        # has been acquired by the service.
        result = await self.db.execute(
            select(
                func.max(
                    RefreshToken.absolute_expires_at
                )
            ).where(
                RefreshToken.family_id == family_id
            )
        )

        absolute_expiration = result.scalar_one()

        if (
            absolute_expiration is None
            or absolute_expiration > cutoff
        ):
            return 0

        statement = (
            delete(RefreshToken)
            .where(
                RefreshToken.family_id == family_id
            )
            .returning(RefreshToken.id)
            .execution_options(synchronize_session=False)
        )

        result = await self.db.execute(statement)

        return len(result.scalars().all())