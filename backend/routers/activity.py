from datetime import date, datetime, time, timedelta, timezone
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import AwareDatetime, BaseModel, Field, StringConstraints, model_validator

from .auth import require_student
from .profile import Skill, Sport
from .rsvp_match import match_activity

CAMPUS_TIME = ZoneInfo("Asia/Kuala_Lumpur")
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]

SCHEMA = """
CREATE TABLE IF NOT EXISTS activities (
    id INTEGER PRIMARY KEY,
    organizer INTEGER NOT NULL REFERENCES accounts(id),
    title TEXT NOT NULL, sport TEXT NOT NULL, skill TEXT NOT NULL,
    starts_at INTEGER NOT NULL, ends_at INTEGER NOT NULL CHECK(ends_at > starts_at),
    venue TEXT NOT NULL, location TEXT NOT NULL,
    booking TEXT NOT NULL CHECK(booking IN ('unconfirmed','pending','booked','not-required')),
    capacity INTEGER NOT NULL CHECK(capacity BETWEEN 1 AND 100),
    rules TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','published','cancelled'))
);
CREATE INDEX IF NOT EXISTS activities_discovery ON activities(status, starts_at, id);
CREATE INDEX IF NOT EXISTS activities_by_sport ON activities(status, sport, starts_at);
CREATE INDEX IF NOT EXISTS activities_by_skill ON activities(status, skill, starts_at);
CREATE INDEX IF NOT EXISTS activities_organizer ON activities(organizer, starts_at);
CREATE TABLE IF NOT EXISTS participants (
    activity_id INTEGER NOT NULL REFERENCES activities(id),
    account_id INTEGER NOT NULL REFERENCES accounts(id),
    PRIMARY KEY(activity_id, account_id)
);
CREATE TRIGGER IF NOT EXISTS sport_roster_capacity BEFORE INSERT ON participants
WHEN (SELECT count(*) FROM participants WHERE activity_id=NEW.activity_id)
     >= (SELECT capacity FROM activities WHERE id=NEW.activity_id)
BEGIN SELECT RAISE(ABORT,'Sports session capacity reached'); END;
CREATE TRIGGER IF NOT EXISTS sport_capacity_roster BEFORE UPDATE OF capacity ON activities
WHEN NEW.capacity < (SELECT count(*) FROM participants WHERE activity_id=OLD.id)
BEGIN SELECT RAISE(ABORT,'Sports session capacity below roster size'); END;
"""

class Activity(BaseModel):
    title: ShortText
    sport: Sport
    skill: Skill | Literal["all"]
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    venue: ShortText
    location: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
    booking: Literal["unconfirmed", "pending", "booked", "not-required"]
    capacity: int = Field(ge=1, le=100)
    rules: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""

    @model_validator(mode="after")
    def validate_times(self):
        if int(self.ends_at.timestamp()) <= int(self.starts_at.timestamp()):
            raise ValueError("Session end must be after its start.")
        return self

    def values(self):
        return (
            self.title, self.sport, self.skill, int(self.starts_at.timestamp()), int(self.ends_at.timestamp()),
            self.venue, self.location, self.booking, self.capacity, self.rules,
        )

class Cancellation(BaseModel):
    confirm: Literal[True]

SELECT = """
SELECT activity.*, organizer.code AS organizer_code,
       (SELECT count(*) FROM participants WHERE activity_id=activity.id) AS participant_count
FROM activities activity
JOIN account_numbers organizer ON organizer.account_id=activity.organizer
"""

def serialize(row, user):
    result = dict(row)
    result["owned"] = result.pop("organizer") == user["id"]
    for field in ("starts_at", "ends_at"):
        result[field] = datetime.fromtimestamp(result[field], timezone.utc).isoformat()
    result["places"] = max(result["capacity"] - result["participant_count"], 0)
    return result

def get_activity(connection, activity_id):
    return connection.execute(SELECT + " WHERE activity.id=?", (activity_id,)).fetchone()

def require_owner(connection, activity_id, user):
    activity = get_activity(connection, activity_id)
    if not activity or activity["organizer"] != user["id"]:
        raise HTTPException(404, "Sports session not found.")
    return activity

def find_conflicts(connection, account_id, starts_at, ends_at, exclude_id):
    rows = connection.execute("""
        SELECT DISTINCT a.id, a.title, a.starts_at, a.ends_at,
               CASE WHEN a.organizer=? THEN 'organizer' ELSE 'participant' END AS relation
        FROM activities a
        LEFT JOIN participants p ON p.activity_id=a.id AND p.account_id=?
        WHERE a.status='published' AND a.id<>? AND (a.organizer=? OR p.account_id=?)
          AND a.starts_at<? AND a.ends_at>?
        ORDER BY a.starts_at, a.id
    """, (account_id, account_id, exclude_id, account_id, account_id, ends_at, starts_at)).fetchall()
    return [
        {
            "id": row["id"],
            "title": row["title"],
            "starts_at": datetime.fromtimestamp(row["starts_at"], timezone.utc).isoformat(),
            "ends_at": datetime.fromtimestamp(row["ends_at"], timezone.utc).isoformat(),
            "relation": row["relation"],
        }
        for row in rows
    ]

def timestamp_at_day(day):
    return int(datetime.combine(day, time.min, CAMPUS_TIME).timestamp())

def router(db):
    routes = APIRouter(prefix="/api/sports/activities", tags=["Sports sessions"])

    @routes.get("/public")
    def public_discover(
        q: Annotated[str | None, Query(max_length=120)] = None,
        sport: Sport | None = None,
        location: Annotated[str | None, Query(max_length=120)] = None,
        day: date | None = None,
        limit: Annotated[int, Query(ge=1, le=24)] = 6,
    ):
        if day == date.max:
            raise HTTPException(422, "Choose a date before 31 December 9999.")
        conditions = ["status='published'", "starts_at>=?"]
        values = [int(datetime.now(timezone.utc).timestamp())]
        if sport:
            conditions.append("sport=?")
            values.append(sport)
        if q and q.strip():
            conditions.append("(instr(lower(title),lower(?))>0 OR instr(lower(venue),lower(?))>0)")
            values.extend([q.strip()] * 2)
        if location and location.strip():
            conditions.append("instr(lower(location),lower(?))>0")
            values.append(location.strip())
        if day:
            conditions.extend(["starts_at>=?", "starts_at<?"])
            values.extend([timestamp_at_day(day), timestamp_at_day(day + timedelta(days=1))])
        with db() as connection:
            rows = connection.execute(
                "SELECT id,title,sport,skill,starts_at,ends_at,venue,location,booking,capacity, "
                "(SELECT count(*) FROM participants WHERE activity_id=activities.id) "
                "AS participant_count FROM activities WHERE " + " AND ".join(conditions) +
                " ORDER BY starts_at,id LIMIT ?", (*values, limit + 1),
            ).fetchall()
        activities = []
        for row in rows[:limit]:
            entry = dict(row)
            for field in ("starts_at", "ends_at"):
                entry[field] = datetime.fromtimestamp(entry[field], timezone.utc).isoformat()
            entry["places"] = max(entry["capacity"] - entry["participant_count"], 0)
            activities.append(entry)
        return {"activities": activities, "has_more": len(rows) > limit}

    @routes.get("")
    def discover(
        request: Request,
        mine: bool = False,
        preferred: bool = False,
        q: Annotated[str | None, Query(max_length=120)] = None,
        sport: Sport | None = None,
        skill: Skill | Literal["all"] | None = None,
        day: date | None = None,
        after: AwareDatetime | None = None,
        before: AwareDatetime | None = None,
        time_from: time | None = None,
        time_until: time | None = None,
        sort: Literal["asc", "desc", "match"] = "asc",
        limit: Annotated[int, Query(ge=1, le=100)] = 30,
        offset: Annotated[int, Query(ge=0, le=100000)] = 0,
    ):
        if after is not None and before is not None and after >= before:
            raise HTTPException(422, "End of filter range must be after its start.")
        if day == date.max:
            raise HTTPException(422, "Choose a date before 31 December 9999.")
        if time_from and time_until and time_from >= time_until:
            raise HTTPException(422, "End of time range must be after its start.")
        with db() as connection:
            user = require_student(connection, request)
            conditions = ["activity.organizer=?"] if mine else ["activity.status=?", "activity.starts_at>=?"]
            values = [user["id"]] if mine else ["published", int(datetime.now(timezone.utc).timestamp())]
            for field, value in (("sport", sport), ("skill", skill)):
                if value:
                    conditions.append(f"activity.{field}=?")
                    values.append(value)
            if preferred:
                conditions.append("activity.sport IN (SELECT sport FROM sports WHERE account_id=?)")
                values.append(user["id"])
            if q and q.strip():
                conditions.append(
                    "(instr(lower(activity.title),lower(?))>0 OR instr(lower(activity.venue),lower(?))>0 "
                    "OR instr(lower(activity.location),lower(?))>0)"
                )
                values.extend([q.strip()] * 3)
            lower_bounds = [timestamp_at_day(day)] if day else []
            upper_bounds = [timestamp_at_day(day + timedelta(days=1))] if day else []
            if after:
                lower_bounds.append(int(after.timestamp()))
            if before:
                upper_bounds.append(int(before.timestamp()))
            if time_from or time_until:
                local_time = "strftime('%H:%M', activity.starts_at, 'unixepoch', '+8 hours')"
                if time_from:
                    conditions.append(f"{local_time}>=?")
                    values.append(time_from.strftime("%H:%M"))
                if time_until:
                    conditions.append(f"{local_time}<?")
                    values.append(time_until.strftime("%H:%M"))
            if lower_bounds:
                conditions.append("activity.starts_at>=?")
                values.append(max(lower_bounds))
            if upper_bounds:
                conditions.append("activity.starts_at<?")
                values.append(min(upper_bounds))
            sql_sort = "asc" if sort == "match" else sort
            if sort == "match":
                results = connection.execute(
                    SELECT + " WHERE " + " AND ".join(conditions) +
                    " ORDER BY activity.starts_at ASC, activity.id ASC LIMIT 500",
                    values,
                ).fetchall()
                all_entries = [serialize(row, user) for row in results]
                for entry in all_entries:
                    entry["match"] = match_activity(connection, user["id"], entry)
                all_entries.sort(key=lambda item: (-item["match"]["score"], item["starts_at"], item["id"]))
                has_more = len(all_entries) > offset + limit
                entries = all_entries[offset:offset + limit]
            else:
                results = connection.execute(
                    SELECT + " WHERE " + " AND ".join(conditions) +
                    f" ORDER BY activity.starts_at {sql_sort}, activity.id {sql_sort} LIMIT ? OFFSET ?",
                    (*values, limit + 1, offset),
                ).fetchall()
                has_more = len(results) > limit
                entries = [serialize(row, user) for row in results[:limit]]
                for entry in entries:
                    entry["match"] = match_activity(connection, user["id"], entry)
            if not mine and entries:
                activity_ids = [entry["id"] for entry in entries]
                placeholders = ",".join("?" * len(activity_ids))
                confirmed_ids = {
                    row[0] for row in connection.execute(
                        f"SELECT activity_id FROM participants WHERE account_id=? AND activity_id IN ({placeholders})",
                        (user["id"], *activity_ids),
                    ).fetchall()
                }
                waitlisted_ids = {
                    row[0] for row in connection.execute(
                        f"SELECT activity_id FROM activity_waitlist WHERE account_id=? AND activity_id IN ({placeholders})",
                        (user["id"], *activity_ids),
                    ).fetchall()
                }
                attendance_map = {
                    row["activity_id"]: row["status"]
                    for row in connection.execute(
                        f"SELECT activity_id, status, dispute_status FROM attendance_records "
                        f"WHERE account_id=? AND activity_id IN ({placeholders})",
                        (user["id"], *activity_ids),
                    ).fetchall()
                    if row["dispute_status"] != "open"
                }
                for entry in entries:
                    aid = entry["id"]
                    if entry["owned"]:
                        entry["participation"] = "organizer"
                    elif aid in confirmed_ids:
                        entry["participation"] = "confirmed"
                    elif aid in waitlisted_ids:
                        entry["participation"] = "waitlisted"
                    else:
                        entry["participation"] = "none"
                    entry["attendance"] = attendance_map.get(aid)
            return {"activities": entries, "has_more": has_more}

    @routes.post("", status_code=201)
    def create(payload: Activity, request: Request):
        if payload.starts_at.timestamp() <= datetime.now(timezone.utc).timestamp():
            raise HTTPException(422, "Session start must be in the future.")
        with db() as connection:
            user = require_student(connection, request)
            activity = connection.execute("""
                INSERT INTO activities(
                    organizer,title,sport,skill,starts_at,ends_at,venue,location,booking,capacity,rules
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?)
            """, (user["id"], *payload.values())).lastrowid
            return serialize(get_activity(connection, activity), user)

    @routes.get("/my-participation")
    def my_participation(request: Request, state: Literal["confirmed", "waitlisted"] | None = None):
        with db() as connection:
            user = require_student(connection, request)
            conditions = []
            if state != "waitlisted":
                conditions.append("SELECT activity_id, 'confirmed' AS participation, NULL AS joined_at FROM participants WHERE account_id=?")
            if state != "confirmed":
                conditions.append("SELECT activity_id, 'waitlisted' AS participation, joined_at FROM activity_waitlist WHERE account_id=?")
            rows = connection.execute(" UNION ALL ".join(conditions), (user["id"],) * len(conditions)).fetchall()
            entries = []
            from .rsvp import status as rsvp_status
            for row in rows:
                activity = get_activity(connection, row["activity_id"])
                if not activity:
                    continue
                entry = serialize(activity, user)
                entry["participation"] = row["participation"]
                entry["joined_at"] = datetime.fromtimestamp(row["joined_at"], timezone.utc).isoformat() if row["joined_at"] else None
                entry["waitlist_position"] = (rsvp_status(connection, row["activity_id"], user["id"])["position"]
                                              if row["participation"] == "waitlisted" else None)
                entries.append(entry)
            entries.sort(key=lambda item: (item["starts_at"], item["id"]))
            return {"activities": entries}

    @routes.get("/{activity_id}")
    def details(activity_id: int, request: Request):
        with db() as connection:
            user = require_student(connection, request)
            activity = get_activity(connection, activity_id)
            if not activity or (activity["status"] != "published" and activity["organizer"] != user["id"]):
                raise HTTPException(404, "Sports session not found.")
            entry = serialize(activity, user)
            entry["match"] = match_activity(connection, user["id"], entry)
            entry["conflicts"] = find_conflicts(connection, user["id"], activity["starts_at"], activity["ends_at"], activity["id"])
            return entry

    @routes.put("/{activity_id}")
    def edit(activity_id: int, payload: Activity, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            activity = require_owner(connection, activity_id, user)
            if activity["status"] == "cancelled":
                raise HTTPException(409, "A cancelled session cannot be edited.")
            if payload.starts_at.timestamp() <= datetime.now(timezone.utc).timestamp():
                raise HTTPException(422, "Session start must be in the future.")
            if payload.capacity < activity["participant_count"]:
                raise HTTPException(409, "Capacity cannot be below the current participant count.")
            connection.execute("""
                UPDATE activities
                SET title=?,sport=?,skill=?,starts_at=?,ends_at=?,venue=?,location=?,booking=?,capacity=?,rules=?
                WHERE id=?
            """, (*payload.values(), activity_id))
            if activity["status"] == "published" and (int(payload.starts_at.timestamp()) != activity["starts_at"]
                    or int(payload.ends_at.timestamp()) != activity["ends_at"] or payload.venue != activity["venue"]
                    or payload.location != activity["location"]):
                from .community import alert
                members = connection.execute("SELECT account_id FROM participants WHERE activity_id=? UNION SELECT account_id FROM activity_waitlist WHERE activity_id=?",
                                             (activity_id, activity_id)).fetchall()
                for member in members:
                    alert(connection, member[0], "session-update", f"Schedule updated for {payload.title}.",
                          "/sports?view=discover&activity=" + str(activity_id))
            from .rsvp import promote
            promote(connection, activity_id)
            return serialize(get_activity(connection, activity_id), user)

    @routes.post("/{activity_id}/publish")
    def publish(activity_id: int, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            activity = require_owner(connection, activity_id, user)
            if activity["status"] == "cancelled":
                raise HTTPException(409, "A cancelled session cannot be published.")
            if activity["status"] == "draft" and activity["starts_at"] <= datetime.now(timezone.utc).timestamp():
                raise HTTPException(422, "Choose a future start time before publishing.")
            connection.execute("UPDATE activities SET status='published' WHERE id=?", (activity_id,))
            return serialize(get_activity(connection, activity_id), user)

    @routes.post("/{activity_id}/cancel")
    def cancel(activity_id: int, payload: Cancellation, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            activity = require_owner(connection, activity_id, user)
            if activity["status"] == "cancelled":
                raise HTTPException(409, "This session is already cancelled.")
            connection.execute("UPDATE activities SET status='cancelled' WHERE id=?", (activity_id,))
            from .community import alert
            members = connection.execute("SELECT account_id FROM participants WHERE activity_id=? UNION SELECT account_id FROM activity_waitlist WHERE activity_id=?",
                                         (activity_id, activity_id)).fetchall()
            for member in members:
                alert(connection, member[0], "session-cancelled", f"Session cancelled: {activity['title']}.",
                      "/sports?view=discover")
            connection.execute("DELETE FROM activity_waitlist WHERE activity_id=?", (activity_id,))
            return serialize(get_activity(connection, activity_id), user)

    @routes.get("/{activity_id}/participants")
    def participants(activity_id: int, request: Request):
        with db() as connection:
            user = require_student(connection, request)
            require_owner(connection, activity_id, user)
            rows = connection.execute("""
                SELECT numbers.code AS account_code,
                       CASE WHEN profile.visibility='members' THEN profile.display_name END AS display_name
                FROM participants participants
                JOIN account_numbers numbers ON numbers.account_id=participants.account_id
                LEFT JOIN profiles profile ON profile.account_id=participants.account_id
                WHERE participants.activity_id=? ORDER BY numbers.code
            """, (activity_id,))
            return {"participants": [dict(row) for row in rows]}

    return routes
