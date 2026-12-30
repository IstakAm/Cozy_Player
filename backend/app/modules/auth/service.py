from uuid import UUID
from app.modules.auth.exceptions import (
    EmailAlreadyRegisteredError,
)
from app.modules.auth.role_repository import RoleRepository
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timezone
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    hash_password_async,
    verify_password_async,
    create_access_token,
)
from app.db.models import RefreshToken, User
from app.modules.auth.repository import UserRepository
from app.modules.auth.refresh_token_repository import (
    RefreshTokenRepository,
)
from app.modules.auth.refresh_tokens import (
    generate_refresh_token,
    hash_refresh_token,
    generate_token_family_id,
    get_session_expirations,
)
from app.schemas.auth import AuthTokenResult, UserRegister
from app.modules.auth.refresh_tokens import (
    generate_refresh_token,
    hash_refresh_token,
    generate_token_family_id,
    get_session_expirations,
    get_next_token_expiration,
)

class AuthService:
    """Handles authentication and user-related business logic."""

    def __init__(
        self,
        db: AsyncSession,
        repository: UserRepository,
        refresh_token_repository: RefreshTokenRepository,
        role_repository: RoleRepository,
    ):
        self.db = db
        self.repository = repository
        self.refresh_token_repository = refresh_token_repository
        self.role_repository = role_repository

    async def register_user(
        self,
        data: UserRegister,
    ) -> User:

        email = data.email.strip().lower()

        existing_user = await self.repository.get_by_email(
            email,
        )

        if existing_user:
            raise EmailAlreadyRegisteredError()

        hashed_password = await hash_password_async(
            data.password,
        )

        user = User(
            email=email,
            hashed_password=hashed_password,
            display_name=data.display_name,
        )

        try:
            default_role = await self.role_repository.get_by_name(
                "user",
            )

            if default_role is None:
                raise RuntimeError(
                    "Default user role is missing"
                )

            user = await self.repository.create(user)

            await self.role_repository.assign_role(
                user_id=user.id,
                role_id=default_role.id,
            )

            await self.db.commit()

            return user

        except Exception:
            await self.db.rollback()
            raise
    async def authenticate_user(
        self,
        email: str,
        password: str,
    ) -> AuthTokenResult | None:

        user = await self.repository.get_by_email(
            email,
        )

        stored_hash = (
            user.hashed_password
            if user is not None
            else DUMMY_PASSWORD_HASH
        )

        password_valid = await verify_password_async(
            password,
            stored_hash,
        )

        if user is None:
            return None

        if not password_valid:
            return None

        if not user.is_active:
            return None

        return await self._issue_tokens(user.id)

    async def _issue_tokens(
        self,
        user_id: UUID,
    ) -> AuthTokenResult:

        access_token = create_access_token(
            str(user_id),
        )

        raw_refresh_token = generate_refresh_token()

        family_id = generate_token_family_id()

        expires_at, absolute_expires_at = (
            get_session_expirations()
        )

        refresh_token = RefreshToken(
            user_id=user_id,
            family_id=family_id,
            token_hash=hash_refresh_token(
                raw_refresh_token,
            ),
            expires_at=expires_at,
            absolute_expires_at=absolute_expires_at,
        )

        tokens = AuthTokenResult(
            access_token=SecretStr(access_token),
            refresh_token=SecretStr(raw_refresh_token),
            refresh_expires_at=expires_at,
        )

        try:
            await self.refresh_token_repository.create(
                refresh_token,
            )

            await self.db.commit()

            return tokens

        except Exception:
            await self.db.rollback()
            raise

    async def get_user(
        self,
        user_id: UUID,
    ) -> User | None:

        return await self.repository.get_by_id(user_id)


    async def refresh_session(
        self,
        raw_refresh_token: str,
    ) -> AuthTokenResult | None:

        token_hash = hash_refresh_token(
            raw_refresh_token,
        )

        repository = self.refresh_token_repository

        try:
            # Determine which session needs to be locked.
            family_id = await repository.get_family_id_by_hash(
                token_hash,
            )

            if family_id is None:
                await self.db.rollback()
                return None

            # Serialize operations within this token family.
            await repository.lock_family(family_id)

            # Read the current state AFTER acquiring the lock.
            token = await repository.get_by_hash(
                token_hash,
            )

            if token is None:
                await self.db.rollback()
                return None

            now = datetime.now(timezone.utc)

            # The entire session has expired.
            if token.absolute_expires_at <= now:
                await self.db.rollback()
                return None

            # Detect previously rotated tokens.
            if token.revoked_at is not None:

                if token.replaced_by_id is not None:
                    await repository.revoke_family(
                        family_id,
                        now,
                    )

                    # Persist reuse detection and revocation.
                    await self.db.commit()

                else:
                    await self.db.rollback()

                return None

            # The individual refresh token has expired.
            if token.expires_at <= now:
                await self.db.rollback()
                return None

            # Ensure the user is still allowed to authenticate.
            user = await self.repository.get_by_id(
                token.user_id,
            )

            if user is None or not user.is_active:
                await repository.revoke_family(
                    family_id,
                    now,
                )

                await self.db.commit()
                return None

            raw_replacement = generate_refresh_token()

            expires_at = get_next_token_expiration(
                token.absolute_expires_at,
                now,
            )

            replacement = RefreshToken(
                user_id=token.user_id,
                family_id=family_id,
                token_hash=hash_refresh_token(
                    raw_replacement,
                ),
                expires_at=expires_at,
                absolute_expires_at=(
                    token.absolute_expires_at
                ),
            )

            replacement = await repository.create(
                replacement,
            )

            await repository.mark_rotated(
                token=token,
                replacement_id=replacement.id,
                now=now,
            )

            tokens = AuthTokenResult(
                access_token=SecretStr(
                    create_access_token(str(user.id))
                ),
                refresh_token=SecretStr(raw_replacement),
                refresh_expires_at=expires_at,
            )

            await self.db.commit()

            return tokens

        except Exception:
            await self.db.rollback()
            raise



    async def logout_session(
        self,
        raw_refresh_token: str,
    ) -> None:

        token_hash = hash_refresh_token(
            raw_refresh_token,
        )

        repository = self.refresh_token_repository

        try:
            family_id = await repository.get_family_id_by_hash(
                token_hash,
            )

            if family_id is None:
                await self.db.rollback()
                return

            # Serialize logout with concurrent refresh requests.
            await repository.lock_family(family_id)

            token = await repository.get_by_hash(
                token_hash,
            )

            if token is None:
                await self.db.rollback()
                return

            await repository.revoke_family(
                family_id,
                datetime.now(timezone.utc),
            )

            await self.db.commit()

        except Exception:
            await self.db.rollback()
            raise