# SynSport Technical Decisions (ADR Collection)

**Prepared under:** Liu Changqing — Project Coordinator & Integration  
**Revision date:** 2027-01-01  
**Related documents:** [README.md](./README.md) · [SYSTEM_ARCHITECTURE.md](./SYSTEM_ARCHITECTURE.md) · [DEPLOYMENT_ARCHITECTURE.md](./DEPLOYMENT_ARCHITECTURE.md)

---

*Note: ADRs marked **Accepted (Observed in Code)** document decisions already implemented in the repository. Items marked **Proposed** are newly recommended future decisions and are not yet implemented.*

---

## ADR-001: Separated Vue 3 SPA and FastAPI Backend

- **Status:** Accepted (Observed in Code)
- **Context:** SynSport requires a responsive multi-view campus workspace (including interactive map pinning, live chat, and admin tables) backed by transactional validation and security controls.
- **Decision:** Build the frontend as a decoupled Vue 3 + TypeScript + Tailwind CSS v4 SPA (`frontend/`) communicating with a FastAPI REST backend (`backend/`) over JSON `/api/*` endpoints.
- **Rationale:** Clear separation of UI state and API invariants; TypeScript (`vue-tsc`) and ESLint catch frontend errors independently; Vite provides fast HMR in development while `frontend/dist` is served directly by FastAPI in production to avoid extra static-server containers.
- **Consequences:** Single production origin eliminates CORS complexity; however, client routes (`frontend/src/shared/routes.ts`) must stay aligned with backend SPA fallback rules (`backend/app.py:256-263`).
- **Alternatives Considered:** Server-rendered Jinja templates (poor interactivity for Digital Twin map & dual-pane chat); separate Nginx static container (additional moving part for a single-host deployment).

---

## ADR-002: REST API with Modular `APIRouter` Factory Injection

- **Status:** Accepted (Observed in Code)
- **Context:** Backend domains (auth, profiles, activities, RSVP, attendance, chat, community, tickets, account center, admin) needed clean boundaries and fast isolated testing.
- **Decision:** Organize endpoints into 10 modular FastAPI `APIRouter` modules under `backend/routers/`, each exporting `router(db)` to accept the database context manager.
- **Rationale:** Keeps route ownership obvious, generates a unified OpenAPI schema (**74 paths**), and lets `unittest` suites bind isolated temporary SQLite databases cleanly.
- **Consequences:** Cross-router calls (e.g., `activity.py` invoking `rsvp.promote` or `community.alert`) use deferred imports inside handler functions. Over time, `backend/routers/community.py` (844 lines) has grown large and is a candidate for domain splitting.
- **Alternatives Considered:** GraphQL (unnecessary complexity for CRUD/workflow operations); microservices (disproportionate operational overhead for coursework scale).

---

## ADR-003: SQLite 3 (WAL Mode) with Trigger-Enforced Invariants

- **Status:** Accepted (Observed in Code)
- **Context:** SynSport deploys as a single container on a single host with strict consistency needs (no overbooking on last-seat RSVP races, append-only attendance audit logs).
- **Decision:** Use SQLite 3 (`synsport.sqlite3`) with `WAL`, `foreign_keys=ON`, `synchronous=FULL`, `secure_delete=ON`, `BEGIN IMMEDIATE` write transactions, and SQLite triggers enforcing capacity and append-only audit constraints.
- **Rationale:** Zero external database service to administer, strong single-node ACID guarantees, fast reads, simple file-based backup/restore (`scripts/backup.py`, `scripts/verify_backup.py`), and database-enforced invariants that protect data even if multiple routes touch the same tables.
- **Consequences:** Horizontal multi-replica scaling is **not supported** while using local SQLite; contention under heavy concurrent writes surfaces as `SQLITE_BUSY` / HTTP `503` retries.
- **Alternatives Considered:** Managed PostgreSQL (better horizontal scaling, but higher deployment cost and complexity for a single-VM student deployment).

---

## ADR-004: Multi-Stage Docker Containerization with Non-Root Execution

- **Status:** Accepted (Observed in Code)
- **Context:** Production builds must be reproducible across developer machines, CI, and Coolify while minimizing attack surface.
- **Decision:** Package both built frontend assets and Python backend into a two-stage `Dockerfile` (`node:22-bookworm-slim` → `python:3.12-slim`) executing as unprivileged user `10001:10001` with `SYNSPORT_REQUIRE_PERSISTENT_DB=1`.
- **Rationale:** Ensures Node build tooling is absent from the runtime image, enforces least privilege, and guarantees fail-closed storage checks on boot.
- **Consequences:** Any database schema change must be additive and idempotent on startup. Build context relies on recursive `.dockerignore` patterns (`**/node_modules/`, `**/dist/`).
- **Alternatives Considered:** Bare-metal systemd deployment (harder to reproduce and verify persistence in CI).

---

## ADR-005: Coolify Single-Host Deployment with Explicit External Volume

- **Status:** Accepted (Observed in Code)
- **Context:** Redeploying a container must never accidentally wipe or fork the production SQLite file.
- **Decision:** Require `SYNSPORT_DATA_VOLUME` explicitly in `compose.full.yaml` and `compose.coolify.yaml` with `external: true` and `nocopy: true`, verified in CI by `tests/docker-persistence.sh`.
- **Rationale:** Prevents silent data loss from unnamed or ephemeral volumes and makes recovery explicit via backup verification.
- **Consequences:** Operators must manually provision or attach the named volume before first deployment.
- **Alternatives Considered:** Bind-mounting arbitrary host directories (more prone to UID `10001` ownership drift across hosts).

---

## ADR-006: Session Digests, Argon2id, Turnstile & HMAC QR Check-in

- **Status:** Accepted (Observed in Code)
- **Context:** Campus accounts require strong authentication, bot/abuse protection, CSRF defense, and lightweight anti-proxy session attendance verification.
- **Decision:**
  - Hash passwords with Argon2id (`argon2-cffi`).
  - Store only SHA-256 digests of opaque session tokens (`sessions.digest`).
  - Enforce `HttpOnly` + `SameSite=Lax` (+ `Secure` in prod) cookies, origin validation (`require_auth_origin`), and Cloudflare Turnstile on auth flows.
  - Generate rotating 5-minute HMAC-SHA256 QR check-in codes (`backend/routers/attendance.py`) verified with `hmac.compare_digest`.
- **Rationale:** Limits blast radius if the SQLite file is read, stops replay/automated sign-ups, and avoids introducing JWT refresh complexity for same-origin web apps.
- **Consequences:** Session revocation (e.g., logging out other devices in `account_center.py`) is immediate and exact.
- **Alternatives Considered:** Stateless JWTs in `localStorage` (harder to revoke immediately and exposed to XSS).

---

## ADR-007: Static Satellite Image Digital Twin (`map_x`, `map_y`)

- **Status:** Accepted (Observed in Code)
- **Context:** Integrating Google Maps JavaScript API requires billing setup and API key restrictions, which was impractical for immediate coursework delivery.
- **Decision:** Store normalized campus coordinates (`map_x`, `map_y` in `0..100`) on `activities` and render them in `CampusMapTwin.vue` over a cropped UTM JB satellite image (`frontend/public/utm-campus-map.jpg`), with pin clustering, pan/wheel-zoom, fullscreen toggle, and approximate GPS links to Google Maps.
- **Rationale:** Zero external billing dependency, instant offline/local rendering, and clean interactive picking for organisers.
- **Consequences:** GPS values mapped from image percentages are approximate rather than surveyed coordinates; static background labels can partially overlap optional `Zones` pills.
- **Alternatives Considered:** Google Maps JS API (billing requirement); Leaflet + OpenStreetMap (viable future upgrade for true vector tiles and exact lat/lng).

---

## ADR-008: Split `community.py` & Add Waitlist Promotion Notifications

- **Status:** Proposed (Not Yet Implemented)
- **Context:** `backend/routers/community.py` currently spans 844 lines across multiple domains (messages, notifications, facilities, history, stats, achievements, clubs, tournaments), and `rsvp.promote()` does not yet emit an alert notification.
- **Decision (Proposed):** Split `community.py` into focused routers (`messages.py`, `facilities.py`, `clubs.py`, `tournaments.py`, `stats.py`) and invoke `community.alert(..., "waitlist-promoted", ...)` inside `rsvp.promote()`.
- **Rationale:** Reduces merge conflicts, clarifies subsystem ownership, and closes the user-facing notification gap when waitlisted members are promoted.
- **Consequences:** Requires careful migration of route imports and unit test updates; no database schema changes required.
- **Alternatives Considered:** Retaining `community.py` as-is (lower short-term effort, higher long-term maintenance cost).

---

## ADR-009: Evaluate PostgreSQL & WebSocket Transport for Scale

- **Status:** Proposed (Not Yet Implemented)
- **Context:** Multi-replica high availability and true real-time chat cannot be achieved cleanly with single-file SQLite and 30-second HTTP polling.
- **Decision (Proposed):** Introduce a repository abstraction if SynSport moves beyond single-host deployment, migrate persistent state to PostgreSQL, and add WebSocket/SSE delivery for `MessagesCenter.vue` and notifications.
- **Rationale:** Enables horizontal scaling, row-level concurrency, and instant message delivery without polling load.
- **Consequences:** Adds operational complexity (managed DB, connection pooling, sticky/pub-sub broker for WebSockets); only justified when concurrent campus usage outgrows a single container.
- **Alternatives Considered:** Staying on SQLite + polling (adequate for current coursework and pilot traffic).
