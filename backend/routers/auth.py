"""Single-use UTM student email activation."""
import re
import secrets
import time
from typing import Annotated

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field, StringConstraints, field_validator

from backend.accounts import auth_portal as portal
from backend.accounts.security import COOKIE, audit, authenticate, issue_session, password_hash, session_digest

STUDENT_DOMAIN = "graduate.utm.my"
TOKEN_SECONDS = 1800
SEND_INTERVAL_SECONDS = 30
SCHEMA = """
CREATE TABLE IF NOT EXISTS signup_links (
    email TEXT NOT NULL,
    digest TEXT NOT NULL PRIMARY KEY,
    expires INTEGER NOT NULL
);
"""


def migrate_signup_links(connection):
    # The earlier schema kept only one link per address. Carry pending links
    # forward in the same transaction as the schema change.
    columns = connection.execute("PRAGMA table_info(signup_links)").fetchall()
    if any(column["name"] == "email" and column["pk"] for column in columns):
        connection.execute("ALTER TABLE signup_links RENAME TO signup_links_legacy")
        connection.execute(SCHEMA)
        connection.execute("""INSERT INTO signup_links(email,digest,expires)
                              SELECT email,digest,expires FROM signup_links_legacy""")
        connection.execute("DROP TABLE signup_links_legacy")
    connection.execute("CREATE INDEX IF NOT EXISTS signup_links_email_expiry ON signup_links(email,expires)")
    connection.execute("CREATE INDEX IF NOT EXISTS signup_links_expiry ON signup_links(expires)")


def is_student(email):
    if not isinstance(email, str):
        return False
    username, _, domain = email.casefold().rpartition("@")
    return domain == STUDENT_DOMAIN and re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,63}", username) is not None


def require_student(connection, request):
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        portal.require_auth_origin(request)
    user = authenticate(connection, request)
    email = connection.execute("SELECT email FROM verified_emails WHERE account=?", (user["id"],)).fetchone()
    local_test_account = (portal.development() and email and email[0] == "123@123.com")
    if not email or (not is_student(email[0]) and not local_test_account):
        raise HTTPException(403, "A verified UTM student email is required.")
    return user


class Challenge(BaseModel):
    challenge: str = Field(default="", max_length=2048)


class RegistrationRequest(Challenge):
    email: Annotated[str, StringConstraints(
        strip_whitespace=True, min_length=3, max_length=254, pattern=r"^[^\s@]+@[^\s@]+$"
    )]

    @field_validator("email")
    @classmethod
    def student_email(cls, value):
        if not is_student(value):
            raise ValueError(f"Use your UTM student email (@{STUDENT_DOMAIN}).")
        return value.casefold()


class Activation(Challenge):
    token: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")
    password: str = Field(min_length=12, max_length=256)
    confirm_password: str = Field(min_length=12, max_length=256)


def registered(connection, email):
    return connection.execute("SELECT 1 FROM verified_emails WHERE email=?", (email,)).fetchone() is not None


def router(db):
    routes = APIRouter(prefix="/api/auth/register", tags=["Student registration"])

    def deliver_link(email):
        token = secrets.token_urlsafe(32)
        digest = session_digest(token)
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            if registered(connection, email):
                raise HTTPException(409, "An account with this email already exists. Sign in instead.")
            now = int(time.time())
            connection.execute("DELETE FROM signup_links WHERE expires<=?", (now,))
            previous = connection.execute("""SELECT expires FROM signup_links
                WHERE email=? ORDER BY expires DESC LIMIT 1""", (email,)).fetchone()
            if previous:
                retry_after = previous["expires"] - (now + TOKEN_SECONDS - SEND_INTERVAL_SECONDS)
                if retry_after > 0:
                    raise HTTPException(429, f"Wait {retry_after} seconds before requesting another verification link.",
                                        headers={"Retry-After": str(retry_after)})
            connection.execute("INSERT INTO signup_links(email,digest,expires) VALUES(?,?,?)",
                               (email, digest, now + TOKEN_SECONDS))
        try:
            portal.send_registration(email, token)
        except portal.MailDeliveryError:
            with db() as connection:
                connection.execute("DELETE FROM signup_links WHERE digest=?", (digest,))
            raise HTTPException(503, "Email delivery is unavailable. Please try again later.") from None

    @routes.post("/link", status_code=202)
    def send_link(payload: RegistrationRequest, request: Request):
        if not portal.provider_config()["registration"]:
            raise HTTPException(503, "Email registration is not configured. Contact support.")
        portal.verify_challenge(db, request, payload.challenge)
        deliver_link(payload.email)
        return {"accepted": True}

    @routes.post("/activate", status_code=201)
    def activate(payload: Activation, request: Request, response: Response):
        portal.verify_challenge(db, request, payload.challenge)
        if payload.password != payload.confirm_password:
            raise HTTPException(422, "Passwords do not match.")
        digest = session_digest(payload.token)
        error = "This verification link is invalid, expired, or already used. Request a new link."
        with db() as connection:
            match = connection.execute("SELECT 1 FROM signup_links WHERE digest=? AND expires>?",
                                       (digest, int(time.time()))).fetchone()
        if not match:
            raise HTTPException(422, error)
        hashed = password_hash(payload.password)
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute("SELECT email FROM signup_links WHERE digest=? AND expires>?",
                                     (digest, int(time.time()))).fetchone()
            if not row or not is_student(row["email"]) or registered(connection, row["email"]):
                raise HTTPException(422, error)
            account = connection.execute("INSERT INTO accounts(username,password_hash,role) VALUES(?,?,'researcher')",
                                         ("email-" + secrets.token_hex(12), hashed)).lastrowid
            connection.execute("INSERT INTO verified_emails VALUES(?,?)", (account, row["email"]))
            connection.execute("DELETE FROM signup_links WHERE email=?", (row["email"],))
            audit(connection, account, "account_registered")
            code = connection.execute("SELECT code FROM account_numbers WHERE account_id=?", (account,)).fetchone()[0]
            session = issue_session(connection, account, request.cookies.get(COOKIE, ""))
        portal.set_session(response, session)
        return {"registered": True, "account_id": code, "signed_in": True}

    return routes
