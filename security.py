"""Research identities, opaque sessions and project-scoped roles."""
import hashlib
import hmac
import secrets
import time

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import HTTPException, Request

COOKIE = "synsport_session"
SESSION_SECONDS = 8 * 3600

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
  id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK(role IN ('admin','researcher'))
);
CREATE TABLE IF NOT EXISTS account_numbers (
  number INTEGER PRIMARY KEY AUTOINCREMENT,
  account_id INTEGER NOT NULL UNIQUE REFERENCES accounts(id),
  code TEXT GENERATED ALWAYS AS (printf('SS%04d', number)) STORED UNIQUE
);
CREATE TRIGGER IF NOT EXISTS account_number_on_insert AFTER INSERT ON accounts
BEGIN INSERT INTO account_numbers(account_id) VALUES(NEW.id); END;
CREATE TABLE IF NOT EXISTS sessions (
  digest TEXT PRIMARY KEY, account INTEGER NOT NULL REFERENCES accounts(id),
  expires INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS sessions_expiry ON sessions(expires);
CREATE TABLE IF NOT EXISTS audit (
  id INTEGER PRIMARY KEY, actor INTEGER, event TEXT NOT NULL, target TEXT NOT NULL,
  detail TEXT NOT NULL, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit
BEGIN SELECT RAISE(ABORT,'audit records are append-only'); END;
CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit
BEGIN SELECT RAISE(ABORT,'audit records are append-only'); END;
CREATE TABLE IF NOT EXISTS login_limits (
  username TEXT PRIMARY KEY, attempts INTEGER NOT NULL, window INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS login_limits_window ON login_limits(window);
"""


hasher = PasswordHasher()
dummy_hash = hasher.hash(secrets.token_urlsafe(32))


def password_hash(password: str) -> str:
    return hasher.hash(password)


def legacy_hash(password: str, salt: str) -> str:
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=32768,
                            r=8, p=1, maxmem=64 * 1024**2).hex()
    return f"{salt}:{digest}"


def session_digest(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def password_login_bucket(identifier, by_email):
    return session_digest(("email:" if by_email else "username:") + identifier)


def audit(db, actor, event, target="", detail=""):
    db.execute("INSERT INTO audit(actor,event,target,detail) VALUES(?,?,?,?)",
               (actor, event, str(target), detail))


def login_account(db, username, by_email):
    if by_email:
        return db.execute("""SELECT accounts.id, accounts.password_hash
            FROM accounts JOIN verified_emails ON verified_emails.account=accounts.id
            WHERE verified_emails.email=?""", (username,)).fetchone()
    return db.execute("SELECT id,password_hash FROM accounts WHERE username=?", (username,)).fetchone()


def login_limited(db, bucket, now):
    return db.execute("""SELECT 1 FROM login_limits
        WHERE username=? AND window>? AND attempts>=8""", (bucket, now - 900)).fetchone() is not None


def verify_login(db, username: str, password: str, previous="", *, by_email=False):
    bucket = password_login_bucket(username, by_email)
    # Retry once if another request changes the credential while we verify it.
    for _ in range(2):
        if login_limited(db, bucket, int(time.time())):
            return None, 429
        account = login_account(db, username, by_email)
        stored = account["password_hash"] if account else dummy_hash
        legacy = not stored.startswith("$argon2")
        try:
            matches = (hmac.compare_digest(legacy_hash(password, stored.split(":")[0]), stored)
                       if legacy else hasher.verify(stored, password))
        except (VerificationError, ValueError):
            matches = False
        replacement = None
        if account and matches and (legacy or hasher.check_needs_rehash(stored)):
            replacement = password_hash(password)

        db.execute("BEGIN IMMEDIATE")
        now = int(time.time())
        if login_limited(db, bucket, now):
            return None, 429
        current = login_account(db, username, by_email)
        if current != account:
            db.rollback()
            continue
        if not current or not matches:
            db.execute("DELETE FROM login_limits WHERE window<=?", (now - 900,))
            db.execute("""INSERT INTO login_limits VALUES(?,1,?)
                          ON CONFLICT(username) DO UPDATE SET attempts=attempts+1""", (bucket, now))
            audit(db, current["id"] if current else None, "login_failed")
            return None, 401
        db.execute("DELETE FROM login_limits WHERE username=?", (bucket,))
        if replacement:
            db.execute("UPDATE accounts SET password_hash=? WHERE id=?", (replacement, current["id"]))
        return issue_session(db, current["id"], previous), 200
    return None, 401


def issue_session(db, account_id, previous="", event="login"):
    now = int(time.time())
    db.execute("DELETE FROM sessions WHERE expires<=? OR digest=?", (now, session_digest(previous)))
    token = secrets.token_urlsafe(32)
    db.execute("INSERT INTO sessions VALUES(?,?,?)", (session_digest(token), account_id, now + SESSION_SECONDS))
    audit(db, account_id, event)
    return token


def authenticate(db, request: Request):
    if request.method not in {"GET", "HEAD", "OPTIONS"} and request.headers.get("X-SynSport-Request") != "1":
        raise HTTPException(403, "Request verification header required.")
    token = request.cookies.get(COOKIE, "")
    row = db.execute("""SELECT accounts.id,username,role,account_numbers.code AS account_code FROM sessions
                     JOIN accounts ON accounts.id=sessions.account
                     JOIN account_numbers ON account_numbers.account_id=accounts.id
                     WHERE digest=? AND expires>?""",
                     (session_digest(token), int(time.time()))).fetchone()
    if not row:
        raise HTTPException(401, "Sign in to continue.")
    return row


def project_access(db, user, project_id):
    project = db.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
    if not project or (user["role"] != "admin" and project["owner"] != user["id"]):
        raise HTTPException(404, "Research project not found.")
    return project
