import asyncio
from datetime import date, datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import AwareDatetime, BaseModel, Field, StringConstraints
from typing import Annotated

from .auth import require_student
from .profile import Skill, Sport, read_profile

SCHEMA = """
CREATE TABLE IF NOT EXISTS member_settings (
  account INTEGER PRIMARY KEY REFERENCES accounts(id),
  discoverable INTEGER NOT NULL DEFAULT 1 CHECK(discoverable IN (0,1)),
  allow_messages INTEGER NOT NULL DEFAULT 1 CHECK(allow_messages IN (0,1))
);
CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY,
  sender INTEGER NOT NULL REFERENCES accounts(id),
  recipient INTEGER NOT NULL REFERENCES accounts(id),
  body TEXT NOT NULL,
  created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  read_at TEXT
);
CREATE INDEX IF NOT EXISTS messages_pair ON messages(sender,recipient,id);
CREATE TABLE IF NOT EXISTS alerts (
  id INTEGER PRIMARY KEY,
  account INTEGER NOT NULL REFERENCES accounts(id),
  kind TEXT NOT NULL,
  text TEXT NOT NULL,
  href TEXT NOT NULL,
  created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  read_at TEXT
);
CREATE INDEX IF NOT EXISTS alerts_account ON alerts(account,id DESC);
CREATE TABLE IF NOT EXISTS clubs (
  id INTEGER PRIMARY KEY,
  owner INTEGER NOT NULL REFERENCES accounts(id),
  name TEXT NOT NULL,
  sport TEXT NOT NULL,
  description TEXT NOT NULL,
  created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS club_members (
  club INTEGER NOT NULL REFERENCES clubs(id), account INTEGER NOT NULL REFERENCES accounts(id),
  joined TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(club,account)
);
CREATE TABLE IF NOT EXISTS tournaments (
  id INTEGER PRIMARY KEY,
  owner INTEGER NOT NULL REFERENCES accounts(id),
  title TEXT NOT NULL, sport TEXT NOT NULL, venue TEXT NOT NULL,
  starts_at INTEGER NOT NULL, capacity INTEGER NOT NULL CHECK(capacity BETWEEN 2 AND 200),
  description TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','cancelled')),
  created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS tournament_entries (
  tournament INTEGER NOT NULL REFERENCES tournaments(id), account INTEGER NOT NULL REFERENCES accounts(id),
  joined TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(tournament,account)
);
"""

Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]

class Settings(BaseModel):
    discoverable: bool = True
    allow_messages: bool = True

class Message(BaseModel):
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    client_nonce: Annotated[str, StringConstraints(min_length=16, max_length=80, pattern=r"^[A-Za-z0-9_-]+$")] | None = None

def migrate_messages(connection):
    for table in ("messages", "session_chat_messages"):
        columns = {row["name"] for row in connection.execute(f"PRAGMA table_info({table})")}
        if "client_nonce" not in columns:
            connection.execute(f"ALTER TABLE {table} ADD COLUMN client_nonce TEXT")
        connection.execute(f"CREATE UNIQUE INDEX IF NOT EXISTS {table}_nonce ON {table}(sender,client_nonce) WHERE client_nonce IS NOT NULL")
    group_columns = {row["name"] for row in connection.execute("PRAGMA table_info(session_chat_messages)")}
    if "kind" not in group_columns:
        connection.execute("ALTER TABLE session_chat_messages ADD COLUMN kind TEXT NOT NULL DEFAULT 'message'")

def check_message_rate(connection, sender):
    sent = connection.execute("""SELECT count(*) FROM (
        SELECT id FROM messages WHERE sender=? AND created>=datetime('now','-1 minute')
        UNION ALL
        SELECT id FROM session_chat_messages WHERE sender=? AND created>=datetime('now','-1 minute')
    )""", (sender, sender)).fetchone()[0]
    if sent >= 30:
        raise HTTPException(429, "Message limit reached. Try again shortly.")

class Club(BaseModel):
    name: Short
    sport: Sport
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""

class Tournament(BaseModel):
    title: Short
    sport: Sport
    venue: Short
    starts_at: AwareDatetime
    capacity: int = Field(ge=2, le=200)
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""
    ends_at: AwareDatetime | None = None
    registration_deadline: AwareDatetime | None = None
    rules: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""
    approval_required: bool = False
    published: bool = True

class TournamentDecision(BaseModel):
    approved: bool

class TournamentAnnouncement(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]

def migrate_tournaments(connection):
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(tournaments)")}
    additions = {
        "ends_at": "INTEGER",
        "registration_deadline": "INTEGER",
        "rules": "TEXT NOT NULL DEFAULT ''",
        "approval_required": "INTEGER NOT NULL DEFAULT 0 CHECK(approval_required IN (0,1))",
        "publication": "TEXT NOT NULL DEFAULT 'published' CHECK(publication IN ('draft','published'))",
    }
    for name, declaration in additions.items():
        if name not in columns:
            connection.execute(f"ALTER TABLE tournaments ADD COLUMN {name} {declaration}")
    entry_columns = {row["name"] for row in connection.execute("PRAGMA table_info(tournament_entries)")}
    if "status" not in entry_columns:
        connection.execute("ALTER TABLE tournament_entries ADD COLUMN status TEXT NOT NULL DEFAULT 'approved' CHECK(status IN ('pending','approved','rejected'))")
    connection.execute("CREATE INDEX IF NOT EXISTS tournaments_discovery ON tournaments(publication,status,starts_at,id)")
    connection.execute("CREATE INDEX IF NOT EXISTS tournament_entries_status ON tournament_entries(tournament,status,account)")

def tournament_phase(row, now):
    if row["status"] == "cancelled":
        return "cancelled"
    if row["publication"] == "draft":
        return "draft"
    if row["ends_at"] is not None and row["ends_at"] <= now:
        return "completed"
    if row["starts_at"] <= now:
        return "ongoing" if row["ends_at"] is not None else "completed"
    return "upcoming"

def tournament_response(row, now):
    result = dict(row)
    result["starts_at"] = iso(row["starts_at"])
    result["ends_at"] = iso(row["ends_at"]) if row["ends_at"] is not None else None
    result["registration_deadline"] = iso(row["registration_deadline"]) if row["registration_deadline"] is not None else None
    result["owned"] = bool(row["owned"])
    result["joined"] = row["my_registration"] == "approved"
    result["my_registration"] = row["my_registration"] or None
    result["approval_required"] = bool(row["approval_required"])
    result["phase"] = tournament_phase(row, now)
    result["registration_status"] = ("closed" if result["phase"] != "upcoming" or (row["registration_deadline"] is not None and row["registration_deadline"] <= now)
                                     else "full" if row["entries"] >= row["capacity"] else "open")
    return result

def iso(timestamp):
    return datetime.fromtimestamp(timestamp, timezone.utc).isoformat()

def person(connection, account):
    row = connection.execute("SELECT code FROM account_numbers WHERE account_id=?", (account,)).fetchone()
    profile = read_profile(connection, account, own=False)
    return {"account_code": row["code"], "display_name": profile["display_name"] if profile else None,
            "avatar_url": profile["avatar_url"] if profile else None}

def alert(connection, account, kind, text, href):
    connection.execute("INSERT INTO alerts(account,kind,text,href) VALUES(?,?,?,?)", (account, kind, text, href))

def settings(connection, account):
    row = connection.execute("SELECT discoverable,allow_messages FROM member_settings WHERE account=?", (account,)).fetchone()
    return {"discoverable": bool(row["discoverable"]) if row else True,
            "allow_messages": bool(row["allow_messages"]) if row else True}

def require_message_target(connection, sender, recipient):
    if sender == recipient:
        raise HTTPException(404, "Member not available for messaging.")
    preference = settings(connection, recipient)
    if not preference["allow_messages"]:
        raise HTTPException(403, "This member is not receiving messages.")
    has_history = connection.execute("SELECT 1 FROM messages WHERE (sender=? AND recipient=?) OR (sender=? AND recipient=?) LIMIT 1",
                                     (sender, recipient, recipient, sender)).fetchone()
    if not has_history and (not preference["discoverable"] or not read_profile(connection, recipient, own=False)):
        raise HTTPException(404, "Member not available for messaging.")

def router(db):
    routes = APIRouter(prefix="/api/community", tags=["Community"])

    @routes.get("/settings")
    def get_settings(request: Request):
        with db() as connection:
            user = require_student(connection, request)
            return settings(connection, user["id"])

    @routes.put("/settings")
    def put_settings(payload: Settings, request: Request):
        with db() as connection:
            user = require_student(connection, request)
            connection.execute("""INSERT INTO member_settings(account,discoverable,allow_messages) VALUES(?,?,?)
                ON CONFLICT(account) DO UPDATE SET discoverable=excluded.discoverable,
                allow_messages=excluded.allow_messages""", (user["id"], payload.discoverable, payload.allow_messages))
            return settings(connection, user["id"])

    @routes.get("/partners")
    def partners(request: Request, sport: Sport | None = None, q: str = Query(default="", max_length=80),
                 skill: Skill | None = None, weekday: int | None = Query(default=None, ge=0, le=6),
                 period: Literal["morning", "afternoon", "evening"] | None = None,
                 available_only: bool = False):
        with db() as connection:
            user = require_student(connection, request)
            conditions = ["a.id<>?"]
            values: list = [user["id"]]
            if sport:
                conditions.append("p.visibility='members' AND coalesce(s.discoverable,1)=1")
                conditions.append("EXISTS(SELECT 1 FROM sports sp WHERE sp.account_id=a.id AND sp.sport=?)")
                values.append(sport)
            if skill:
                if not sport:
                    conditions.append("p.visibility='members' AND coalesce(s.discoverable,1)=1")
                conditions.append("EXISTS(SELECT 1 FROM sports sp WHERE sp.account_id=a.id AND sp.skill=?" +
                                  (" AND sp.sport=?" if sport else "") + ")")
                values.extend([skill, sport] if sport else [skill])
            if q.strip():
                conditions.append("(instr(lower(CASE WHEN p.visibility='members' AND coalesce(s.discoverable,1)=1 THEN p.display_name ELSE '' END),lower(?))>0 OR instr(lower(n.code),lower(?))>0)")
                values.extend([q.strip(), q.strip()])
            rows = connection.execute("SELECT a.id AS account_id,n.code,coalesce(s.discoverable,1) AS discoverable FROM accounts a "
                                      "JOIN verified_emails v ON v.account=a.id JOIN account_numbers n ON n.account_id=a.id "
                                      "LEFT JOIN profiles p ON p.account_id=a.id LEFT JOIN member_settings s ON s.account=a.id WHERE " + " AND ".join(conditions) +
                                      " ORDER BY n.number", values).fetchall()
            people = []
            own_slots = connection.execute("SELECT weekday,start,end FROM availability WHERE account_id=?", (user["id"],)).fetchall()
            periods = {"morning": ("00:00", "12:00"), "afternoon": ("12:00", "18:00"), "evening": ("18:00", "24:00")}
            for row in rows:
                profile = read_profile(connection, row["account_id"], own=False) if row["discoverable"] else None
                public_profile = profile is not None
                if profile is None:
                    profile = {"display_name": "Private member", "avatar_url": None, "preferences": [],
                               "availability": [], "share_availability": False}
                else:
                    profile.pop("contact_email", None)
                    profile.pop("contact_phone", None)
                slots = profile["availability"]
                visible_slots = [slot for slot in slots if (weekday is None or slot["weekday"] == weekday)
                                 and (period is None or (slot["start"] < periods[period][1] and slot["end"] > periods[period][0]))]
                if (weekday is not None or period is not None) and not visible_slots:
                    continue
                overlap = any(mine["weekday"] == theirs["weekday"] and mine["start"] < theirs["end"]
                              and mine["end"] > theirs["start"] for mine in own_slots for theirs in visible_slots)
                if available_only and not overlap:
                    continue
                people.append({"account_code": row["code"], "profile": profile,
                               "profile_visible": public_profile,
                               "can_message": public_profile and settings(connection, row["account_id"])["allow_messages"],
                               "availability_overlap": overlap, "match": None})
            return {"people": people}

    @routes.get("/messages")
    def conversations(request: Request):
        with db() as connection:
            user = require_student(connection, request)
            rows = connection.execute("""
                SELECT DISTINCT CASE WHEN sender=? THEN recipient ELSE sender END AS other
                FROM messages WHERE sender=? OR recipient=?
            """, (user["id"], user["id"], user["id"])).fetchall()
            result = []
            for row in rows:
                other = row["other"]
                last = connection.execute("SELECT body,created FROM messages WHERE (sender=? AND recipient=?) OR (sender=? AND recipient=?) ORDER BY id DESC LIMIT 1",
                                          (user["id"], other, other, user["id"])).fetchone()
                unread = connection.execute("SELECT count(*) FROM messages WHERE sender=? AND recipient=? AND read_at IS NULL",
                                            (other, user["id"])).fetchone()[0]
                result.append({"person": person(connection, other), "last": dict(last) if last else None,
                               "unread": unread})
            result.sort(key=lambda item: item["last"]["created"], reverse=True)
            return {"conversations": result}

    @routes.get("/message-events")
    async def message_events(request: Request):
        with db() as connection:
            require_student(connection, request)

        async def updates():
            while not await request.is_disconnected():
                with db() as connection:
                    try:
                        require_student(connection, request)
                    except HTTPException:
                        break
                yield "data: {}\n\n"
                await asyncio.sleep(3)

        return StreamingResponse(updates(), media_type="text/event-stream", headers={
            "Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no",
        })

    @routes.get("/messages/{account_code}")
    def thread(account_code: str, request: Request, before_id: int | None = Query(default=None, gt=0)):
        with db() as connection:
            user = require_student(connection, request)
            target = connection.execute("SELECT account_id FROM account_numbers WHERE code=?", (account_code,)).fetchone()
            if not target:
                raise HTTPException(404, "Conversation not found.")
            has_history = connection.execute("SELECT 1 FROM messages WHERE (sender=? AND recipient=?) OR (sender=? AND recipient=?) LIMIT 1",
                                             (user["id"], target["account_id"], target["account_id"], user["id"])).fetchone()
            if not has_history:
                require_message_target(connection, user["id"], target["account_id"])
            rows = connection.execute("SELECT id,sender,body,created FROM messages WHERE ((sender=? AND recipient=?) OR (sender=? AND recipient=?)) "
                                      + ("AND id<? " if before_id else "") + "ORDER BY id DESC LIMIT 51",
                                      (user["id"], target["account_id"], target["account_id"], user["id"], *([before_id] if before_id else []))).fetchall()
            connection.execute("UPDATE messages SET read_at=CURRENT_TIMESTAMP WHERE sender=? AND recipient=? AND read_at IS NULL",
                               (target["account_id"], user["id"]))
            connection.execute("UPDATE alerts SET read_at=CURRENT_TIMESTAMP WHERE account=? AND kind='message' AND href=? AND read_at IS NULL",
                               (user["id"], "/messages?with=" + account_code))
            return {"person": person(connection, target["account_id"]), "has_more": len(rows) > 50,
                    "messages": [{"id": row["id"], "body": row["body"], "created": row["created"], "mine": row["sender"] == user["id"]} for row in reversed(rows[:50])]}

    @routes.post("/messages/{account_code}", status_code=201)
    def send_message(account_code: str, payload: Message, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            target = connection.execute("SELECT account_id FROM account_numbers WHERE code=?", (account_code,)).fetchone()
            if not target:
                raise HTTPException(404, "Conversation not found.")
            require_message_target(connection, user["id"], target["account_id"])
            if payload.client_nonce:
                existing = connection.execute("SELECT id,recipient,body FROM messages WHERE sender=? AND client_nonce=?",
                                              (user["id"], payload.client_nonce)).fetchone()
                if existing:
                    if existing["recipient"] != target["account_id"] or existing["body"] != payload.body:
                        raise HTTPException(409, "Message request ID was already used.")
                    return {"id": existing["id"]}
            check_message_rate(connection, user["id"])
            message_id = connection.execute("INSERT INTO messages(sender,recipient,body,client_nonce) VALUES(?,?,?,?)",
                                            (user["id"], target["account_id"], payload.body, payload.client_nonce)).lastrowid
            alert(connection, target["account_id"], "message", f"New message from {user['account_code']}.", "/messages?with=" + user["account_code"])
            return {"id": message_id}

    @routes.get("/notifications")
    def notifications(request: Request):
        with db() as connection:
            user = require_student(connection, request)
            rows = connection.execute("SELECT id,kind,text,href,created,read_at FROM alerts WHERE account=? ORDER BY id DESC LIMIT 100", (user["id"],)).fetchall()
            return {"notifications": [dict(row) for row in rows]}

    @routes.post("/notifications/{alert_id}/read")
    def read_alert(alert_id: int, request: Request):
        with db() as connection:
            user = require_student(connection, request)
            result = connection.execute("UPDATE alerts SET read_at=CURRENT_TIMESTAMP WHERE id=? AND account=?", (alert_id, user["id"]))
            if not result.rowcount:
                raise HTTPException(404, "Notification not found.")
            return {"read": True}

    @routes.get("/facilities")
    def facilities(request: Request, q: str = Query(default="", max_length=120), sport: Sport | None = None,
                   day: date | None = None):
        with db() as connection:
            require_student(connection, request)
            now = int(datetime.now(timezone.utc).timestamp())
            conditions = ["a.status='published'", "a.starts_at>=?"]
            values: list = [now]
            if q.strip():
                conditions.append("(instr(lower(a.venue),lower(?))>0 OR instr(lower(a.location),lower(?))>0)")
                values.extend([q.strip(), q.strip()])
            if sport:
                conditions.append("a.sport=?")
                values.append(sport)
            if day:
                conditions.append("date(a.starts_at,'unixepoch','+8 hours')=?")
                values.append(day.isoformat())
            rows = connection.execute("""SELECT a.id,a.title,a.sport,a.venue,a.location,a.starts_at,a.booking,a.capacity,
                (SELECT COUNT(*) FROM participants p WHERE p.activity_id=a.id) AS participant_count
                FROM activities a WHERE """ + " AND ".join(conditions) + " ORDER BY a.starts_at,a.id LIMIT 500", values).fetchall()
            facilities_by_key = {}
            for row in rows:
                key = (row["venue"].casefold(), row["location"].casefold())
                if key not in facilities_by_key:
                    facilities_by_key[key] = {"venue": row["venue"], "location": row["location"],
                                              "session_count": 0, "next_at": iso(row["starts_at"]),
                                              "sports": [], "sessions": []}
                facility = facilities_by_key[key]
                facility["session_count"] += 1
                if row["sport"] not in facility["sports"]:
                    facility["sports"].append(row["sport"])
                facility["sessions"].append({"id": row["id"], "title": row["title"], "sport": row["sport"],
                                             "starts_at": iso(row["starts_at"]), "booking": row["booking"],
                                             "participant_count": row["participant_count"], "capacity": row["capacity"]})
            return {"facilities": list(facilities_by_key.values())}

    @routes.get("/calendar")
    def calendar(request: Request):
        with db() as connection:
            user = require_student(connection, request)
            rows = connection.execute("SELECT DISTINCT a.id,a.title,a.sport,a.venue,a.starts_at,a.ends_at,a.status,"
                                      "CASE WHEN a.organizer=? THEN 'organizer' ELSE 'participant' END AS relation "
                                      "FROM activities a LEFT JOIN participants p ON p.activity_id=a.id AND p.account_id=? "
                                      "WHERE a.organizer=? OR p.account_id=? ORDER BY a.starts_at DESC LIMIT 200",
                                      (user["id"], user["id"], user["id"], user["id"])).fetchall()
            return {"sessions": [{**dict(row), "starts_at": iso(row["starts_at"]), "ends_at": iso(row["ends_at"])} for row in rows]}

    @routes.get("/history")
    def history(request: Request):
        with db() as connection:
            user = require_student(connection, request)
            now = int(datetime.now(timezone.utc).timestamp())
            rows = connection.execute("""
                SELECT DISTINCT a.id,a.title,a.sport,a.venue,a.starts_at,a.status,
                    CASE WHEN a.organizer=? THEN 'organizer' ELSE 'participant' END AS relation,
                    CASE WHEN a.organizer=? THEN NULL ELSE COALESCE(att.status,'pending') END AS attendance,
                    CASE WHEN a.organizer=? THEN NULL ELSE COALESCE(att.dispute_status,'none') END AS dispute_status
                FROM activities a
                LEFT JOIN participants p ON p.activity_id=a.id AND p.account_id=?
                LEFT JOIN attendance_records att ON att.activity_id=a.id AND att.account_id=?
                WHERE (a.organizer=? OR p.account_id=?) AND a.ends_at<?
                ORDER BY a.starts_at DESC LIMIT 100
            """, (user["id"], user["id"], user["id"], user["id"], user["id"], user["id"], user["id"], now)).fetchall()
            return {"sessions": [{**dict(row), "starts_at": iso(row["starts_at"])} for row in rows]}

    @routes.get("/statistics")
    def statistics(request: Request):
        with db() as connection:
            user = require_student(connection, request)
            now = int(datetime.now(timezone.utc).timestamp())
            counts = connection.execute("SELECT COUNT(*) AS organized, SUM(status='published' AND starts_at>=?) AS upcoming, "
                                        "COUNT(DISTINCT sport) AS sports FROM activities WHERE organizer=?", (now, user["id"])).fetchone()
            attendance = connection.execute("""
                SELECT COUNT(*) AS completed,
                    SUM(CASE WHEN r.status='present' AND r.dispute_status!='open' THEN 1 ELSE 0 END) AS attended,
                    SUM(CASE WHEN r.status='absent' AND r.dispute_status!='open' THEN 1 ELSE 0 END) AS absent,
                    SUM(CASE WHEN r.dispute_status='open' THEN 1 ELSE 0 END) AS disputed,
                    SUM(CASE WHEN r.status IS NULL THEN 1 ELSE 0 END) AS pending
                FROM participants p JOIN activities a ON a.id=p.activity_id
                LEFT JOIN attendance_records r ON r.activity_id=p.activity_id AND r.account_id=p.account_id
                WHERE p.account_id=? AND a.ends_at<? AND a.status='published'
            """, (user["id"], now)).fetchone()
            joined = connection.execute("SELECT COUNT(*) FROM participants WHERE account_id=?", (user["id"],)).fetchone()[0]
            waitlisted = connection.execute("SELECT COUNT(*) FROM activity_waitlist WHERE account_id=?", (user["id"],)).fetchone()[0]
            organized_attendance = connection.execute("""
                SELECT COUNT(*) AS recorded FROM attendance_records r JOIN activities a ON a.id=r.activity_id
                WHERE a.organizer=? AND a.status='published' AND a.ends_at<?
            """, (user["id"], now)).fetchone()["recorded"]
            return {"organized": counts["organized"], "upcoming": counts["upcoming"] or 0,
                    "sports": counts["sports"], "joined": joined, "waitlisted": waitlisted,
                    "attended": attendance["attended"] or 0, "absent": attendance["absent"] or 0,
                    "disputed": attendance["disputed"] or 0, "pending": attendance["pending"] or 0,
                    "completed": attendance["completed"] or 0, "organized_attendance": organized_attendance}

    @routes.get("/achievements")
    def achievements(request: Request):
        with db() as connection:
            user = require_student(connection, request)
            profile = connection.execute("SELECT 1 FROM profiles WHERE account_id=?", (user["id"],)).fetchone()
            organized = connection.execute("SELECT COUNT(*) FROM activities WHERE organizer=? AND status='published'", (user["id"],)).fetchone()[0]
            attended = connection.execute("""
                SELECT COUNT(*) FROM attendance_records r JOIN activities a ON a.id=r.activity_id
                WHERE r.account_id=? AND r.status='present' AND r.dispute_status!='open'
                    AND a.ends_at<? AND a.status='published'
            """, (user["id"], int(datetime.now(timezone.utc).timestamp()))).fetchone()[0]
            return {"achievements": [
                {"name": "Ready to play", "description": "Create a sports profile.", "earned": bool(profile), "progress": int(bool(profile)), "target": 1},
                {"name": "Game organiser", "description": "Publish your first session.", "earned": organized >= 1, "progress": min(organized, 1), "target": 1},
                {"name": "Regular organiser", "description": "Publish five sessions.", "earned": organized >= 5, "progress": min(organized, 5), "target": 5},
                {"name": "Played together", "description": "Be marked present at a completed session.", "earned": attended >= 1, "progress": min(attended, 1), "target": 1},
                {"name": "Regular player", "description": "Be marked present at five completed sessions.", "earned": attended >= 5, "progress": min(attended, 5), "target": 5},
            ]}

    @routes.get("/clubs")
    def clubs(request: Request):
        with db() as connection:
            user = require_student(connection, request)
            rows = connection.execute("SELECT c.*,n.code AS owner_code,(SELECT COUNT(*) FROM club_members WHERE club=c.id) AS members,"
                                      "EXISTS(SELECT 1 FROM club_members WHERE club=c.id AND account=?) AS joined "
                                      "FROM clubs c JOIN account_numbers n ON n.account_id=c.owner ORDER BY c.id DESC LIMIT 100", (user["id"],)).fetchall()
            return {"clubs": [{**dict(row), "owned": row["owner"] == user["id"]} for row in rows]}

    @routes.get("/clubs/{club_id}")
    def club_details(club_id: int, request: Request):
        with db() as connection:
            user = require_student(connection, request)
            club = connection.execute("SELECT c.id,c.owner,c.name,c.sport,c.description,n.code AS owner_code "
                                      "FROM clubs c JOIN account_numbers n ON n.account_id=c.owner WHERE c.id=?", (club_id,)).fetchone()
            if not club:
                raise HTTPException(404, "Club not found.")
            members = connection.execute("SELECT n.code FROM club_members m JOIN account_numbers n ON n.account_id=m.account "
                                         "WHERE m.club=? ORDER BY m.joined,n.number", (club_id,)).fetchall()
            return {"id": club["id"], "name": club["name"], "sport": club["sport"],
                    "description": club["description"], "owner_code": club["owner_code"],
                    "owned": club["owner"] == user["id"], "joined": any(member["code"] == user["account_code"] for member in members),
                    "members": len(members), "member_codes": [member["code"] for member in members]}

    @routes.post("/clubs", status_code=201)
    def create_club(payload: Club, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            if connection.execute("SELECT 1 FROM clubs WHERE lower(name)=lower(?) AND sport=? LIMIT 1",
                                  (payload.name, payload.sport)).fetchone():
                raise HTTPException(409, "A club with this name and sport already exists.")
            club_id = connection.execute("INSERT INTO clubs(owner,name,sport,description) VALUES(?,?,?,?)",
                                         (user["id"], payload.name, payload.sport, payload.description)).lastrowid
            connection.execute("INSERT INTO club_members(club,account) VALUES(?,?)", (club_id, user["id"]))
            return {"id": club_id}

    @routes.put("/clubs/{club_id}")
    def update_club(club_id: int, payload: Club, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            if connection.execute("SELECT 1 FROM clubs WHERE lower(name)=lower(?) AND sport=? AND id<>? LIMIT 1",
                                  (payload.name, payload.sport, club_id)).fetchone():
                raise HTTPException(409, "A club with this name and sport already exists.")
            result = connection.execute("UPDATE clubs SET name=?,sport=?,description=? WHERE id=? AND owner=?",
                                        (payload.name, payload.sport, payload.description, club_id, user["id"]))
            if not result.rowcount:
                raise HTTPException(404, "Club not found.")
            return {"updated": True}

    @routes.delete("/clubs/{club_id}")
    def delete_club(club_id: int, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            club = connection.execute("SELECT name FROM clubs WHERE id=? AND owner=?", (club_id, user["id"])).fetchone()
            if not club:
                raise HTTPException(404, "Club not found.")
            members = connection.execute("SELECT account FROM club_members WHERE club=? AND account<>?", (club_id, user["id"])).fetchall()
            connection.execute("DELETE FROM club_members WHERE club=?", (club_id,))
            connection.execute("DELETE FROM clubs WHERE id=?", (club_id,))
            for member in members:
                alert(connection, member["account"], "club", f"{club['name']} was closed by its organiser.", "/clubs")
            return {"deleted": True}

    @routes.post("/clubs/{club_id}/join")
    def join_club(club_id: int, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            club = connection.execute("SELECT owner FROM clubs WHERE id=?", (club_id,)).fetchone()
            if not club:
                raise HTTPException(404, "Club not found.")
            if connection.execute("SELECT 1 FROM club_members WHERE club=? AND account=?", (club_id, user["id"])).fetchone():
                raise HTTPException(409, "You already belong to this club.")
            connection.execute("INSERT INTO club_members(club,account) VALUES(?,?)", (club_id, user["id"]))
            alert(connection, club["owner"], "club", f"{user['account_code']} joined your sports club.", "/clubs")
            return {"joined": True}

    @routes.delete("/clubs/{club_id}/join")
    def leave_club(club_id: int, request: Request):
        with db() as connection:
            user = require_student(connection, request)
            club = connection.execute("SELECT owner FROM clubs WHERE id=?", (club_id,)).fetchone()
            if not club:
                raise HTTPException(404, "Club not found.")
            if club["owner"] == user["id"]:
                raise HTTPException(409, "Club owners cannot leave their club.")
            connection.execute("DELETE FROM club_members WHERE club=? AND account=?", (club_id, user["id"]))
            return {"joined": False}

    def tournament_row(connection, tournament_id, account):
        return connection.execute("""SELECT t.*,n.code AS owner_code,
            (SELECT COUNT(*) FROM tournament_entries e WHERE e.tournament=t.id AND e.status='approved') AS entries,
            (SELECT COUNT(*) FROM tournament_entries e WHERE e.tournament=t.id AND e.status='pending') AS pending,
            (SELECT COUNT(*) FROM tournament_entries e WHERE e.tournament=t.id) AS registrations_total,
            (SELECT e.status FROM tournament_entries e WHERE e.tournament=t.id AND e.account=?) AS my_registration,
            (t.owner=?) AS owned
            FROM tournaments t JOIN account_numbers n ON n.account_id=t.owner WHERE t.id=?""",
            (account, account, tournament_id)).fetchone()

    def validate_schedule(payload, *, require_future=True):
        now = int(datetime.now(timezone.utc).timestamp())
        start = int(payload.starts_at.timestamp())
        end = int(payload.ends_at.timestamp()) if payload.ends_at else None
        deadline = int(payload.registration_deadline.timestamp()) if payload.registration_deadline else None
        if require_future and start <= now:
            raise HTTPException(422, "Tournament start must be in the future.")
        if end is not None and end <= start:
            raise HTTPException(422, "End time must follow start time.")
        if deadline is not None and (deadline <= now or deadline > start):
            raise HTTPException(422, "Registration deadline must be in the future and no later than the start.")
        return start, end, deadline

    @routes.get("/tournaments")
    def tournaments(request: Request, q: str = Query("", max_length=120), sport: str = "", status: str = "",
                    sort: Literal["start", "latest", "popular", "availability", "name"] = "start",
                    mine: Literal["all", "joined", "organized"] = "all", page: int = Query(1, ge=1),
                    page_size: int = Query(12, ge=1, le=100)):
        if status not in ("", "draft", "upcoming", "ongoing", "completed", "cancelled", "registration_open", "registration_full"):
            raise HTTPException(422, "Unknown tournament status.")
        with db() as connection:
            user = require_student(connection, request)
            now = int(datetime.now(timezone.utc).timestamp())
            rows = connection.execute("""SELECT t.*,n.code AS owner_code,
                (SELECT COUNT(*) FROM tournament_entries e WHERE e.tournament=t.id AND e.status='approved') AS entries,
                (SELECT COUNT(*) FROM tournament_entries e WHERE e.tournament=t.id AND e.status='pending') AS pending,
                (SELECT e.status FROM tournament_entries e WHERE e.tournament=t.id AND e.account=?) AS my_registration,
                (t.owner=?) AS owned
                FROM tournaments t JOIN account_numbers n ON n.account_id=t.owner
                WHERE t.publication='published' OR t.owner=? ORDER BY t.id DESC""",
                (user["id"], user["id"], user["id"])).fetchall()
            found = [tournament_response(row, now) for row in rows]
            found = [item for item in found if
                     (not q or q.casefold() in item["title"].casefold() or q.casefold() in item["venue"].casefold())
                     and (not sport or item["sport"] == sport)
                     and (mine == "all" or mine == "joined" and item["my_registration"] in ("approved", "pending")
                          or mine == "organized" and item["owned"])
                     and (not status or item["phase"] == status or status == "registration_open" and item["registration_status"] == "open"
                          or status == "registration_full" and item["registration_status"] == "full")]
            if sort == "popular":
                found.sort(key=lambda item: (-item["entries"], item["starts_at"], item["id"]))
            elif sort == "availability":
                found.sort(key=lambda item: (-(item["capacity"] - item["entries"]), item["starts_at"], item["id"]))
            elif sort == "latest":
                found.sort(key=lambda item: (item["starts_at"], item["id"]), reverse=True)
            elif sort == "name":
                found.sort(key=lambda item: (item["title"].casefold(), item["id"]))
            else:
                found.sort(key=lambda item: (item["starts_at"], item["id"]))
            start = (page - 1) * page_size
            return {"tournaments": found[start:start + page_size], "total": len(found), "page": page,
                    "page_size": page_size}

    @routes.get("/tournaments/stats")
    def tournament_stats(request: Request):
        with db() as connection:
            user = require_student(connection, request)
            now = int(datetime.now(timezone.utc).timestamp())
            rows = connection.execute("SELECT starts_at,ends_at,status,publication,owner,id FROM tournaments WHERE publication='published' OR owner=?",
                                      (user["id"],)).fetchall()
            counts = {"upcoming": 0, "ongoing": 0, "completed": 0, "cancelled": 0, "my_events": 0}
            mine = {row["tournament"] for row in connection.execute("SELECT tournament FROM tournament_entries WHERE account=? AND status IN ('pending','approved')", (user["id"],))}
            for row in rows:
                phase = tournament_phase(row, now)
                if phase in counts:
                    counts[phase] += 1
                if row["owner"] == user["id"] or row["id"] in mine:
                    counts["my_events"] += 1
            return counts

    @routes.get("/tournaments/{tournament_id}")
    def tournament_details(tournament_id: int, request: Request):
        with db() as connection:
            user = require_student(connection, request)
            row = tournament_row(connection, tournament_id, user["id"])
            if not row or row["publication"] == "draft" and not row["owned"]:
                raise HTTPException(404, "Tournament not found.")
            result = tournament_response(row, int(datetime.now(timezone.utc).timestamp()))
            if result["owned"]:
                result["participants"] = [{"account_code": member["code"], "status": member["status"]}
                    for member in connection.execute("""SELECT n.code,e.status FROM tournament_entries e
                        JOIN account_numbers n ON n.account_id=e.account
                        WHERE e.tournament=? ORDER BY e.joined,n.number""", (tournament_id,))]
            return result

    @routes.post("/tournaments", status_code=201)
    def create_tournament(payload: Tournament, request: Request):
        start, end, deadline = validate_schedule(payload)
        with db() as connection:
            user = require_student(connection, request)
            tournament_id = connection.execute("""INSERT INTO tournaments(owner,title,sport,venue,starts_at,capacity,description,ends_at,
                registration_deadline,rules,approval_required,publication) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                (user["id"], payload.title, payload.sport, payload.venue, start, payload.capacity, payload.description,
                 end, deadline, payload.rules, int(payload.approval_required), "published" if payload.published else "draft")).lastrowid
            return {"id": tournament_id}

    @routes.put("/tournaments/{tournament_id}")
    def update_tournament(tournament_id: int, payload: Tournament, request: Request):
        start, end, deadline = validate_schedule(payload)
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            row = tournament_row(connection, tournament_id, user["id"])
            if not row or not row["owned"]:
                raise HTTPException(404, "Tournament not found.")
            if row["status"] == "cancelled" or row["starts_at"] <= datetime.now(timezone.utc).timestamp():
                raise HTTPException(409, "Only future active tournaments can be edited.")
            if payload.capacity < row["entries"]:
                raise HTTPException(409, "Capacity cannot be below confirmed registrations.")
            if bool(row["approval_required"]) != payload.approval_required and row["entries"] + row["pending"] > 0:
                raise HTTPException(409, "Approval mode cannot change after registrations begin.")
            if not payload.published and row["entries"] + row["pending"] > 0:
                raise HTTPException(409, "Unpublish requires all registrations to be removed first.")
            connection.execute("""UPDATE tournaments SET title=?,sport=?,venue=?,starts_at=?,capacity=?,description=?,ends_at=?,
                registration_deadline=?,rules=?,approval_required=?,publication=? WHERE id=?""",
                (payload.title, payload.sport, payload.venue, start, payload.capacity, payload.description, end, deadline,
                 payload.rules, int(payload.approval_required), "published" if payload.published else "draft", tournament_id))
            if (row["title"], row["venue"], row["starts_at"], row["ends_at"]) != (payload.title, payload.venue, start, end):
                for member in connection.execute("SELECT account FROM tournament_entries WHERE tournament=? AND status IN ('pending','approved')", (tournament_id,)):
                    alert(connection, member["account"], "tournament", f"{payload.title} schedule or venue was updated.", "/tournaments")
            return {"updated": True}

    @routes.post("/tournaments/{tournament_id}/publish")
    def publish_tournament(tournament_id: int, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            row = tournament_row(connection, tournament_id, user["id"])
            if not row or not row["owned"]:
                raise HTTPException(404, "Tournament not found.")
            now = int(datetime.now(timezone.utc).timestamp())
            if row["status"] == "cancelled" or row["starts_at"] <= now or row["registration_deadline"] is not None and row["registration_deadline"] <= now:
                raise HTTPException(409, "This tournament can no longer be published.")
            connection.execute("UPDATE tournaments SET publication='published' WHERE id=?", (tournament_id,))
            return {"published": True}

    @routes.post("/tournaments/{tournament_id}/unpublish")
    def unpublish_tournament(tournament_id: int, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            row = tournament_row(connection, tournament_id, user["id"])
            if not row or not row["owned"]:
                raise HTTPException(404, "Tournament not found.")
            if row["starts_at"] <= datetime.now(timezone.utc).timestamp() or row["entries"] + row["pending"] > 0 or row["status"] == "cancelled":
                raise HTTPException(409, "Only future tournaments without registrations can be unpublished.")
            connection.execute("UPDATE tournaments SET publication='draft' WHERE id=?", (tournament_id,))
            return {"published": False}

    @routes.delete("/tournaments/{tournament_id}")
    def delete_tournament(tournament_id: int, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            row = tournament_row(connection, tournament_id, user["id"])
            if not row or not row["owned"]:
                raise HTTPException(404, "Tournament not found.")
            if row["publication"] != "draft" or row["registrations_total"] > 0:
                raise HTTPException(409, "Only empty draft tournaments can be deleted.")
            connection.execute("DELETE FROM tournament_entries WHERE tournament=?", (tournament_id,))
            connection.execute("DELETE FROM tournaments WHERE id=?", (tournament_id,))
            return {"deleted": True}

    @routes.post("/tournaments/{tournament_id}/join")
    def join_tournament(tournament_id: int, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            row = tournament_row(connection, tournament_id, user["id"])
            now = int(datetime.now(timezone.utc).timestamp())
            if not row or row["publication"] != "published" or row["status"] != "open":
                raise HTTPException(404, "Open tournament not found.")
            if row["owned"] or row["starts_at"] <= now or row["registration_deadline"] is not None and row["registration_deadline"] <= now:
                raise HTTPException(409, "Registration is closed or unavailable to the organiser.")
            if row["my_registration"]:
                raise HTTPException(409, "Registration already recorded.")
            if row["entries"] >= row["capacity"]:
                raise HTTPException(409, "Tournament is full.")
            status = "pending" if row["approval_required"] else "approved"
            connection.execute("INSERT INTO tournament_entries(tournament,account,status) VALUES(?,?,?)", (tournament_id, user["id"], status))
            alert(connection, row["owner"], "tournament", f"{user['account_code']} {'requested to join' if status == 'pending' else 'registered for'} {row['title']}.", "/tournaments")
            alert(connection, user["id"], "tournament", f"Registration {'pending approval' if status == 'pending' else 'confirmed'} for {row['title']}.", "/tournaments")
            return {"joined": status == "approved", "status": status}

    @routes.delete("/tournaments/{tournament_id}/join")
    def leave_tournament(tournament_id: int, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            row = tournament_row(connection, tournament_id, user["id"])
            if not row or row["status"] == "cancelled" or row["starts_at"] <= datetime.now(timezone.utc).timestamp():
                raise HTTPException(409, "Registration can no longer be cancelled.")
            if row["my_registration"] not in ("approved", "pending"):
                raise HTTPException(409, "No active registration found.")
            connection.execute("DELETE FROM tournament_entries WHERE tournament=? AND account=?", (tournament_id, user["id"]))
            alert(connection, row["owner"], "tournament", f"{user['account_code']} cancelled a registration for {row['title']}.", "/tournaments")
            return {"joined": False}

    @routes.post("/tournaments/{tournament_id}/registrations/{account_code}/decision")
    def decide_registration(tournament_id: int, account_code: str, payload: TournamentDecision, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            row = tournament_row(connection, tournament_id, user["id"])
            if not row or not row["owned"]:
                raise HTTPException(404, "Tournament not found.")
            if not row["approval_required"] or row["publication"] != "published" or row["status"] != "open" or row["starts_at"] <= datetime.now(timezone.utc).timestamp():
                raise HTTPException(409, "Registration approval is unavailable.")
            member = connection.execute("""SELECT e.account FROM tournament_entries e JOIN account_numbers n ON n.account_id=e.account
                WHERE e.tournament=? AND n.code=? AND e.status='pending'""", (tournament_id, account_code)).fetchone()
            if not member:
                raise HTTPException(404, "Pending registration not found.")
            if payload.approved and row["entries"] >= row["capacity"]:
                raise HTTPException(409, "Tournament is full.")
            status = "approved" if payload.approved else "rejected"
            connection.execute("UPDATE tournament_entries SET status=? WHERE tournament=? AND account=?", (status, tournament_id, member["account"]))
            alert(connection, member["account"], "tournament", f"Your registration for {row['title']} was {status}.", "/tournaments")
            return {"status": status}

    @routes.delete("/tournaments/{tournament_id}/registrations/{account_code}")
    def remove_registration(tournament_id: int, account_code: str, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            row = tournament_row(connection, tournament_id, user["id"])
            if not row or not row["owned"]:
                raise HTTPException(404, "Tournament not found.")
            if row["starts_at"] <= datetime.now(timezone.utc).timestamp() or row["status"] == "cancelled":
                raise HTTPException(409, "Registrations cannot be changed after the tournament starts.")
            member = connection.execute("""SELECT e.account FROM tournament_entries e JOIN account_numbers n ON n.account_id=e.account
                WHERE e.tournament=? AND n.code=?""", (tournament_id, account_code)).fetchone()
            if not member:
                raise HTTPException(404, "Registration not found.")
            connection.execute("DELETE FROM tournament_entries WHERE tournament=? AND account=?", (tournament_id, member["account"]))
            alert(connection, member["account"], "tournament", f"Your registration for {row['title']} was removed by the organiser.", "/tournaments")
            return {"removed": True}

    @routes.post("/tournaments/{tournament_id}/announce")
    def announce_tournament(tournament_id: int, payload: TournamentAnnouncement, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            row = tournament_row(connection, tournament_id, user["id"])
            if not row or not row["owned"]:
                raise HTTPException(404, "Tournament not found.")
            if row["publication"] != "published" or row["status"] == "cancelled" or tournament_phase(row, int(datetime.now(timezone.utc).timestamp())) == "completed":
                raise HTTPException(409, "Announcements are unavailable for this tournament.")
            members = connection.execute("SELECT account FROM tournament_entries WHERE tournament=? AND status IN ('pending','approved')", (tournament_id,)).fetchall()
            for member in members:
                alert(connection, member["account"], "tournament", f"{row['title']}: {payload.message}", "/tournaments")
            return {"notified": len(members)}

    @routes.post("/tournaments/{tournament_id}/cancel")
    def cancel_tournament(tournament_id: int, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            row = tournament_row(connection, tournament_id, user["id"])
            if not row or not row["owned"]:
                raise HTTPException(404, "Tournament not found.")
            if row["status"] == "cancelled" or row["starts_at"] <= datetime.now(timezone.utc).timestamp():
                raise HTTPException(409, "Tournament can no longer be cancelled.")
            connection.execute("UPDATE tournaments SET status='cancelled' WHERE id=?", (tournament_id,))
            for member in connection.execute("SELECT account FROM tournament_entries WHERE tournament=? AND status IN ('pending','approved')", (tournament_id,)):
                alert(connection, member["account"], "tournament", f"{row['title']} was cancelled by the organiser.", "/tournaments")
            return {"status": "cancelled"}

    return routes
