"""Fixture executed inside a disposable production-shaped Docker container."""
import sys
import time
from urllib.request import Request, urlopen

from backend.app import db
from backend.accounts.security import COOKIE, audit, issue_session, password_hash


if sys.argv[1:] == ["seed"]:
    with db() as connection:
        accounts = []
        for label in ("organizer", "player"):
            account = connection.execute(
                "INSERT INTO accounts(username,password_hash,role) VALUES(?,?,'researcher')",
                (label, password_hash("isolated-fixture-password")),
            ).lastrowid
            accounts.append(account)
            connection.execute("INSERT INTO verified_emails VALUES(?,?)",
                               (account, f"{label}@graduate.utm.my"))
        organizer, player = accounts
        starts = int(time.time()) + 3600
        activity = connection.execute("""INSERT INTO activities
            (organizer,title,sport,skill,starts_at,ends_at,venue,location,booking,capacity,rules,status)
            VALUES(?,'Persistence test','badminton','beginner',?,?,'Hall','Court','unconfirmed',5,'','published')""",
                                      (organizer, starts, starts + 3600)).lastrowid
        connection.execute("INSERT INTO participants VALUES(?,?)", (activity, player))
        connection.execute("INSERT INTO messages(sender,recipient,body) VALUES(?,?,'Persist this message')",
                           (player, organizer))
        connection.execute("INSERT INTO login_limits VALUES('fixture-limit',2,?)", (int(time.time()),))
        audit(connection, player, "login_failed")
        print(issue_session(connection, player))
else:
    # Check the previously issued session through the actual HTTP service.
    request = Request("http://127.0.0.1:8000/api/auth/me", headers={"Cookie": f"{COOKIE}={sys.argv[1]}"})
    with urlopen(request, timeout=5) as response:
        assert response.status == 200
    with db() as connection:
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert not connection.execute("PRAGMA foreign_key_check").fetchall()
        print("\n".join(connection.iterdump()))
