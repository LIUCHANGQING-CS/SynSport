# SynSport Sprint 2 — Local Development Audit

## 1. Executive summary

**Implementation source:** `/Users/zhangxiaorou/Desktop/Dev/SynSport`. Source paths below are relative to this root and include line numbers. The report draft was read separately as the artifact under review, never as evidence of implementation. This audit inspected code, configuration declarations, tests and schema metadata. It did not run tests, start services, change source or configuration, read account rows, run migrations, or inspect GitHub.

- **PB05:** Sports partner filtering, session scoring, published-session discovery, direct RSVP, an automatic FIFO waitlist, cancellation and organizer roster viewing are implemented. A separate organizer approval/rejection flow for ordinary sports sessions is absent. Partner score is always null on the current provider. Session scoring is implemented.
- **PB06:** Source implements membership-gated messaging, history, organizer announcements and unread markers. It uses Server-Sent Events (SSE) to trigger REST refreshes, not WebSocket delivery. The SSE stream sends empty signals every three seconds. See `frontend/src/features/sports/MessagesCenter.vue:361–413` and `backend/routers/community.py:279–296`.
- **Saved local database:** Read-only, immutable inspection of `data/dev-synsport.sqlite3` found `session_chat_messages` without `client_nonce` or `kind`. The current source creates both and has a startup migration for both. Runtime group-chat behavior on port 8176 cannot be inferred from this saved file or its schema; the audit did not establish which database that process uses. The fresh-database tests and this physical snapshot represent different evidence.

## 2. Project structure

| Area | Local location and purpose |
| --- | --- |
| Frontend | `frontend/src`, Vue single-file components and TypeScript. Workspace route map and mounts in `frontend/src/features/sports/SportsApp.vue:13–44,359–361`. PB05 pages in `features/community` and `features/sports`. PB06 is in `features/sports/MessagesCenter.vue`. Dependencies in `frontend/package.json`, build via the frontend stage of `Dockerfile:1–7`. |
| Backend and routes | `backend/app.py:177–186` mounts the routers. `backend/routers` contains activity, RSVP, chat, profile, community, attendance, authentication and supporting routes. `backend/accounts` contains identity/session DDL and authentication helpers. `backend/research` is a separate subtree. |
| Data | SQLite through Python `sqlite3` and inline SQL, with request models in router modules. Connection and initialization in `backend/app.py:15–52`, storage checks in `backend/storage.py`. Saved development database at `data/dev-synsport.sqlite3`. |
| Tests | `tests/test_sports.py`, `tests/test_community.py`, `tests/test_session_chat.py`, supporting tests under `tests`, and browser spec `frontend/tests/e2e/synsport.spec.ts`. Dependencies in `tests/requirements.txt` and `backend/requirements.txt`. |
| Deployment | `Dockerfile:1–23` builds frontend and Python service. `compose.yaml:1–31`, `compose.coolify.yaml:1–29`, `compose.full.yaml` and `compose.prod.yaml` define service configurations. `infrastructure/Caddyfile:1–3` is a reverse proxy example. `scripts` contains provisioning, backup, verification and retention utilities. Presence of a file does not establish active deployment. |
| Technical documentation | `README.md`, `docs/synsport-project.md`, `docs/pb05-matching-rsvp-waitlist.md`, `docs/data-dictionary.md`, `docs/deployment.md`, `docs/reproducibility.md`, `docs/security-and-privacy.md`, `docs/facilities-discovery.md`, `docs/tournaments.md`, `docs/pb07-dashboard-attendance.md` and `docs/sprint-1`. Executable source and inspected schema control where documents differ. |

## 3. PB05 feature audit

UI aliases in the table refer to exact paths: **Partners** = `frontend/src/features/community/FindPartners.vue`; **Sessions** = `frontend/src/features/sports/SportsSessions.vue`; **Participation** = `frontend/src/features/sports/SportsParticipation.vue`. Endpoint prefix **A** means `/api/sports/activities`. **S** means `tests/test_sports.py`; **C** means `tests/test_community.py`.

| Feature | Status and source | Endpoint / UI | SQLite data and test evidence |
| --- | --- | --- | --- |
| Sports partner discovery | Implemented. Sport, skill, name/member ID, shared day/period and overlap filters. `backend/routers/community.py:206–257`. | GET `/api/community/partners`; Partners `:11–66`, route `/partners`. | `accounts.id`, `account_numbers.code`, `verified_emails.account`, `profiles.visibility`, `sports.sport/skill`, `availability.weekday/start/end`, `member_settings.discoverable/allow_messages`. C `:89–114` covers filter/privacy behavior. |
| Matching recommendations | Partial across both targets. Session recommendations work; the partner response sets `match: None`. `backend/routers/community.py:248–257`, `backend/routers/activity.py:223–246`. | GET A with `sort=match`, session details; Sessions `:91–112,455–475`. Partners `:11–15,55–61` offers Best Match but falls back to name when scores are missing. | `sports`, `availability`, `activities`. S `:358–366` asserts a session score and reason. C `:89–105` explicitly expects a null partner score. |
| Compatibility algorithm | Implemented for sessions only. `backend/routers/rsvp_match.py:4–29`; candidate ranking in `backend/routers/activity.py:223–235`. | GET A `?sort=match`. Sessions Best Match. | +50 preferred sport; +25 preferred-sport skill equality or session skill `all`; +25 same campus-date span fully contained in one availability slot. Sort descending score, then start and ID, over first 500 chronological candidates before pagination. S `:358–366,408+` covers profile-based scoring/filtering; the `:336–357` sort test checks chronological ordering rather than full ranking. |
| Session discovery | Implemented. `backend/routers/activity.py:123–282,321–331`. | GET A, GET A`/public`, GET A`/{id}`; Sessions `/sports?view=discover&activity={id}`, browse, filter and open details. | `activities.status/sport/skill/starts_at/ends_at/venue/location/capacity`, roster and waitlist joins. S `:57–73,336–357,387–408`. |
| Direct joining | Implemented for authenticated, eligible members and future published sessions. `backend/routers/rsvp.py:52–74`. | POST A`/{id}/rsvp`; Sessions `:251–258,394–404`, use RSVP. | Inserts `participants(activity_id,account_id)` if there is room and no waiting member after promotion. S `:168–200`. |
| Participation approval requests | Not implemented for ordinary sessions. `backend/routers/rsvp.py:19–26,52–74`; `backend/routers/activity.py:31–35`. | POST RSVP produces confirmed/waitlisted outcomes. No ordinary-session request resource, Pending state or request UI in Sessions. | `participants` and `activity_waitlist` contain no approval status. S `:168–200` exercises direct outcomes. |
| Organizer approval / rejection | Not implemented for ordinary sessions. `backend/routers/activity.py:333–407`; separate tournament decisions at `backend/routers/community.py:770–790`. | No ordinary-session approval/rejection route or Vue control. Tournament decisions belong to Tournament registration. | `tournament_entries` is separate from `participants`. `tests/test_tournaments.py:169+` does not establish ordinary-session approval. |
| Participant roster | Implemented for organizer viewing. `backend/routers/activity.py:90–94,394–407`; waitlist endpoint `backend/routers/rsvp.py:91+`. | GET A`/{id}/participants`, GET A`/{id}/waitlist`; Sessions `:222–228,407–451`, `/sports?view=manage&activity={id}`, View participants. | Joins `participants`, `account_numbers`, `profiles`; waitlist uses `activity_waitlist`. Attendance is a separate feature. S `:139–167,168–200,251–290`. |
| Waitlist registration | Implemented through the RSVP operation. `backend/routers/rsvp.py:52–74`. | POST A`/{id}/rsvp`; Sessions `:394–402` presents the waitlist action when appropriate. | `activity_waitlist.id/activity_id/account_id/joined_at`. S `:168–200,317–335`. |
| Queue management | Implemented as automatic FIFO. `backend/routers/rsvp.py:19–38,68–73,86–89,91+`; `backend/routers/activity.py:333–362,376–392`. | GET RSVP returns current position, GET waitlist gives organizer view, GET A`/my-participation?state=waitlisted` gives user's view. No manual reorder UI observed. | Position counts rows up to the entry ID within the activity; promotion selects the lowest ID and removes it after inserting a participant. S `:168–200,225–237` covers persistence and promotion. |
| Participation cancellation | Implemented through leave. `backend/routers/rsvp.py:76–89`. | DELETE A`/{id}/rsvp`; Sessions panel and Participation `:17–30,45–55`. | Deletes qualifying roster/queue rows, promotes next eligible row, returns `none`. A cancelled RSVP is not kept as a status row. S `:168–200,238–250`. |
| Duplicate registration | Implemented and idempotent at API level. `backend/routers/rsvp.py:9–26,64–67`, `backend/routers/activity.py:31–35`. | Repeated POST RSVP returns existing status, not necessarily an HTTP error. Same Sessions UI. | Composite participant PK and waitlist UNIQUE constrain each table. Service checks both tables before inserting. S `:168–200`. |
| Capacity enforcement | Implemented. `backend/routers/activity.py:23,36–42,333–362`, `backend/routers/rsvp.py:28–38,68–73`. | POST RSVP and PUT A`/{id}`. Session availability and edit UI in Sessions. | Capacity 1–100, roster insert trigger and capacity reduction trigger. S `:139–167,168–200,225–237`. |
| Concurrent registration | Implemented with transactional serialization. `backend/routers/rsvp.py:52–74,76–89`, `backend/app.py:18–26`. | POST/DELETE RSVP from Sessions or Participation. | Immediate write transaction encompasses eligibility, capacity and writes. S `:214–224` sends two simultaneous last-place requests and asserts one confirmation and one waitlist entry. |

## 4. PB06 feature audit

**G** means `/api/sports/group-chats`; **Messages** means `frontend/src/features/sports/MessagesCenter.vue`. All UI features below use `/messages?view=groups&session={id}` for the selected thread. Results describe the current source. The saved development database discrepancy is documented in Section 5.

| Feature | Implementation and exact source | Endpoint, records and checked UI | Related checked-in tests |
| --- | --- | --- | --- |
| List and access | Implemented for verified users who organize or are confirmed members of a published or cancelled session. `backend/routers/session_chat.py:35–43,55–91`; `backend/routers/auth.py:40+`. | GET G and GET G`/{id}`. `activities.organizer/status`, `participants`, read/message tables. Messages `:266–321`, select Groups and a thread. | `tests/test_session_chat.py:45–80`. |
| Authorization | Enforced on read, write and mark-read. A waitlist row alone does not grant group access. Leaving can revoke it. Cancelled sessions are readable for eligible users, but writes require published status. `backend/routers/session_chat.py:35–43,93–97,111–120,141–150`. | GET/POST G`/{id}), POST G`/{id}/read`; Messages `:314–317,428–465`. | `tests/test_session_chat.py:45–80`. |
| Send and persistence | Implemented. Valid messages insert activity, sender, body, nonce and kind in a write transaction, then generate alerts for other eligible members. `backend/routers/session_chat.py:28–33,111–139`. | POST G`/{id}` → 201 and message ID; `session_chat_messages`, `alerts`; composer and Send in Messages `:428–468,800–830`. | `tests/test_session_chat.py:45–72,81+`; refresh versus full process restart should be identified separately. |
| Receive / refresh | SSE-triggered REST refresh, implemented in source. No chat payload is carried in the SSE frames. `backend/routers/community.py:279–296`, Messages `:361–413`. | EventSource GET `/api/community/message-events` sends empty events about every three seconds. Client fetches group listings and selected thread with REST and appends unseen IDs. Skips hidden-tab refresh and signals reconnecting on errors. | No dedicated SSE timing, hidden-tab or reconnection assertion found in the checked-in PB06 tests. |
| History | Implemented. Activity-scoped query, reverse ID order internally, up to 50 returned in ascending ID order; `before_id` for older pages. Sender names are conditionally shared. `backend/routers/session_chat.py:93–109`. | GET G`/{id}?before_id=...`; message table, `account_numbers.code`, `profiles.display_name/visibility`; Messages `:314–355`. | `tests/test_session_chat.py:45–72` exercises history. Dedicated group pagination coverage should be added; direct-message cursor tests at `tests/test_community.py:64–88` concern a different implementation. |
| Organizer announcements | Implemented in source. The organizer alone can send the announcement kind. `backend/routers/session_chat.py:117–138`. | POST G`/{id}` with `announcement:true`. `session_chat_messages.kind`, `alerts.kind`; Messages `:783–789,800–815` renders label and organizer option. | `tests/test_session_chat.py:81+` covers announcement authorization and read/alert behavior. |
| Cross-session isolation | Explicit activity predicate plus membership verification. `backend/routers/session_chat.py:35–43,93–109`. | Same GET/POST thread API. `activity_id` scopes each message; `participants` supplies membership. | Nonmember isolation in `tests/test_session_chat.py:45–80`; add a two-thread test for a member who belongs to both. |
| Validation and retries | API trims body and requires 1–2,000 characters. Optional nonce is 16–80 characters with a restricted alphabet. Matching retries reuse the existing ID by sender/nonce; changed activity/body/kind returns 409. No database UNIQUE constraint on chat nonce. `backend/routers/session_chat.py:28–33,114–130`; Messages `:428–468`. | POST G`/{id}`; body CHECK also in SQLite. `backend/routers/community.py:84+` applies a send rate check. | Check current PB06 file for its targeted content assertions; add explicit blank/oversized payload and same/different-payload nonce cases if absent. |
| Errors and read state | HTTP errors are caught in the composer; application middleware handles SQLite busy/locked API responses. Read markers advance monotonically. `backend/routers/session_chat.py:141–151`, `backend/app.py:61–75`, Messages `:428–481`. | POST G`/{id}/read`; composite read key and `alerts.read_at`. Unknown database errors can surface as 500. | `tests/test_session_chat.py:45–72,81+` covers unread/alert state. No checked-in fault injection or browser retry test was found. |

## 5. Actual SQLite schema and data dictionary

Inspected `sqlite_schema` and index metadata via `mode=ro&immutable=1` on `data/dev-synsport.sqlite3`. No application rows were read. A read-only immutable snapshot is evidence for that file only, not a live connection. `NN` = NOT NULL, `PK` = primary key, `FK` = foreign key, `UQ` = unique. SQLite creates implicit indexes for the composite primary keys and unique constraints listed here. Foreign keys use the default referential actions in the listed core DDL. Runtime connections enable foreign keys at `backend/app.py:18–26`.

| Table and local declaration | Actual columns and constraints |
| --- | --- |
| `accounts` — `backend/accounts/security.py:14–17` | `id INTEGER PK`; `username TEXT NN UQ`; `password_hash TEXT NN`; `role TEXT NN CHECK admin/researcher`. These are account roles, separate from per-activity organizer/member relationships. |
| `account_numbers` — `backend/accounts/security.py:18–24` | `number INTEGER PK AUTOINCREMENT`; `account_id INTEGER NN UQ FK accounts.id`; `code TEXT` generated stored via `printf('SS%04d', number)`, UQ. Insert trigger assigns a number to new accounts. |
| `verified_emails` — `backend/accounts/auth_portal.py:18–20` | `account INTEGER PK FK accounts.id`; `email TEXT NN UQ`. |
| `profiles` — `backend/routers/profile.py:19–24` | `account_id INTEGER PK FK accounts.id`; `display_name TEXT NN`, length 1–80; `visibility TEXT NN` private/members; `share_availability INTEGER NN` 0/1. |
| `sports` — `backend/routers/profile.py:25–30` | `account_id INTEGER NN FK profiles.account_id`; `sport TEXT NN`; `skill TEXT NN` beginner/intermediate/advanced. PK `(account_id,sport)`. |
| `availability` — `backend/routers/profile.py:31–36` | `account_id INTEGER NN FK profiles.account_id`; `weekday INTEGER NN` 0–6; `start TEXT NN`; `end TEXT NN CHECK end > start`. PK `(account_id,weekday,start)`. |
| `member_settings` — `backend/routers/community.py:14–18` | `account INTEGER PK FK accounts.id`; `discoverable INTEGER NN DEFAULT 1`, 0/1; `allow_messages INTEGER NN DEFAULT 1`, 0/1. |
| `activities` — `backend/routers/activity.py:16–30` | `id INTEGER PK`; `organizer INTEGER NN FK accounts.id`; `title,sport,skill,venue,location,rules TEXT NN`; `starts_at,ends_at INTEGER NN` Unix timestamps, with `ends_at>starts_at`; `booking TEXT NN` unconfirmed/pending/booked/not-required; `capacity INTEGER NN` 1–100; `status TEXT NN DEFAULT 'draft'` draft/published/cancelled. Indexes: `activities_discovery(status,starts_at,id)`, `activities_by_sport(status,sport,starts_at)`, `activities_by_skill(status,skill,starts_at)`, `activities_organizer(organizer,starts_at)`. |
| `participants` — `backend/routers/activity.py:31–42` | `activity_id INTEGER NN FK activities.id`; `account_id INTEGER NN FK accounts.id`. PK `(activity_id,account_id)`. Triggers `sport_roster_capacity` and `sport_capacity_roster` guard roster inserts and capacity reductions. No participant status/date column. |
| `activity_waitlist` — `backend/routers/rsvp.py:9–17` | `id INTEGER PK`; `activity_id INTEGER NN FK activities.id`; `account_id INTEGER NN FK accounts.id`; `joined_at INTEGER NN DEFAULT unixepoch()`. UQ `(activity_id,account_id)`. Index `activity_waitlist_order(activity_id,id)`. Position is computed, not a column. |
| `session_chat_messages` — `backend/routers/session_chat.py:12–21` | In saved file: `id INTEGER PK`; `activity_id INTEGER NN FK activities.id`; `sender INTEGER NN FK accounts.id`; `body TEXT NN CHECK length 1–2000`; `created TEXT NN DEFAULT CURRENT_TIMESTAMP`. Index `session_chat_messages_activity(activity_id,id)`. Current source adds `client_nonce TEXT` nullable and `kind TEXT NN DEFAULT 'message'`. API writes message/announcement. The source DDL has no kind CHECK and no nonce UQ. Both added columns are absent in the inspected file. |
| `session_chat_reads` — `backend/routers/session_chat.py:22–27` | `activity_id INTEGER NN FK activities.id`; `account_id INTEGER NN FK accounts.id`; `last_message_id INTEGER NN DEFAULT 0`. PK `(activity_id,account_id)`. Last message ID is a scalar marker with no FK to messages. |
| `alerts` — `backend/routers/community.py:28–37` | `id INTEGER PK`; `account INTEGER NN FK accounts.id`; `kind,text,href TEXT NN`; `created TEXT NN DEFAULT CURRENT_TIMESTAMP`; `read_at TEXT` nullable. Index `alerts_account(account,id DESC)`. |

Initialization calls `community.migrate_messages` at `backend/app.py:47–52`. The migration checks and adds the missing columns at `backend/routers/community.py:74–82`. It was inspected as code and never executed in this audit. Separately, RSVP status is derived as `confirmed`, `waitlisted` or `none` in `backend/routers/rsvp.py:19–26`; discovery can also show the organizer view at `backend/routers/activity.py:248–280`. Venue booking `pending` and attendance `pending` are different concepts.

## 6. Corrected ERDs

The data dictionary supplies attributes and keys. The diagrams show declared relationships found in the saved database and current source. PB06's two source-only message columns do not change these edges.

### PB05

```mermaid
erDiagram
    accounts ||--o| account_numbers : identifies
    accounts ||--o| verified_emails : verifies
    accounts ||--o| profiles : owns
    accounts ||--o| member_settings : configures
    profiles ||--o{ sports : prefers
    profiles ||--o{ availability : shares
    accounts ||--o{ activities : organizes
    accounts ||--o{ participants : joins
    activities ||--o{ participants : has
    accounts ||--o{ activity_waitlist : queues
    activities ||--o{ activity_waitlist : has
```

### PB06

```mermaid
erDiagram
    accounts ||--o{ activities : organizes
    accounts ||--o{ participants : joins
    activities ||--o{ participants : has
    activities ||--o{ session_chat_messages : scopes
    accounts ||--o{ session_chat_messages : sends
    activities ||--o{ session_chat_reads : scopes
    accounts ||--o{ session_chat_reads : tracks
    accounts ||--o{ alerts : receives
```

There is no separate chat-room table. Membership is evaluated through the organizer and participant queries. `last_message_id` is intentionally absent as an ERD foreign-key edge. Alerts carry destination information as data, with no declared foreign key to a message or activity.

## 7. Frontend mapping and screenshot selection

| Route | Component and evidence to capture |
| --- | --- |
| `/partners` | `CommunityPage.vue:4,110` mounts `FindPartners.vue:11–66`. Capture populated partner filters and **Score unavailable** if shown. Treat this as filtered discovery. |
| `/sports?view=discover` | `SportsSessions.vue:91–112,292–340,455–475`. Capture published results and the Best Match sort control together. Empty-state evidence only establishes the UI and controls. |
| `/sports?view=discover&activity={id}` | `SportsSessions.vue:110–112,142–149,394–404`. Best screenshot is a future published activity with a visible RSVP or waitlist button. Capture status from an eligible account with an existing record. |
| `/sports?view=rsvp` / `/sports?view=waitlist` | `SportsParticipation.vue:5–29,36–55`. Capture a confirmed card, or a populated waitlist card with computed position and Leave waitlist. There is no pending approval tab in this implementation. |
| `/sports?view=manage&activity={id}` | `SportsSessions.vue:222–228,407–451`. Capture an organizer-owned session after opening View participants. Use a separate attendance screenshot if reporting attendance. |
| `/messages`, `/messages?view=groups`, `/messages?view=groups&session={id}` | `MessagesCenter.vue:266–321,428–468,766–830`. Capture Groups list, populated session thread with history and send control, and organizer view with **Send as announcement**. Empty inbox establishes only the entry UI and filter. |
| `/dashboard` | `SportsApp.vue:317–358`. Capture the local running workspace for supplemental deployment evidence. It does not establish public service availability. |

## 8. API mapping

The authoritative endpoint declarations appear in the PB05/PB06 feature matrices. These are the principal method-and-path groups for report references:

| Operation | Method/path and source |
| --- | --- |
| Partner search and filters | GET `/api/community/partners` · `backend/routers/community.py:206–257`. |
| Session discovery, match ordering and detail | GET `/api/sports/activities/public`, GET `/api/sports/activities`, GET `/api/sports/activities/{id}` · `backend/routers/activity.py:123–282,321–331`. |
| Session lifecycle and owner roster | POST activity, PUT activity, POST `/{id}/publish`, POST `/{id}/cancel`, GET `/{id}/participants` under `/api/sports/activities` · `backend/routers/activity.py:283–295,333–407`. |
| RSVP and queue | GET/POST/DELETE `/api/sports/activities/{id}/rsvp`; GET `/api/sports/activities/{id}/waitlist` · `backend/routers/rsvp.py:43–106`. GET `/api/sports/activities/my-participation` · `backend/routers/activity.py:296–320`. |
| Chat and read state | GET `/api/sports/group-chats`; GET/POST `/api/sports/group-chats/{id}`; POST `/api/sports/group-chats/{id}/read` · `backend/routers/session_chat.py:52–152`. Publishing an announcement uses the same POST with `announcement:true`. |
| Refresh signal | GET `/api/community/message-events` · `backend/routers/community.py:279–296`. This stream triggers REST retrieval. |

## 9. Automated test coverage and execution feasibility

| Checked-in test | What it establishes by inspection |
| --- | --- |
| `tests/test_sports.py:57–96,139–200,214–237,317–366,387+` | Visibility/discovery, profiles, organizer checks, roster, duplicate RSVP, FIFO waitlist, cancellation, capacity, last-place race and ranking inputs. The fixture points the application at a temporary SQLite file at `:24–34`. |
| `tests/test_community.py:37–63,89–114` | Partner privacy, filters, overlap and current null partner score. Direct-message test `:64–88` is distinct from PB06 group chat. |
| `tests/test_session_chat.py:45–100+` | Group access, message history/unread state, cancellation, loss of access after leaving, announcements and notifications. Inspect fixture setup `:16–44` before use. |
| `frontend/tests/e2e/synsport.spec.ts:4–30` | Public landing and authentication entry flows. No checked-in authenticated end-to-end PB05 or PB06 flow is defined here. |
| `tests/test_tournaments.py:169+` | Tournament approval capacity checks only. |

No test was executed during the read-only audit. The isolated Python suites can be run separately with their declared dependencies and a temporary database after verifying fixtures. Scripts such as `tests/docker-persistence.sh`, `tests/smoke.py`, the migration entry point and deployment tooling were excluded. The report may separately cite prior recorded runs as historical evidence if labeled with the environment and scope.

Coverage gaps worth tracking are deterministic tie-break/500-candidate boundaries, partner scoring if later added, multi-party queue promotion under mixed join/leave traffic, explicit chat pagination, duplicate nonce behavior, two-session isolation for dual members, fault injection, SSE reconnection and authenticated UI interaction. An absent feature does not receive a passed test outcome.

## 10. Sprint 2 report correction checklist

Reviewed the 48-page working draft before adding screenshot appendices. Page numbers here are PDF positions for that revision.

| Location | Correction based on local source |
| --- | --- |
| Chapter 1, §§1.1–1.4 (PDF 3–5) | Describe member filtering and separate session-only scoring. Move submitted requests/organizer approval from delivered scope to proposed scope. Add the missing §1.5 if the outline retains it. |
| Chapter 2, Figures 2.1–2.5 (PDF 6–10) | Mark UC16 proposed or omit it from an implemented-use-case diagram. Redraw PB05 activity flow as direct confirmation or waitlist. Promotion is automatic; ordinary sports RSVP has no approval diamond. Replace component diagram's partner compatibility ranking and ordinary RSVP approval labels. Use SSE heartbeat plus REST refresh where communication transport is shown. |
| Chapter 3, UC12–UC19 (PDF 11–23) | UC12: filter-only partner results, authorization/shareability constraints. UC13: rename to Session Recommendations or explicitly mark only session scoring implemented. UC14: implemented published discovery; use actual list/details labels. UC15: direct RSVP or waitlist only. UC16: proposed. UC17: queue position derived by ID, promotion automatic. UC18: leave removes active records and returns none. UC19: ownership-restricted roster/waitlist viewing; generic membership editing and approval are unsupported. |
| Chapter 3, §§3.2–3.4 (PDF 24–34) | Replace the proposed ERD with actual `accounts/profiles/sports/availability/activities/participants/activity_waitlist`. No `participation_id`, participation status column or stored queue position exists. Change §3.3's “separate rankings” to session ranking plus partner filters/name fallback. For tests, describe duplicate RSVP as returning the existing result. Preserve approval cases as out of scope. |
| Chapter 4, UC20–UC23 (PDF 35–38) | UC20: organizer or confirmed member; published/cancelled history access. UC21: sent messages require a published session, with nonce-based retry behavior. UC22: use cursor paging and conditional sender display. UC23: owner-only POST using the same message endpoint and announcement flag. FR-PB06-07 overlaps FR-PB06-03 and FR-PB06-05; retain its ID if needed and cross-reference rather than double-count coverage. |
| Chapter 4, §§4.2–4.4 (PDF 39–44) | Label the data dictionary as current source schema and disclose the saved-file differences. Identify SSE-triggered REST reload; distinguish empty inbox screenshots from message/announcement evidence. The prior API reload test is separate from an actual browser refresh. The earlier injected database-write test demonstrates HTTP 500 and no persisted message in its test fixture, not comprehensive UI error handling. |
| Chapter 5 (PDF 45–48) | Describe shipped partner filters, session ranking, direct RSVP, waitlist and chat. Keep organizer approval and partner scoring as future work. Reword “add real-time messaging” to improving SSE refresh/reconnect behavior if a stronger delivery mechanism is an intended enhancement. |

## 11. Confirmed implementation status

| Status | Scope |
| --- | --- |
| Implemented in current source | Partner discovery filters, session scoring, published-session discovery, direct RSVP, FIFO waitlist and promotion, cancellation, organizer roster viewing, duplicate and capacity controls, serialized RSVP, group authorization, messaging, history, announcements, read markers and SSE-triggered refresh. |
| Partial or conditional | Combined partner/session recommendations (session only); roster management (view/waitlist and separately attendance, no ordinary approval); readiness of the inspected saved DB for current PB06 source (startup migration exists, saved snapshot lacks two columns); screenshot coverage for populated local flows. |
| Not implemented for Sprint 2's ordinary sports-session flow | Scored partner compatibility, Pending participation requests, organizer approval/rejection, persisted Cancelled RSVP state, manual queue reordering, and WebSocket chat transport. |
