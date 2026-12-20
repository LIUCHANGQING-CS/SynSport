"""Execute only due, independently approved retention requests."""
from backend.accounts.security import audit
from backend.research.collection import purge_expired

SCHEMA = """
CREATE TABLE IF NOT EXISTS retention_requests (
    id INTEGER PRIMARY KEY,
    survey TEXT NOT NULL REFERENCES surveys(slug),
    due TEXT NOT NULL,
    reason TEXT NOT NULL,
    requester INTEGER NOT NULL REFERENCES accounts(id),
    approver INTEGER REFERENCES accounts(id),
    approval_reason TEXT,
    status TEXT NOT NULL DEFAULT 'requested'
       CHECK(status IN ('requested','approved','cancelled','completed')),
    created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed TEXT,
    CHECK(approver IS NULL OR approver != requester)
);
CREATE UNIQUE INDEX IF NOT EXISTS active_retention_request ON retention_requests(survey)
WHERE status IN ('requested','approved');
"""


def due_retention(connection):
    return connection.execute("""SELECT r.id,r.survey,r.due,r.approver FROM retention_requests r
        JOIN surveys s ON s.slug=r.survey WHERE r.status='approved' AND s.status='archived'
        AND r.due<=date('now') ORDER BY r.due,r.id""").fetchall()


def execute_retention(connection):
    connection.execute("BEGIN IMMEDIATE")
    purge_expired(connection)
    actions = []
    for request in due_retention(connection):
        slug = request["survey"]
        connection.execute("DELETE FROM dispositions WHERE response_id IN (SELECT id FROM responses WHERE survey=?)", (slug,))
        responses = connection.execute("DELETE FROM responses WHERE survey=?", (slug,)).rowcount
        pilot = connection.execute("DELETE FROM pilot_responses WHERE survey=?", (slug,)).rowcount
        connection.execute("DELETE FROM pilot_versions WHERE survey=?", (slug,))
        connection.execute("DELETE FROM response_starts WHERE survey=?", (slug,))
        connection.execute("DELETE FROM recruitment_codes WHERE survey=?", (slug,))
        connection.execute("UPDATE retention_requests SET status='completed',completed=CURRENT_TIMESTAMP WHERE id=?", (request["id"],))
        audit(connection, request["approver"], "retention_executed", slug,
              f"Scheduled worker; request {request['id']}; {responses} response records and {pilot} pilot records")
        actions.append({"request": request["id"], "survey": slug, "responses": responses, "pilot": pilot})
    return actions
