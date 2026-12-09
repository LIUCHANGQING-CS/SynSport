# SynSport — Sprint 1 production package

This package contains the Vue frontend and FastAPI backend for PB01–PB04. SQLite is created at `/app/data/synsport.sqlite3` in the persistent `synsport_data` Docker volume. It starts empty; old `research.sqlite3` data is not imported.

## Configure and start

Copy `.env.full.example` to a private `.env`. Set the real HTTPS origin, a random `SYNSPORT_SESSION_SECRET` of at least 32 characters, production Cloudflare Turnstile keys and hostname, and SMTP sender/server credentials. Replace `synsport.example.org` in `infrastructure/Caddyfile` with your domain.

```sh
docker compose -f compose.full.yaml -f compose.prod.yaml up --build -d --wait
```

Point the HTTPS reverse proxy to `127.0.0.1:8000`. Check `GET /api/health`. Registration and password reset remain unavailable until Turnstile and SMTP are configured. The example SMTP host is `smtp.gmail.com` on port `587` with STARTTLS. In Coolify Dockerfile deployments, set every `SYNSPORT_*` value in the application Environment Variables screen; the example file is not loaded automatically. Set `SYNSPORT_SMTP_PASSWORD` there. No SMTP password or user data are included.

The active SQLite tables are listed in `docs/sprint-1/database-design.md`.
