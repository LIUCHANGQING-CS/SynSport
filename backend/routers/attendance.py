from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from .activity import get_activity
from .auth import require_student

SCHEMA = """
CREATE TABLE IF NOT EXISTS attendance_records (
    activity_id INTEGER NOT NULL,
    account_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('present','absent')),
    recorded_by INTEGER NOT NULL REFERENCES accounts(id),
    recorded_at INTEGER NOT NULL DEFAULT (unixepoch()),
    dispute_status TEXT NOT NULL DEFAULT 'none' CHECK(dispute_status IN ('none','open','resolved')),
    dispute_note TEXT NOT NULL DEFAULT '',
    PRIMARY KEY(activity_id,account_id),
    FOREIGN KEY(activity_id,account_id) REFERENCES participants(activity_id,account_id)
);
CREATE INDEX IF NOT EXISTS attendance_by_account ON attendance_records(account_id,status,activity_id);
CREATE TABLE IF NOT EXISTS attendance_events (
    id INTEGER PRIMARY KEY,
    activity_id INTEGER NOT NULL REFERENCES activities(id),
    account_id INTEGER NOT NULL REFERENCES accounts(id),
    actor_id INTEGER NOT NULL REFERENCES accounts(id),
    action TEXT NOT NULL CHECK(action IN ('record','correct','dispute','resolve')),
    previous_status TEXT,
    new_status TEXT,
    note TEXT NOT NULL,
    created_at INTEGER NOT NULL DEFAULT (unixepoch())
);
CREATE INDEX IF NOT EXISTS attendance_events_member ON attendance_events(account_id,activity_id,id);
CREATE TRIGGER IF NOT EXISTS attendance_events_no_update BEFORE UPDATE ON attendance_events
BEGIN SELECT RAISE(ABORT,'attendance events are append-only'); END;
CREATE TRIGGER IF NOT EXISTS attendance_events_no_delete BEFORE DELETE ON attendance_events
BEGIN SELECT RAISE(ABORT,'attendance events are append-only'); END;
"""

class AttendanceDecision(BaseModel):
    status: Literal["present", "absent"]
    reason: str = Field(default="", max_length=500)

class AttendanceDispute(BaseModel):
    note: str = Field(min_length=10, max_length=500)

def completed_session(connection, activity_id):
    activity = get_activity(connection, activity_id)
    if not activity:
        raise HTTPException(404, "Sports session not found.")
    if activity["status"] != "published" or activity["ends_at"] > datetime.now(timezone.utc).timestamp():
        raise HTTPException(409, "Attendance opens after a published session ends.")
    return activity

def router(db):
    routes = APIRouter(prefix="/api/sports/activities", tags=["Sports attendance"])

    @routes.get("/attendance-overview")
    def overview(request: Request):
        with db() as connection:
            user = require_student(connection, request)
            now = int(datetime.now(timezone.utc).timestamp())
            rows = connection.execute("""
                SELECT a.id,a.title,a.sport,a.starts_at,a.ends_at,a.status,
                       CASE WHEN a.organizer=? THEN 'organizer' ELSE 'participant' END AS relation,
                       CASE WHEN a.organizer=? THEN NULL ELSE COALESCE(ar.status,'pending') END AS attendance,
                       CASE WHEN a.organizer=? THEN NULL ELSE COALESCE(ar.dispute_status,'none') END AS dispute_status,
                       (SELECT COUNT(*) FROM participants p WHERE p.activity_id=a.id) AS total,
                       (SELECT COUNT(*) FROM attendance_records r WHERE r.activity_id=a.id) AS recorded
                FROM activities a
                LEFT JOIN participants mine ON mine.activity_id=a.id AND mine.account_id=?
                LEFT JOIN attendance_records ar ON ar.activity_id=a.id AND ar.account_id=?
                WHERE a.organizer=? OR mine.account_id=?
                ORDER BY CASE WHEN a.status='published' AND a.ends_at>=? THEN 0 ELSE 1 END,
                         a.starts_at DESC,a.id DESC LIMIT 12
            """, (user["id"], user["id"], user["id"], user["id"], user["id"], user["id"], user["id"], now)).fetchall()
            return {"sessions": [{**dict(row), "starts_at": datetime.fromtimestamp(row["starts_at"], timezone.utc).isoformat(),
                                   "ends_at": datetime.fromtimestamp(row["ends_at"], timezone.utc).isoformat()}
                                  for row in rows]}

    @routes.get("/{activity_id}/attendance")
    def roster(activity_id: int, request: Request):
        with db() as connection:
            user = require_student(connection, request)
            activity = completed_session(connection, activity_id)
            if activity["organizer"] != user["id"]:
                raise HTTPException(404, "Sports session not found.")
            rows = connection.execute("""
                SELECT n.code AS account_code,
                       CASE WHEN p.visibility='members' THEN p.display_name END AS display_name,
                       COALESCE(a.status,'pending') AS attendance,
                       COALESCE(a.dispute_status,'none') AS dispute_status,
                       COALESCE(a.dispute_note,'') AS dispute_note
                FROM participants member
                JOIN account_numbers n ON n.account_id=member.account_id
                LEFT JOIN profiles p ON p.account_id=member.account_id
                LEFT JOIN attendance_records a ON a.activity_id=member.activity_id AND a.account_id=member.account_id
                WHERE member.activity_id=? ORDER BY n.code
            """, (activity_id,)).fetchall()
            return {"participants": [dict(row) for row in rows]}

    @routes.put("/{activity_id}/attendance/{account_code}")
    def mark(activity_id: int, account_code: str, payload: AttendanceDecision, request: Request):
        reason = payload.reason.strip()
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            activity = completed_session(connection, activity_id)
            if activity["organizer"] != user["id"]:
                raise HTTPException(404, "Sports session not found.")
            participant = connection.execute("""
                SELECT n.account_id FROM account_numbers n JOIN participants p ON p.account_id=n.account_id
                WHERE n.code=? AND p.activity_id=?
            """, (account_code, activity_id)).fetchone()
            if not participant:
                raise HTTPException(404, "Confirmed participant not found.")
            account_id = participant["account_id"]
            old = connection.execute("SELECT status,dispute_status FROM attendance_records WHERE activity_id=? AND account_id=?",
                                     (activity_id, account_id)).fetchone()
            if old and (old["status"] != payload.status or old["dispute_status"] == "open") and not reason:
                raise HTTPException(422, "Give a reason when changing or resolving an attendance record.")
            if old and old["status"] == payload.status and old["dispute_status"] != "open":
                return {"status": old["status"], "dispute_status": old["dispute_status"]}
            action = "record" if not old else ("resolve" if old["dispute_status"] == "open" else "correct")
            connection.execute("""
                INSERT INTO attendance_records(activity_id,account_id,status,recorded_by,dispute_status,dispute_note)
                VALUES(?,?,?,?,'none','')
                ON CONFLICT(activity_id,account_id) DO UPDATE SET status=excluded.status,recorded_by=excluded.recorded_by,
                    recorded_at=unixepoch(),dispute_status=CASE WHEN attendance_records.dispute_status='open' THEN 'resolved' ELSE attendance_records.dispute_status END,
                    dispute_note=CASE WHEN attendance_records.dispute_status='open' THEN attendance_records.dispute_note ELSE '' END
            """, (activity_id, account_id, payload.status, user["id"]))
            connection.execute("""
                INSERT INTO attendance_events(activity_id,account_id,actor_id,action,previous_status,new_status,note)
                VALUES(?,?,?,?,?,?,?)
            """, (activity_id, account_id, user["id"], action, old["status"] if old else None, payload.status, reason))
            return {"status": payload.status, "dispute_status": "resolved" if action == "resolve" else "none"}

    @routes.post("/{activity_id}/attendance/dispute")
    def dispute(activity_id: int, payload: AttendanceDispute, request: Request):
        note = payload.note.strip()
        if len(note) < 10:
            raise HTTPException(422, "Explain the correction in at least 10 characters.")
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            activity = completed_session(connection, activity_id)
            if activity["organizer"] == user["id"]:
                raise HTTPException(409, "The organiser cannot dispute their own attendance.")
            record = connection.execute("SELECT status,dispute_status FROM attendance_records WHERE activity_id=? AND account_id=?",
                                        (activity_id, user["id"])).fetchone()
            if not record:
                raise HTTPException(409, "Attendance has not been recorded yet.")
            if record["dispute_status"] == "open":
                raise HTTPException(409, "A correction request is already open.")
            connection.execute("""
                UPDATE attendance_records SET dispute_status='open',dispute_note=? WHERE activity_id=? AND account_id=?
            """, (note, activity_id, user["id"]))
            connection.execute("""
                INSERT INTO attendance_events(activity_id,account_id,actor_id,action,previous_status,new_status,note)
                VALUES(?,?,?,'dispute',?,?,?)
            """, (activity_id, user["id"], user["id"], record["status"], record["status"], note))
            return {"dispute_status": "open"}

    return routes
