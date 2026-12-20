"""Authentication providers and one-time transactions for SynSport."""
import hmac
import json
import os
import secrets
import smtplib
import ssl
import time
from email.message import EmailMessage
from urllib.parse import urlencode, urlsplit
from urllib.request import Request as OutboundRequest, urlopen

from fastapi import HTTPException

from backend.accounts.security import COOKIE, SESSION_SECONDS, session_digest

AUTH_SCHEMA = """
CREATE TABLE IF NOT EXISTS verified_emails (
    account INTEGER PRIMARY KEY REFERENCES accounts(id), email TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS auth_links (
    digest TEXT PRIMARY KEY, purpose TEXT NOT NULL CHECK(purpose='reset'),
    email TEXT NOT NULL, account INTEGER REFERENCES accounts(id), expires INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS auth_links_email ON auth_links(email,purpose,expires);
CREATE TABLE IF NOT EXISTS challenge_receipts (digest TEXT PRIMARY KEY, expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS auth_throttle (
    bucket TEXT PRIMARY KEY, attempts INTEGER NOT NULL, expires INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS auth_links_expiry ON auth_links(expires);
CREATE INDEX IF NOT EXISTS challenge_receipts_expiry ON challenge_receipts(expires);
CREATE INDEX IF NOT EXISTS auth_throttle_expiry ON auth_throttle(expires);
"""
TEST_SITE_KEYS = {"1x00000000000000000000AA", "2x00000000000000000000AB", "3x00000000000000000000FF"}
TEST_SECRET_KEYS = {"1x0000000000000000000000000000000AA",
                    "2x0000000000000000000000000000000AA", "3x0000000000000000000000000000000AA"}


def env(key):
    return os.getenv("SYNSPORT_" + key, "").strip()


def origin():
    return env("APP_ORIGIN").rstrip("/")


def development():
    return env("ENV") == "development" and urlsplit(origin()).hostname in {"localhost", "127.0.0.1", "::1"}


def local_challenge_bypass():
    return development() and env("DEV_BYPASS_CHALLENGE") == "1"


def secure_cookie():
    return not development() or origin().startswith("https://")


def provider_config():
    try:
        app_url = urlsplit(origin())
        valid_port = app_url.port is None or app_url.port > 0
    except ValueError:
        return {"site_key": "", "reset": False, "registration": False, "challenge_bypass": False}
    valid_origin = valid_port and (app_url.scheme == "https" or development()) and bool(app_url.hostname) and not (
        app_url.username or app_url.password or app_url.path or app_url.query or app_url.fragment
    )
    site, secret, hostname = (env(key) for key in ("TURNSTILE_SITE_KEY", "TURNSTILE_SECRET_KEY", "TURNSTILE_HOSTNAME"))
    dummy_key = site in TEST_SITE_KEYS or secret in TEST_SECRET_KEYS
    test_pair = development() and site in TEST_SITE_KEYS and secret in TEST_SECRET_KEYS
    enabled = bool(valid_origin and len(env("SESSION_SECRET")) >= 32 and site and secret
                   and hostname == app_url.hostname and (test_pair or not dummy_key))
    bypass = local_challenge_bypass() and valid_origin and len(env("SESSION_SECRET")) >= 32
    reset = bool((enabled or bypass) and all(env(key) for key in ("SMTP_HOST", "SMTP_FROM", "SMTP_USERNAME", "SMTP_PASSWORD")))
    return {"site_key": site if enabled and not bypass else "", "reset": reset, "registration": reset, "challenge_bypass": bypass}


def require_auth_origin(request):
    if request.headers.get("X-SynSport-Request") != "1" or request.headers.get("origin") != origin():
        raise HTTPException(403, "Request origin could not be verified.")


def throttle(db, request, purpose, limit=25):
    now = int(time.time())
    peer = request.client.host if request.client else "unknown"
    bucket = hmac.new(env("SESSION_SECRET").encode(), f"{purpose}:{peer}".encode(), "sha256").hexdigest()
    with db() as connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("DELETE FROM auth_throttle WHERE expires<=?", (now,))
        connection.execute("""INSERT INTO auth_throttle VALUES(?,1,?)
            ON CONFLICT(bucket) DO UPDATE SET attempts=attempts+1""", (bucket, now + 300))
        attempts = connection.execute("SELECT attempts FROM auth_throttle WHERE bucket=?", (bucket,)).fetchone()[0]
    if attempts > limit:
        raise HTTPException(429, "Too many requests. Try again in a few minutes.")


def provider_post(url, fields):
    request = OutboundRequest(url, urlencode(fields).encode(), {"Accept": "application/json"})
    with urlopen(request, timeout=8) as response:
        return json.loads(response.read(65536))


def verify_challenge(db, request, token):
    config = provider_config()
    if not config["site_key"] and not config["challenge_bypass"]:
        raise HTTPException(503, "Secure sign-in is unavailable. Contact the platform administrator.")
    require_auth_origin(request)
    throttle(db, request, "challenge")
    if config["challenge_bypass"]:
        return
    if not token:
        raise HTTPException(422, "Complete the security verification.")
    test_widget = development() and env("TURNSTILE_SITE_KEY") in TEST_SITE_KEYS
    # Official dummy widgets emit a fixed token. Production tokens always use the replay ledger.
    if not test_widget:
        now = int(time.time())
        with db() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("DELETE FROM challenge_receipts WHERE expires<=?", (now,))
            inserted = connection.execute("INSERT OR IGNORE INTO challenge_receipts VALUES(?,?)",
                                          (session_digest(token), now + 300)).rowcount
        if not inserted:
            raise HTTPException(422, "Security verification expired or was already used. Try again.")
    try:
        result = provider_post("https://challenges.cloudflare.com/turnstile/v0/siteverify",
                               {"secret": env("TURNSTILE_SECRET_KEY"), "response": token})
    except (OSError, ValueError):
        raise HTTPException(503, "Security verification is temporarily unavailable.") from None
    expected = ("example.com", None) if test_widget else (env("TURNSTILE_HOSTNAME"), "research_auth")
    if not isinstance(result, dict) or result.get("success") is not True or (result.get("hostname"), result.get("action")) != expected:
        raise HTTPException(422, "Security verification failed or expired. Try again.")


def set_session(response, token):
    response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS, httponly=True,
                        samesite="lax", secure=secure_cookie())


def issue_link(connection, purpose, email, account=None):
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    connection.execute("DELETE FROM auth_links WHERE expires<=?", (now,))
    if account is not None:
        connection.execute("DELETE FROM auth_links WHERE purpose=? AND account=?", (purpose, account))
    connection.execute("INSERT INTO auth_links VALUES(?,?,?,?,?)",
                       (session_digest(token), purpose, email, account, now + 1800))
    return token


def consume_link(connection, token, purpose):
    return connection.execute("""DELETE FROM auth_links WHERE digest=? AND purpose=? AND expires>?
        RETURNING email,account""", (session_digest(token), purpose, int(time.time()))).fetchone()


def send_registration(email, token):
    send_mail(email, "Verify your SynSport student email",
              "Use this Email Verification Link within 30 minutes to verify your UTM student email and choose a password.\n\n"
              + origin() + "/register#verify=" + token
              + "\n\nIf you did not request this, you can ignore this email.")


def send_reset(email, token):
    send_mail(email, "Reset your SynSport password",
              "Use this link within 30 minutes to reset your password.\n\n"
              + origin() + "/login#reset=" + token
              + "\n\nIf you did not request this, you can ignore this email.")


class MailDeliveryError(Exception):
    """The SMTP server did not accept an authentication email."""


def send_mail(email, subject, body):
    import logging
    logger = logging.getLogger("uvicorn.error")
    message = EmailMessage()
    message["From"], message["To"] = env("SMTP_FROM"), email
    message["Subject"] = subject
    message.set_content(body)
    try:
        port = int(env("SMTP_PORT") or "587")
        context = ssl.create_default_context()
        transport = smtplib.SMTP_SSL if port == 465 else smtplib.SMTP
        with transport(env("SMTP_HOST"), port, timeout=10,
                       **({"context": context} if port == 465 else {})) as smtp:
            if port != 465:
                smtp.starttls(context=context)
            if env("SMTP_USERNAME"):
                smtp.login(env("SMTP_USERNAME"), env("SMTP_PASSWORD"))
            smtp.send_message(message)
    except (OSError, ValueError, smtplib.SMTPException) as exc:
        logger.warning("Authentication email delivery failed: %s", type(exc).__name__)
        raise MailDeliveryError from exc
    logger.info("Authentication email accepted by SMTP for recipient domain %s", email.rsplit("@", 1)[-1])
