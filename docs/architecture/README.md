# SynSport Architecture Documentation

**Prepared under:** Liu Changqing — Project Coordinator & Integration  
**Course:** SCSE2243 Application Development 1  
**Source of truth:** `/Users/zhangxiaorou/Desktop/Dev/SynSport`  
**Revision date:** 2027-01-01

---

## 1. Documentation Purpose

This directory provides an independent, implementation-grounded architecture documentation set for **SynSport** (campus sports coordination platform at Universiti Teknologi Malaysia). It is maintained separately from Sprint 2 feature reports so that system-wide boundaries, cross-subsystem contracts, data flows, deployment topology, and architectural decisions can be reviewed and audited as a single engineering baseline.

All descriptions in this documentation reflect the **actual local source code** inspected on 2027-01-01. Where a requirement or concept (for example, a standalone numeric reliability score or WebSocket push delivery) is **not yet implemented**, it is explicitly marked as *Not Implemented / Planned*.

## 2. Scope

- **In scope:**
  - Active SynSport three-tier runtime: Vue 3 + Tailwind CSS v4 SPA (`frontend/`), FastAPI REST API (`backend/`), and SQLite database (`data/synsport.sqlite3`).
  - Core subsystems: Authentication & Accounts, SS01 User & Fitness Profile, SS02 Activity Management (including the UTM Campus Digital Twin coordinate model), SS03 Matching & RSVP/Waitlist, SS04 Chat, Notifications, Clubs, Tournaments & Achievements, PB07 Attendance & Participation History, PB08 Achievements & Reporting, Account Center & Admin Console, and Support Tickets.
  - Production containerization, persistent volume policy, CI workflow, and operational maintenance scripts.
- **Out of scope:**
  - Legacy research/SynPoll modules (`backend/research/`, `frontend/src/features/research/`, and `frontend/src/App.vue` study routes), which remain in the repository for historical compatibility and are documented only as legacy boundaries.
  - Detailed endpoint-by-endpoint duplication of existing PB05/PB06 feature specs in `docs/pb05-matching-rsvp-waitlist.md` and `docs/pb07-dashboard-attendance.md`.

## 3. Document Navigation

| Document | Focus | Key Diagrams |
| --- | --- | --- |
| [SYSTEM_ARCHITECTURE.md](./SYSTEM_ARCHITECTURE.md) | Three-tier overview, frontend/backend/database layers, middleware, authN/authZ, subsystem boundaries | High-level system architecture (`flowchart`) |
| [INTEGRATION_DESIGN.md](./INTEGRATION_DESIGN.md) | Cross-subsystem dependencies (SS01–SS04, PB07–PB08), API contracts, transactional consistency, error handling, authZ | Integration sequence diagrams (`sequenceDiagram`) |
| [DATA_FLOW.md](./DATA_FLOW.md) | End-to-end authentication, participation, attendance/QR check-in, history, achievement, and reporting/reliability status flows | Flowcharts & sequence diagrams |
| [DEPLOYMENT_ARCHITECTURE.md](./DEPLOYMENT_ARCHITECTURE.md) | `Dockerfile`, Compose stacks, environment config, networking, persistent SQLite volume, Coolify runtime, backup/recovery | Deployment infrastructure (`flowchart`) |
| [TECHNICAL_DECISIONS.md](./TECHNICAL_DECISIONS.md) | Architecture Decision Records (ADRs) capturing current decisions and clearly labeled proposals | — |

## 4. System Overview

SynSport is a single-container full-stack web application built with:

- **Frontend:** Vue 3 (`^3.5.46`), TypeScript (`~6.0.2`), Vite (`^8.2.6`), Tailwind CSS v4 (`^4.3.3` via `@tailwindcss/vite`), `lucide-vue-next`, and `qrcode` (`^1.5.4`).
- **Backend:** FastAPI (`0.141.1`), Uvicorn (`0.52.1`), Pydantic v2 (bundled with FastAPI), `argon2-cffi` (`>=25.1,<26`), `Pillow` (`>=11,<13`), and `python-dotenv` (`>=1.1,<2`).
- **Database:** SQLite 3 in Write-Ahead Logging (`WAL`) mode with `PRAGMA foreign_keys=ON`, `PRAGMA synchronous=FULL`, and `PRAGMA secure_delete=ON`.
- **Deployment:** Multi-stage `Dockerfile` (`node:22-bookworm-slim` → `python:3.12-slim`) running as non-root UID/GID `10001:10001`, backed by an explicit external Docker volume mounted at `/app/data`.

The backend mounts **74 OpenAPI paths** across `backend/app.py` and 10 FastAPI routers (`auth`, `profile`, `attendance`, `activity`, `rsvp`, `session_chat`, `tickets`, `community`, `account_center`, `admin`), and serves the compiled SPA from `frontend/dist` when present.

## 5. Ownership and Responsibilities

| Role / Subsystem | Owner / Source Entry Points |
| --- | --- |
| Project Coordinator & Integration | Liu Changqing — Cross-module contracts, database startup migrations (`backend/app.py`), shared frontend routing (`frontend/src/shared/routes.ts`), CI & production packaging |
| Accounts & Authentication | `backend/accounts/security.py`, `backend/accounts/auth_portal.py`, `backend/accounts/bootstrap_admin.py`, `backend/routers/auth.py` |
| SS01 User & Fitness Profile | `backend/routers/profile.py`, `frontend/src/features/sports/SportsProfile.vue`, `frontend/src/features/account/AvatarCropper.vue` |
| SS02 Activity Management & Digital Twin | `backend/routers/activity.py`, `frontend/src/features/sports/SportsSessions.vue`, `frontend/src/features/sports/CampusMapTwin.vue` |
| SS03 Matching & RSVP/Waitlist | `backend/routers/rsvp.py`, `backend/routers/rsvp_match.py`, `frontend/src/features/sports/SportsParticipation.vue` |
| SS04 Chat, Community & Achievements | `backend/routers/session_chat.py`, `backend/routers/community.py`, `frontend/src/features/sports/MessagesCenter.vue`, `frontend/src/features/community/` |
| PB07 Attendance & Participation History | `backend/routers/attendance.py`, `backend/routers/community.py` (`/history`, `/calendar`) |
| PB08 Achievements, Statistics & Reporting | `backend/routers/community.py` (`/achievements`, `/statistics`), `frontend/src/features/community/AchievementsBoard.vue`, `frontend/src/features/community/StatisticsBoard.vue` |
| Account Center, Admin & Support | `backend/routers/account_center.py`, `backend/routers/admin.py`, `backend/routers/tickets.py`, `frontend/src/features/admin/AdminConsole.vue`, `frontend/src/features/support/TicketCenter.vue` |

---

*Next: [SYSTEM_ARCHITECTURE.md](./SYSTEM_ARCHITECTURE.md)*
