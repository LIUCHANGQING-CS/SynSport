# PB05 Matching, RSVP & Waitlist (DEV)

## Behaviour

- Published future sessions accept student RSVPs. The organiser cannot RSVP to their own session.
- Capacity counts confirmed participants, excluding the organiser. A full session places new members on a first-in, first-out waitlist.
- Repeating an RSVP returns the existing state without creating a duplicate. Members can leave either state.
- Leaving a confirmed place and increasing capacity immediately promote waiting members in the same SQLite write transaction.
- Cancelling a session closes RSVP and removes its waitlist. Confirmed participant rows remain for historical records.
- Organisers alone can view the ordered waitlist and confirmed roster. Members can see only their own RSVP state and waitlist position.
- Recommendations use the current member's sport, skill and weekly availability. They return a score and reasons, without publishing profile data. Existing discovery order remains chronological.

## API

- `GET /api/sports/activities/{id}/rsvp` returns `status` and `position`.
- `POST /api/sports/activities/{id}/rsvp` confirms or waitlists the member.
- `DELETE /api/sports/activities/{id}/rsvp` leaves and triggers promotion.
- `GET /api/sports/activities/{id}/waitlist` is organiser-only.
- Authenticated discovery and details include `match` with `score` and `reasons`.

## Storage and migration

The existing `participants` table stays intact. `activity_waitlist` is created with `CREATE TABLE IF NOT EXISTS` and a unique membership constraint. Startup is repeatable and does not erase existing accounts, activities or confirmed participants. All writes that allocate or release places use `BEGIN IMMEDIATE`; the existing capacity trigger remains in force.
