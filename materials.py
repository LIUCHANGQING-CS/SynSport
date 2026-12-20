"""File formats allowed for questionnaire materials."""
from pathlib import PurePath

MAX_BYTES = 32 * 1024 * 1024
PROJECT_LIMIT = 256 * 1024 * 1024
FORMATS = {
    ".pdf": ("application/pdf", "pdf"),
    ".png": ("image/png", "image"),
    ".jpg": ("image/jpeg", "image"),
    ".jpeg": ("image/jpeg", "image"),
    ".webp": ("image/webp", "image"),
    ".gif": ("image/gif", "image"),
    ".mp4": ("video/mp4", "video"),
    ".webm": ("video/webm", "video"),
    ".mp3": ("audio/mpeg", "audio"),
    ".m4a": ("audio/mp4", "audio"),
    ".wav": ("audio/wav", "audio"),
    ".ogg": ("audio/ogg", "audio"),
    ".oga": ("audio/ogg", "audio"),
    ".doc": ("application/msword", "document"),
    ".docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", "document"),
    ".pptx": ("application/vnd.openxmlformats-officedocument.presentationml.presentation", "document"),
    ".xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "document"),
    ".txt": ("text/plain", "document"),
    ".csv": ("text/csv", "document"),
    ".odt": ("application/vnd.oasis.opendocument.text", "document"),
}
SCHEMA = """
CREATE TABLE IF NOT EXISTS question_materials (
    id TEXT PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES projects(id),
    name TEXT NOT NULL, mime TEXT NOT NULL, kind TEXT NOT NULL, content BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS material_project ON question_materials(project_id);
"""


def format_for(name, data):
    suffix = PurePath(name).suffix.lower()
    signatures = {
        ".pdf": data.startswith(b"%PDF-"),
        ".png": data.startswith(b"\x89PNG\r\n\x1a\n"),
        ".jpg": data.startswith(b"\xff\xd8\xff"),
        ".jpeg": data.startswith(b"\xff\xd8\xff"),
        ".webp": data.startswith(b"RIFF") and data[8:12] == b"WEBP",
        ".gif": data.startswith((b"GIF87a", b"GIF89a")),
        ".mp4": len(data) >= 24 and data[4:8] == b"ftyp" and b"moov" in data,
        ".webm": data.startswith(b"\x1a\x45\xdf\xa3") and b"\x16\x54\xae\x6b" in data and b"\x1f\x43\xb6\x75" in data,
        ".mp3": (data.startswith(b"ID3") or
                 len(data) >= 4 and data[0] == 0xFF and data[1] & 0xE0 == 0xE0),
        ".m4a": data[4:8] == b"ftyp",
        ".wav": data.startswith(b"RIFF") and data[8:12] == b"WAVE",
        ".ogg": data.startswith(b"OggS"),
        ".oga": data.startswith(b"OggS"),
        ".doc": data.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"),
    }
    if suffix in {".docx", ".pptx", ".xlsx", ".odt"}:
        signatures[suffix] = data.startswith(b"PK\x03\x04")
    if suffix in {".txt", ".csv"}:
        try:
            data.decode("utf-8")
            signatures[suffix] = b"\x00" not in data
        except UnicodeDecodeError:
            return None
    return FORMATS.get(suffix) if signatures.get(suffix) else None
