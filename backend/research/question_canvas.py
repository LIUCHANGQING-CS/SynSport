"""Versioned content blocks for questionnaire prompts."""
from typing import Annotated, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator

MaterialID = Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{32}$")]
BlockText = Annotated[str, StringConstraints(min_length=1, max_length=4000)]
Label = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class Placement(BaseModel, extra="forbid"):
    x: int = Field(ge=0, le=100, strict=True)
    y: int = Field(ge=0, le=100, strict=True)
    width: int = Field(ge=15, le=100, strict=True)
    height: int = Field(ge=12, le=100, strict=True)

    @model_validator(mode="after")
    def inside_canvas(self):
        if self.x + self.width > 100 or self.y + self.height > 100:
            raise ValueError("Keep canvas elements inside the page.")
        return self


class Block(BaseModel, extra="forbid"):
    placement: Placement | None = None


class TextBlock(Block):
    kind: Literal["text"]
    text: BlockText


class CodeBlock(Block):
    kind: Literal["code"]
    text: BlockText
    language: Annotated[str, StringConstraints(strip_whitespace=True, max_length=32)] = ""


class LinkBlock(Block):
    kind: Literal["link"]
    url: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2048)]
    label: Label = ""

    @field_validator("url")
    @classmethod
    def web_url(cls, value):
        if any(character.isspace() or ord(character) < 32 for character in value) or chr(92) in value:
            raise ValueError("Use an HTTP or HTTPS link.")
        url = urlsplit(value)
        if url.scheme not in {"http", "https"} or not url.hostname or url.username is not None or url.password is not None:
            raise ValueError("Use an HTTP or HTTPS link without embedded credentials.")
        return value


class FileBlock(Block):
    kind: Literal["file"]
    material_id: MaterialID
    label: Label = ""


ContentBlock = Annotated[TextBlock | CodeBlock | LinkBlock | FileBlock, Field(discriminator="kind")]


class PresetBackground(BaseModel, extra="forbid"):
    kind: Literal["preset"]
    palette: Literal["mist", "sand", "sage", "lavender", "graphite"]


class ColourBackground(BaseModel, extra="forbid"):
    kind: Literal["color"]
    color: Annotated[str, StringConstraints(pattern=r"^#[a-fA-F0-9]{6}$")]


class ImageBackground(BaseModel, extra="forbid"):
    kind: Literal["image"]
    material_id: MaterialID


QuestionBackground = Annotated[PresetBackground | ColourBackground | ImageBackground, Field(discriminator="kind")]
