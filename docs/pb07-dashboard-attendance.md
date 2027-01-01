# PB07 Dashboard attendance integration

The Dashboard's existing **Your sessions** section combines sessions a member organises and sessions they have confirmed through RSVP. It reads `GET /api/sports/activities/attendance-overview`; results come from the existing `activities`, `participants`, and `attendance_records` tables. No dashboard-specific records or sample data are stored.

For an ended, published session, organisers see the number of confirmed participants with recorded attendance and can open the existing session management interface with its attendance roster selected (`/sports?view=manage&activity=<id>&attendance=1`). Only the organiser may read or update that roster. Each update uses the existing attendance endpoint, which writes one record per participant and keeps an append-only event history. Repeating the same decision does not create a second record.

Participants see their own status or an open correction request. Their Activity History shows completed sessions, dates, venues, attendance status, and correction requests. Statistics and achievements use the same verified attendance records. Cancelled sessions are not counted as absences.

The overview is read-only and requires a verified student account. Attendance is available only after a published session ends. The existing non-destructive `CREATE TABLE IF NOT EXISTS` schema supports databases created before PB07. Regression coverage includes role restrictions, pending and recorded states, repeated updates, history, and state after database reinitialisation.
