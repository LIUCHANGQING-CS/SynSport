"""SynSport Sprint 1 API and SQLite database."""
import os
import re
import sqlite3
from contextlib import asynccontextmanager, closing, contextmanager
from pathlib import Path
from argon2.exceptions import VerificationError

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.accounts import auth_portal as portal
from .routers import activity, auth, community, profile, tickets
from backend.accounts.security import COOKIE, SCHEMA, authenticate, hasher, password_hash, session_digest, verify_login


database = Path(os.getenv("SYNSPORT_DB", "data/synsport.sqlite3"))


@contextmanager
def db():
    with closing(sqlite3.connect(database, timeout=10)) as connection, connection:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA secure_delete=ON")
        yield connection


def initialize_database():
    database.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with db() as connection:
        database.chmod(0o600)
        connection.execute("PRAGMA journal_mode=WAL")
        connection.executescript(SCHEMA + portal.AUTH_SCHEMA + auth.SCHEMA + profile.SCHEMA + activity.SCHEMA + tickets.SCHEMA + community.SCHEMA)
        auth.migrate_signup_links(connection)
        connection.commit()
        provision_admin(connection)


def admin_settings():
    username = os.getenv("SYNSPORT_ADMIN_USERNAME", "").strip().casefold()
    password = os.getenv("SYNSPORT_ADMIN_PASSWORD", "")
    email = os.getenv("SYNSPORT_ADMIN_EMAIL", "").strip().casefold()
    if not (re.fullmatch(r"[a-z0-9._-]{3,64}", username) and len(password) >= 12 and auth.is_student(email)):
        return None
    return username, password, email


def provision_admin(connection):
    settings = admin_settings()
    if not settings:
        return
    username, password, email = settings
    connection.execute("BEGIN IMMEDIATE")
    account = connection.execute("SELECT accounts.id,accounts.username,accounts.password_hash,accounts.role "
                                 "FROM accounts JOIN verified_emails ON verified_emails.account=accounts.id "
                                 "WHERE verified_emails.email=?", (email,)).fetchone()
    taken = connection.execute("SELECT id FROM accounts WHERE username=?", (username,)).fetchone()
    if account and taken and account["id"] != taken["id"]:
        raise RuntimeError("Admin username belongs to a different account.")
    if account:
        account_id = account["id"]
        try:
            same_password = hasher.verify(account["password_hash"], password)
        except (VerificationError, ValueError):
            same_password = False
        if not same_password or account["username"] != username or account["role"] != "admin":
            connection.execute("UPDATE accounts SET username=?,password_hash=?,role='admin' WHERE id=?",
                               (username, password_hash(password), account_id))
            connection.execute("DELETE FROM sessions WHERE account=?", (account_id,))
    elif taken:
        raise RuntimeError("Admin username belongs to an account without the configured email.")
    else:
        account_id = connection.execute(
            "INSERT INTO accounts(username,password_hash,role) VALUES(?,?,'admin')",
            (username, password_hash(password)),
        ).lastrowid
        connection.execute("INSERT INTO verified_emails(account,email) VALUES(?,?)", (account_id, email))


@asynccontextmanager
async def lifespan(_app):
    initialize_database()
    yield


app = FastAPI(title="SynSport", lifespan=lifespan)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    try:
        response = await call_next(request)
    except sqlite3.OperationalError as exc:
        code = getattr(exc, "sqlite_errorcode", 0)
        if code & 0xff not in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED) or not request.url.path.startswith("/api/"):
            raise
        response = JSONResponse(
            {"detail": "The database is busy. Please try again shortly."},
            status_code=503, headers={"Retry-After": "2"},
        )
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self' https://challenges.cloudflare.com; "
        "frame-src https://challenges.cloudflare.com; style-src 'self' 'unsafe-inline'; "
        "connect-src 'self' https://challenges.cloudflare.com; img-src 'self' data:; "
        "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
    )
    return response


class Challenge(BaseModel):
    challenge: str = Field(default="", max_length=2048)


class Credentials(Challenge):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=256)


class AdminCredentials(Challenge):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class EmailChallenge(Challenge):
    email: str = Field(min_length=3, max_length=254)


class ResetPassword(Challenge):
    token: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")
    password: str = Field(min_length=12, max_length=256)
    confirm_password: str = Field(min_length=12, max_length=256)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/auth/config")
def auth_config():
    return portal.provider_config()


@app.post("/api/auth/login")
def login(payload: Credentials, request: Request, response: Response):
    portal.verify_challenge(db, request, payload.challenge)
    with db() as connection:
        token, status = verify_login(connection, payload.email.strip().casefold(), payload.password,
                                     request.cookies.get(COOKIE, ""), by_email=True)
    if not token:
        raise HTTPException(status, "Sign-in limit reached." if status == 429 else "Invalid credentials.")
    portal.set_session(response, token)
    return {"signed_in": True}


def deliver_reset(email):
    with db() as connection:
        connection.execute("BEGIN IMMEDIATE")
        account = connection.execute("SELECT account FROM verified_emails WHERE email=?", (email,)).fetchone()
        if not account:
            return
        token = portal.issue_link(connection, "reset", email, account["account"])
    try:
        portal.send_reset(email, token)
    except portal.MailDeliveryError:
        with db() as connection:
            connection.execute("DELETE FROM auth_links WHERE digest=? AND purpose='reset'", (session_digest(token),))
        raise HTTPException(503, "Email delivery is unavailable. Please try again later.") from None


@app.post("/api/auth/reset/request", status_code=202)
def request_reset(payload: EmailChallenge, request: Request):
    if not portal.provider_config()["reset"]:
        raise HTTPException(503, "Password recovery is not configured. Contact support.")
    portal.verify_challenge(db, request, payload.challenge)
    deliver_reset(payload.email.strip().casefold())
    return {"accepted": True}


@app.post("/api/auth/reset/complete")
def reset_password(payload: ResetPassword, request: Request):
    portal.verify_challenge(db, request, payload.challenge)
    if payload.password != payload.confirm_password:
        raise HTTPException(422, "Passwords do not match.")
    hashed = password_hash(payload.password)
    with db() as connection:
        connection.execute("BEGIN IMMEDIATE")
        link = portal.consume_link(connection, payload.token, "reset")
        if not link:
            raise HTTPException(422, "The password reset link is invalid or expired.")
        connection.execute("UPDATE accounts SET password_hash=? WHERE id=?", (hashed, link["account"]))
        connection.execute("DELETE FROM sessions WHERE account=?", (link["account"],))
    return {"reset": True}


@app.get("/api/auth/me")
def whoami(request: Request):
    with db() as connection:
        return dict(authenticate(connection, request))


@app.get("/api/admin2223/overview")
def admin_overview(request: Request):
    with db() as connection:
        user = authenticate(connection, request)
        settings = admin_settings()
        owns_admin_email = settings and user["username"] == settings[0] and connection.execute(
            "SELECT 1 FROM verified_emails WHERE account=? AND email=?",
            (user["id"], settings[2]),
        ).fetchone()
        if not owns_admin_email:
            raise HTTPException(403, "Administrator access required.")
        return {
            "accounts": connection.execute("SELECT count(*) FROM verified_emails").fetchone()[0],
            "profiles": connection.execute("SELECT count(*) FROM profiles").fetchone()[0],
            "draft_sessions": connection.execute("SELECT count(*) FROM activities WHERE status='draft'").fetchone()[0],
            "published_sessions": connection.execute("SELECT count(*) FROM activities WHERE status='published'").fetchone()[0],
            "cancelled_sessions": connection.execute("SELECT count(*) FROM activities WHERE status='cancelled'").fetchone()[0],
        }


@app.post("/api/admin2223/login")
def admin_login(payload: AdminCredentials, request: Request, response: Response):
    portal.verify_challenge(db, request, payload.challenge)
    settings = admin_settings()
    if not settings or payload.username.strip().casefold() != settings[0]:
        raise HTTPException(401, "Invalid credentials.")
    with db() as connection:
        token, status = verify_login(connection, settings[0], payload.password,
                                     request.cookies.get(COOKIE, ""))
        if token:
            user = connection.execute(
                "SELECT accounts.id FROM accounts JOIN verified_emails ON verified_emails.account=accounts.id "
                "WHERE accounts.username=? AND accounts.role='admin' AND verified_emails.email=?",
                (settings[0], settings[2]),
            ).fetchone()
            if not user:
                connection.execute("DELETE FROM sessions WHERE digest=?", (session_digest(token),))
                token = None
    if not token:
        raise HTTPException(status if status == 429 else 401, "Sign-in limit reached." if status == 429 else "Invalid credentials.")
    portal.set_session(response, token)
    return {"signed_in": True}


@app.post("/api/auth/logout")
def logout(request: Request, response: Response):
    portal.require_auth_origin(request)
    with db() as connection:
        authenticate(connection, request)
        connection.execute("DELETE FROM sessions WHERE digest=?",
                           (session_digest(request.cookies.get(COOKIE, "")),))
    response.delete_cookie(COOKIE, secure=portal.secure_cookie(), httponly=True, samesite="lax")
    return {"signed_in": False}


app.include_router(auth.router(db))
app.include_router(profile.router(db))
app.include_router(activity.router(db))
app.include_router(tickets.router(db))
app.include_router(community.router(db))


dist = Path(__file__).resolve().parents[1] / "frontend" / "dist"
if dist.is_dir():
    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str):
        asset = (dist / path).resolve()
        if path and asset.is_relative_to(dist.resolve()) and asset.is_file():
            return FileResponse(asset)
        if path.startswith("api/"):
            raise HTTPException(404, "Not found")
        return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})
