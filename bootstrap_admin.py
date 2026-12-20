"""Provision the administrator identity controlled by deployment configuration."""
import os
import re
import secrets

from argon2.exceptions import InvalidHashError, VerificationError

from backend.accounts.security import audit, hasher, password_hash, password_login_bucket

SCHEMA = """
CREATE TABLE IF NOT EXISTS deployment_administrator (
    singleton INTEGER PRIMARY KEY CHECK(singleton=1),
    account INTEGER NOT NULL UNIQUE REFERENCES accounts(id)
);
"""


def is_managed(connection, account):
    return connection.execute("SELECT 1 FROM deployment_administrator WHERE account=?", (account,)).fetchone() is not None


def sync(connection):
    email = os.getenv("SYNSPORT_ADMIN_EMAIL", "").strip().casefold()
    password = os.getenv("SYNSPORT_ADMIN_PASSWORD", "")
    configured = connection.execute("""SELECT a.id,a.role,a.password_hash,e.email FROM deployment_administrator d
        JOIN accounts a ON a.id=d.account LEFT JOIN verified_emails e ON e.account=a.id WHERE d.singleton=1""").fetchone()
    if not email and not password and not configured:
        return
    if (not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email) or len(email) > 254
            or not 16 <= len(password) <= 256 or not password.strip()):
        raise RuntimeError("Set SYNSPORT_ADMIN_EMAIL and SYNSPORT_ADMIN_PASSWORD (16–256 characters) together.")

    occupied = connection.execute("SELECT account FROM verified_emails WHERE email=? COLLATE NOCASE", (email,)).fetchone()
    if occupied and (not configured or occupied["account"] != configured["id"]):
        raise RuntimeError("SYNSPORT_ADMIN_EMAIL is already assigned to another account.")
    if not configured:
        account = connection.execute("INSERT INTO accounts(username,password_hash,role) VALUES(?,?,'admin')",
                                     ("admin-" + secrets.token_hex(12), password_hash(password))).lastrowid
        connection.execute("INSERT INTO verified_emails VALUES(?,?)", (account, email))
        connection.execute("INSERT INTO deployment_administrator VALUES(1,?)", (account,))
        audit(connection, None, "deployment_admin_created", account)
        return

    account = configured["id"]
    try:
        current_password = hasher.verify(configured["password_hash"], password)
    except (InvalidHashError, VerificationError):
        current_password = False
    if current_password and configured["email"] == email and configured["role"] == "admin":
        return

    stored = configured["password_hash"] if current_password else password_hash(password)
    connection.execute("UPDATE accounts SET password_hash=?,role='admin' WHERE id=?", (stored, account))
    connection.execute("INSERT INTO verified_emails VALUES(?,?) ON CONFLICT(account) DO UPDATE SET email=excluded.email",
                       (account, email))
    connection.execute("DELETE FROM sessions WHERE account=?", (account,))
    connection.execute("DELETE FROM auth_links WHERE account=?", (account,))
    connection.execute("DELETE FROM login_limits WHERE username=?", (password_login_bucket(email, True),))
    audit(connection, None, "deployment_admin_updated", account)
