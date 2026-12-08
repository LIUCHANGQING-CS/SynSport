"""Sports profile preferences and privacy."""
from datetime import time
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, StringConstraints, model_validator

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
    return {
        "display_name": row["display_name"], "visibility": row["visibility"],
        "share_availability": bool(row["share_availability"]),
        "preferences": [dict(entry) for entry in preferences],
        "availability": [dict(entry) for entry in availability],
    }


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
            return {"profile": read_profile(connection, account, own=True)}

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
