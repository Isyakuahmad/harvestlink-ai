import os

from workers import WorkerEntrypoint, asgi


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        # Secrets and bindings are injected by the Workers runtime, not by .env.
        os.environ["ENVIRONMENT"] = "production"
        os.environ["SECRET_KEY"] = self.env.SECRET_KEY
        os.environ["GEMINI_API_KEY"] = self.env.GEMINI_API_KEY
        os.environ["GEMINI_MODEL"] = getattr(self.env, "GEMINI_MODEL", "gemini-2.5-flash")
        from app.db import configure_database

        configure_database(self.env.HYPERDRIVE.connectionString)
        from app.main import app

        return await asgi.fetch(app, request, self.env)
