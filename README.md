# AutoDBA

AutoDBA is an explainable, advisory self-tuning assistant for PostgreSQL 17+. It collects safe execution plans and catalog metadata, detects performance problems with deterministic rules, calculates health scores, produces traceable recommendations, compares analyses, and exports immutable Markdown reports.

AutoDBA never applies a recommendation or changes an analyzed database. `EXPLAIN ANALYZE` runs inside a read-only transaction; data-changing statements are accepted only in EXPLAIN-only mode.

## Start locally

Requirements: Docker Desktop with the Linux engine running and Docker Compose v2.

1. Copy `.env.example` to `.env`.
2. Replace `SECRET_KEY`, `API_TOKEN`, and `METADATA_DB_PASSWORD` with long random values.
3. Run:

   ```sh
   docker compose up --build
   ```

4. Open `http://localhost:8080`, enter the configured API token under Settings, add a PostgreSQL connection, and submit a query.

The API documentation is available at `http://localhost:8080/docs`. Metadata migrations run automatically before the backend starts.

## Production TLS

Place a trusted `fullchain.pem` and `privkey.pem` in a protected directory, then configure `PUBLIC_ORIGIN` and `TLS_CERT_DIR` in `.env` and run:

```sh
docker compose -f docker-compose.yml -f docker-compose.production.yml up --build -d
```

The production overlay exposes HTTPS on port 8443, requires non-development secrets, enables TLS 1.2/1.3, HSTS, security headers, restricted CORS, and API rate limiting. Terminate on standard port 443 at the host or load balancer when appropriate.

## Development

Backend (Python 3.13+):

```sh
python -m venv .venv
.venv/Scripts/python -m pip install -e "backend[dev]"
cd backend
../.venv/Scripts/python -m pytest --cov=app
../.venv/Scripts/python -m ruff check app tests
../.venv/Scripts/python -m black --check app tests
../.venv/Scripts/python -m mypy app
```

Frontend (Node.js 22+):

```sh
cd frontend
npm ci
npm run lint
npm run typecheck
npm run test
npm run build
npx playwright install chromium
npm run e2e
```

## Architecture

- `backend/app/domain`: pure entities, value objects, diagnostic rules, and deterministic engines.
- `backend/app/application`: application services and report generation.
- `backend/app/infrastructure`: async persistence, PostgreSQL collection, encryption, and EXPLAIN parsing.
- `backend/app/api`: versioned FastAPI routes, schemas, authentication, correlation IDs, and sanitized errors.
- `frontend/src`: Vue 3 dashboard using Pinia, Vue Router, Naive UI, ECharts, Vue Flow, Monaco, TanStack Table, UnoCSS, Lucide, VeeValidate, and Zod.
- `deploy`: development and production Nginx reverse-proxy configurations.

The numbered specification documents remain authoritative. `AGENTS.md` and `Workbox.md` define the implementation and audit workflow.

## Security notes

- External PostgreSQL credentials are encrypted at rest and never returned by the API.
- Use a least-privilege PostgreSQL role with `CONNECT` and `SELECT` access to the objects being analyzed.
- Authentication uses a bearer token supplied via `API_TOKEN`; the browser keeps a user-entered token only for the current tab session.
- Review every generated SQL example in staging. SQL suggestions are labeled advisory and are never executed by AutoDBA.
