from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)
from fastapi_utils.cbv import cbv
from datetime import datetime, timezone

from fastapi import Response

from app.core.config import settings
from app.schemas.auth import AuthTokenResult
from app.infrastructure.rate_limit import (
    rate_limit,
    rate_limiter,
)
from app.modules.auth.dependencies import (
    CurrentUser,
    get_auth_service,
)
from app.modules.auth.service import AuthService
from app.schemas.auth import (
    UserRegister,
    UserLogin,
    UserResponse,
    TokenResponse,
)
from app.modules.auth.exceptions import (
    EmailAlreadyRegisteredError,
)

import re

from typing import Annotated

from fastapi import Cookie
from fastapi.responses import JSONResponse

from app.modules.auth.csrf import require_csrf_header

router = APIRouter(
    tags=["Authentication"],
)

def is_valid_refresh_token_format(
    token: str,
) -> bool:

    return re.fullmatch(
        r"[A-Za-z0-9_-]{43}",
        token,
    ) is not None


def set_refresh_token_cookie(
    response: Response,
    tokens: AuthTokenResult,
) -> None:

    max_age = max(
        0,
        int(
            (
                tokens.refresh_expires_at
                - datetime.now(timezone.utc)
            ).total_seconds()
        ),
    )

    response.set_cookie(
        key=settings.REFRESH_TOKEN_COOKIE_NAME,
        value=tokens.refresh_token.get_secret_value(),
        httponly=True,
        secure=settings.APP_ENV != "development",
        samesite="lax",
        path=settings.REFRESH_TOKEN_COOKIE_PATH,
        max_age=max_age,
    )

    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"



def clear_refresh_token_cookie(
    response: Response,
) -> None:

    response.set_cookie(
        key=settings.REFRESH_TOKEN_COOKIE_NAME,
        value="",
        max_age=0,
        expires=0,
        path=settings.REFRESH_TOKEN_COOKIE_PATH,
        httponly=True,
        secure=settings.APP_ENV != "development",
        samesite="lax",
    )

    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"


@cbv(router)
class AuthView:

    service: AuthService = Depends(get_auth_service)

    @router.post(
        "/auth/register",
        response_model=UserResponse,
        status_code=status.HTTP_201_CREATED,
        dependencies=[
            Depends(
                rate_limit(
                    name="register-ip",
                    requests=5,
                    window_seconds=60,
                )
            ),
        ],
    )
    async def register(
        self,
        data: UserRegister,
    ):
        try:
            return await self.service.register_user(data)

        except EmailAlreadyRegisteredError as exc:
            raise HTTPException(
                status_code=409,
                detail=str(exc),
            ) from exc


    @router.post(
        "/auth/login",
        response_model=TokenResponse,
        dependencies=[
            Depends(require_csrf_header),
            Depends(
                rate_limit(
                    name="login-ip",
                    requests=20,
                    window_seconds=60,
                )
            ),
        ],
    )
    async def login(
        self,
        data: UserLogin,
        response: Response,
    ):
        normalized_email = data.email.strip().lower()

        await rate_limiter.enforce(
            name="login-email",
            identity=normalized_email,
            requests=5,
            window_seconds=60,
        )

        tokens = await self.service.authenticate_user(
            normalized_email,
            data.password,
        )

        if tokens is None:
            raise HTTPException(
                status_code=401,
                detail="Incorrect email or password",
                headers={"WWW-Authenticate": "Bearer"},
            )

        await rate_limiter.reset(
            name="login-email",
            identity=normalized_email,
        )

        set_refresh_token_cookie(
            response,
            tokens,
        )

        return TokenResponse(
            access_token=tokens.access_token.get_secret_value(),
        )


    @router.post(
    "/auth/refresh",
    response_model=TokenResponse,
    dependencies=[
        Depends(require_csrf_header),
        Depends(
            rate_limit(
                name="refresh-ip",
                requests=30,
                window_seconds=60,
            )
        ),
    ],
    )
    async def refresh(
        self,
        response: Response,
        refresh_token: Annotated[
            str | None,
            Cookie(
                alias=settings.REFRESH_TOKEN_COOKIE_NAME,
            ),
        ] = None,
    ):
        tokens = None

        if (
            refresh_token is not None
            and is_valid_refresh_token_format(refresh_token)
        ):
            tokens = await self.service.refresh_session(
                refresh_token,
            )

        if tokens is None:
            error_response = JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={
                    "detail": "Invalid or expired refresh token",
                },
            )

            clear_refresh_token_cookie(
                error_response,
            )

            return error_response

        set_refresh_token_cookie(
            response,
            tokens,
        )

        return TokenResponse(
            access_token=(
                tokens.access_token.get_secret_value()
            ),
        )


    
    @router.get(
        "/auth/me",
        response_model=UserResponse,
    )
    async def get_me(
        self,
        current_user: CurrentUser,
    ):
        user = await self.service.get_user(
            current_user.id,
        )

        if user is None:
            raise HTTPException(
                status_code=404,
                detail="User not found",
            )

        return user




    @router.post(
        "/auth/logout",
        status_code=status.HTTP_204_NO_CONTENT,
        response_class=Response,
        dependencies=[
            Depends(require_csrf_header),
            Depends(
                rate_limit(
                    name="logout-ip",
                    requests=30,
                    window_seconds=60,
                )
            ),
        ],
    )
    async def logout(
        self,
        refresh_token: Annotated[
            str | None,
            Cookie(
                alias=settings.REFRESH_TOKEN_COOKIE_NAME,
            ),
        ] = None,
    ):
        if (
            refresh_token is not None
            and is_valid_refresh_token_format(
                refresh_token,
            )
        ):
            await self.service.logout_session(
                refresh_token,
            )

        response = Response(
            status_code=status.HTTP_204_NO_CONTENT,
        )

        clear_refresh_token_cookie(response)

        return response