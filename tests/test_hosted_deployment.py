from threading import Event

from app.db import normalize_database_url
from app.workflow_execution import run_forever


def test_normalize_render_postgres_connection_strings():
    assert normalize_database_url(
        "postgresql://user:secret@db.example:5432/harvestlink"
    ) == "postgresql+psycopg://user:secret@db.example:5432/harvestlink"
    assert normalize_database_url(
        "postgres://user:secret@db.example:5432/harvestlink"
    ) == "postgresql+psycopg://user:secret@db.example:5432/harvestlink"
    assert normalize_database_url("sqlite:///./harvestlink.db") == "sqlite:///./harvestlink.db"


def test_embedded_workflow_worker_respects_shutdown_event(monkeypatch):
    def unexpected_work():
        raise AssertionError("A pre-stopped worker must not claim work")

    monkeypatch.setattr("app.workflow_execution.run_pending_once", unexpected_work)
    stop_event = Event()
    stop_event.set()
    run_forever(stop_event=stop_event)
