from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
)
from fastapi_utils.cbv import cbv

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


router = APIRouter(
    tags=["Authentication"],
)


@cbv(router)
class AuthView:

    service: AuthService = Depends(get_auth_service)

    @router.post(
        "/auth/register",
        response_model=UserResponse,
        status_code=status.HTTP_201_CREATED,
    )
    async def register(
        self,
        data: UserRegister,
    ):
        try:
            return await self.service.register_user(data)

        except ValueError as exc:
            raise HTTPException(
                status_code=409,
                detail=str(exc),
            ) from exc

    @router.post(
        "/auth/login",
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
        self,
        data: UserLogin,
    ):
        normalized_email = data.email.strip().lower()

        # Limit attempts against this particular account.
        await rate_limiter.enforce(
            name="login-email",
            identity=normalized_email,
            requests=5,
            window_seconds=60,
        )

        token = await self.service.authenticate_user(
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
        await rate_limiter.reset(
            name="login-email",
            identity=normalized_email,
        )

        return TokenResponse(access_token=token)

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