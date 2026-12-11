import argparse

import os

from app.db import SessionLocal, configure_database
from app.models import User


def main():
    parser = argparse.ArgumentParser(description="Promote an existing HarvestLink user to administrator.")
    parser.add_argument("email", help="Email address of the existing account to promote")
    args = parser.parse_args()
    if os.environ.get("DATABASE_URL", "").startswith(("postgres://", "postgresql://")):
        configure_database(os.environ["DATABASE_URL"])
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == args.email.lower()).first()
        if user is None:
            raise SystemExit("User not found. Create and verify the account first.")
        user.is_admin = True
        db.commit()
        print("Administrator access enabled for " + user.email)
    finally:
        db.close()


if __name__ == "__main__":
    main()
