import pytest
from app.core.config import get_settings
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


@pytest.fixture(autouse=True)
def no_real_model_calls(monkeypatch):
    """A developer's own AI_API_KEY must never be used by the tests."""
    monkeypatch.setenv("AI_API_KEY", "")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
