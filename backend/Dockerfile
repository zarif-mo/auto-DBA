FROM python:3.13-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN addgroup --system autodba && adduser --system --ingroup autodba autodba
COPY backend/pyproject.toml /app/pyproject.toml
COPY README.md /README.md
COPY backend/app /app/app
COPY backend/scripts /app/scripts
RUN pip install --no-cache-dir .
COPY backend/alembic /app/alembic
COPY backend/alembic.ini /app/alembic.ini
USER autodba
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health')"
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
