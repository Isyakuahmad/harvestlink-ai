import os

from workers import WorkerEntrypoint, asgi


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        # Set runtime bindings before importing FastAPI and its cached settings.
        os.environ["ENVIRONMENT"] = "production"
        os.environ["SECRET_KEY"] = self.env.SECRET_KEY
        os.environ["GEMINI_API_KEY"] = getattr(self.env, "GEMINI_API_KEY", "")
        os.environ["GEMINI_MODEL"] = getattr(self.env, "GEMINI_MODEL", "gemini-2.5-flash")
        os.environ["DATABASE_URL"] = self.env.HYPERDRIVE.connectionString

        from app.main import app

        return await asgi.fetch(app, request, self.env)
