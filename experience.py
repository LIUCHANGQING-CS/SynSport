"""Configuration captured in each published participant experience."""
from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Message = Annotated[str, StringConstraints(strip_whitespace=True, max_length=240)]


HexColor = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}$")]


def contrast(first, second):
    def luminance(color):
        channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        linear = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in channels]
        return sum(channel * weight for channel, weight in zip(linear, (0.2126, 0.7152, 0.0722)))
    low, high = sorted((luminance(first), luminance(second)))
    return (high + 0.05) / (low + 0.05)


class Appearance(BaseModel):
    model_config = ConfigDict(extra="forbid")
    heading_font: Literal["inherit", "system", "serif", "humanist", "classic", "mono"] = "inherit"
    text_size: Literal["standard", "large", "extra_large"] = "standard"
    spacing: Literal["compact", "standard", "relaxed"] = "standard"
    corners: Literal["square", "soft", "rounded"] = "soft"
    palette: Literal["preset", "custom"] = "preset"
    accent: HexColor = "#174fae"
    surface: HexColor = "#ffffff"
    ink: HexColor = "#14243c"

    @model_validator(mode="after")
    def readable_palette(self):
        if self.palette == "custom" and min(contrast(self.ink, self.surface),
                                            contrast(self.accent, self.surface),
                                            contrast("#ffffff", self.accent)) < 4.5:
            raise ValueError("Custom colours must have at least 4.5:1 contrast for text, links and buttons.")
        return self


ParticipationMode = Literal["anonymous", "identified", "choice"]
IdentityKey = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,47}$")]
IdentityValue = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class IdentityField(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: IdentityKey
    label: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


LEGACY_FIELDS = [{"key": "name", "label": "Name"}, {"key": "student_id", "label": "Student ID"}]


def participation_policy(settings):
    settings = settings or {}
    mode = settings.get("participation_mode")
    if mode:
        return mode, settings.get("identity_fields", [])
    return ("choice", LEGACY_FIELDS) if settings.get("allow_identified") else ("anonymous", [])


class CollectionWindow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    opens_at: Annotated[str, StringConstraints(pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")] | None = None
    closes_at: Annotated[str, StringConstraints(pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$")] | None = None

    @model_validator(mode="after")
    def check_window(self):
        for date in (self.opens_at, self.closes_at):
            if date:
                datetime.fromisoformat(date)
        if self.opens_at and self.closes_at and self.opens_at >= self.closes_at:
            raise ValueError("Collection must close after it opens.")
        return self


class Experience(CollectionWindow):
    theme: Literal["academic", "forest", "slate"] = "academic"
    font: Literal["system", "serif", "humanist", "classic", "mono"] = "system"
    appearance: Appearance | None = None
    recruitment_mode: Literal["open", "invitation"] = "open"
    collection_protocol: Literal["session_v1"] | None = None
    allow_anonymous_withdrawal: bool = False
    allow_identified: bool = False
    participation_mode: ParticipationMode | None = None
    identity_fields: list[IdentityField] = Field(default_factory=list, max_length=8)

    @model_validator(mode="after")
    def check_identity_fields(self):
        keys = {field.key for field in self.identity_fields}
        labels = {field.label.casefold() for field in self.identity_fields}
        if len(keys) != len(self.identity_fields) or len(labels) != len(self.identity_fields):
            raise ValueError("Identity field keys and labels must be unique.")
        collects_identity = self.participation_mode in ("identified", "choice")
        if collects_identity != bool(self.identity_fields):
            raise ValueError("Configure at least one required identity field for identified participation.")
        return self

    progress: bool = True
    animate_progress: bool = False
    feedback: Message = ""
    feedback_every: int = Field(default=3, ge=1, le=50)
    break_every: int = Field(default=0, ge=0, le=50)
    estimated_minutes: int = Field(default=0, ge=0, le=180)
    assistant: bool = False
    illustration: Literal["none", "classroom"] = "none"
    completion_animation: bool = False
    thanks: Message = ""


def recruitment_status(status, experience, now=None):
    if status != "open":
        return status
    current = (now or datetime.now(timezone.utc)).strftime("%Y-%m-%dT%H:%M")
    settings = experience or {}
    if settings.get("closes_at") and current >= settings["closes_at"]:
        return "closed"
    if settings.get("opens_at") and current < settings["opens_at"]:
        return "scheduled"
    return status
