"""Fail-closed storage checks and explicit provisioning for Docker."""
import os
from pathlib import Path
import sys

DATA_DIRECTORY = Path("/app/data")
DATABASE_FILE = DATA_DIRECTORY / "synsport.sqlite3"


def require_persistent_storage(database):
    if database != DATABASE_FILE or database.parent.resolve() != DATA_DIRECTORY:
        raise RuntimeError(f"Persistent SQLite must use {DATABASE_FILE}.")
    mounts = Path("/proc/self/mountinfo").read_text().splitlines()
    if not any(fields[4] == str(DATA_DIRECTORY) and "rw" in fields[5].split(",")
               for fields in map(str.split, mounts)):
        raise RuntimeError(f"Missing writable persistent mount at {DATA_DIRECTORY}.")
    if not os.access(DATA_DIRECTORY, os.R_OK | os.W_OK | os.X_OK):
        raise RuntimeError(f"{DATA_DIRECTORY} must be writable by the SynSport container user.")
    for path in (database, database.with_suffix(".sqlite3-wal"), database.with_suffix(".sqlite3-shm")):
        if path.is_symlink() or (path.exists() and not path.is_file()):
            raise RuntimeError(f"Unexpected SQLite storage entry: {path.name}.")


def provision():
    from backend.app import database, initialize_database

    require_persistent_storage(database)
    for path in (database.with_suffix(".sqlite3-wal"), database.with_suffix(".sqlite3-shm")):
        if path.exists():
            raise RuntimeError(f"Found {path.name}; investigate or restore the matching database first.")
    # O_EXCL also rejects an existing zero-byte file and concurrent provisioning.
    fd = os.open(database, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    os.close(fd)
    initialize_database(provisioning=True)


if __name__ == "__main__":
    if sys.argv[1:] != ["initialize"]:
        raise SystemExit("Usage: python -m backend.storage initialize")
    provision()
