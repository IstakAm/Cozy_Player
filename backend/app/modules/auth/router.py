
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.auth.dependencies import CurrentUser
from app.modules.auth.service import (
    register_user,
    authenticate_user,
)
from app.schemas.auth import (
    UserRegister,
    UserLogin,
    UserResponse,
    TokenResponse,
)

from app.infrastructure.rate_limit import (
    rate_limit,
    enforce_rate_limit,
    reset_rate_limit,
)

from uuid import UUID

from sqlalchemy import select
from app.db.models import User



router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)

DBSession = Annotated[AsyncSession, Depends(get_db)]


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(
    data: UserRegister,
    db: DBSession,
):
    try:
        return await register_user(db, data)

    except ValueError as exc:
        raise HTTPException(
            status_code=409,
            detail=str(exc),
        ) from exc


@router.post(
    "/login",
    response_model=TokenResponse,
    dependencies=[
        Depends(
            rate_limit(
                name="login-ip",
                requests=20,
                window_seconds=60,
            )
        )
    ],
)
async def login(
    data: UserLogin,
    db: DBSession,
):
    normalized_email = data.email.strip().lower()

    # Limit attempts against this particular account.
    await enforce_rate_limit(
        name="login-email",
        identity=normalized_email,
        requests=5,
        window_seconds=60,
    )

    token = await authenticate_user(
        db,
        normalized_email,
        data.password,
    )

    if token is None:
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Successful authentication resets the email counter.
    await reset_rate_limit(
        name="login-email",
        identity=normalized_email,
    )

    return TokenResponse(access_token=token)

@router.get(
    "/me",
    response_model=UserResponse,
)
async def get_me(
    current_user: CurrentUser,
    db: DBSession,
):
    result = await db.execute(
        select(User).where(
            User.id == current_user.id
        )
    )

    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="User not found",
        )

    return user
