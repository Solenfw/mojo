"""
Give an existing account the admin role, or take it away. After that, admins can manage roles from /admin.

    make make-admin email=you@example.com
    make make-admin email=you@example.com ARGS=--revoke
"""

import argparse
import asyncio
import sys

from sqlalchemy import func, select

from app.db.database import SessionLocal, engine
from app.models import User


async def set_role(email: str, role: str) -> int:
    engine.echo = False
    async with SessionLocal() as db:
        user = await db.scalar(select(User).where(func.lower(User.email) == email.lower()))
        if user is None:
            print(f"No account with the email {email}. Register it first, then run this again.", file=sys.stderr)
            return 1
        user.role = role
        await db.commit()
        print(f"{user.email} ({user.username}) is now {'an admin' if role == 'admin' else 'a learner'}.")
        return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("email")
    parser.add_argument("--revoke", action="store_true", help="make the account a learner again")
    args = parser.parse_args()
    return asyncio.run(set_role(args.email, "learner" if args.revoke else "admin"))


if __name__ == "__main__":
    sys.exit(main())
