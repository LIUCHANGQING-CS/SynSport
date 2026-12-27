from datetime import datetime, timezone
import json
import time
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, StringConstraints

from backend.accounts import auth_portal
from backend.accounts.security import COOKIE, audit, authenticate, session_digest
from .auth import require_student
from .profile import read_profile

ReportTarget = Literal["activity", "member", "message", "club", "tournament"]
ReportReason = Literal["no_show", "cancellation", "harassment", "spam", "safety", "other"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reporter_id INTEGER NOT NULL REFERENCES accounts(id),
    target_type TEXT NOT NULL CHECK(target_type IN ('activity','member','message','club','tournament')),
    target_ref TEXT NOT NULL CHECK(length(target_ref) BETWEEN 1 AND 80),
    reason TEXT NOT NULL CHECK(reason IN ('no_show','cancellation','harassment','spam','safety','other')),
    details TEXT NOT NULL CHECK(length(details) BETWEEN 10 AND 2000),
    status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','reviewed','resolved','dismissed')),
    resolution_note TEXT NOT NULL DEFAULT '',
    resolved_by INTEGER REFERENCES accounts(id),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS reports_status_created ON reports(status, created_at DESC);
CREATE INDEX IF NOT EXISTS reports_reporter ON reports(reporter_id, id DESC);
"""

class ReportCreate(BaseModel):
    target_type: ReportTarget
    target_ref: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    reason: ReportReason
    details: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=2000)]

def iso_unix(timestamp: int) -> str:
    return datetime.fromtimestamp(timestamp, timezone.utc).isoformat()

def router(db):
    routes = APIRouter(tags=["Account & safety"])

    @routes.get("/api/account/export")
    def export_data(request: Request):
        with db() as connection:
            user = require_student(connection, request)
            account_id = user["id"]
            email_row = connection.execute(
                "SELECT email FROM verified_emails WHERE account=?", (account_id,)
            ).fetchone()
            profile = read_profile(connection, account_id, own=True)
            settings_row = connection.execute(
                "SELECT discoverable, allow_messages FROM member_settings WHERE account=?", (account_id,)
            ).fetchone()
            organized = [
                dict(row)
                for row in connection.execute(
                    "SELECT id,title,sport,skill,starts_at,ends_at,venue,location,booking,capacity,rules,status "
                    "FROM activities WHERE organizer=? ORDER BY id",
                    (account_id,),
                ).fetchall()
            ]
            participations = [
                dict(row)
                for row in connection.execute(
                    "SELECT p.activity_id, a.title, a.sport, a.starts_at, a.status, "
                    "ar.status AS attendance, ar.dispute_status "
                    "FROM participants p JOIN activities a ON a.id=p.activity_id "
                    "LEFT JOIN attendance_records ar ON ar.activity_id=p.activity_id AND ar.account_id=p.account_id "
                    "WHERE p.account_id=? ORDER BY a.starts_at DESC",
                    (account_id,),
                ).fetchall()
            ]
            waitlist = [
                dict(row)
                for row in connection.execute(
                    "SELECT activity_id, joined_at FROM activity_waitlist WHERE account_id=? ORDER BY id",
                    (account_id,),
                ).fetchall()
            ]
            clubs = [
                dict(row)
                for row in connection.execute(
                    "SELECT c.id, c.name, c.sport, cm.joined FROM club_members cm "
                    "JOIN clubs c ON c.id=cm.club WHERE cm.account=? ORDER BY cm.joined",
                    (account_id,),
                ).fetchall()
            ]
            tournaments = [
                dict(row)
                for row in connection.execute(
                    "SELECT t.id, t.title, t.sport, te.status, te.joined FROM tournament_entries te "
                    "JOIN tournaments t ON t.id=te.tournament WHERE te.account=? ORDER BY te.joined",
                    (account_id,),
                ).fetchall()
            ]
            direct_messages = [
                dict(row)
                for row in connection.execute(
                    "SELECT id, body, created FROM messages WHERE sender=? ORDER BY id", (account_id,)
                ).fetchall()
            ]
            group_messages = [
                dict(row)
                for row in connection.execute(
                    "SELECT id, activity_id, kind, body, created FROM session_chat_messages WHERE sender=? ORDER BY id",
                    (account_id,),
                ).fetchall()
            ]
            tickets = [
                dict(row)
                for row in connection.execute(
                    "SELECT id, title, created, updated FROM tickets WHERE account=? ORDER BY id", (account_id,)
                ).fetchall()
            ]
            reports = [
                dict(row)
                for row in connection.execute(
                    "SELECT id, target_type, target_ref, reason, details, status, created_at, updated_at "
                    "FROM reports WHERE reporter_id=? ORDER BY id DESC",
                    (account_id,),
                ).fetchall()
            ]
            audit(connection, account_id, "account_data_exported")

        payload = {
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "account": {
                "code": user["account_code"],
                "email": email_row["email"] if email_row else None,
                "role": user["role"],
            },
            "profile": profile,
            "community_settings": {
                "discoverable": bool(settings_row["discoverable"]) if settings_row else True,
                "allow_messages": bool(settings_row["allow_messages"]) if settings_row else True,
            },
            "organized_activities": organized,
            "participations": participations,
            "waitlist": waitlist,
            "clubs": clubs,
            "tournaments": tournaments,
            "sent_direct_messages": direct_messages,
            "sent_group_messages": group_messages,
            "tickets": tickets,
            "reports": reports,
        }
        filename = f"synsport-data-{user['account_code'].lower()}.json"
        return Response(
            content=json.dumps(payload, ensure_ascii=False, indent=2),
            media_type="application/json",
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Cache-Control": "private, no-store",
                "X-Content-Type-Options": "nosniff",
            },
        )

    @routes.get("/api/account/sessions")
    def list_sessions(request: Request):
        current_digest = session_digest(request.cookies.get(COOKIE, ""))
        now = int(time.time())
        with db() as connection:
            user = authenticate(connection, request)
            rows = connection.execute(
                "SELECT digest, expires FROM sessions WHERE account=? AND expires>? ORDER BY expires DESC",
                (user["id"], now),
            ).fetchall()
            return {
                "sessions": [
                    {
                        "session_ref": row["digest"][:12],
                        "expires_at": iso_unix(row["expires"]),
                        "current": row["digest"] == current_digest,
                    }
                    for row in rows
                ]
            }

    @routes.delete("/api/account/sessions/others")
    def revoke_other_sessions(request: Request):
        auth_portal.require_auth_origin(request)
        current_digest = session_digest(request.cookies.get(COOKIE, ""))
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = authenticate(connection, request)
            removed = connection.execute(
                "DELETE FROM sessions WHERE account=? AND digest<>?", (user["id"], current_digest)
            ).rowcount
            audit(connection, user["id"], "sessions_revoked_others", detail=f"count={removed}")
            return {"revoked": removed}

    @routes.delete("/api/account/sessions/{session_ref}")
    def revoke_session(session_ref: str, request: Request):
        auth_portal.require_auth_origin(request)
        if len(session_ref) != 12 or not all(ch in "0123456789abcdef" for ch in session_ref):
            raise HTTPException(404, "Session not found.")
        current_digest = session_digest(request.cookies.get(COOKIE, ""))
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = authenticate(connection, request)
            row = connection.execute(
                "SELECT digest FROM sessions WHERE account=? AND substr(digest,1,12)=?",
                (user["id"], session_ref),
            ).fetchone()
            if not row:
                raise HTTPException(404, "Session not found.")
            if row["digest"] == current_digest:
                raise HTTPException(409, "Use Sign out to end your current session.")
            connection.execute("DELETE FROM sessions WHERE digest=?", (row["digest"],))
            audit(connection, user["id"], "session_revoked", target=session_ref)
            return {"revoked": True}

    @routes.post("/api/reports", status_code=201)
    def create_report(payload: ReportCreate, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            report_id = connection.execute(
                """INSERT INTO reports(reporter_id, target_type, target_ref, reason, details)
                   VALUES(?,?,?,?,?)""",
                (user["id"], payload.target_type, payload.target_ref, payload.reason, payload.details),
            ).lastrowid
            audit(
                connection,
                user["id"],
                "report_submitted",
                target=f"{payload.target_type}:{payload.target_ref}",
                detail=payload.reason,
            )
            return {"id": report_id, "status": "open"}

    @routes.get("/api/reports/mine")
    def my_reports(request: Request):
        with db() as connection:
            user = require_student(connection, request)
            rows = connection.execute(
                """SELECT id, target_type, target_ref, reason, details, status,
                          resolution_note, created_at, updated_at
                   FROM reports WHERE reporter_id=? ORDER BY id DESC LIMIT 50""",
                (user["id"],),
            ).fetchall()
            return {"reports": [dict(row) for row in rows]}

    return routes
