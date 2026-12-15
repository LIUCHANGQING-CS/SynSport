# SynSport Sprint 2 — UI/UX Design Document

- **Course**: SCSE2243 – Application Development 1
- **Sprint**: Sprint 2 (2026-12-07 to 2026-12-20)
- **Covered Features**: PB05 (Matching, RSVP & Waitlist) and PB06 (Session Group Chat)
- **Author**: Huang Xinyi (A24CS4051) — UI/UX Designer & Testing Coordinator
- **Date**: 2026-12-15

---

## 1. General UI Rules

To match the current SynSport web app (Vue.js, TypeScript, Tailwind CSS) and backend rules, all Sprint 2 pages will follow these basic rules:

1. **Local Icons and Images**: Use local SVG icons or files inside `frontend/public/` instead of external image links. This follows the backend security rules.
2. **Privacy Rules**:
   - Show a user's `display_name` only if their profile visibility is set to `members`. Otherwise, show their `account_code` (for example, `SS0001`).
   - If a user has not uploaded a profile picture (`avatar_url` is empty), show a simple circle with their first letter.
   - Do not show weekly free time slots if the user turned off `share_availability`.
3. **Basic Usability**:
   - All main buttons, filters, and input boxes should work with a keyboard and have clear labels.
   - Pages should work well on both phones and laptops.
   - All dates and times use Malaysia local time (`Asia/Kuala_Lumpur`, UTC+8).

---

## 2. PB05 — Matching, RSVP & Waitlist

### 2.1 Sports Partner Matching Page (PB05-T01, PB05-T02)

**Page**: `/partners`

**Top Filter Area**:
- **Sport filter**: Choose from the 8 supported sports (`badminton`, `basketball`, `football`, `running`, `tennis`, `volleyball`, `table-tennis`, `other`).
- **Skill filter**: `beginner`, `intermediate`, or `advanced`.
- **Search box**: Search by display name or `account_code`.
- **Sort by**: `Best Match` (default) or `Name (A–Z)`.

**Partner Card Layout**:
- **Top row**: Profile picture (or initial circle), display name, `account_code`, and a **Match Score badge** (for example, green for 75%+, yellow for 40%–74%, gray for below 40%).
- **Match reasons**: Short tags explaining the match (e.g., `Same Sport: Badminton`, `Same Skill Level`, `2 Free Slots Match`).
- **Sports list**: Shows the partner's sports and skill levels.
- **Free time**: Shows available time slots only if `share_availability` is on. Otherwise, show `"Availability hidden"`.
- **Button**: `Connect`, `Request Sent` (disabled), or `Connected` (opens direct message).

**Special Cases**:
- Users who set `visibility = "private"` or `discoverable = false` must not appear in the list.
- If the logged-in user has not filled in their sports profile yet, show a short notice at the top with a link to `/profile`.

---

### 2.2 Joining, Cancelling & Capacity Display (PB05-T03, PB05-T07, PB05-T08)

**Page**: Session Details (`/sessions/:id`)

**Spot Counter**:
- Show a simple progress bar and text, such as `3 / 4 spots filled (1 left)` or `4 / 4 Full (2 on waitlist)`.

**Button States for Users**:

| User Status | Status Tag | Main Button | Extra Behavior |
| :--- | :--- | :--- | :--- |
| Not joined (spots left) | `Open` | `Request to Join` | Disable button while loading to stop double clicks |
| Not joined (session full) | `Full` | `Join Waitlist` | Adds the user to the waitlist and shows queue number |
| Waiting for approval | `Pending` (Yellow) | `Cancel Request` | Ask for confirmation before cancelling |
| Approved to join | `Confirmed` (Green) | `Open Group Chat` | Also show a `Cancel Participation` button with a confirm popup |
| On the waitlist | `Waitlisted (#N)` (Blue) | `Leave Waitlist` | Shows current place in the queue |
| Rejected by organizer | `Declined` (Red) | Disabled | User cannot submit the same request again |
| Session organizer | `Organizer` | `Manage Roster` | Opens the approval and member list panel |
| Cancelled / Ended session | `Cancelled` / `Ended` | Disabled | All join and cancel buttons are locked |

**Preventing Duplicate Requests**:
- Disable the button right after the user clicks it so they do not send two requests by mistake.
- If the backend returns `409 Conflict` (for example, already joined or the last spot was just taken), show a warning message and refresh the page data.

---

### 2.3 Organizer Approval, Roster & Waitlist Panel (PB05-T04, PB05-T05, PB05-T06)

**Page**: Organizer section inside Session Details (`/sessions/:id`)

The organizer sees three tabs:

1. **Pending Requests**:
   - Shows each student who wants to join (avatar, name or `account_code`, skill level, and request time).
   - Each row has an `Approve` button (green) and a `Reject` button (red).
   - If the session is already full, disable the `Approve` button and show a short note (`Session is full`).
2. **Confirmed Roster**:
   - Lists all approved participants and total count (e.g., `3 / 4`).
   - Show phone or contact email only if that student enabled `share_contact`.
3. **Waitlist**:
   - Lists waiting students in first-come, first-served order (`#1`, `#2`, `#3`...).
   - Show a short note: *"If a confirmed member cancels, the next person in line will be moved up."*

---

### 2.4 Participation Notifications (PB05-T09)

Notifications will use the existing Notification Center (`/api/community/notifications` and the `alerts` table):

| Event | Who Gets It | Message Text | Link |
| :--- | :--- | :--- | :--- |
| New join request | Organizer | `{account_code} requested to join "{session_title}".` | `/sessions/{id}` |
| Request approved | Student | `Your request to join "{session_title}" was approved.` | `/sessions/{id}` |
| Request rejected | Student | `Your request to join "{session_title}" was declined.` | `/sessions/{id}` |
| Joined waitlist | Student | `You are #{pos} on the waitlist for "{session_title}".` | `/sessions/{id}` |
| Promoted from waitlist | Student | `A spot opened up! You are now in "{session_title}".` | `/sessions/{id}` |
| Member cancels | Organizer | `{account_code} cancelled their spot in "{session_title}".` | `/sessions/{id}` |

Unread notifications show a small colored dot. Clicking a notification marks it as read and opens the session page.

---

## 3. PB06 — Session Group Chat

**Page**: `/sessions/:id/chat` (or a `Group Chat` tab inside the session page)

### 3.1 Who Can Access Chat (PB06-T04)

- **Allowed**: Only the session organizer and confirmed (`approved`) participants can read and send messages.
- **Not Allowed**: Users who are `pending`, `waitlisted`, `rejected`, or not part of the session see a simple locked card:
  - *"Only the organizer and confirmed participants can view this group chat."*
  - Includes a button to go back to Session Details.

### 3.2 Chat Page Layout (PB06-T01, PB06-T02, PB06-T03, PB06-T05)

1. **Header**:
   - Shows the session title, sport, venue, number of members, and a small `Refresh` button.
2. **Organizer Announcement Bar (PB06-T05)**:
   - Placed right below the header in a highlighted box.
   - Displays the latest pinned announcement from the organizer (such as court change or reminder).
   - Only the organizer sees a checkbox (`Post as announcement`) near the input box.
3. **Message List (PB06-T03)**:
   - Messages appear from oldest to newest. Add a `Load older messages` button at the top if there are many messages.
   - **Own messages (`mine = true`)**: Placed on the right side with a timestamp.
   - **Other members' messages (`mine = false`)**: Placed on the left side with a small avatar, name (or `account_code`), an `Organizer` tag if sent by the host, and timestamp.
   - **Announcements**: Shown in a highlighted box across the chat so everyone notices them easily.
4. **Message Input Box (PB06-T02)**:
   - Text box allowing 1 to 2,000 characters (empty spaces cannot be sent).
   - Show a character counter once the user types over 1,600 characters.
   - Press `Enter` to send, `Shift + Enter` for a new line.
   - If the session is `cancelled`, hide the input box and show: *"This session was cancelled. Chat is read-only."*

### 3.3 Updating Messages (PB06-T06)

- Check for new messages every 5–10 seconds while the chat page is open, or when the user clicks `Refresh`.
- If the user is already at the bottom of the chat, scroll down automatically when a new message arrives.
- If the user scrolled up to read older messages, keep their current position and show a small `New messages ↓` button instead.

---

## 4. Error Messages on the UI

When the backend returns an error, the frontend shows clear feedback to the user:

| Status Code | Common Reason | What the UI Shows |
| :--- | :--- | :--- |
| `401` | Not logged in or session expired | Send user to `/login` with message: *"Please sign in again."* |
| `403` | No permission (e.g., blocked from chat) | Show the locked message card or permission alert |
| `404` | Session does not exist or is still a draft | Show `"Session not found"` with a link back to `/sessions` |
| `409` | Already joined, session full, or cancelled | Show a warning banner and reload the latest session info |
| `422` | Empty message, message too long, or bad input | Show a red error text right below the input field |
