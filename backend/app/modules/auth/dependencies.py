
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.auth.repository import UserRepository
from app.modules.auth.service import AuthService
from app.modules.auth.refresh_token_repository import (
    RefreshTokenRepository,
)
from typing import Annotated
from uuid import UUID

import jwt

from fastapi import Depends, HTTPException
from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials,
)
from app.modules.auth.role_repository import RoleRepository
from app.core.security import decode_access_token
from app.schemas.auth import AuthenticatedUser


bearer_scheme = HTTPBearer()


credentials_exception = HTTPException(
    status_code=401,
    detail="Could not validate credentials",
    headers={"WWW-Authenticate": "Bearer"},
)


async def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials,
        Depends(bearer_scheme),
    ],
) -> AuthenticatedUser:

    try:
        payload = decode_access_token(
            credentials.credentials
        )

        subject = payload.get("sub")

        if not isinstance(subject, str):
            raise credentials_exception

        user_id = UUID(subject)

    except (jwt.InvalidTokenError, ValueError):
        raise credentials_exception

    return AuthenticatedUser(id=user_id)


CurrentUser = Annotated[
    AuthenticatedUser,
    Depends(get_current_user),
]



DBSession = Annotated[
    AsyncSession,
    Depends(get_db),
]


async def get_auth_service(
    db: DBSession,
) -> AuthService:

    return AuthService(
        db=db,
        repository=UserRepository(db),
        refresh_token_repository=RefreshTokenRepository(db),
        role_repository=RoleRepository(db),
    )




async def get_current_admin(
    current_user: CurrentUser,
    db: DBSession,
) -> AuthenticatedUser:

    repository = RoleRepository(db)

    is_admin = await repository.has_active_role(
        user_id=current_user.id,
        role_name="admin",
    )

    if not is_admin:
        raise HTTPException(
            status_code=403,
            detail="Administrator privileges required",
        )

    return current_user


AdminUser = Annotated[
    AuthenticatedUser,
    Depends(get_current_admin),
]