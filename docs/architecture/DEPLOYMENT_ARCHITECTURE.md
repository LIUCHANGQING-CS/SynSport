# SynSport Deployment Architecture

**Prepared under:** Liu Changqing — Project Coordinator & Integration  
**Revision date:** 2027-01-01  
**Related documents:** [SYSTEM_ARCHITECTURE.md](./SYSTEM_ARCHITECTURE.md) · [TECHNICAL_DECISIONS.md](./TECHNICAL_DECISIONS.md)

---

## 1. Infrastructure Topology

In production, SynSport runs as a single non-root container behind a TLS-terminating reverse proxy (host Caddy or Coolify Traefik proxy), persisting its SQLite database on an explicit external Docker volume.

```mermaid
flowchart LR
    Client["Browser (HTTPS)"] --> Proxy["Reverse Proxy (Caddy / Coolify Proxy)"]
    Proxy -->|"HTTP :8000 (trusted proxy IP)"| Container["synsport Container (UID 10001:10001)"]

    subgraph ContainerBox["Docker Container (python:3.12-slim)"]
        Uvicorn["Uvicorn + FastAPI (backend.app:app)"]
        Dist["Static SPA (frontend/dist)"]
        Scripts["scripts/backup.py & verify_backup.py"]
    end

    Container --- Uvicorn
    Uvicorn --- Dist
    Uvicorn --> Vol[("External Docker Volume: /app/data/synsport.sqlite3")]
    Uvicorn --> Turnstile["Cloudflare Turnstile API"]
    Uvicorn --> SMTP["SMTP Relay (TLS/465)"]
```

## 2. Container Build (`Dockerfile`)

SynSport uses a **two-stage `Dockerfile`**:

1. **Frontend Build Stage (`node:22-bookworm-slim`):**
   - Copies `frontend/package*.json` and runs `npm ci` for reproducible lockfile installs.
   - Copies `frontend/` and runs `npm run build` (`vue-tsc --noEmit && vite build`).
2. **Runtime Stage (`python:3.12-slim`):**
   - Installs `backend/requirements.txt` with `--no-cache-dir`.
   - Creates system user/group `synsport` (`UID 10001`, `GID 10001`) and `/app/data` with mode `0700`.
   - Copies `backend/`, `scripts/backup.py`, `scripts/verify_backup.py`, and the compiled `frontend/dist` from Stage 1.
   - Drops privileges via `USER 10001:10001`.
   - Sets runtime defaults:
     - `SYNSPORT_DB=/app/data/synsport.sqlite3`
     - `SYNSPORT_REQUIRE_PERSISTENT_DB=1`
     - `PYTHONDONTWRITEBYTECODE=1`
   - Exposes port `8000` and launches:
     `uvicorn backend.app:app --host 0.0.0.0 --port 8000 --no-access-log`
     *(Application-level structured JSON access logs are emitted instead by `backend/app.py` middleware.)*

## 3. Docker Compose Stacks

| File | Purpose | Port Binding | Volume Strategy |
| --- | --- | --- | --- |
| `compose.full.yaml` | Production Compose behind host reverse proxy (`infrastructure/Caddyfile`) | `127.0.0.1:${SYNSPORT_PORT:-8000}:8000` | External volume `${SYNSPORT_DATA_VOLUME:?}` mounted at `/app/data` (`nocopy: true`) |
| `compose.prod.yaml` | Override file enforcing `SYNSPORT_ENV=production` | Inherited | Inherited |
| `compose.coolify.yaml` | Coolify-managed deployment (no host port binding; routed via Coolify network) | Internal port `8000` | External volume `${SYNSPORT_DATA_VOLUME:?}` mounted at `/app/data` (`nocopy: true`) |
| `compose.yaml` | Local/full baseline stack matching `compose.full.yaml` | `127.0.0.1:${SYNSPORT_PORT:-8000}:8000` | External volume |

Both `compose.full.yaml` and `compose.coolify.yaml` define a container **healthcheck** polling `http://127.0.0.1:8000/api/health` every `30s` (timeout `5s`, `3` retries), and `restart: unless-stopped`.

## 4. Environment Configuration (Names Only — No Secret Values)

Configured via private server-side `.env` (template: `.env.full.example`):

| Variable | Required in Prod | Purpose |
| --- | --- | --- |
| `SYNSPORT_ENV` | Yes | Must be `production` (disables dev bypasses, enforces `Secure` cookies) |
| `SYNSPORT_APP_ORIGIN` | Yes | Canonical HTTPS origin used for cookie and origin checks |
| `SYNSPORT_SESSION_SECRET` | Yes | Secret key used for auth signing and rotating QR check-in HMACs |
| `SYNSPORT_TURNSTILE_SITE_KEY` | Yes | Public Cloudflare Turnstile widget site key |
| `SYNSPORT_TURNSTILE_SECRET_KEY` | Yes | Server-side Turnstile verification secret |
| `SYNSPORT_TURNSTILE_HOSTNAME` | Yes | Expected hostname verified against Turnstile responses |
| `SYNSPORT_SMTP_HOST`, `SYNSPORT_SMTP_PORT` | Yes | Outbound SMTP relay host and TLS port (default `465`) |
| `SYNSPORT_SMTP_FROM`, `SYNSPORT_SMTP_USERNAME`, `SYNSPORT_SMTP_PASSWORD` | Yes | Sender address and relay credentials |
| `SYNSPORT_TRUSTED_PROXY_IPS` | No (default `127.0.0.1`) | Passed to Uvicorn `FORWARDED_ALLOW_IPS`; never set to `*` |
| `SYNSPORT_DATA_VOLUME` | Yes | Exact pre-existing Docker volume name holding `synsport.sqlite3` |
| `SYNSPORT_PORT` | No (default `8000`) | Host loopback binding port for `compose.full.yaml` |

*Never commit real `.env` files, keys, or database snapshots. `.gitignore` and `.dockerignore` exclude `.env`, `.env.*`, `data/`, `**/node_modules/`, `**/dist/`, `**/__pycache__/`, `**/*.sqlite*`, `**/*.db*`, `**/*.pem`, and `**/*.key`.*

## 5. Persistent Storage & Fail-Closed Database Policy

`backend/storage.py` and `backend/app.py:initialize_database()` implement a **fail-closed** startup contract when `SYNSPORT_REQUIRE_PERSISTENT_DB=1`:

1. Confirms the database path resolves to `/app/data/synsport.sqlite3`.
2. Refuses to start if the file is missing or empty (unless explicitly invoked via `provisioning=True`).
3. Verifies existing SQLite files contain the expected core tables (`accounts`, `verified_emails`, `activities`) so an unrelated database is never silently modified.
4. Enforces `0600` file permissions and confirms `PRAGMA journal_mode=WAL` succeeds.
5. Applies idempotent `CREATE TABLE IF NOT EXISTS` statements and additive column migrations (`migrate_signup_links`, `migrate_map_coordinates`, `migrate_messages`, `migrate_tournaments`).

## 6. Coolify Runtime Status (Observed 2026-12-30)

Verified in the Coolify v4.7.13 dashboard on the deployment host (`localhost`):

- **Application:** `SynSport` (`production` environment), public HTTPS domain `https://synsport.astlora.com`.
- **Build Strategy:** `Dockerfile` (base directory `/`, Dockerfile location `/Dockerfile`), Docker network `coolify`, exposed port `8000`.
- **Observed Operational Notes:**
  - Coolify reported `Running (no healthcheck)` at the platform layer — enabling the `/api/health` check inside Coolify UI is recommended in addition to Compose healthchecks.
  - Host server `localhost` reported `26 updates · Reboot required` during inspection.

## 7. CI Pipeline (`.github/workflows/ci.yaml`)

On every push and pull request:

1. **`verify` job (Ubuntu, Node 22, Python 3.12):**
   - `npm --prefix frontend ci`
   - `npm --prefix frontend run lint`
   - `npm --prefix frontend run build`
   - `python -m pip install -r tests/requirements.txt ruff`
   - `ruff check backend/app.py backend/storage.py backend/accounts backend/routers`
   - `make test` (`python3 -m unittest discover -s tests`)
2. **`compose` job:**
   - Runs `bash tests/docker-persistence.sh` to prove SQLite survives image rebuild and container replacement.

## 8. Backup & Operational Maintenance

- **Hot Backup:** `python3 scripts/backup.py /app/data/synsport.sqlite3 <destination>` creates a consistent SQLite backup copy.
- **Restore Verification:** `python3 scripts/verify_backup.py <backup_file>` validates table integrity and schema count (verified at 33 tables).
- **Reverse Proxy:** `infrastructure/Caddyfile` provides the minimal HTTPS reverse-proxy template forwarding to `127.0.0.1:8000`.

---

*Next: [TECHNICAL_DECISIONS.md](./TECHNICAL_DECISIONS.md)*
