import os
from urllib.parse import quote_plus

from workers import WorkerEntrypoint, asgi


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        # Python Workers exposes Hyperdrive's connection fields individually.
        # Build a pg8000 URL; do not assume a Node-style connectionString property.
        hyperdrive = self.env.HYPERDRIVE
        username = quote_plus(hyperdrive.user)
        password = quote_plus(hyperdrive.password)
        database = quote_plus(hyperdrive.database)
        database_url = (
            f"postgresql+pg8000://{username}:{password}"
            f"@{hyperdrive.host}:{int(hyperdrive.port)}/{database}"
        )

        os.environ["ENVIRONMENT"] = "production"
        os.environ["SECRET_KEY"] = self.env.SECRET_KEY
        os.environ["GEMINI_API_KEY"] = getattr(self.env, "GEMINI_API_KEY", "")
        os.environ["GEMINI_MODEL"] = getattr(self.env, "GEMINI_MODEL", "gemini-2.5-flash")
        os.environ["DATABASE_URL"] = database_url

        from app.main import app

        return await asgi.fetch(app, request, self.env)
