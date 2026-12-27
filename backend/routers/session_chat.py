from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, StringConstraints

from .activity import get_activity
from .auth import require_student
from .community import alert, check_message_rate

SCHEMA = """
CREATE TABLE IF NOT EXISTS session_chat_messages (
  id INTEGER PRIMARY KEY,
  activity_id INTEGER NOT NULL REFERENCES activities(id),
  sender INTEGER NOT NULL REFERENCES accounts(id),
  body TEXT NOT NULL CHECK(length(body) BETWEEN 1 AND 2000),
  created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  client_nonce TEXT,
  kind TEXT NOT NULL DEFAULT 'message'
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
    client_nonce: Annotated[str, StringConstraints(min_length=16, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")] | None = None
    announcement: bool = False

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
                SELECT a.id, a.title, a.sport, a.starts_at, a.status, a.organizer,
                       (SELECT count(*) FROM participants p WHERE p.activity_id=a.id) + 1 AS member_count,
                       (SELECT count(*) FROM session_chat_messages m
                        WHERE m.activity_id=a.id AND m.sender<>? AND m.id>coalesce(r.last_message_id, 0)) AS unread,
                       lm.body AS last_body, lm.created AS last_created, lm.kind AS last_kind
                FROM activities a
                LEFT JOIN session_chat_reads r ON r.activity_id=a.id AND r.account_id=?
                LEFT JOIN session_chat_messages lm ON lm.id=(
                    SELECT max(id) FROM session_chat_messages WHERE activity_id=a.id
                )
                WHERE a.status IN ('published','cancelled') AND
                  (a.organizer=? OR EXISTS(SELECT 1 FROM participants p WHERE p.activity_id=a.id AND p.account_id=?))
                ORDER BY a.starts_at DESC, a.id DESC LIMIT 100
            """, (user["id"], user["id"], user["id"], user["id"])).fetchall()
            chats = [
                {
                    "activity_id": row["id"],
                    "title": row["title"],
                    "sport": row["sport"],
                    "starts_at": datetime.fromtimestamp(row["starts_at"], timezone.utc).isoformat(),
                    "status": row["status"],
                    "unread": row["unread"],
                    "member_count": row["member_count"],
                    "owned": row["organizer"] == user["id"],
                    "last": (
                        {"body": row["last_body"], "created": row["last_created"], "kind": row["last_kind"]}
                        if row["last_body"] is not None else None
                    ),
                }
                for row in rows
            ]
            return {"chats": chats}

    @routes.get("/{activity_id}")
    def thread(activity_id: int, request: Request, before_id: int | None = Query(default=None, gt=0)):
        with db() as connection:
            user = require_student(connection, request)
            activity = require_member(connection, activity_id, user)
            rows = connection.execute("""
                SELECT m.id,m.body,m.created,m.kind,m.sender,n.code AS sender_code,
                       CASE WHEN p.visibility='members' THEN p.display_name END AS sender_name
                FROM session_chat_messages m
                JOIN account_numbers n ON n.account_id=m.sender
                LEFT JOIN profiles p ON p.account_id=m.sender
                WHERE m.activity_id=? """ + ("AND m.id<? " if before_id else "") + "ORDER BY m.id DESC LIMIT 51",
                (activity_id, *([before_id] if before_id else []))).fetchall()
            return {"activity_id": activity_id, "title": activity["title"], "status": activity["status"], "has_more": len(rows) > 50,
                    "messages": [{"id": row["id"], "body": row["body"], "created": row["created"], "kind": row["kind"],
                                  "sender_code": row["sender_code"], "sender_name": row["sender_name"],
                                  "mine": row["sender"] == user["id"]} for row in reversed(rows[:50])]}

    @routes.post("/{activity_id}", status_code=201)
    def send(activity_id: int, payload: Message, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            activity = require_member(connection, activity_id, user)
            if activity["status"] != "published":
                raise HTTPException(409, "This session chat is closed.")
            if payload.announcement and activity["organizer"] != user["id"]:
                raise HTTPException(403, "Only the organiser can announce to the group.")
            if payload.client_nonce:
                existing = connection.execute("SELECT id,activity_id,body,kind FROM session_chat_messages WHERE sender=? AND client_nonce=?",
                                              (user["id"], payload.client_nonce)).fetchone()
                if existing:
                    if existing["activity_id"] != activity_id or existing["body"] != payload.body or existing["kind"] != ("announcement" if payload.announcement else "message"):
                        raise HTTPException(409, "Message request ID was already used.")
                    return {"id": existing["id"]}
            check_message_rate(connection, user["id"])
            kind = "announcement" if payload.announcement else "message"
            message_id = connection.execute("INSERT INTO session_chat_messages(activity_id,sender,body,client_nonce,kind) VALUES(?,?,?,?,?)",
                                            (activity_id, user["id"], payload.body, payload.client_nonce, kind)).lastrowid
            members = connection.execute("SELECT account_id FROM participants WHERE activity_id=? UNION SELECT organizer FROM activities WHERE id=?",
                                         (activity_id, activity_id)).fetchall()
            for member in members:
                if member[0] != user["id"]:
                    alert(connection, member[0], "group-announcement" if payload.announcement else "group-message",
                          ("Announcement in " if payload.announcement else "New message in ") + activity["title"] + ".",
                          "/messages?view=groups&session=" + str(activity_id))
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
            connection.execute("UPDATE alerts SET read_at=CURRENT_TIMESTAMP WHERE account=? AND kind IN ('group-message','group-announcement') AND href=? AND read_at IS NULL",
                               (user["id"], "/messages?view=groups&session=" + str(activity_id)))
            return {"read": True}

    return routes
