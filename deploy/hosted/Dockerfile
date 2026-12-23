FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd -m -u 1000 user
WORKDIR /app
COPY --chown=user pyproject.toml README.md ./
COPY --chown=user backend ./backend
COPY --chown=user alembic.ini ./alembic.ini
COPY --chown=user alembic ./alembic
COPY --chown=user deploy/hosted/start.sh deploy/hosted/seed_demo.py ./deploy/
RUN pip install --no-cache-dir .
USER user
# The free host clears local disk on restart, so the database lives in /tmp.
# The host sets PORT itself when it starts the container.
ENV PORT=10000 DATABASE_URL=sqlite:////tmp/harvestlink.db ENVIRONMENT=production
EXPOSE 10000
CMD ["bash", "deploy/start.sh"]
