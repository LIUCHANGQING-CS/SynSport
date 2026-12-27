from datetime import datetime, timezone
import time
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, StringConstraints

from backend.accounts import auth_portal
from backend.accounts.security import audit, authenticate
from .community import alert

class ReportResolution(BaseModel):
    status: Literal["reviewed", "resolved", "dismissed"]
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""

class AdminCancelReason(BaseModel):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]

def require_admin(connection, request: Request):
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        auth_portal.require_auth_origin(request)
    user = authenticate(connection, request)
    if user["role"] != "admin":
        raise HTTPException(403, "Administrator access required.")
    return user

def iso_unix(timestamp: int) -> str:
    return datetime.fromtimestamp(timestamp, timezone.utc).isoformat()

def router(db):
    routes = APIRouter(prefix="/api/admin", tags=["Administration"])

    @routes.get("/overview")
    def overview(request: Request):
        now = int(time.time())
        with db() as connection:
            require_admin(connection, request)
            return {
                "users": connection.execute("SELECT COUNT(*) FROM accounts").fetchone()[0],
                "verified_emails": connection.execute("SELECT COUNT(*) FROM verified_emails").fetchone()[0],
                "active_sessions": connection.execute(
                    "SELECT COUNT(*) FROM sessions WHERE expires>?", (now,)
                ).fetchone()[0],
                "activities": connection.execute("SELECT COUNT(*) FROM activities").fetchone()[0],
                "published_activities": connection.execute(
                    "SELECT COUNT(*) FROM activities WHERE status='published'"
                ).fetchone()[0],
                "clubs": connection.execute("SELECT COUNT(*) FROM clubs").fetchone()[0],
                "tournaments": connection.execute("SELECT COUNT(*) FROM tournaments").fetchone()[0],
                "open_reports": connection.execute(
                    "SELECT COUNT(*) FROM reports WHERE status='open'"
                ).fetchone()[0],
                "tickets": connection.execute("SELECT COUNT(*) FROM tickets").fetchone()[0],
            }

    @routes.get("/users")
    def list_users(request: Request, q: Annotated[str, Query(max_length=120)] = ""):
        now = int(time.time())
        with db() as connection:
            require_admin(connection, request)
            needle = q.strip()
            params: list = [now]
            where = ""
            if needle:
                where = (
                    "WHERE instr(lower(n.code), lower(?))>0 "
                    "OR instr(lower(coalesce(v.email,'')), lower(?))>0 "
                    "OR instr(lower(coalesce(p.display_name,'')), lower(?))>0"
                )
                params.extend([needle, needle, needle])
            rows = connection.execute(
                f"""SELECT a.id, n.code AS account_code, a.role, v.email, p.display_name,
                           coalesce(p.visibility,'none') AS visibility,
                           (SELECT COUNT(*) FROM activities act WHERE act.organizer=a.id) AS organized_count,
                           (SELECT COUNT(*) FROM participants pt WHERE pt.account_id=a.id) AS joined_count,
                           (SELECT COUNT(*) FROM sessions s WHERE s.account=a.id AND s.expires>?) AS active_sessions
                    FROM accounts a
                    JOIN account_numbers n ON n.account_id=a.id
                    LEFT JOIN verified_emails v ON v.account=a.id
                    LEFT JOIN profiles p ON p.account_id=a.id
                    {where}
                    ORDER BY a.id DESC LIMIT 200""",
                params,
            ).fetchall()
            return {"users": [dict(row) for row in rows]}

    @routes.get("/activities")
    def list_activities(
        request: Request,
        status: Literal["draft", "published", "cancelled"] | None = None,
        q: Annotated[str, Query(max_length=120)] = "",
    ):
        with db() as connection:
            require_admin(connection, request)
            conditions = []
            params: list = []
            if status:
                conditions.append("a.status=?")
                params.append(status)
            if q.strip():
                conditions.append("(instr(lower(a.title),lower(?))>0 OR instr(lower(a.venue),lower(?))>0)")
                params.extend([q.strip(), q.strip()])
            where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
            rows = connection.execute(
                f"""SELECT a.id, a.title, a.sport, a.skill, a.venue, a.starts_at, a.ends_at,
                           a.capacity, a.status, n.code AS organizer_code,
                           (SELECT COUNT(*) FROM participants p WHERE p.activity_id=a.id) AS participant_count
                    FROM activities a
                    JOIN account_numbers n ON n.account_id=a.organizer
                    {where}
                    ORDER BY a.starts_at DESC, a.id DESC LIMIT 200""",
                params,
            ).fetchall()
            return {
                "activities": [
                    {**dict(row), "starts_at": iso_unix(row["starts_at"]), "ends_at": iso_unix(row["ends_at"])}
                    for row in rows
                ]
            }

    @routes.post("/activities/{activity_id}/cancel")
    def cancel_activity(activity_id: int, payload: AdminCancelReason, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            admin = require_admin(connection, request)
            activity = connection.execute(
                "SELECT id, title, organizer, status FROM activities WHERE id=?", (activity_id,)
            ).fetchone()
            if not activity:
                raise HTTPException(404, "Sports session not found.")
            if activity["status"] == "cancelled":
                raise HTTPException(409, "This session is already cancelled.")
            connection.execute("UPDATE activities SET status='cancelled' WHERE id=?", (activity_id,))
            affected = connection.execute(
                "SELECT organizer FROM activities WHERE id=? "
                "UNION SELECT account_id FROM participants WHERE activity_id=? "
                "UNION SELECT account_id FROM activity_waitlist WHERE activity_id=?",
                (activity_id, activity_id, activity_id),
            ).fetchall()
            for member in affected:
                alert(
                    connection,
                    member[0],
                    "session-cancelled",
                    f"Session cancelled by admin: {activity['title']}.",
                    "/sports?view=discover",
                )
            connection.execute("DELETE FROM activity_waitlist WHERE activity_id=?", (activity_id,))
            audit(connection, admin["id"], "admin_activity_cancelled", target=activity_id, detail=payload.reason)
            return {"cancelled": True}

    @routes.get("/reports")
    def list_reports(
        request: Request,
        status: Literal["open", "reviewed", "resolved", "dismissed"] | None = None,
    ):
        with db() as connection:
            require_admin(connection, request)
            where = "WHERE r.status=?" if status else ""
            params = (status,) if status else ()
            rows = connection.execute(
                f"""SELECT r.id, r.target_type, r.target_ref, r.reason, r.details, r.status,
                           r.resolution_note, r.created_at, r.updated_at,
                           n.code AS reporter_code
                    FROM reports r
                    JOIN account_numbers n ON n.account_id=r.reporter_id
                    {where}
                    ORDER BY CASE WHEN r.status='open' THEN 0 ELSE 1 END, r.id DESC LIMIT 200""",
                params,
            ).fetchall()
            return {"reports": [dict(row) for row in rows]}

    @routes.post("/reports/{report_id}/resolve")
    def resolve_report(report_id: int, payload: ReportResolution, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            admin = require_admin(connection, request)
            row = connection.execute(
                "SELECT id, reporter_id, target_type, target_ref FROM reports WHERE id=?", (report_id,)
            ).fetchone()
            if not row:
                raise HTTPException(404, "Report not found.")
            connection.execute(
                """UPDATE reports
                   SET status=?, resolution_note=?, resolved_by=?, updated_at=CURRENT_TIMESTAMP
                   WHERE id=?""",
                (payload.status, payload.note, admin["id"], report_id),
            )
            alert(
                connection,
                row["reporter_id"],
                "report-update",
                f"Your report #{report_id} ({row['target_type']} {row['target_ref']}) was marked {payload.status}.",
                "/settings",
            )
            audit(connection, admin["id"], "admin_report_updated", target=report_id, detail=payload.status)
            return {"status": payload.status}

    @routes.get("/audit")
    def list_audit(
        request: Request,
        event: Annotated[str, Query(max_length=80)] = "",
        limit: Annotated[int, Query(ge=1, le=200)] = 100,
    ):
        with db() as connection:
            require_admin(connection, request)
            where = "WHERE instr(lower(a.event), lower(?))>0" if event.strip() else ""
            params = (event.strip(), limit) if event.strip() else (limit,)
            rows = connection.execute(
                f"""SELECT a.id, a.actor, n.code AS actor_code, a.event, a.target, a.detail, a.created
                    FROM audit a
                    LEFT JOIN account_numbers n ON n.account_id=a.actor
                    {where}
                    ORDER BY a.id DESC LIMIT ?""",
                params,
            ).fetchall()
            return {"events": [dict(row) for row in rows]}

    return routes
