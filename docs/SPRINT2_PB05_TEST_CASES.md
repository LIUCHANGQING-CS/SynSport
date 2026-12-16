# SynSport Sprint 2 — PB05 Test Cases (Matching, RSVP & Waitlist)

- **Course**: SCSE2243 – Application Development 1
- **Sprint**: Sprint 2 (2026-12-07 to 2026-12-20)
- **Module**: PB05 — Matching, RSVP & Waitlist (`PB05-T01` to `PB05-T09`)
- **Author**: Huang Xinyi (A24CS4051) — UI/UX Designer & Testing Coordinator
- **Date**: 2026-12-16

---

## 1. Test User Roles

Before running the tests, prepare these sample accounts in the test database:

- **Organizer (`owner`)**: Verified UTM student (`@graduate.utm.my`) who created and published a sports session.
- **Student A (`member_a`)**: Verified UTM student with a completed sports profile (`visibility = "members"`).
- **Student B (`member_b`)**: Verified UTM student used to test waitlist order and second-user actions.
- **Private Student (`private_user`)**: Verified UTM student with `visibility = "private"` or `discoverable = false`.
- **Guest (`anonymous`)**: User who is not signed in.

---

## 2. Functional & Boundary Test Cases

| Test ID | Task ID | Scenario | Steps / Input | Expected Result |
| :--- | :--- | :--- | :--- | :--- |
| **TC-05-01** | PB05-T01 | Filter partners by sport and skill | Sign in as `member_a`. Open `/partners` and filter by `sport = "badminton"` and `skill = "intermediate"`. | Returns `200 OK`. Only matching students with `visibility = "members"` are shown. |
| **TC-05-02** | PB05-T01 | Privacy check on partner list | Search for `private_user` or view a member who set `share_availability = false`. | `private_user` is hidden from results. Members with `share_availability = false` show empty availability slots. |
| **TC-05-03** | PB05-T02 | Compatibility ranking order | Compare two candidates: Candidate 1 shares the same sport, skill level, and time slot; Candidate 2 shares none. | Candidate 1 gets a higher match score and appears above Candidate 2 in default `Best Match` sort. |
| **TC-05-04** | PB05-T03 | Request to join an open session | `member_a` sends a join request to a published session with available spots. | Request succeeds (`200` / `201`). Participant status becomes `pending`, and `owner` gets a new notification. |
| **TC-05-05** | PB05-T04 | Organizer approves join request | `owner` approves `member_a`'s pending request. | Status changes to `approved`. Available `places` decreases by 1, and `member_a` receives an approval alert. |
| **TC-05-06** | PB05-T04 | Organizer rejects join request | `owner` rejects `member_b`'s pending request. | Status changes to `rejected`. Available `places` does not change, and `member_b` receives a decline alert. |
| **TC-05-07** | PB05-T05 | View roster and contact privacy | `owner` opens the session roster list. One approved student set `share_contact = true`, another set `false`. | Roster separates `pending`, `approved`, and `waitlisted` users. Contact info shows only when `share_contact = true`. |
| **TC-05-08** | PB05-T06 | Join waitlist when session is full | Session has `capacity = 1` (already filled). `member_b` requests to join. | `member_b` is added to the waitlist (`status = "waitlisted"`, queue position `#1`) and gets a waitlist notification. |
| **TC-05-09** | PB05-T06, PB05-T07 | Confirmed user cancels and waitlist promotes | `member_a` (approved) cancels participation while `member_b` is `#1` on the waitlist. | `member_a` is removed from confirmed roster. `member_b` moves up / gets notified of the open spot. |
| **TC-05-10** | PB05-T07 | Withdraw pending request or leave waitlist | A user with `pending` or `waitlisted` status clicks `Cancel Request` / `Leave Waitlist`. | Record is cancelled/removed (`200 OK`). User can view the session as `Open` or `Full` again. |
| **TC-05-11** | PB05-T08 | Block duplicate join & over-capacity approval | 1) `member_a` submits a second join request for the same session.<br>2) `owner` tries to approve another user when session is already full. | Both actions are blocked with `409 Conflict`. Roster count never exceeds session `capacity`. |
| **TC-05-12** | PB05-T08 | Invalid session state & permission check | 1) `member_a` tries to join a `draft` or `cancelled` session.<br>2) `member_a` tries to approve requests.<br>3) `anonymous` tries to join. | 1) Returns `404` or `409`.<br>2) Non-owner approval returns `404` or `403`.<br>3) Unauthenticated request returns `401`. |
| **TC-05-13** | PB05-T09 | Notification & calendar sync check | Check `GET /api/community/notifications` and `GET /api/community/calendar` for a `pending` or `rejected` user. | All RSVP alerts appear in notifications. Only `approved` participants appear in confirmed session calendar/stats. |

---

## 3. Execution Notes

- **Status**: Planned (waiting for PB05 backend endpoints to be merged into `main`).
- **Next Step**: Once backend routes for RSVP and waitlist are ready, automated `unittest` cases will be added under `tests/` and actual pass/fail results will be recorded.
