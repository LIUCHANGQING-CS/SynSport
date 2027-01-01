# SynSport System Architecture

**Prepared under:** Liu Changqing — Project Coordinator & Integration  
**Revision date:** 2027-01-01  
**Related documents:** [README.md](./README.md) · [INTEGRATION_DESIGN.md](./INTEGRATION_DESIGN.md) · [DEPLOYMENT_ARCHITECTURE.md](./DEPLOYMENT_ARCHITECTURE.md)

---

## 1. Three-Tier Architecture

SynSport follows a **three-tier web architecture** packaged into a single deployable runtime unit in production:

1. **Presentation Tier (SPA Client):** Vue 3 + TypeScript + Tailwind CSS v4 served as static assets from `frontend/dist` by FastAPI (or proxied during local development via Vite at `frontend/vite.config.ts`).
2. **Application Tier (REST API & Middleware):** FastAPI (`backend/app.py`) executing synchronous request handlers backed by Python's standard `sqlite3` module, protected by HTTP middleware for `X-Request-ID` tracing, structured JSON request logging, sliding-window write rate limiting, security headers, and busy-lock retry translation (`503` + `Retry-After: 2`).
3. **Data Tier (Embedded Relational Database):** Single-file SQLite database (`data/synsport.sqlite3` locally; `/app/data/synsport.sqlite3` in containers) configured with `WAL`, `foreign_keys=ON`, `synchronous=FULL`, and `secure_delete=ON`.

```mermaid
flowchart TB
    User["Student / Organiser / Admin Browser"]

    subgraph Client["Presentation Tier — Vue 3 + Tailwind CSS v4"]
        SPA["SportsApp.vue Shell & Sidebar"]
        Routes["shared/routes.ts"]
        Features["Feature Modules: sports / community / account / admin / support"]
        Twin["CampusMapTwin.vue (utm-campus-map.jpg)"]
        API["sportsApi.ts fetch('/api/...')"]
    end

    subgraph Server["Application Tier — FastAPI (backend/app.py)"]
        MW["Middleware: X-Request-ID, Rate Limit, JSON Log, CSP/Security Headers"]
        CoreAuth["Core Auth Routes (/api/health, /api/auth/*)"]
        Routers["10 Modular APIRouters (74 OpenAPI paths)"]
        Static["SPA Static Fallback (frontend/dist)"]
    end

    subgraph External["External Services (Production)"]
        Turnstile["Cloudflare Turnstile"]
        SMTP["SMTP Server (SSL/TLS)"]
    end

    subgraph Data["Data Tier — SQLite 3 (WAL Mode)"]
        DB[("synsport.sqlite3 (33 tables + integrity triggers)")]
    end

    User -->|"HTTPS / Cookies"| MW
    SPA --> Features
    SPA --> Routes
    Features --> Twin
    Features --> API
    API -->|"REST JSON + X-SynSport-Request"| MW
    MW --> CoreAuth
    MW --> Routers
    MW --> Static
    CoreAuth --> Turnstile
    CoreAuth --> SMTP
    CoreAuth --> DB
    Routers --> DB
```

## 2. Presentation Tier — Vue 3 Frontend

- **Entry & Routing:** `frontend/src/main.ts` dispatches between the active SynSport workspace (`frontend/src/features/sports/SportsApp.vue`) and the legacy portal/research bundle (`frontend/src/App.vue`). Shared workspace route prefixes live in `frontend/src/shared/routes.ts` (`WORKSPACE_ROUTES`, `isWorkspacePath`).
- **Styling:** `frontend/src/style.css` initializes Tailwind CSS v4 (`@import "tailwindcss";`) alongside design tokens in `@theme` and reusable console/shell styles. The sidebar collapses to a slide-over drawer at `<= 900px` with `Escape` key dismissal.
- **API Client:** `frontend/src/features/sports/sportsApi.ts` wraps `fetch('/api/' + path)`, attaches `Content-Type: application/json` and `X-SynSport-Request: 1` for non-GET calls, and redirects `401` responses to `/login?next=<path>` before throwing.
- **Key Feature Components:**
  - `frontend/src/features/account/`: `AuthPortal.vue`, `TurnstileCheck.vue`, `AvatarCropper.vue`
  - `frontend/src/features/sports/`: `SportsApp.vue`, `SportsSessions.vue`, `SportsParticipation.vue`, `SportsCalendar.vue`, `SportsProfile.vue`, `MessagesCenter.vue`, `CampusMapTwin.vue`, `SportsInfoPage.vue`
  - `frontend/src/features/community/`: `CommunityPage.vue`, `FacilitiesDiscovery.vue`, `FindPartners.vue`, `SportsClubs.vue`, `TournamentsDiscovery.vue`, `AchievementsBoard.vue`, `StatisticsBoard.vue`, `SettingsPanel.vue`
  - `frontend/src/features/admin/`: `AdminConsole.vue` (role-gated to `account.role === 'admin'`)
  - `frontend/src/features/support/`: `TicketCenter.vue`
- **Build & Code Splitting:** `frontend/vite.config.ts` runs `@vitejs/plugin-vue` and `@tailwindcss/vite`. `npm run build` executes `vue-tsc --noEmit && vite build`, producing split chunks (`index`, `SportsApp`, `App`, `ManagementApp`, and `browser` for `qrcode`).

## 3. Application Tier — FastAPI Backend

`backend/app.py` defines the database context manager `db(*, create=False)`, startup schema initialization (`initialize_database()`), middleware, core auth endpoints, router registration, and SPA fallback serving.

### 3.1 HTTP Middleware & Observability

Implemented directly in `backend/app.py` (`security_headers`):

- **Request Correlation:** Echoes a validated incoming `X-Request-ID` (`^[A-Za-z0-9._-]{1,64}$`) or generates a UUID4 hex identifier on every response.
- **Structured Logging:** Logs JSON records (`event`, `request_id`, `method`, `path`, `status`, `duration_ms`) to stdout for `/api/*` requests excluding `/api/health`.
- **Rate Limiting:** In-memory per-IP sliding window (`60` mutating requests per `60s`) on `/api/community/messages`, `/api/sports/group-chats`, `/api/tickets`, `/api/reports`, and `/api/sports/activities`. Excess traffic receives HTTP `429` with `Retry-After: 10`.
- **Security Headers:** Sets `Cache-Control: no-store` on `/api/*`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `X-Frame-Options: DENY`, and a strict `Content-Security-Policy` allowing only `'self'` and `https://challenges.cloudflare.com` (plus `img-src 'self' data:` and `style-src 'self' 'unsafe-inline'`).
- **Database Busy Handling:** Catches `sqlite3.SQLITE_BUSY` / `SQLITE_LOCKED` on `/api/*` and returns HTTP `503` with `Retry-After: 2`.

### 3.2 Modular Router Inventory

| Router File | Prefix | Primary Responsibility |
| --- | --- | --- |
| `backend/routers/auth.py` | `/api/auth/register` | Student email registration link & account activation |
| `backend/routers/profile.py` | `/api/sports/profiles` | Sports profiles, sport/skill preferences, weekly availability, contacts, avatars |
| `backend/routers/activity.py` | `/api/sports/activities` | Session CRUD, publish/cancel, discovery (`sort=asc\|desc\|match`), conflict detection, map coordinates |
| `backend/routers/rsvp.py` | `/api/sports/activities` | RSVP join/cancel, FIFO waitlist, automatic promotion, organiser waitlist view |
| `backend/routers/attendance.py` | `/api/sports/activities` | Attendance roster, manual mark/correction, dispute requests, rotating QR check-in |
| `backend/routers/session_chat.py` | `/api/sports/group-chats` | Session-scoped group messaging, announcements, read cursors |
| `backend/routers/community.py` | `/api/community` | Member settings, partner search, direct messages, alerts, facilities, calendar, history, statistics, achievements, clubs, tournaments |
| `backend/routers/tickets.py` | `/api/tickets` | Support tickets, threaded replies, file attachment uploads/downloads |
| `backend/routers/account_center.py` | `/api/account/*`, `/api/reports*` | Personal JSON data export, active session management, structured safety reports |
| `backend/routers/admin.py` | `/api/admin` | Platform KPIs, user/activity search, forced cancellation, report resolution, audit log & CSV export |

*(Helper module `backend/routers/rsvp_match.py` has no router and provides `match_activity()` scoring.)*

## 4. Data Tier — SQLite 3

All schemas are created idempotently inside a single `BEGIN IMMEDIATE` transaction in `backend/app.py:initialize_database()`, followed by safe additive migrations (`auth.migrate_signup_links`, `activity.migrate_map_coordinates`, `community.migrate_messages`, `community.migrate_tournaments`).

| Domain | Tables | Notable Constraints / Triggers |
| --- | --- | --- |
| Accounts & Security | `accounts`, `account_numbers`, `sessions`, `audit`, `login_limits`, `deployment_administrator` | Sessions store SHA-256 token digests (`sessions.digest`), never plaintext tokens |
| Auth Portal | `verified_emails`, `auth_links`, `challenge_receipts`, `auth_throttle`, `signup_links` | Single-use challenge receipts and link digests with expiry |
| SS01 Profiles | `profiles`, `sports`, `availability`, `profile_contacts`, `profile_avatars` | Foreign keys to `accounts(id)`; `visibility` enum (`private`/`members`) |
| SS02 Activities | `activities`, `participants` | `map_x`/`map_y` constrained to `0..100`; triggers `sport_roster_capacity` & `sport_capacity_roster` |
| SS03 Waitlist | `activity_waitlist` | `UNIQUE(activity_id, account_id)`; FIFO ordering index `(activity_id, id)` |
| PB07 Attendance | `attendance_records`, `attendance_events` | Composite FK to `participants`; triggers `attendance_events_no_update` & `attendance_events_no_delete` (append-only audit) |
| SS04 Chat & Community | `session_chat_messages`, `session_chat_reads`, `member_settings`, `messages`, `alerts`, `clubs`, `club_members`, `tournaments`, `tournament_entries` | Idempotency keys (`client_nonce`) and read cursors |
| Support & Governance | `tickets`, `ticket_messages`, `ticket_files`, `reports` | Structured target types, reporter linkage, resolution status tracking |

*Total active tables:* **33** (verified against `tests/test_auth_portal.py:test_database_has_current_feature_tables` and backup verification).

## 5. Authentication & Authorization

- **Password Hashing:** Argon2id via `argon2-cffi` (`backend/accounts/security.py:password_hash`), with legacy PBKDF2 fallback upgrade support (`legacy_hash`).
- **Session Cookies:** Opaque random token issued on login/activation; only `session_digest(token)` is persisted in `sessions`. Cookies are set `HttpOnly`, `SameSite=Lax`, and `Secure` outside loopback development (`backend/accounts/auth_portal.py:secure_cookie`).
- **CSRF / Origin Defense:** Mutating auth and admin calls invoke `auth_portal.require_auth_origin(request)`, validating `Origin` and `X-SynSport-Request` semantics.
- **Bot Protection:** Cloudflare Turnstile verification (`auth_portal.verify_challenge`) with replay protection via `challenge_receipts`. Development loopback bypass is explicitly disabled when `SYNSPORT_ENV=production` or origin is non-loopback.
- **Role & Ownership Guards:**
  - `require_student(connection, request)` (`backend/routers/auth.py`) enforces an authenticated session for workspace routes.
  - `require_owner(connection, activity_id, user)` (`backend/routers/activity.py`) restricts edits, publish/cancel, rosters, attendance recording, and QR check-in code issuance to the activity organiser.
  - `require_admin(connection, request)` (`backend/routers/admin.py`) requires `user["role"] == "admin"`, returning `403` otherwise.

## 6. Subsystem Boundaries & Legacy Isolation

- **Active SynSport runtime:** Everything under `backend/accounts/`, `backend/routers/`, `backend/app.py`, `backend/storage.py`, `frontend/src/features/{account,admin,community,marketing,sports,support}/`, and `frontend/src/shared/`.
- **Legacy research modules (not integrated into active Sports workspace):** `backend/research/` and `frontend/src/features/research/` remain in the repo but are excluded from `backend/app.py` router mounts and active `ruff` checks (`pyproject.toml`).

---

*Next: [INTEGRATION_DESIGN.md](./INTEGRATION_DESIGN.md)*
