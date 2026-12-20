"""Account-scoped, unpublished editor snapshots and temporary attachments."""
import re


def new_kind(slot):
    match = re.fullmatch(r"new-(survey|quiz)(?:-[a-f0-9]{32})?", slot or "")
    return match[1] if match else None


SCHEMA = """
CREATE TABLE IF NOT EXISTS working_drafts (
    account INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    slot TEXT NOT NULL, revision INTEGER NOT NULL, snapshot TEXT NOT NULL,
    PRIMARY KEY(account,slot)
);
CREATE TABLE IF NOT EXISTS working_draft_files (
    account INTEGER NOT NULL, slot TEXT NOT NULL, id TEXT NOT NULL,
    filename TEXT NOT NULL, mime TEXT NOT NULL, content BLOB NOT NULL,
    PRIMARY KEY(account,slot,id),
    FOREIGN KEY(account,slot) REFERENCES working_drafts(account,slot) ON DELETE CASCADE
);
"""
MAX_SNAPSHOT_BYTES = 20 * 1024 * 1024
