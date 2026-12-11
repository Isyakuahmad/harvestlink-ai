import os

from workers import WorkerEntrypoint, asgi

_database_configured = False


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        global _database_configured
        # Secrets and bindings are injected by the Workers runtime, not by .env.
        os.environ["ENVIRONMENT"] = "production"
        os.environ["SECRET_KEY"] = self.env.SECRET_KEY
        os.environ["GEMINI_API_KEY"] = getattr(self.env, "GEMINI_API_KEY", "")
        os.environ["GEMINI_MODEL"] = getattr(self.env, "GEMINI_MODEL", "gemini-2.5-flash")
        database_url = self.env.HYPERDRIVE.connectionString
        os.environ["DATABASE_URL"] = database_url
        from app.db import configure_database

        if not _database_configured:
            configure_database(database_url)
            _database_configured = True
        from app.main import app

        return await asgi.fetch(app, request, self.env)
