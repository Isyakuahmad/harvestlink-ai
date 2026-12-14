import os
from types import SimpleNamespace

from app.cloudflare import build_hyperdrive_database_url, configure_worker_environment


def test_build_hyperdrive_url_encodes_credentials():
    binding = SimpleNamespace(
        user="harvest user",
        password="p@ss/word",
        host="db.example.com",
        port=5432,
        database="harvest link",
    )

    assert build_hyperdrive_database_url(binding) == (
        "postgresql+pg8000://harvest+user:p%40ss%2Fword"
        "@db.example.com:5432/harvest+link"
    )


def test_configure_worker_environment_maps_current_app_settings(monkeypatch):
    for key in (
        "ENVIRONMENT", "SECRET_KEY", "DATABASE_URL", "AI_API_KEY", "AI_BASE_URL", "AI_MODEL"
    ):
        monkeypatch.delenv(key, raising=False)

    env = SimpleNamespace(
        SECRET_KEY="a-real-secret-value-that-is-long-enough-for-production",
        HYPERDRIVE=SimpleNamespace(
            user="harvest",
            password="secret",
            host="db.example.com",
            port=5432,
            database="harvest",
        ),
        AI_API_KEY="gemini-test-key",
        AI_BASE_URL="https://generativelanguage.googleapis.com/v1beta/openai",
        AI_MODEL="gemini-3.8-flash",
    )

    database_url = configure_worker_environment(env)

    assert database_url.startswith("postgresql+pg8000://")
    assert os.environ["ENVIRONMENT"] == "production"
    assert os.environ["SECRET_KEY"] == env.SECRET_KEY
    assert os.environ["DATABASE_URL"] == database_url
    assert os.environ["AI_API_KEY"] == env.AI_API_KEY
    assert os.environ["AI_BASE_URL"] == env.AI_BASE_URL
    assert os.environ["AI_MODEL"] == env.AI_MODEL
