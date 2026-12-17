# SynSport Sprint 2 — PB06 Test Cases (Session Group Chat)

- **Course**: SCSE2243 – Application Development 1
- **Sprint**: Sprint 2 (2026-12-07 to 2026-12-20)
- **Module**: PB06 — Session Group Chat (`PB06-T01` to `PB06-T06`)
- **Author**: Huang Xinyi (A24CS4051) — UI/UX Designer & Testing Coordinator
- **Date**: 2026-12-17

---

## 1. Test User Roles

Before running the tests, prepare these accounts for one published sports session:

- **Organizer (`owner`)**: Verified UTM student (`@graduate.utm.my`) who created the session.
- **Member A (`member_a`)**: Approved participant (`visibility = "members"`).
- **Member B (`member_b`)**: Approved participant (`visibility = "private"`, used to check name fallback).
- **Waitlisted / Pending User (`waiting_user`)**: Student whose join request is still `pending` or `waitlisted`.
- **Outsider (`outsider`)**: Verified UTM student who has not joined this session.
- **Guest (`anonymous`)**: User who is not signed in.

---

## 2. Functional & Security Test Cases

| Test ID | Task ID | Scenario | Steps / Input | Expected Result |
| :--- | :--- | :--- | :--- | :--- |
| **TC-06-01** | PB06-T01 | Open group chat interface | Sign in as `member_a` and open `/sessions/{id}/chat`. | Page loads with `200 OK`. Shows session title, venue, member count, announcement bar, message list, and input box. |
| **TC-06-02** | PB06-T02 | Send and receive a normal message | `member_a` sends `"See everyone at Court 2!"`. `owner` opens the same chat. | Post returns `201 Created`. Message appears on the right for `member_a` (`mine = true`) and on the left for `owner` (`mine = false`). |
| **TC-06-03** | PB06-T02 | Block empty or over-length messages | 1) Send a blank message `"   "`.<br>2) Send a message longer than 2,000 characters.<br>3) Send POST without `X-SynSport-Request: 1` header. | 1) Returns `422`.<br>2) Returns `422`.<br>3) Returns `403`. No bad message is saved in the database. |
| **TC-06-04** | PB06-T03 | Load message history in order | Send 3 messages in sequence, refresh the page, and test loading older messages when history is long. | Messages stay saved in SQLite and appear in oldest-to-newest order with Malaysia local timestamps (UTC+8). |
| **TC-06-05** | PB06-T03 | Privacy fallback in chat bubbles | `member_b` (`visibility = "private"`) sends a message. `member_a` views the chat. | Message shows `member_b`'s `account_code` (e.g., `SS0003`) instead of exposing a private profile name. |
| **TC-06-06** | PB06-T04 | Block unauthorized users from chat | Try to read or send messages as: 1) `waiting_user`, 2) `outsider`, 3) `anonymous`. | `waiting_user` and `outsider` get `403` or `404` and see the locked card on UI. `anonymous` gets `401`. |
| **TC-06-07** | PB06-T04 | Read-only chat after session is cancelled | `owner` cancels the session. `member_a` opens the chat and tries to send a message. | Existing history is still readable, input box is hidden/disabled, and direct POST returns `409 Conflict`. |
| **TC-06-08** | PB06-T05 | Organizer posts an announcement | `owner` checks `Post as announcement` and sends `"Moved to Court 4"`. | Message is saved as an announcement, pinned at the top banner, and triggers a notification for confirmed members. |
| **TC-06-09** | PB06-T05 | Block non-organizer announcement | `member_a` checks UI (option hidden) and sends a direct API request with announcement flag set to `true`. | Request is blocked with `403 Forbidden`. Regular members cannot post announcements. |
| **TC-06-10** | PB06-T06 | Receive live updates without scroll jump | Keep chat open as `member_a` while `owner` sends a new message. Test once at bottom and once scrolled up. | New message appears after polling or clicking `Refresh`. Auto-scrolls at bottom; when scrolled up, keeps position and shows `New messages` button. |

---

## 3. Execution Notes

- **Status**: Planned (waiting for PB06 group chat endpoints to be merged into `main`).
- **Next Step**: Run these checks once backend and frontend chat features are ready, then log results and any bugs found.
