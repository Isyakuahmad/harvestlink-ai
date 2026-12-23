"""Optional first-deploy administrator bootstrap for hosted demo environments."""
import os

from app.create_admin import create_admin
from app.db import SessionLocal
from app.models import User


def main() -> None:
    email = os.getenv("BOOTSTRAP_ADMIN_EMAIL", "").strip()
    password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD", "")
    if not email and not password:
        print("Admin bootstrap skipped; no bootstrap credentials configured.")
        return
    if not email or not password:
        raise SystemExit("Set both BOOTSTRAP_ADMIN_EMAIL and BOOTSTRAP_ADMIN_PASSWORD.")

    with SessionLocal() as db:
        existing = db.query(User).filter(User.email == email.lower()).first()
        if existing is not None:
            if existing.role == "admin":
                print(f"Administrator already exists: {existing.email}")
                return
            raise SystemExit(
                "Bootstrap email belongs to a non-admin account; no account was changed."
            )
        try:
            user = create_admin(db, email, "HarvestLink Demo Administrator", password)
        except ValueError as exc:
            raise SystemExit(str(exc)) from None
        print(f"Administrator created: {user.email}")


if __name__ == "__main__":
    main()
