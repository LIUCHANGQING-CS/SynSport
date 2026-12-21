"""Server evidence for confirmed starts, restricted recruitment and timed items."""
import hashlib
import json
import math
import secrets
import time

from fastapi import HTTPException

from backend.research.instruments import applicable, check_answers

PROTOCOL = "session_v1"
ATTEMPT_SECONDS = 24 * 60 * 60
SCHEMA = """
CREATE TABLE IF NOT EXISTS recruitment_codes (
    survey TEXT NOT NULL REFERENCES surveys(slug) ON DELETE CASCADE,
    digest TEXT NOT NULL, claimed TEXT,
    PRIMARY KEY(survey,digest)
);
CREATE TABLE IF NOT EXISTS response_starts (
    id TEXT PRIMARY KEY,
    survey TEXT NOT NULL REFERENCES surveys(slug) ON DELETE CASCADE,
    consent_version TEXT NOT NULL, started REAL NOT NULL, submitted REAL
);
CREATE INDEX IF NOT EXISTS response_starts_survey ON response_starts(survey,consent_version);
CREATE TABLE IF NOT EXISTS timed_items (
    attempt TEXT NOT NULL REFERENCES response_starts(id) ON DELETE CASCADE,
    position INTEGER NOT NULL, started REAL NOT NULL, deadline REAL NOT NULL,
    sequence INTEGER NOT NULL DEFAULT 0, answer TEXT, received REAL,
    sealed REAL, timed_out INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY(attempt,position)
);
"""


def key(slug, value):
    return hashlib.sha256(f"{slug}:{value}".encode()).hexdigest()


def uses_sessions(survey):
    return (survey["experience"] or {}).get("collection_protocol") == PROTOCOL


def restricted(survey):
    return (survey["experience"] or {}).get("recruitment_mode") == "invitation"


def new_codes(connection, survey, count):
    values = [secrets.token_urlsafe(24) for _ in range(count)]
    connection.executemany("INSERT INTO recruitment_codes(survey,digest) VALUES(?,?)",
                           ((survey, key(survey, value)) for value in values))
    return values


def start(connection, survey, attempt, invitation, now):
    current = connection.execute("SELECT * FROM response_starts WHERE id=?", (attempt,)).fetchone()
    if current:
        if current["submitted"] is not None or current["started"] <= now - ATTEMPT_SECONDS:
            raise HTTPException(409, "This attempt has ended.")
        return
    if restricted(survey):
        if not invitation or not connection.execute("""UPDATE recruitment_codes SET claimed=?
                WHERE survey=? AND digest=? AND claimed IS NULL""", (attempt, survey["slug"], key(survey["slug"], invitation))).rowcount:
            raise HTTPException(403, "This invitation code is unavailable.")
    connection.execute("INSERT INTO response_starts(id,survey,consent_version,started) VALUES(?,?,?,?)",
                       (attempt, survey["slug"], survey["consent_version"], now))


def require_start(connection, survey, attempt, now):
    if not connection.execute("""SELECT 1 FROM response_starts WHERE id=? AND consent_version=? AND submitted IS NULL
                                 AND started>?""", (attempt, survey["consent_version"], now - ATTEMPT_SECONDS)).fetchone():
        raise HTTPException(409, "Start or resume this questionnaire before submitting answers.")


def timed_action(connection, survey, attempt, position, payload, now):
    require_start(connection, survey, attempt, now)
    questions = survey["questions"]
    if not 0 <= position < len(questions) or not questions[position].get("time_limit_seconds"):
        raise HTTPException(404, "This question has no time limit.")
    question = questions[position]
    row = connection.execute("SELECT * FROM timed_items WHERE attempt=? AND position=?", (attempt, position)).fetchone()
    if not row:
        if payload.action != "start":
            raise HTTPException(409, "Start this question before answering.")
        # A resumed attempt can move past expired items, but can hold only one active timer.
        connection.execute("""UPDATE timed_items SET sealed=?,timed_out=(answer IS NULL)
            WHERE attempt=? AND sealed IS NULL AND deadline<=?""", (now, attempt, now))
        if connection.execute("SELECT 1 FROM timed_items WHERE attempt=? AND sealed IS NULL", (attempt,)).fetchone():
            raise HTTPException(409, "Finish the previous timed question first.")
        connection.execute("INSERT INTO timed_items(attempt,position,started,deadline) VALUES(?,?,?,?)",
                           (attempt, position, now, now + question["time_limit_seconds"]))
        row = connection.execute("SELECT * FROM timed_items WHERE attempt=? AND position=?", (attempt, position)).fetchone()
    if row["sealed"] is None and payload.action != "start":
        answer = row["answer"]
        if now < row["deadline"] and payload.sequence > row["sequence"]:
            proposed = payload.answer
            invalid = check_answers([question | {"show_if": None, "required": True}], [proposed])
            answer = None if invalid else json.dumps(proposed, ensure_ascii=False)
            connection.execute("""UPDATE timed_items SET sequence=?,answer=?,received=?
                                  WHERE attempt=? AND position=?""",
                               (payload.sequence, answer, now, attempt, position))
        if payload.action == "finish" or now >= row["deadline"]:
            if now < row["deadline"] and answer is None and question.get("required", True):
                raise HTTPException(422, "Provide a complete answer or wait for the timer.")
            connection.execute("UPDATE timed_items SET sealed=?,timed_out=? WHERE attempt=? AND position=?",
                               (now, int(now >= row["deadline"] and answer is None), attempt, position))
        row = connection.execute("SELECT * FROM timed_items WHERE attempt=? AND position=?", (attempt, position)).fetchone()
    return {"remaining_ms": max(0, min(question["time_limit_seconds"] * 1000, math.ceil((row["deadline"] - now) * 1000))),
            "sealed": row["sealed"] is not None, "sequence": row["sequence"],
            "answer": json.loads(row["answer"]) if row["answer"] is not None else None,
            "timed_out": bool(row["timed_out"])}


def verify_timing(connection, survey, attempt, answers, timeouts):
    questions = survey["questions"]
    visited = {row["position"]: row for row in connection.execute(
        "SELECT * FROM timed_items WHERE attempt=?", (attempt,))}
    evidence = []
    expected = []
    for index, question in enumerate(questions):
        if not question.get("time_limit_seconds"):
            continue
        included = applicable(question, questions, answers)
        row = visited.get(index)
        if included:
            if not row or row["sealed"] is None or (
                json.loads(row["answer"]) if row["answer"] is not None else None
            ) != answers[index]:
                raise HTTPException(409, "Review the recorded timed answers before submitting.")
            if row["timed_out"]:
                expected.append(index)
        if row:
            evidence.append({"position": index, "started_epoch": row["started"], "deadline_epoch": row["deadline"],
                             "last_received_epoch": row["received"], "sealed_epoch": row["sealed"],
                             "included_in_final_branch": included, "complete_answer_recorded": row["answer"] is not None,
                             "timed_out": bool(row["timed_out"]) if row["sealed"] is not None else None})
    if expected != timeouts:
        raise HTTPException(409, "Submitted timeout flags differ from the timed record.")
    return evidence


def metrics(connection, survey):
    if not uses_sessions(survey):
        return None
    row = connection.execute("""SELECT COUNT(*) AS started,COUNT(submitted) AS submitted
        FROM response_starts WHERE survey=? AND consent_version=?""",
                             (survey["slug"], survey["consent_version"])).fetchone()
    started, submitted = row["started"], row["submitted"]
    return {"consented_starts": started, "submitted": submitted,
            "completion_rate": round(100 * submitted / started, 1) if started else None,
            "recruitment_mode": "invitation" if restricted(survey) else "open"}


def purge_expired(connection):
    # Keep consented-start counts, but remove temporary, unsubmitted answers after expiry.
    return connection.execute("""DELETE FROM timed_items WHERE attempt IN (
        SELECT id FROM response_starts WHERE submitted IS NULL AND started<=?)""", (time.time() - ATTEMPT_SECONDS,)).rowcount
