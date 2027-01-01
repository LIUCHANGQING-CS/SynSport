# Tournament implementation (DEV)

The Tournaments page uses `/api/community/tournaments`. Authentication and account codes are the same as the rest of SynSport. All writes use the existing SQLite database and notification table.

## Data and migration

`community.migrate_tournaments()` adds `ends_at`, `registration_deadline`, `rules`, `approval_required`, and `publication` to the existing `tournaments` table, plus `status` to existing `tournament_entries`. Existing tournaments become published, and existing registrations become approved. The migration is repeatable and does not replace either table or remove historical rows.

New events can be saved as drafts or published immediately. `starts_at` must be in the future; when supplied, `ends_at` must follow it and the optional registration deadline must be between now and the start. The new UI requires an end time so it can show ongoing and completed states. Older tournaments without an end time become completed after their start time.

The API derives phase from publication, cancellation, start, and end time: draft, upcoming, ongoing, completed, or cancelled. Registration is separately open, full, or closed. No background status job is needed. The statistics endpoint counts these states from database rows.

## API

- `GET /api/community/tournaments`: search by title or venue, filter by sport, phase or registration status, filter joined or organised events, sort by start, popularity, availability or name, and paginate.
- `GET /api/community/tournaments/stats`: real upcoming, ongoing, completed, cancelled and personal event counts.
- `GET /api/community/tournaments/{id}`: details. Only the owner receives participant account codes and their registration states; other members see counts.
- `POST /api/community/tournaments`: create published or draft. Existing clients that omit `published` continue creating published events.
- `PUT /api/community/tournaments/{id}`: owner update before start. Capacity cannot be reduced below confirmed registrations. Approval mode cannot change after registrations begin.
- `POST /api/community/tournaments/{id}/publish` and `/unpublish`: owner lifecycle controls. Unpublish requires no active registrations.
- `DELETE /api/community/tournaments/{id}`: owner deletion of an empty draft only. Published or registered events must be cancelled or retain their history.
- `POST` and `DELETE /api/community/tournaments/{id}/join`: register or cancel before start. Registration uses `BEGIN IMMEDIATE` to prevent overbooking. Approval-enabled events create a pending registration.
- `POST /api/community/tournaments/{id}/registrations/{account_code}/decision`: owner approves or rejects pending requests; approval rechecks capacity.
- `DELETE /api/community/tournaments/{id}/registrations/{account_code}`: owner removes a registration before start.
- `POST /api/community/tournaments/{id}/announce`: owner sends a notification to active registrants.
- `POST /api/community/tournaments/{id}/cancel`: owner cancellation before start; registrants are notified.

Tournament entries represent individual student accounts. Team registration, brackets, match generation and official venue booking are outside the current data model. Rejected requests remain recorded and cannot be resubmitted automatically. No participant email or private profile field is returned by tournament endpoints.

## Verification

`tests/test_tournaments.py` covers old-row migration, draft/publish/unpublish/delete, ownership, filters, pagination, deadlines, approval/rejection, notifications, capacity and concurrent competition for the last place. Frontend validation uses `npm run build` and `eslint src`.
