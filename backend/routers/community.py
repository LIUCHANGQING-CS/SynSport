"""Authenticated community features backed by real accounts and sessions."""
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import AwareDatetime, BaseModel, Field, StringConstraints
from typing import Annotated

from .auth import require_student
from .profile import Sport, read_profile

SCHEMA = """
CREATE TABLE IF NOT EXISTS member_settings (
  account INTEGER PRIMARY KEY REFERENCES accounts(id),
  discoverable INTEGER NOT NULL DEFAULT 1 CHECK(discoverable IN (0,1)),
  allow_messages INTEGER NOT NULL DEFAULT 1 CHECK(allow_messages IN (0,1))
);
CREATE TABLE IF NOT EXISTS connections (
  id INTEGER PRIMARY KEY,
  low_account INTEGER NOT NULL REFERENCES accounts(id),
  high_account INTEGER NOT NULL REFERENCES accounts(id),
  requester INTEGER NOT NULL REFERENCES accounts(id),
  state TEXT NOT NULL DEFAULT 'pending' CHECK(state IN ('pending','accepted')),
  created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(low_account,high_account), CHECK(low_account<high_account)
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


class Connect(BaseModel):
    account_code: str = Field(pattern=r"^SS[0-9]{4,}$")


class Decision(BaseModel):
    decision: Literal["accept", "decline"]


class Message(BaseModel):
    body: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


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


def connection_for(connection, one, other):
    return connection.execute("SELECT * FROM connections WHERE low_account=? AND high_account=?",
                              (min(one, other), max(one, other))).fetchone()


def require_connection(connection, one, other):
    row = connection_for(connection, one, other)
    if not row or row["state"] != "accepted":
        raise HTTPException(403, "Connect with this member before messaging.")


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
    def partners(request: Request, sport: Sport | None = None, q: str = Query(default="", max_length=80)):
        with db() as connection:
            user = require_student(connection, request)
            conditions = ["p.visibility='members'", "p.account_id<>?", "coalesce(s.discoverable,1)=1"]
            values: list = [user["id"]]
            if sport:
                conditions.append("EXISTS(SELECT 1 FROM sports sp WHERE sp.account_id=p.account_id AND sp.sport=?)")
                values.append(sport)
            if q.strip():
                conditions.append("(instr(lower(p.display_name),lower(?))>0 OR instr(lower(n.code),lower(?))>0)")
                values.extend([q.strip(), q.strip()])
            rows = connection.execute("SELECT p.account_id,n.code FROM profiles p JOIN account_numbers n ON n.account_id=p.account_id "
                                      "LEFT JOIN member_settings s ON s.account=p.account_id WHERE " + " AND ".join(conditions) +
                                      " ORDER BY p.display_name,n.code LIMIT 100", values).fetchall()
            people = []
            for row in rows:
                profile = read_profile(connection, row["account_id"], own=False)
                relation = connection_for(connection, user["id"], row["account_id"])
                people.append({"account_code": row["code"], "profile": profile,
                               "connection": relation["state"] if relation else None,
                               "requested_by_me": bool(relation and relation["requester"] == user["id"])})
            return {"people": people}

    @routes.get("/connections")
    def list_connections(request: Request):
        with db() as connection:
            user = require_student(connection, request)
            rows = connection.execute("SELECT * FROM connections WHERE low_account=? OR high_account=? ORDER BY id DESC",
                                      (user["id"], user["id"])).fetchall()
            return {"connections": [{"id": row["id"], "person": person(connection, row["high_account"] if row["low_account"] == user["id"] else row["low_account"]),
                                     "state": row["state"], "requested_by_me": row["requester"] == user["id"]} for row in rows]}

    @routes.post("/connections", status_code=201)
    def connect(payload: Connect, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            target = connection.execute("SELECT account_id FROM account_numbers WHERE code=?", (payload.account_code,)).fetchone()
            if not target or target["account_id"] == user["id"] or not read_profile(connection, target["account_id"], own=False) or not settings(connection, target["account_id"])["discoverable"]:
                raise HTTPException(404, "Member not available for connection.")
            if connection_for(connection, user["id"], target["account_id"]):
                raise HTTPException(409, "A connection already exists.")
            connection.execute("INSERT INTO connections(low_account,high_account,requester) VALUES(?,?,?)",
                               (min(user["id"], target["account_id"]), max(user["id"], target["account_id"]), user["id"]))
            code = user["account_code"]
            alert(connection, target["account_id"], "connection", f"{code} sent you a connection request.", "/connections")
            return {"requested": True}

    @routes.post("/connections/{connection_id}")
    def decide_connection(connection_id: int, payload: Decision, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            row = connection.execute("SELECT * FROM connections WHERE id=? AND state='pending'", (connection_id,)).fetchone()
            if not row or user["id"] not in (row["low_account"], row["high_account"]) or row["requester"] == user["id"]:
                raise HTTPException(404, "Connection request not found.")
            if payload.decision == "accept":
                connection.execute("UPDATE connections SET state='accepted' WHERE id=?", (connection_id,))
                alert(connection, row["requester"], "connection", f"{user['account_code']} accepted your connection request.", "/connections")
            else:
                connection.execute("DELETE FROM connections WHERE id=?", (connection_id,))
            return {"state": "accepted" if payload.decision == "accept" else "declined"}

    @routes.delete("/connections/{connection_id}")
    def remove_connection(connection_id: int, request: Request):
        with db() as connection:
            user = require_student(connection, request)
            row = connection.execute("SELECT 1 FROM connections WHERE id=? AND (low_account=? OR high_account=?)",
                                     (connection_id, user["id"], user["id"])).fetchone()
            if not row:
                raise HTTPException(404, "Connection not found.")
            connection.execute("DELETE FROM connections WHERE id=?", (connection_id,))
            return {"removed": True}

    @routes.get("/messages")
    def conversations(request: Request):
        with db() as connection:
            user = require_student(connection, request)
            rows = connection.execute("SELECT * FROM connections WHERE state='accepted' AND (low_account=? OR high_account=?) ORDER BY id DESC",
                                      (user["id"], user["id"])).fetchall()
            result = []
            for row in rows:
                other = row["high_account"] if row["low_account"] == user["id"] else row["low_account"]
                last = connection.execute("SELECT body,created FROM messages WHERE (sender=? AND recipient=?) OR (sender=? AND recipient=?) ORDER BY id DESC LIMIT 1",
                                          (user["id"], other, other, user["id"])).fetchone()
                result.append({"person": person(connection, other), "last": dict(last) if last else None})
            return {"conversations": result}

    @routes.get("/messages/{account_code}")
    def thread(account_code: str, request: Request):
        with db() as connection:
            user = require_student(connection, request)
            target = connection.execute("SELECT account_id FROM account_numbers WHERE code=?", (account_code,)).fetchone()
            if not target:
                raise HTTPException(404, "Conversation not found.")
            require_connection(connection, user["id"], target["account_id"])
            rows = connection.execute("SELECT id,sender,body,created FROM messages WHERE (sender=? AND recipient=?) OR (sender=? AND recipient=?) ORDER BY id DESC LIMIT 100",
                                      (user["id"], target["account_id"], target["account_id"], user["id"])).fetchall()
            connection.execute("UPDATE messages SET read_at=CURRENT_TIMESTAMP WHERE sender=? AND recipient=? AND read_at IS NULL",
                               (target["account_id"], user["id"]))
            return {"person": person(connection, target["account_id"]),
                    "messages": [{"id": row["id"], "body": row["body"], "created": row["created"], "mine": row["sender"] == user["id"]} for row in reversed(rows)]}

    @routes.post("/messages/{account_code}", status_code=201)
    def send_message(account_code: str, payload: Message, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            target = connection.execute("SELECT account_id FROM account_numbers WHERE code=?", (account_code,)).fetchone()
            if not target:
                raise HTTPException(404, "Conversation not found.")
            require_connection(connection, user["id"], target["account_id"])
            if not settings(connection, target["account_id"])["allow_messages"]:
                raise HTTPException(403, "This member is not receiving messages.")
            message_id = connection.execute("INSERT INTO messages(sender,recipient,body) VALUES(?,?,?)",
                                            (user["id"], target["account_id"], payload.body)).lastrowid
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
    def facilities(request: Request):
        with db() as connection:
            require_student(connection, request)
            now = int(datetime.now(timezone.utc).timestamp())
            rows = connection.execute("SELECT venue,location,COUNT(*) AS session_count,MIN(starts_at) AS next_at FROM activities "
                                      "WHERE status='published' AND starts_at>=? GROUP BY lower(venue),lower(location) ORDER BY next_at LIMIT 100", (now,)).fetchall()
            return {"facilities": [{**dict(row), "next_at": iso(row["next_at"])} for row in rows]}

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
            rows = connection.execute("SELECT DISTINCT a.id,a.title,a.sport,a.venue,a.starts_at,a.status,"
                                      "CASE WHEN a.organizer=? THEN 'organizer' ELSE 'participant' END AS relation "
                                      "FROM activities a LEFT JOIN participants p ON p.activity_id=a.id AND p.account_id=? "
                                      "WHERE (a.organizer=? OR p.account_id=?) AND a.ends_at<? ORDER BY a.starts_at DESC LIMIT 100",
                                      (user["id"], user["id"], user["id"], user["id"], now)).fetchall()
            return {"sessions": [{**dict(row), "starts_at": iso(row["starts_at"])} for row in rows]}

    @routes.get("/statistics")
    def statistics(request: Request):
        with db() as connection:
            user = require_student(connection, request)
            now = int(datetime.now(timezone.utc).timestamp())
            counts = connection.execute("SELECT COUNT(*) AS organized, SUM(status='published' AND starts_at>=?) AS upcoming, "
                                        "COUNT(DISTINCT sport) AS sports FROM activities WHERE organizer=?", (now, user["id"])).fetchone()
            attended = connection.execute("SELECT COUNT(*) FROM participants p JOIN activities a ON a.id=p.activity_id WHERE p.account_id=? AND a.ends_at<? AND a.status='published'", (user["id"], now)).fetchone()[0]
            joined = connection.execute("SELECT COUNT(*) FROM participants WHERE account_id=?", (user["id"],)).fetchone()[0]
            return {"organized": counts["organized"], "upcoming": counts["upcoming"] or 0,
                    "sports": counts["sports"], "attended": attended, "joined": joined}

    @routes.get("/achievements")
    def achievements(request: Request):
        with db() as connection:
            user = require_student(connection, request)
            profile = connection.execute("SELECT 1 FROM profiles WHERE account_id=?", (user["id"],)).fetchone()
            organized = connection.execute("SELECT COUNT(*) FROM activities WHERE organizer=? AND status='published'", (user["id"],)).fetchone()[0]
            attended = connection.execute("SELECT COUNT(*) FROM participants p JOIN activities a ON a.id=p.activity_id "
                                          "WHERE p.account_id=? AND a.ends_at<? AND a.status='published'",
                                          (user["id"], int(datetime.now(timezone.utc).timestamp()))).fetchone()[0]
            return {"achievements": [
                {"name": "Ready to play", "description": "Create a sports profile.", "earned": bool(profile)},
                {"name": "Game organiser", "description": "Publish your first session.", "earned": organized >= 1},
                {"name": "Regular organiser", "description": "Publish five sessions.", "earned": organized >= 5},
                {"name": "Played together", "description": "Attend a completed session.", "earned": attended >= 1},
            ]}

    @routes.get("/clubs")
    def clubs(request: Request):
        with db() as connection:
            user = require_student(connection, request)
            rows = connection.execute("SELECT c.*,n.code AS owner_code,(SELECT COUNT(*) FROM club_members WHERE club=c.id) AS members,"
                                      "EXISTS(SELECT 1 FROM club_members WHERE club=c.id AND account=?) AS joined "
                                      "FROM clubs c JOIN account_numbers n ON n.account_id=c.owner ORDER BY c.id DESC LIMIT 100", (user["id"],)).fetchall()
            return {"clubs": [{**dict(row), "owned": row["owner"] == user["id"]} for row in rows]}

    @routes.post("/clubs", status_code=201)
    def create_club(payload: Club, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            club_id = connection.execute("INSERT INTO clubs(owner,name,sport,description) VALUES(?,?,?,?)",
                                         (user["id"], payload.name, payload.sport, payload.description)).lastrowid
            connection.execute("INSERT INTO club_members(club,account) VALUES(?,?)", (club_id, user["id"]))
            return {"id": club_id}

    @routes.put("/clubs/{club_id}")
    def update_club(club_id: int, payload: Club, request: Request):
        with db() as connection:
            user = require_student(connection, request)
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

    @routes.get("/tournaments")
    def tournaments(request: Request):
        with db() as connection:
            user = require_student(connection, request)
            rows = connection.execute("SELECT t.*,n.code AS owner_code,(SELECT COUNT(*) FROM tournament_entries WHERE tournament=t.id) AS entries,"
                                      "EXISTS(SELECT 1 FROM tournament_entries WHERE tournament=t.id AND account=?) AS joined "
                                      "FROM tournaments t JOIN account_numbers n ON n.account_id=t.owner ORDER BY t.starts_at,t.id LIMIT 100", (user["id"],)).fetchall()
            return {"tournaments": [{**dict(row), "starts_at": iso(row["starts_at"]), "owned": row["owner"] == user["id"]} for row in rows]}

    @routes.post("/tournaments", status_code=201)
    def create_tournament(payload: Tournament, request: Request):
        if payload.starts_at.timestamp() <= datetime.now(timezone.utc).timestamp():
            raise HTTPException(422, "Tournament date must be in the future.")
        with db() as connection:
            user = require_student(connection, request)
            tournament_id = connection.execute("INSERT INTO tournaments(owner,title,sport,venue,starts_at,capacity,description) VALUES(?,?,?,?,?,?,?)",
                (user["id"], payload.title, payload.sport, payload.venue, int(payload.starts_at.timestamp()), payload.capacity, payload.description)).lastrowid
            return {"id": tournament_id}

    @routes.post("/tournaments/{tournament_id}/join")
    def join_tournament(tournament_id: int, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            tournament = connection.execute("SELECT owner,capacity,starts_at,status FROM tournaments WHERE id=?", (tournament_id,)).fetchone()
            if not tournament or tournament["status"] != "open" or tournament["starts_at"] <= datetime.now(timezone.utc).timestamp():
                raise HTTPException(404, "Open tournament not found.")
            if connection.execute("SELECT 1 FROM tournament_entries WHERE tournament=? AND account=?", (tournament_id, user["id"])).fetchone():
                raise HTTPException(409, "Already registered.")
            count = connection.execute("SELECT COUNT(*) FROM tournament_entries WHERE tournament=?", (tournament_id,)).fetchone()[0]
            if count >= tournament["capacity"]:
                raise HTTPException(409, "Tournament is full.")
            connection.execute("INSERT INTO tournament_entries(tournament,account) VALUES(?,?)", (tournament_id, user["id"]))
            alert(connection, tournament["owner"], "tournament", f"{user['account_code']} registered for your tournament.", "/tournaments")
            return {"joined": True}

    @routes.delete("/tournaments/{tournament_id}/join")
    def leave_tournament(tournament_id: int, request: Request):
        with db() as connection:
            user = require_student(connection, request)
            connection.execute("DELETE FROM tournament_entries WHERE tournament=? AND account=?", (tournament_id, user["id"]))
            return {"joined": False}

    @routes.post("/tournaments/{tournament_id}/cancel")
    def cancel_tournament(tournament_id: int, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            user = require_student(connection, request)
            tournament = connection.execute("SELECT owner,status FROM tournaments WHERE id=?", (tournament_id,)).fetchone()
            if not tournament or tournament["owner"] != user["id"]:
                raise HTTPException(404, "Tournament not found.")
            if tournament["status"] == "cancelled":
                raise HTTPException(409, "Tournament is already cancelled.")
            connection.execute("UPDATE tournaments SET status='cancelled' WHERE id=?", (tournament_id,))
            attendees = connection.execute("SELECT account FROM tournament_entries WHERE tournament=?", (tournament_id,)).fetchall()
            for attendee in attendees:
                alert(connection, attendee["account"], "tournament", "A tournament you joined was cancelled.", "/tournaments")
            return {"status": "cancelled"}

    return routes
