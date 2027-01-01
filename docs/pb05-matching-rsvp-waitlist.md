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

## Find Partners discovery

The member discovery page filters the existing `/api/community/partners` data by sport, skill, case-insensitive name or member ID, and shared availability day or period. “Show only available partners” requires an overlap between the signed-in member's availability and availability the other member chose to share. Private availability and contact details are not returned to this page. The current PB05 score matches a member to an activity, not two members; partner cards therefore show “Score unavailable” until a verified partner-scoring service exists. Best Match sorting uses a score only if the API supplies one and otherwise falls back to name. Message links reuse the direct-message route and its existing permission checks.

The unfiltered directory lists all other verified accounts. Members without a public discoverable profile appear as “Private member” with their member code only; their sports, availability, avatar and new-message action are withheld. Sport and skill filters apply only to discoverable public profiles.

## Storage and migration

The existing `participants` table stays intact. `activity_waitlist` is created with `CREATE TABLE IF NOT EXISTS` and a unique membership constraint. Startup is repeatable and does not erase existing accounts, activities or confirmed participants. All writes that allocate or release places use `BEGIN IMMEDIATE`; the existing capacity trigger remains in force.
