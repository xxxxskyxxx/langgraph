"""Pydantic schemas shared by API + LangGraph nodes."""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class AspectRatio(str, Enum):
    CF_SQUARE = "1:1"
    CF_PORTRAIT = "4:5"
    SHORTS = "9:16"
    WIDESCREEN = "16:9"
    CINEMA = "2.39:1"


class Resolution(str, Enum):
    HD = "1080p"
    QHD = "2K"
    UHD = "4K"


class FormatPreset(str, Enum):
    CF = "cf"
    MOVIE = "movie"
    SHORTS = "shorts"
    MUSIC_VIDEO = "music_video"


class CharacterRef(BaseModel):
    id: str
    name: str
    role: Literal["character", "product"] = "character"
    description: str | None = None
    image_url: str
    """URL or data URL accessible to Higgsfield."""


class StoryboardRequest(BaseModel):
    story: str = Field(..., description="Free-form story description")
    references: list[CharacterRef] = Field(default_factory=list)
    aspect_ratio: AspectRatio = AspectRatio.WIDESCREEN
    resolution: Resolution = Resolution.QHD
    format_preset: FormatPreset = FormatPreset.MOVIE
    shot_count: int | None = Field(
        None, ge=1, le=30, description="Override auto-selected shot count"
    )
    style_notes: str | None = Field(None, description="Additional director notes")


class CameraSpec(BaseModel):
    type: str = Field(..., description="Camera body, e.g. 'ARRI Alexa 35'")
    lens: str = Field(..., description="Lens, e.g. '35mm anamorphic T2.0'")
    angle: str = Field(..., description="e.g. 'low angle', 'eye-level'")
    movement: str = Field(..., description="e.g. 'static', 'slow dolly in'")
    shot_size: str = Field(..., description="e.g. 'medium close-up', 'wide establishing'")


class LightingSpec(BaseModel):
    setup: str
    color_temperature: str
    mood: str


class CompositionSpec(BaseModel):
    framing: str
    rule: str
    depth_of_field: str


class ImagePrompt(BaseModel):
    """Detailed JSON prompt for the image generator (Higgsfield / Nano Banana 2)."""

    shot_id: str
    scene_description: str
    subjects: list[dict[str, Any]]
    composition: CompositionSpec
    camera: CameraSpec
    lighting: LightingSpec
    color_palette: list[str]
    atmosphere: str
    style_keywords: list[str]
    aspect_ratio: str
    resolution: str
    negative: list[str] = Field(default_factory=list)
    character_reference_ids: list[str] = Field(default_factory=list)


class VideoPrompt(BaseModel):
    """Prompt payload for a video model (Kling / Seedance)."""

    model: Literal["kling-2.1", "seedance-2"]
    prompt: str
    negative_prompt: str | None = None
    duration_seconds: float = 5.0
    aspect_ratio: str
    camera_motion: str
    motion_strength: float = Field(0.5, ge=0.0, le=1.0)
    seed: int | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


class Shot(BaseModel):
    shot_id: str
    order: int
    title: str
    beat: str = Field(..., description="Story beat / purpose of this shot")
    duration_seconds: float = 5.0
    image_prompt: ImagePrompt
    image_url: str | None = None
    image_error: str | None = None
    kling_prompt: VideoPrompt
    seedance_prompt: VideoPrompt


class StoryboardResponse(BaseModel):
    project_id: str
    format_preset: FormatPreset
    aspect_ratio: AspectRatio
    resolution: Resolution
    logline: str
    shots: list[Shot]


class GraphState(BaseModel):
    """Mutable LangGraph state."""

    request: StoryboardRequest
    logline: str | None = None
    shot_blueprints: list[dict[str, Any]] = Field(default_factory=list)
    shots: list[Shot] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
