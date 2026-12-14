"""Create an administrator account. Only someone with server access can run this."""
import argparse
from getpass import getpass

from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import User
from app.schemas import UserRegister
from app.security import hash_password


def create_admin(db: Session, email: str, full_name: str, password: str) -> User:
    data = UserRegister(email=email, full_name=full_name, password=password)
    normalized_email = str(data.email).lower()
    # Never promote an existing account: someone else may know its password.
    if db.query(User).filter(User.email == normalized_email).first():
        raise ValueError("An account with this email already exists")
    user = User(
        email=normalized_email,
        full_name=data.full_name.strip(),
        password_hash=hash_password(data.password),
        role="admin",
        verification_status="unverified",
    )
    db.add(user)
    db.commit()
    return user


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("email")
    parser.add_argument("--name", default="Administrator")
    args = parser.parse_args()
    password = getpass("New admin password (at least 10 characters): ")
    with SessionLocal() as db:
        try:
            user = create_admin(db, args.email, args.name, password)
        except ValueError as exc:
            raise SystemExit(str(exc)) from None
        print(f"Administrator created: {user.email}")


if __name__ == "__main__":
    main()
