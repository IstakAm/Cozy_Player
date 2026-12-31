import argparse
import asyncio
import sys

from app.core.config import settings
from app.db.manager import DatabaseManager
from app.modules.auth.repository import UserRepository
from app.modules.auth.role_repository import RoleRepository
from app.modules.auth.role_service import (
    RoleManagementError,
    RoleManagementService,
)


async def run(
    command: str,
    email: str,
) -> int:

    database_manager = DatabaseManager(
        database_url=settings.DATABASE_URL,
        pool_size=1,
        max_overflow=0,
    )

    try:
        async with database_manager.session() as db:

            service = RoleManagementService(
                db=db,
                user_repository=UserRepository(db),
                role_repository=RoleRepository(db),
            )

            if command == "grant-admin":

                changed = await service.grant_admin(email)

                if changed:
                    print("Administrator role assigned")
                else:
                    print("User is already an administrator")

            elif command == "revoke-admin":

                changed = await service.revoke_admin(email)

                if changed:
                    print("Administrator role removed")
                else:
                    print("User is not an administrator")

            return 0

    except RoleManagementError as exc:

        print(f"Error: {exc}", file=sys.stderr)

        return 1

    finally:
        await database_manager.disconnect()


def main() -> int:

    parser = argparse.ArgumentParser(
        description="Cozy Player role management",
    )

    parser.add_argument(
        "command",
        choices=[
            "grant-admin",
            "revoke-admin",
        ],
    )

    parser.add_argument(
        "email",
        help="Email address of an existing user",
    )

    args = parser.parse_args()

    return asyncio.run(
        run(
            command=args.command,
            email=args.email,
        )
    )


if __name__ == "__main__":
    raise SystemExit(main())