from typing import Annotated

from fastapi import Header, HTTPException, status


async def require_csrf_header(
    csrf_header: Annotated[
        str | None,
        Header(alias="X-CSRF-Protection"),
    ] = None,
) -> None:

    if csrf_header != "1":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or missing CSRF header",
        )