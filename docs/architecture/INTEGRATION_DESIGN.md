# SynSport Integration Design

**Prepared under:** Liu Changqing — Project Coordinator & Integration  
**Revision date:** 2027-01-01  
**Related documents:** [SYSTEM_ARCHITECTURE.md](./SYSTEM_ARCHITECTURE.md) · [DATA_FLOW.md](./DATA_FLOW.md)

---

## 1. Cross-Subsystem Integration Map

SynSport uses a **modular monolith** integration pattern: routers share a single SQLite database handle (`db` factory injected via `router(db)`) and invoke small, explicit cross-module Python helpers rather than internal HTTP calls.

| Subsystem | Backend Modules | Upstream Dependencies | Downstream Consumers |
| --- | --- | --- | --- |
| **SS01 User & Fitness Profile** | `backend/routers/profile.py` | `accounts`, `auth.require_student` | `rsvp_match`, `activity` (organizer profile lookup), `community` (partner search & achievements), `tickets` (display name masking) |
| **SS02 Activity Management** | `backend/routers/activity.py` | `auth`, `profile` (`Sport`, `Skill`), `rsvp_match`, `rsvp.promote`, `community.alert` | `rsvp`, `attendance`, `session_chat`, `community` (facilities, calendar, history, stats, achievements), `admin` |
| **SS03 Matching & RSVP** | `backend/routers/rsvp.py`, `backend/routers/rsvp_match.py` | `activity.get_activity`, `profile` (`sports`, `availability`) | `activity` (discovery `sort=match` & edit capacity promotion), `attendance`, `session_chat` |
| **SS04 Chat & Community** | `backend/routers/session_chat.py`, `backend/routers/community.py` | `activity`, `participants`, `profiles`, `member_settings` | `SportsApp.vue` (unread badges), `MessagesCenter.vue`, `FacilitiesDiscovery.vue` |
| **PB07 Attendance & History** | `backend/routers/attendance.py`, `backend/routers/community.py` (`/history`, `/calendar`) | `activity`, `participants` | `community` (`/statistics`, `/achievements`), `SportsSessions.vue` (QR check-in) |
| **PB08 Achievements & Reporting** | `backend/routers/community.py` (`/achievements`, `/statistics`) | `profiles`, `activities`, `participants`, `activity_waitlist`, `attendance_records` | `AchievementsBoard.vue`, `StatisticsBoard.vue`, `SportsSessions.vue` (`My Activities` KPI summary) |

## 2. Module Dependencies & Coupling Rules

1. **Shared Identity Contract:** External API responses expose `account_code` (e.g., `SS0005` from `account_numbers.code`) and member-visible `display_name`, never raw internal `accounts.username` (`email-<hex>`) or password hashes.
2. **Router Factory Injection:** Every router exposes `router(db)` so unit tests (`tests/test_*.py`) can swap `application.db` to an isolated temporary SQLite file without monkey-patching global imports inside each router.
3. **Database-Level Invariants:** Capacity and audit integrity are enforced inside SQLite itself via triggers:
   - `sport_roster_capacity` prevents inserting into `participants` beyond `activities.capacity`.
   - `sport_capacity_roster` prevents shrinking `activities.capacity` below current roster count.
   - `attendance_events_no_update` and `attendance_events_no_delete` enforce append-only attendance audit trails.
4. **Deferred Cross-Imports:** Where two routers reference each other (e.g., `activity.py` importing `community.alert` or `rsvp.promote`), imports are placed inside handler functions to avoid circular module initialization errors.

## 3. Key Integration API Contracts

| Contract | Endpoint(s) | Producer → Consumer | Request / Response Notes |
| --- | --- | --- | --- |
| Profile Preferences | `GET/PUT /api/sports/profiles/me` | SS01 → SS03, PB08 | Stores `sports` (`sport`, `skill`), `availability` (`weekday`, `start`, `end`), `visibility` (`private`/`members`) |
| Discovery + Match | `GET /api/sports/activities?sort=match` | SS02 + SS03 → Frontend | Returns `match: { score, reasons[] }`, `participation`, `attendance` batched via SQL `IN (...)` |
| Activity Detail + Conflicts | `GET /api/sports/activities/{id}` | SS02 + SS03 → `SportsSessions.vue` | Returns `map_x`, `map_y`, `match`, and `conflicts[]` overlapping published sessions |
| RSVP & Waitlist | `GET/POST/DELETE /api/sports/activities/{id}/rsvp` | SS03 → SS02, PB07 | Returns `{ status: 'none'\|'confirmed'\|'waitlisted', position }` |
| QR Check-in | `GET .../checkin-code`, `POST .../checkin` | PB07 → `SportsSessions.vue` | HMAC-SHA256 8-char rotating code (300s window); accepts current or previous window |
| Live Venues Twin | `GET /api/community/facilities` | SS02 → SS04 (`CampusMapTwin.vue`) | Aggregates published future sessions with `map_x`, `map_y`, `participant_count`, `capacity` |
| Statistics & Achievements | `GET /api/community/statistics`, `/achievements` | PB07 → PB08 | Strictly excludes open disputes (`dispute_status != 'open'`) from verified counts |
| Group Chat | `GET/POST /api/sports/group-chats/{activity_id}` | SS02 + SS03 → SS04 | Access restricted to organiser or confirmed `participants`; leaving removes access immediately |

## 4. Transactional Consistency & Known Integration Gaps

- **Write Serialization:** Critical mutations (`rsvp.join`, `rsvp.leave`, `activity.edit`, `activity.cancel`, `attendance.mark`, `attendance.dispute`, `attendance.qr_checkin`, `admin.cancel_activity`, `admin.resolve_report`) open transactions with `BEGIN IMMEDIATE` so concurrent requests cannot race for the last slot or double-record state.
- **Known Integration Gap — Waitlist Promotion Alerts (*Not Implemented*):** `rsvp.promote()` (`backend/routers/rsvp.py:29-39`) atomically moves the earliest waitlisted account into `participants`, but **does not currently emit** an alert via `community.alert(...)`. Callers see the updated state on next fetch/refresh. Adding a `waitlist-promoted` alert inside `promote()` is recommended as a follow-up integration task.
- **Known Integration Gap — Real-Time Transport (*Not Implemented*):** `MessagesCenter.vue` and `SportsApp.vue` use HTTP polling rather than WebSockets or Server-Sent Events (SSE). Unread badge polling runs every 30 seconds when the tab is visible (`SportsApp.vue:123`).

## 5. Error Handling & Authorization Matrix

| HTTP Status | Condition | Example Source |
| --- | --- | --- |
| `401 Unauthorized` | Missing, expired, or invalid session cookie | `security.authenticate()` → `sportsApi.ts` redirects to `/login?next=...` |
| `403 Forbidden` | Authenticated user lacks role or roster permission | `admin.require_admin()`, `attendance.qr_checkin()` for non-participants |
| `404 Not Found` | Resource missing or hidden by ownership/visibility rules | `activity.require_owner()`, unpublished draft access by non-owner |
| `409 Conflict` | Business lifecycle violation | Editing cancelled session, open duplicate dispute, check-in before publish |
| `422 Unprocessable Entity` | Input validation or invariant error | Paired `map_x`/`map_y` check, invalid/expired QR code, end before start |
| `429 Too Many Requests` | Rate limit or auth throttle exceeded | `app.py` write limiter (`Retry-After: 10`), `login_limits` |
| `503 Service Unavailable` | SQLite busy/locked or mail delivery failure | `app.py` middleware (`Retry-After: 2`), `auth_portal.MailDeliveryError` |

## 6. Integration Sequence Diagrams

### 6.1 Activity Publication & Digital Twin Sync

```mermaid
sequenceDiagram
    actor Org as Organiser
    participant UI as SportsSessions.vue + CampusMapTwin.vue
    participant Act as activity.py
    participant DB as SQLite (activities)
    participant Fac as community.py (/facilities)
    participant Twin as FacilitiesDiscovery.vue

    Org->>UI: Drag pin / Quick-snap landmark
    UI-->>UI: Set map_x, map_y (0..100)
    Org->>UI: Save draft
    UI->>Act: POST /api/sports/activities (with map_x, map_y)
    Act->>DB: INSERT activities (status='draft')
    Act-->>UI: 201 Created (draft session)
    Org->>UI: Publish
    UI->>Act: POST /api/sports/activities/{id}/publish
    Act->>DB: UPDATE status='published'
    Act-->>UI: 200 OK (published)
    Twin->>Fac: GET /api/community/facilities
    Fac->>DB: SELECT published future activities + participant_count
    Fac-->>Twin: Facilities list with map_x, map_y
    Twin-->>Twin: Render clustered pin + occupancy heat halo
```

### 6.2 Session Edit Triggering Alerts & Waitlist Promotion

```mermaid
sequenceDiagram
    actor Org as Organiser
    participant Act as activity.py (PUT /{id})
    participant DB as SQLite (BEGIN IMMEDIATE)
    participant Com as community.alert()
    participant Rsvp as rsvp.promote()

    Org->>Act: Update time, venue, or capacity
    Act->>DB: BEGIN IMMEDIATE + verify owner & capacity >= roster
    Act->>DB: UPDATE activities
    opt Published & schedule/venue changed
        Act->>DB: SELECT participants UNION activity_waitlist
        loop Each affected member
            Act->>Com: Insert 'session-update' alert
        end
    end
    Act->>Rsvp: promote(connection, activity_id)
    loop While participant_count < capacity
        Rsvp->>DB: Pop lowest waitlist id -> INSERT participants
    end
    Act->>DB: COMMIT
    Act-->>Org: 200 OK (updated session)
```

---

*Next: [DATA_FLOW.md](./DATA_FLOW.md)*
