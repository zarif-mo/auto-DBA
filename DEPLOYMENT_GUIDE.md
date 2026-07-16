# AutoDBA Deployment Guide

This guide explains how to deploy, operate, verify, update, and troubleshoot
AutoDBA. It is written for the current Docker Compose implementation of the
project. AutoDBA is an advisory PostgreSQL analysis system: it stores its own
metadata database and never applies recommendations to an analyzed database.

## 1. Deployment architecture

```text
Browser
  |
  v
Nginx gateway (host port 8080 in development, 8443 in production)
  |-------------------> Vue frontend
  |
  `-------------------> FastAPI backend ---> Metadata PostgreSQL
                                      |
                                      `---> Read-only PostgreSQL targets
```

The Compose stack also contains a `demo-db` service and a one-time
`demo-bootstrap` service. They populate a safe demonstration environment so
the dashboard can be used immediately after startup.

| Service | Purpose | Persistent data | Host port |
| --- | --- | --- | --- |
| `nginx` | Reverse proxy, security headers, public entry point | No | 8080 / 8443 |
| `frontend` | Built Vue application | No | None |
| `backend` | FastAPI API, migrations, analysis engines | No | None |
| `metadata-db` | AutoDBA connections, analyses, reports, and settings | `metadata-data` | 5433 (development only) |
| `demo-db` | PostgreSQL data used for demonstrations | `demo-data` | None |
| `demo-bootstrap` | Creates a demo connection and dashboard data once | No | None |

## 2. Prerequisites

Before deployment, install and verify:

- Docker Desktop with the Linux engine enabled on Windows, or Docker Engine on Linux.
- Docker Compose v2 (`docker compose version`).
- At least 4 GB RAM available to Docker.
- Internet access on the first build to pull the Python, Node, PostgreSQL, and Nginx images.

For a non-Docker development workflow, also install Python 3.13+, Node.js 22+,
and PostgreSQL 17+. Docker Compose is the recommended way to run the complete
application.

## 3. Configure environment variables

Docker Compose reads the root-level `.env` file. Create it from the template:

```powershell
Copy-Item .env.example .env
```

Set these required values in `.env` before starting the application:

```dotenv
APP_ENV=development
METADATA_DB_PASSWORD=use-a-long-unique-database-password
SECRET_KEY=use-at-least-32-random-characters-here
API_TOKEN=use-a-long-random-bearer-token
```

Do not commit `.env`. Use distinct values for every environment. `SECRET_KEY`
protects stored target-database credentials, and `API_TOKEN` protects all API
endpoints except health and documentation routes.

For host-side Alembic commands while Compose is running, ensure the root
`DATABASE_URL` points to the mapped metadata database and includes the same
password, for example:

```dotenv
DATABASE_URL=postgresql+asyncpg://autodba:use-a-long-unique-database-password@localhost:5433/autodba
```

The `backend/.env.example` file is only for running Uvicorn directly from the
host. Docker Compose does **not** use it for variable interpolation.

## 4. Development deployment with Docker Compose

From the repository root, start the full stack:

```powershell
docker compose up --build -d
```

The backend runs `alembic upgrade head` before it starts. Compose waits for
database health checks, and the bootstrap job then creates demonstration data.
Check service status:

```powershell
docker compose ps
docker compose logs -f backend
```

The expected state is that `metadata-db`, `demo-db`, `backend`, `frontend`,
and `nginx` are healthy or running. `demo-bootstrap` should finish with exit
code `0`; it is intentionally not a long-running service.

Open the following URLs:

| URL | Purpose |
| --- | --- |
| `http://localhost:8080` | AutoDBA web application |
| `http://localhost:8080/docs` | Swagger UI API documentation |
| `http://localhost:8080/openapi.json` | OpenAPI JSON contract |
| `http://localhost:8080/api/v1/health` | Liveness endpoint |
| `http://localhost:8080/api/v1/ready` | Metadata database readiness endpoint |

Enter the configured `API_TOKEN` on the **Settings** page before using
authenticated features. The demo connection is designed for local
demonstration only.

## 5. Operational commands

Run all commands in this section from the repository root.

### View logs

```powershell
docker compose logs -f
docker compose logs -f backend
docker compose logs --tail 100 nginx
```

### Restart or rebuild a service

```powershell
docker compose restart backend
docker compose up --build -d frontend
docker compose up --build -d nginx
```

Use `--build` after changing a Dockerfile, Vue source code, or Nginx
configuration. If Nginx still serves an old configuration, force replacement:

```powershell
docker compose build --no-cache nginx
docker compose up -d --force-recreate nginx
```

### Run database migrations

Migrations run automatically on backend startup. To run them manually inside
the correct network:

```powershell
docker compose exec backend alembic upgrade head
```

### Stop the stack

```powershell
docker compose down
```

This keeps the database volumes. The following command deletes all local
AutoDBA metadata and demonstration data, so use it only when a full reset is
intended:

```powershell
docker compose down -v
```

After a reset, start Compose again and wait for `demo-bootstrap` to complete.

## 6. Production TLS deployment

The production overlay changes the public Nginx port to `8443`, enables TLS,
HSTS, API rate limiting, and restricts CORS to one configured public origin.

1. Obtain a trusted TLS certificate and private key.
2. Store `fullchain.pem` and `privkey.pem` in a protected directory that is
   not committed to Git.
3. Add the following production values to `.env`:

   ```dotenv
   APP_ENV=production
   METADATA_DB_PASSWORD=a-unique-production-database-password
   SECRET_KEY=a-unique-long-production-secret
   API_TOKEN=a-unique-long-production-api-token
   PUBLIC_ORIGIN=https://your-hostname:8443
   TLS_CERT_DIR=/absolute/path/to/tls-directory
   ```

4. Start the base Compose file with the production overlay:

   ```powershell
   docker compose -f docker-compose.yml -f docker-compose.production.yml up --build -d
   ```

5. Open `https://your-hostname:8443` and verify the certificate, the health
   endpoint, and the Swagger page.

For standard HTTPS port 443, place a firewall/NAT rule or a load balancer in
front of port 8443, or adapt the production Compose port mapping deliberately.
Only expose the Nginx public port and, when administrative host access is
needed, restrict access to port 5433. Do not expose backend, frontend, or the
demo database directly to the internet.

## 7. Backup and restore metadata

Only `metadata-db` contains AutoDBA application data. AutoDBA never backs up
external PostgreSQL targets.

Create a compressed logical backup:

```powershell
docker compose exec -T metadata-db pg_dump -U autodba -d autodba -Fc > autodba-metadata.backup
```

Restore it into a clean metadata database:

```powershell
Get-Content -Encoding Byte autodba-metadata.backup | docker compose exec -T metadata-db pg_restore -U autodba -d autodba --clean --if-exists
```

Schedule backups outside the repository and test restoration periodically.
Keep backup files encrypted and access-controlled because metadata can contain
encrypted connection credentials and analysis history.

## 8. Security checklist

- Replace every development secret before production deployment.
- Keep `.env`, TLS keys, backups, and database passwords out of version control.
- Use HTTPS and set `PUBLIC_ORIGIN` to the exact browser origin.
- Give target PostgreSQL accounts only `CONNECT` and the minimum required
  `SELECT` permissions.
- Do not grant target accounts schema-changing privileges.
- Keep Docker, base images, Python dependencies, and npm dependencies updated.
- Restrict firewall access to the public gateway and administrative database port.
- Review Nginx and backend logs without exposing secrets in tickets or reports.

The API documentation routes are public by design. All business API routes
require `Authorization: Bearer <API_TOKEN>`.

## 9. Verification after deployment

Run the following checks after each deployment:

```powershell
docker compose ps
Invoke-WebRequest http://localhost:8080/api/v1/health
Invoke-WebRequest http://localhost:8080/api/v1/ready
Invoke-WebRequest http://localhost:8080/openapi.json
```

Then verify manually in the browser:

1. The dashboard loads at the public URL.
2. Swagger UI loads at `/docs` without Content Security Policy errors.
3. The API token can be saved in Settings.
4. The demo connection can be validated.
5. An analysis, report, and benchmark can be created.
6. No backend or Nginx error appears in `docker compose logs`.

For source-level validation before an image build:

```powershell
Set-Location backend
..\.venv\Scripts\python -m ruff check app tests
..\.venv\Scripts\python -m pytest

Set-Location ..\frontend
npm run lint
npm run typecheck
npm run test
```

## 10. Troubleshooting

### Compose reports a missing `SECRET_KEY` or `API_TOKEN`

Create the root `.env` file from `.env.example`, set non-placeholder values,
and run Compose again. The file must be beside `docker-compose.yml`.

### Docker cannot connect to its engine or pull images

Start Docker Desktop and confirm that its Linux engine is running. Then run:

```powershell
docker version
docker compose ps
```

Check internet, DNS, proxy, and Docker Hub access if image downloads fail.

### Backend is unhealthy

Inspect the migration and database logs:

```powershell
docker compose logs --tail 200 backend
docker compose logs --tail 200 metadata-db
```

Confirm `METADATA_DB_PASSWORD` is consistent with the existing volume. If the
password was changed after the database was initialized, restore the original
value or reset the local development volumes intentionally.

### Swagger UI is blank or reports Content Security Policy errors

Confirm the gateway serves the FastAPI page and JSON, not the Vue fallback:

```powershell
Invoke-WebRequest http://localhost:8080/docs
Invoke-WebRequest http://localhost:8080/openapi.json
```

Rebuild Nginx without cache:

```powershell
docker compose build --no-cache nginx
docker compose up -d --force-recreate nginx
```

The Nginx configuration must proxy both `/docs` and `/openapi.json` to the
backend. Its CSP must permit the limited Swagger resources from
`https://cdn.jsdelivr.net`, the FastAPI favicon, and Swagger's inline bootstrap
script. After rebuilding, use a hard refresh (`Ctrl+Shift+R`) in the browser.

### The web application returns 401 responses

Open Settings and enter exactly the `API_TOKEN` configured in `.env`. Clear the
saved browser token and enter it again after rotating the server token.

### The host-side Alembic command cannot connect

Use `docker compose exec backend alembic upgrade head` instead, or configure
the root `DATABASE_URL` with `localhost:5433` and the correct metadata password.
Do not use the Compose-only host name `metadata-db` from the Windows host.

### Reset the local demonstration environment

This removes all local application data:

```powershell
docker compose down -v
docker compose up --build -d
```

## 11. Related documents

- `DEVELOPMENT.md`: local development, testing, and common workflows.
- `README.md`: concise project overview and quick start.
- `submission-archive/16_DEPLOYMENT.md`: original deployment specification.
- `docker-compose.yml`: current development Compose implementation.
- `docker-compose.production.yml`: production TLS overlay.

