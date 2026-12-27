import base64
import binascii
import io
import re
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from PIL import Image, UnidentifiedImageError

from backend.accounts import auth_portal
from backend.accounts.security import authenticate
from .community import alert

MAX_ATTACHMENT = 5 * 1024 * 1024
MAX_BASE64 = ((MAX_ATTACHMENT + 2) // 3) * 4
SCHEMA = """
CREATE TABLE IF NOT EXISTS tickets (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  account INTEGER NOT NULL REFERENCES accounts(id),
  title TEXT NOT NULL,
  created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS tickets_account_updated ON tickets(account, updated DESC);
CREATE TABLE IF NOT EXISTS ticket_messages (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ticket_id INTEGER NOT NULL REFERENCES tickets(id),
  account INTEGER NOT NULL REFERENCES accounts(id),
  body TEXT NOT NULL,
  created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ticket_messages_ticket ON ticket_messages(ticket_id,id);
CREATE TABLE IF NOT EXISTS ticket_files (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  message_id INTEGER NOT NULL REFERENCES ticket_messages(id),
  name TEXT NOT NULL,
  mime TEXT NOT NULL,
  content BLOB NOT NULL CHECK(length(content)<=5242880)
);
"""

class Attachment(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    mime: str = Field(min_length=1, max_length=80)
    data: str = Field(min_length=1, max_length=MAX_BASE64)

class TicketCreate(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    body: str = Field(min_length=3, max_length=4000)
    attachment: Attachment | None = None

class TicketReply(BaseModel):
    body: str = Field(min_length=1, max_length=4000)
    attachment: Attachment | None = None

def decode_attachment(upload: Attachment | None):
    if upload is None:
        return None
    name = upload.name.strip()
    if not name or name != name.split("/")[-1].split("\\")[-1] or any(ord(c) < 32 for c in name):
        raise HTTPException(422, "Choose a valid attachment filename.")
    extension = name.rpartition(".")[2].lower()
    allowed = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "pdf": "application/pdf"}
    if extension not in allowed or upload.mime != allowed[extension]:
        raise HTTPException(422, "Only PNG, JPG and PDF attachments are supported.")
    try:
        content = base64.b64decode(upload.data, validate=True)
    except binascii.Error:
        raise HTTPException(422, "The attachment could not be read.") from None
    if not content or len(content) > MAX_ATTACHMENT:
        raise HTTPException(422, "Attachments must be no larger than 5 MB.")
    valid = (extension == "png" and content.startswith(b"\x89PNG\r\n\x1a\n") or
             extension in {"jpg", "jpeg"} and content.startswith(b"\xff\xd8\xff") or
             extension == "pdf" and content.startswith(b"%PDF-"))
    if not valid:
        raise HTTPException(422, "The attachment content does not match its file type.")
    if extension != "pdf":
        try:
            with Image.open(io.BytesIO(content)) as image:
                if image.format != ("PNG" if extension == "png" else "JPEG") or image.width * image.height > 20_000_000:
                    raise HTTPException(422, "The image format or dimensions are not supported.")
                image.verify()
        except (UnidentifiedImageError, OSError, ValueError):
            raise HTTPException(422, "The image attachment is invalid.") from None
    return name, allowed[extension], content

def ticket_number(ticket_id: int):
    return f"TK{ticket_id:06d}"

def parse_number(number: str):
    if not re.fullmatch(r"TK[0-9]{6,}", number):
        raise HTTPException(404, "Ticket not found.")
    return int(number[2:])

def accessible(connection, ticket_id: int, user):
    ticket = connection.execute("SELECT * FROM tickets WHERE id=?", (ticket_id,)).fetchone()
    if ticket is None or (ticket["account"] != user["id"] and user["role"] != "admin"):
        raise HTTPException(404, "Ticket not found.")
    return ticket

def summary(row):
    return {"number": ticket_number(row["id"]), "title": row["title"], "created": row["created"],
            "updated": row["updated"], "message_count": row["message_count"]}

def router(db):
    routes = APIRouter(prefix="/api/tickets", tags=["Support tickets"])

    @routes.get("")
    def list_tickets(request: Request, scope: str = Query(default="mine", pattern="^(mine|all)$")):
        with db() as connection:
            user = authenticate(connection, request)
            if scope == "all" and user["role"] != "admin":
                raise HTTPException(403, "Administrator access required.")
            where = "" if scope == "all" else "WHERE t.account=?"
            values = () if scope == "all" else (user["id"],)
            rows = connection.execute("SELECT t.*, (SELECT COUNT(*) FROM ticket_messages WHERE ticket_id=t.id) AS message_count "
                                      f"FROM tickets t {where} ORDER BY t.updated DESC,t.id DESC LIMIT 100", values).fetchall()
            return {"tickets": [summary(row) for row in rows]}

    @routes.post("", status_code=201)
    def create_ticket(payload: TicketCreate, request: Request):
        auth_portal.require_auth_origin(request)
        attachment = decode_attachment(payload.attachment)
        title, body = payload.title.strip(), payload.body.strip()
        if len(title) < 3 or len(body) < 3:
            raise HTTPException(422, "Enter a title and a description of the issue.")
        with db() as connection:
            user = authenticate(connection, request)
            connection.execute("BEGIN IMMEDIATE")
            ticket_id = connection.execute("INSERT INTO tickets(account,title) VALUES(?,?)", (user["id"], title)).lastrowid
            message_id = connection.execute("INSERT INTO ticket_messages(ticket_id,account,body) VALUES(?,?,?)",
                                            (ticket_id, user["id"], body)).lastrowid
            if attachment:
                connection.execute("INSERT INTO ticket_files(message_id,name,mime,content) VALUES(?,?,?,?)",
                                   (message_id, *attachment))
        return {"number": ticket_number(ticket_id)}

    @routes.get("/{number}")
    def get_ticket(number: str, request: Request):
        ticket_id = parse_number(number)
        with db() as connection:
            user = authenticate(connection, request)
            ticket = accessible(connection, ticket_id, user)
            messages = connection.execute("SELECT m.id,m.body,m.created,m.account,a.role,n.code AS account_code,"
                                          "CASE WHEN p.visibility='members' THEN p.display_name END AS display_name,"
                                          "f.id AS file_id,f.name AS file_name,f.mime AS file_mime,length(f.content) AS file_size "
                                          "FROM ticket_messages m JOIN accounts a ON a.id=m.account "
                                          "JOIN account_numbers n ON n.account_id=m.account "
                                          "LEFT JOIN profiles p ON p.account_id=m.account "
                                          "LEFT JOIN ticket_files f ON f.message_id=m.id WHERE m.ticket_id=? ORDER BY m.id", (ticket_id,)).fetchall()
            return {"number": number, "title": ticket["title"], "created": ticket["created"],
                    "updated": ticket["updated"], "owner": ticket["account"] == user["id"],
                    "messages": [{"id": row["id"], "body": row["body"], "created": row["created"],
                                  "author": "Support" if row["role"] == "admin" else (row["display_name"] or row["account_code"]),
                                  "mine": row["account"] == user["id"],
                                  "attachment": {"id": row["file_id"], "name": row["file_name"],
                                                 "mime": row["file_mime"], "size": row["file_size"]} if row["file_id"] else None}
                                 for row in messages]}

    @routes.post("/{number}/messages", status_code=201)
    def add_message(number: str, payload: TicketReply, request: Request):
        auth_portal.require_auth_origin(request)
        ticket_id = parse_number(number)
        body = payload.body.strip()
        if not body:
            raise HTTPException(422, "Enter a message.")
        attachment = decode_attachment(payload.attachment)
        with db() as connection:
            user = authenticate(connection, request)
            connection.execute("BEGIN IMMEDIATE")
            ticket = accessible(connection, ticket_id, user)
            message_id = connection.execute("INSERT INTO ticket_messages(ticket_id,account,body) VALUES(?,?,?)",
                                            (ticket_id, user["id"], body)).lastrowid
            if attachment:
                connection.execute("INSERT INTO ticket_files(message_id,name,mime,content) VALUES(?,?,?,?)",
                                   (message_id, *attachment))
            connection.execute("UPDATE tickets SET updated=CURRENT_TIMESTAMP WHERE id=?", (ticket_id,))
            if user["role"] == "admin" and ticket["account"] != user["id"]:
                alert(connection, ticket["account"], "ticket", f"Support replied to ticket {number}.", "/ticket?number=" + number)
        return {"id": message_id}

    @routes.get("/{number}/files/{file_id}")
    def download(number: str, file_id: int, request: Request):
        ticket_id = parse_number(number)
        with db() as connection:
            user = authenticate(connection, request)
            accessible(connection, ticket_id, user)
            row = connection.execute("SELECT f.name,f.content FROM ticket_files f JOIN ticket_messages m "
                                     "ON m.id=f.message_id WHERE f.id=? AND m.ticket_id=?", (file_id, ticket_id)).fetchone()
            if row is None:
                raise HTTPException(404, "Attachment not found.")
            return Response(content=row["content"], media_type="application/octet-stream",
                            headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote(row["name"]),
                                     "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"})

    return routes
