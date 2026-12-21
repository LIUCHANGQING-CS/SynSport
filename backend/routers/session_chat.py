"""Session group conversations for organisers and confirmed participants."""
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, StringConstraints

from .activity import get_activity
from .auth import require_student

SCHEMA = """
CREATE TABLE IF NOT EXISTS session_chat_messages (
  id INTEGER PRIMARY KEY,
  activity_id INTEGER NOT NULL REFERENCES activities(id),
  sender INTEGER NOT NULL REFERENCES accounts(id),
  body TEXT NOT NULL CHECK(length(body) BETWEEN 1 AND 2000),
  created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS session_chat_messages_activity ON session_chat_messages(activity_id,id);
CREATE TABLE IF NOT EXISTS session_chat_reads (
  activity_id INTEGER NOT NULL REFERENCES activities(id),
  account_id INTEGER NOT NULL REFERENCES accounts(id),
  last_message_id INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY(activity_id,account_id)
);
"""


class Message(BaseModel):
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


def require_member(connection, activity_id, user):
    activity = get_activity(connection, activity_id)
    if not activity or activity["status"] not in ("published", "cancelled"):
        raise HTTPException(404, "Session group chat not found.")
    if activity["organizer"] != user["id"] and not connection.execute(
        "SELECT 1 FROM participants WHERE activity_id=? AND account_id=?", (activity_id, user["id"])
    ).fetchone():
        raise HTTPException(404, "Session group chat not found.")
    return activity


def unread(connection, activity_id, account_id):
    return connection.execute("""
        SELECT count(*) FROM session_chat_messages m
        WHERE m.activity_id=? AND m.sender<>? AND m.id>coalesce(
          (SELECT last_message_id FROM session_chat_reads WHERE activity_id=? AND account_id=?),0)
    """, (activity_id, account_id, activity_id, account_id)).fetchone()[0]


def router(db):
    routes = APIRouter(prefix="/api/sports/group-chats", tags=["Session group chats"])

    @routes.get("")
    def list_chats(request: Request):
        with db() as connection:
            user = require_student(connection, request)
            rows = connection.execute("""
                SELECT a.id,a.title,a.starts_at,a.status FROM activities a
                WHERE a.status IN ('published','cancelled') AND
                  (a.organizer=? OR EXISTS(SELECT 1 FROM participants p WHERE p.activity_id=a.id AND p.account_id=?))
                ORDER BY a.starts_at DESC,a.id DESC LIMIT 100
            """, (user["id"], user["id"])).fetchall()
            return {"chats": [{"activity_id": row["id"], "title": row["title"],
                               "starts_at": datetime.fromtimestamp(row["starts_at"], timezone.utc).isoformat(),
                               "status": row["status"], "unread": unread(connection, row["id"], user["id"])}
                              for row in rows]}

    @routes.get("/{activity_id}")
    def thread(activity_id: int, request: Request):
        with db() as connection:
            user = require_student(connection, request)
            activity = require_member(connection, activity_id, user)
            rows = connection.execute("""
                SELECT m.id,m.body,m.created,m.sender,n.code AS sender_code,
                       CASE WHEN p.visibility='members' THEN p.display_name END AS sender_name
                FROM session_chat_messages m
                JOIN account_numbers n ON n.account_id=m.sender
                LEFT JOIN profiles p ON p.account_id=m.sender
                WHERE m.activity_id=? ORDER BY m.id DESC LIMIT 100
            """, (activity_id,)).fetchall()
            return {"activity_id": activity_id, "title": activity["title"], "status": activity["status"],
                    "messages": [{"id": row["id"], "body": row["body"], "created": row["created"],
                                  "sender_code": row["sender_code"], "sender_name": row["sender_name"],
                                  "mine": row["sender"] == user["id"]} for row in reversed(rows)]}

    @routes.post("/{activity_id}", status_code=201)
    def send(activity_id: int, payload: Message, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            activity = require_member(connection, activity_id, user)
            if activity["status"] != "published":
                raise HTTPException(409, "This session chat is closed.")
            message_id = connection.execute("INSERT INTO session_chat_messages(activity_id,sender,body) VALUES(?,?,?)",
                                            (activity_id, user["id"], payload.body)).lastrowid
            return {"id": message_id}

    @routes.post("/{activity_id}/read")
    def mark_read(activity_id: int, request: Request):
        with db() as connection:
            user = require_student(connection, request)
            require_member(connection, activity_id, user)
            latest = connection.execute("SELECT coalesce(max(id),0) FROM session_chat_messages WHERE activity_id=?", (activity_id,)).fetchone()[0]
            connection.execute("""INSERT INTO session_chat_reads(activity_id,account_id,last_message_id) VALUES(?,?,?)
                ON CONFLICT(activity_id,account_id) DO UPDATE SET last_message_id=max(last_message_id,excluded.last_message_id)""",
                               (activity_id, user["id"], latest))
            return {"read": True}

    return routes
