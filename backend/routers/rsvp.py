"""Atomic enrollment and FIFO waitlist for sports activities."""
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request

from .auth import require_student
from .activity import get_activity

SCHEMA = """
CREATE TABLE IF NOT EXISTS activity_waitlist (
    id INTEGER PRIMARY KEY,
    activity_id INTEGER NOT NULL REFERENCES activities(id),
    account_id INTEGER NOT NULL REFERENCES accounts(id),
    joined_at INTEGER NOT NULL DEFAULT (unixepoch()),
    UNIQUE(activity_id, account_id)
);
CREATE INDEX IF NOT EXISTS activity_waitlist_order ON activity_waitlist(activity_id, id);
"""


def status(connection, activity_id, account_id):
    if connection.execute("SELECT 1 FROM participants WHERE activity_id=? AND account_id=?", (activity_id, account_id)).fetchone():
        return {"status": "confirmed", "position": None}
    row = connection.execute("SELECT id FROM activity_waitlist WHERE activity_id=? AND account_id=?", (activity_id, account_id)).fetchone()
    if row:
        position = connection.execute("SELECT count(*) FROM activity_waitlist WHERE activity_id=? AND id<=?", (activity_id, row["id"])).fetchone()[0]
        return {"status": "waitlisted", "position": position}
    return {"status": "none", "position": None}


def promote(connection, activity_id):
    activity = get_activity(connection, activity_id)
    if not activity or activity["status"] != "published" or activity["starts_at"] <= datetime.now(timezone.utc).timestamp():
        return
    while activity["participant_count"] < activity["capacity"]:
        next_member = connection.execute("SELECT id,account_id FROM activity_waitlist WHERE activity_id=? ORDER BY id LIMIT 1", (activity_id,)).fetchone()
        if not next_member:
            break
        connection.execute("INSERT INTO participants(activity_id,account_id) VALUES(?,?)", (activity_id, next_member["account_id"]))
        connection.execute("DELETE FROM activity_waitlist WHERE id=?", (next_member["id"],))
        activity = get_activity(connection, activity_id)


def router(db):
    routes = APIRouter(prefix="/api/sports/activities", tags=["Sports RSVP"])

    @routes.get("/{activity_id}/rsvp")
    def mine(activity_id: int, request: Request):
        with db() as connection:
            user = require_student(connection, request)
            activity = get_activity(connection, activity_id)
            if not activity or (activity["status"] != "published" and activity["organizer"] != user["id"]):
                raise HTTPException(404, "Sports session not found.")
            return status(connection, activity_id, user["id"])

    @routes.post("/{activity_id}/rsvp")
    def join(activity_id: int, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            activity = get_activity(connection, activity_id)
            if not activity or activity["status"] != "published":
                raise HTTPException(404, "Sports session not found.")
            if activity["starts_at"] <= datetime.now(timezone.utc).timestamp():
                raise HTTPException(409, "This session has already started.")
            if activity["organizer"] == user["id"]:
                raise HTTPException(409, "The organiser cannot RSVP to their own session.")
            existing = status(connection, activity_id, user["id"])
            if existing["status"] != "none":
                return existing
            promote(connection, activity_id)
            activity = get_activity(connection, activity_id)
            waiting = connection.execute("SELECT 1 FROM activity_waitlist WHERE activity_id=? LIMIT 1", (activity_id,)).fetchone()
            if activity["participant_count"] < activity["capacity"] and not waiting:
                connection.execute("INSERT INTO participants(activity_id,account_id) VALUES(?,?)", (activity_id, user["id"]))
            else:
                connection.execute("INSERT INTO activity_waitlist(activity_id,account_id) VALUES(?,?)", (activity_id, user["id"]))
            return status(connection, activity_id, user["id"])

    @routes.delete("/{activity_id}/rsvp")
    def leave(activity_id: int, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            activity = get_activity(connection, activity_id)
            if not activity:
                raise HTTPException(404, "Sports session not found.")
            if activity["status"] != "published" or activity["starts_at"] <= datetime.now(timezone.utc).timestamp():
                raise HTTPException(409, "RSVP changes are closed for this session.")
            connection.execute("DELETE FROM participants WHERE activity_id=? AND account_id=?", (activity_id, user["id"]))
            connection.execute("DELETE FROM activity_waitlist WHERE activity_id=? AND account_id=?", (activity_id, user["id"]))
            promote(connection, activity_id)
            return {"status": "none", "position": None}

    @routes.get("/{activity_id}/waitlist")
    def roster(activity_id: int, request: Request):
        with db() as connection:
            user = require_student(connection, request)
            activity = get_activity(connection, activity_id)
            if not activity or activity["organizer"] != user["id"]:
                raise HTTPException(404, "Sports session not found.")
            rows = connection.execute("""
                SELECT numbers.code AS account_code,
                       CASE WHEN profile.visibility='members' THEN profile.display_name END AS display_name
                FROM activity_waitlist w
                JOIN account_numbers numbers ON numbers.account_id=w.account_id
                LEFT JOIN profiles profile ON profile.account_id=w.account_id
                WHERE w.activity_id=? ORDER BY w.id
            """, (activity_id,)).fetchall()
            return {"waitlist": [dict(row) for row in rows]}

    return routes
