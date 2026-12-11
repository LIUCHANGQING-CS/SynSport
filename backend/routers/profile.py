"""Sports profile preferences, optional contact details, and privacy."""
import base64
import binascii
import io
import re
from datetime import time
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator
from PIL import Image, UnidentifiedImageError

from .auth import require_student

Sport = Literal["badminton", "basketball", "football", "running", "tennis", "volleyball", "table-tennis", "other"]
Skill = Literal["beginner", "intermediate", "advanced"]
Visibility = Literal["private", "members"]
SPORTS = ("badminton", "basketball", "football", "running", "tennis", "volleyball", "table-tennis", "other")
SCHEMA = """
CREATE TABLE IF NOT EXISTS profiles (
    account_id INTEGER PRIMARY KEY REFERENCES accounts(id),
    display_name TEXT NOT NULL CHECK(length(display_name) BETWEEN 1 AND 80),
    visibility TEXT NOT NULL CHECK(visibility IN ('private','members')),
    share_availability INTEGER NOT NULL CHECK(share_availability IN (0,1))
);
CREATE TABLE IF NOT EXISTS sports (
    account_id INTEGER NOT NULL REFERENCES profiles(account_id),
    sport TEXT NOT NULL,
    skill TEXT NOT NULL CHECK(skill IN ('beginner','intermediate','advanced')),
    PRIMARY KEY(account_id, sport)
);
CREATE TABLE IF NOT EXISTS availability (
    account_id INTEGER NOT NULL REFERENCES profiles(account_id),
    weekday INTEGER NOT NULL CHECK(weekday BETWEEN 0 AND 6),
    start TEXT NOT NULL, end TEXT NOT NULL CHECK(end > start),
    PRIMARY KEY(account_id, weekday, start)
);
CREATE TABLE IF NOT EXISTS profile_contacts (
    account_id INTEGER PRIMARY KEY REFERENCES profiles(account_id),
    contact_email TEXT NOT NULL DEFAULT '',
    contact_phone TEXT NOT NULL DEFAULT '',
    share_contact INTEGER NOT NULL DEFAULT 0 CHECK(share_contact IN (0,1))
);
CREATE TABLE IF NOT EXISTS profile_avatars (
    account_id INTEGER PRIMARY KEY REFERENCES profiles(account_id),
    content BLOB NOT NULL CHECK(length(content)<=524288)
);
"""


class Preference(BaseModel):
    sport: Sport
    skill: Skill


class Availability(BaseModel):
    weekday: int = Field(ge=0, le=6)
    start: time
    end: time

    @model_validator(mode="after")
    def validate_slot(self):
        if any(value.tzinfo or value.second or value.microsecond for value in (self.start, self.end)):
            raise ValueError("Use local times with hour and minute precision.")
        if self.end <= self.start:
            raise ValueError("End time must be after start time.")
        return self


class Profile(BaseModel):
    display_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    visibility: Visibility = "private"
    share_availability: bool = False
    preferences: list[Preference] = Field(default_factory=list, max_length=len(SPORTS))
    availability: list[Availability] = Field(default_factory=list, max_length=28)
    contact_email: str = Field(default="", max_length=254)
    contact_phone: str = Field(default="", max_length=32)
    share_contact: bool = False

    @field_validator("contact_email", "contact_phone")
    @classmethod
    def valid_contact(cls, value, info):
        value = value.strip()
        if info.field_name == "contact_email" and value and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ValueError("Enter a valid contact email address.")
        if info.field_name == "contact_phone" and value and not re.fullmatch(r"\+?[0-9][0-9 ()-]{3,31}", value):
            raise ValueError("Enter a valid contact phone number.")
        return value

    @model_validator(mode="after")
    def validate_schedule(self):
        if len({entry.sport for entry in self.preferences}) != len(self.preferences):
            raise ValueError("Select each sport only once.")
        slots = sorted(self.availability, key=lambda slot: (slot.weekday, slot.start))
        for previous, current in zip(slots, slots[1:]):
            if previous.weekday == current.weekday and previous.end > current.start:
                raise ValueError("Availability slots on the same day cannot overlap.")
        return self


def read_profile(connection, account, *, own=False):
    row = connection.execute(
        "SELECT display_name, visibility, share_availability FROM profiles WHERE account_id=?",
        (account,),
    ).fetchone()
    if row is None or (not own and row["visibility"] != "members"):
        return None
    preferences = connection.execute(
        "SELECT sport, skill FROM sports WHERE account_id=? ORDER BY sport", (account,)
    )
    availability = connection.execute(
        "SELECT weekday, start, end FROM availability WHERE account_id=? ORDER BY weekday,start", (account,)
    ) if own or row["share_availability"] else ()
    contact = connection.execute("SELECT contact_email,contact_phone,share_contact FROM profile_contacts WHERE account_id=?",
                                 (account,)).fetchone()
    avatar = connection.execute("SELECT 1 FROM profile_avatars WHERE account_id=?", (account,)).fetchone()
    visible_contact = bool(contact and (own or contact["share_contact"]))
    account_code = connection.execute("SELECT code FROM account_numbers WHERE account_id=?", (account,)).fetchone()
    return {
        "display_name": row["display_name"], "visibility": row["visibility"],
        "share_availability": bool(row["share_availability"]),
        "preferences": [dict(entry) for entry in preferences],
        "availability": [dict(entry) for entry in availability],
        "contact_email": contact["contact_email"] if visible_contact else "",
        "contact_phone": contact["contact_phone"] if visible_contact else "",
        "share_contact": bool(contact["share_contact"]) if contact and own else False,
        "avatar_url": ("/api/sports/profiles/me/avatar" if own else
                       f"/api/sports/profiles/{account_code[0]}/avatar") if avatar and account_code else None,
    }


class AvatarUpload(BaseModel):
    data: str = Field(min_length=1, max_length=699052)


def router(db):
    routes = APIRouter(prefix="/api/sports/profiles", tags=["Sports profiles"])

    @routes.get("/me")
    def own_profile(request: Request):
        with db() as connection:
            user = require_student(connection, request)
            return {"profile": read_profile(connection, user["id"], own=True)}

    @routes.put("/me")
    def save_profile(payload: Profile, request: Request):
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            account = require_student(connection, request)["id"]
            connection.execute("""
                INSERT INTO profiles VALUES(?,?,?,?)
                ON CONFLICT(account_id) DO UPDATE SET display_name=excluded.display_name,
                visibility=excluded.visibility, share_availability=excluded.share_availability
            """, (account, payload.display_name, payload.visibility, payload.share_availability))
            connection.execute("DELETE FROM sports WHERE account_id=?", (account,))
            connection.executemany("INSERT INTO sports VALUES(?,?,?)",
                                   [(account, entry.sport, entry.skill) for entry in payload.preferences])
            connection.execute("DELETE FROM availability WHERE account_id=?", (account,))
            connection.executemany("INSERT INTO availability VALUES(?,?,?,?)", [
                (account, slot.weekday, slot.start.strftime("%H:%M"), slot.end.strftime("%H:%M"))
                for slot in payload.availability
            ])
            connection.execute("""INSERT INTO profile_contacts(account_id,contact_email,contact_phone,share_contact)
                VALUES(?,?,?,?) ON CONFLICT(account_id) DO UPDATE SET contact_email=excluded.contact_email,
                contact_phone=excluded.contact_phone,share_contact=excluded.share_contact""",
                (account, payload.contact_email, payload.contact_phone, payload.share_contact))
            return {"profile": read_profile(connection, account, own=True)}

    @routes.put("/me/avatar")
    def save_avatar(payload: AvatarUpload, request: Request):
        try:
            content = base64.b64decode(payload.data, validate=True)
        except binascii.Error:
            raise HTTPException(422, "The avatar could not be read.") from None
        if not content or len(content) > 512 * 1024 or not (content.startswith(b"\xff\xd8\xff") and content.endswith(b"\xff\xd9")):
            raise HTTPException(422, "Upload a cropped JPG avatar no larger than 512 KB.")
        try:
            with Image.open(io.BytesIO(content)) as image:
                if image.format != "JPEG" or image.size != (256, 256):
                    raise HTTPException(422, "Crop the avatar to a 256 × 256 JPG before uploading.")
                image.verify()
        except (UnidentifiedImageError, OSError, ValueError):
            raise HTTPException(422, "The avatar image is invalid.") from None
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            account = require_student(connection, request)["id"]
            if not connection.execute("SELECT 1 FROM profiles WHERE account_id=?", (account,)).fetchone():
                raise HTTPException(409, "Save your sports profile before uploading an avatar.")
            connection.execute("""INSERT INTO profile_avatars(account_id,content) VALUES(?,?)
                ON CONFLICT(account_id) DO UPDATE SET content=excluded.content""", (account, content))
        return {"avatar_url": "/api/sports/profiles/me/avatar"}

    @routes.delete("/me/avatar")
    def remove_avatar(request: Request):
        with db() as connection:
            account = require_student(connection, request)["id"]
            connection.execute("DELETE FROM profile_avatars WHERE account_id=?", (account,))
        return {"avatar_url": None}

    @routes.get("/me/avatar")
    def own_avatar(request: Request):
        with db() as connection:
            account = require_student(connection, request)["id"]
            row = connection.execute("SELECT content FROM profile_avatars WHERE account_id=?", (account,)).fetchone()
            if not row:
                raise HTTPException(404, "Avatar not found.")
            return Response(row["content"], media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})

    @routes.get("/{account_code}/avatar")
    def member_avatar(account_code: str, request: Request):
        with db() as connection:
            user = require_student(connection, request)
            account = connection.execute("SELECT account_id FROM account_numbers WHERE code=?", (account_code,)).fetchone()
            if not account or not read_profile(connection, account[0], own=account[0] == user["id"]):
                raise HTTPException(404, "Avatar not found.")
            row = connection.execute("SELECT content FROM profile_avatars WHERE account_id=?", (account[0],)).fetchone()
            if not row:
                raise HTTPException(404, "Avatar not found.")
            return Response(row["content"], media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})

    @routes.get("/{account_code}")
    def member_profile(account_code: str, request: Request):
        with db() as connection:
            user = require_student(connection, request)
            account = connection.execute("SELECT account_id FROM account_numbers WHERE code=?", (account_code,)).fetchone()
            profile = account and read_profile(connection, account[0], own=account[0] == user["id"])
            if not profile:
                raise HTTPException(404, "Sports profile not found.")
            return {"profile": profile}

    return routes
