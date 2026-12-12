from app.create_admin import create_admin
from app.db import get_db
from app.main import app


def make_admin(password="secure-pass-123", email="admin@example.com"):
    """Create an admin in whichever test database the app is currently using."""
    sessions = app.dependency_overrides[get_db]()
    try:
        create_admin(next(sessions), email, "Admin User", password)
    except ValueError:
        pass  # Already created earlier in the same test.
    finally:
        sessions.close()
