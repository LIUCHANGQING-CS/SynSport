# SynSport Data Flows

**Prepared under:** Liu Changqing — Project Coordinator & Integration  
**Revision date:** 2027-01-01  
**Related documents:** [SYSTEM_ARCHITECTURE.md](./SYSTEM_ARCHITECTURE.md) · [INTEGRATION_DESIGN.md](./INTEGRATION_DESIGN.md)

---

## 1. User Authentication Flow

Covers student sign-in (`backend/app.py:/api/auth/login`), registration (`backend/routers/auth.py`), and session validation (`backend/accounts/security.py`).

```mermaid
sequenceDiagram
    actor U as User
    participant FE as AuthPortal.vue
    participant API as app.py (/api/auth/login)
    participant P as auth_portal.py
    participant Sec as security.py
    participant DB as SQLite

    U->>FE: Submit email, password, Turnstile token
    FE->>API: POST /api/auth/login (X-SynSport-Request: 1)
    API->>P: verify_challenge(db, request, challenge)
    P->>DB: Check auth_throttle & challenge_receipts (single-use)
    API->>Sec: verify_login(email, password, previous_cookie)
    Sec->>DB: Check login_limits (bucketed) & load password_hash
    Sec-->>Sec: Verify Argon2id hash (outside write lock)
    Sec->>DB: BEGIN IMMEDIATE -> verify password unchanged -> INSERT sessions(digest)
    Sec-->>API: Opaque session token
    API->>P: set_session(response, token)
    API-->>FE: 200 OK + Set-Cookie (HttpOnly, SameSite=Lax, Secure*)
    FE-->>U: Navigate to /dashboard
```

*\*`Secure` flag is enabled whenever `SYNSPORT_ENV=production` or the configured origin is non-loopback (`auth_portal.secure_cookie()`).*

## 2. Session Participation & Waitlist Flow

Implemented in `backend/routers/rsvp.py` and protected by SQLite triggers `sport_roster_capacity` and `sport_capacity_roster`.

```mermaid
flowchart TD
    Start["Member clicks Join session / Join waitlist"] --> Auth["require_student()"]
    Auth --> Lock["BEGIN IMMEDIATE write lock"]
    Lock --> Check{"Published & future & not organiser?"}
    Check -->|No| Err404["Return 404 / 409"]
    Check -->|Yes| Existing{"Already confirmed or waitlisted?"}
    Existing -->|Yes| ReturnCurrent["Return current status & position"]
    Existing -->|No| Promote["Run promote() first for FIFO fairness"]
    Promote --> Cap{"participant_count < capacity AND waitlist empty?"}
    Cap -->|Yes| InsertP["INSERT INTO participants"] --> Confirmed["Return status: confirmed"]
    Cap -->|No| InsertW["INSERT INTO activity_waitlist"] --> Waitlisted["Return status: waitlisted, position: N"]
```

When a confirmed participant calls `DELETE /api/sports/activities/{id}/rsvp`, the transaction deletes the participant row and immediately invokes `promote(connection, activity_id)` to move the lowest-ID `activity_waitlist` record into `participants` atomically.

## 3. Attendance Recording & QR Check-in Flow

SynSport supports **two verified attendance paths** in `backend/routers/attendance.py`, both writing to `attendance_records` and appending immutable entries to `attendance_events`.

### 3.1 Rotating QR Self Check-in (Published Sessions)

```mermaid
sequenceDiagram
    actor Org as Organiser
    actor Mem as Confirmed Participant
    participant Att as attendance.py
    participant DB as SQLite

    Org->>Att: GET /api/sports/activities/{id}/checkin-code
    Att-->>Org: 8-char HMAC-SHA256 code (300s window) + checkin_path
    Org-->>Mem: Display QR code (rendered via qrcode package)
    Mem->>Att: POST /api/sports/activities/{id}/checkin { code }
    Att->>DB: BEGIN IMMEDIATE + verify confirmed participant
    Att-->>Att: Compare code against current & previous 300s window (constant-time)
    alt Valid & not already present
        Att->>DB: UPSERT attendance_records (status='present')
        Att->>DB: INSERT attendance_events (action='record'|'correct', note='Verified via QR check-in')
        Att-->>Mem: 200 OK { status: 'present', already_checked_in: false }
    else Invalid / expired
        Att-->>Mem: 422 Invalid or expired check-in code
    end
```

### 3.2 Post-Session Manual Recording & Disputes

After `activities.ends_at <= now`, the organiser can view the roster (`GET /{id}/attendance`) and mark each confirmed participant `present` or `absent` (`PUT /{id}/attendance/{account_code}`). Changing an existing record or resolving an open dispute **requires a non-empty `reason`**. Participants may open one dispute (`POST /{id}/attendance/dispute`, minimum 10 characters), setting `dispute_status='open'`.

## 4. Participation History Retrieval

`GET /api/community/history` (`backend/routers/community.py:409-425`):

- Queries `activities` where the authenticated user is either `organizer` or in `participants`, AND `a.ends_at < now`.
- Left-joins `attendance_records` to attach `attendance` (`present`, `absent`, or `pending`) and `dispute_status` (`none`, `open`, or `resolved`) for participant rows (`NULL` for organiser rows).
- Orders by `a.starts_at DESC`, capped at `LIMIT 100`.
- Converts Unix timestamps to UTC ISO-8601 strings; the frontend formats them in `Asia/Kuala_Lumpur` (MYT).

## 5. Achievement Evaluation Flow

Achievements are **computed on demand** (no background worker or cached badge table) by `GET /api/community/achievements` (`backend/routers/community.py:456-473`):

```mermaid
flowchart LR
    Req["GET /api/community/achievements"] --> Prof{"Row in profiles?"}
    Req --> Org["COUNT activities WHERE organizer=me AND status='published'"]
    Req --> Att["COUNT attendance_records JOIN activities WHERE status='present' AND dispute_status!='open' AND ends_at<now AND a.status='published'"]
    Prof --> B1["Ready to play (0/1)"]
    Org --> B2["Game organiser (0/1)"]
    Org --> B3["Regular organiser (0/5)"]
    Att --> B4["Played together (0/1)"]
    Att --> B5["Regular player (0/5)"]
```

Open disputes (`dispute_status = 'open'`) **do not count** toward verified attendance milestones until resolved by the organiser.

## 6. Reliability Calculation Flow (*Current Status vs. Planned*)

> **Implementation Reality Check:** The current backend (`backend/routers/community.py:427-454`) does **not** implement a weighted numeric reliability score, penalty algorithm, or public reliability badge API.

What is **actually implemented** in `/api/community/statistics`:

- Private per-user counts derived directly from SQLite:
  - `organized`, `upcoming`, `sports` (distinct sports organised)
  - `joined`, `waitlisted`, `completed`
  - `attended` (`r.status='present' AND r.dispute_status!='open'`)
  - `absent` (`r.status='absent' AND r.dispute_status!='open'`)
  - `disputed` (`r.dispute_status='open'`)
  - `pending` (`r.status IS NULL`)
  - `organized_attendance` (count of records written across organiser's ended published sessions)
- The frontend (`StatisticsBoard.vue` and `Dashboard` participation summary) displays a simple verified attendance rate when `attended + absent > 0`:
  `attended / (attended + absent) * 100%`.

A formal multi-factor reliability score (e.g., incorporating late cancellations, no-shows, or public reputation tiers) is **Not Implemented / Planned**.

## 7. Cross-Module Data Dependencies

```mermaid
flowchart TB
    Acc["accounts + account_numbers"] --> Prof["profiles + sports + availability"]
    Acc --> Act["activities (map_x, map_y)"]
    Prof --> Match["rsvp_match.match_activity()"]
    Act --> Match
    Act --> Part["participants + activity_waitlist"]
    Part --> Chat["session_chat_messages + session_chat_reads"]
    Part --> Att["attendance_records + attendance_events"]
    Att --> Hist["/community/history"]
    Att --> Stats["/community/statistics"]
    Prof --> Ach["/community/achievements"]
    Act --> Ach
    Att --> Ach
    Act --> Fac["/community/facilities (Digital Twin)"]
```

---

*Next: [DEPLOYMENT_ARCHITECTURE.md](./DEPLOYMENT_ARCHITECTURE.md)*
