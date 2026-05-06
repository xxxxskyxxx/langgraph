"""Convert shot blueprints into typed Shot objects with image/video prompts."""

from __future__ import annotations

import logging
from typing import Any

from ..schemas import (
    CameraSpec,
    CompositionSpec,
    GraphState,
    ImagePrompt,
    LightingSpec,
    Shot,
    VideoPrompt,
)

logger = logging.getLogger(__name__)


def _build_image_prompt(
    blueprint: dict[str, Any],
    aspect_ratio: str,
    resolution: str,
    ref_index: dict[str, str],
) -> ImagePrompt:
    subjects = blueprint.get("subjects", [])
    used_ref_ids: list[str] = []
    for s in subjects:
        ref_id = s.get("ref_id")
        if ref_id and ref_id in ref_index:
            used_ref_ids.append(ref_id)

    return ImagePrompt(
        shot_id=blueprint.get("shot_id", "S?"),
        scene_description=blueprint.get("scene_description", ""),
        subjects=subjects,
        composition=CompositionSpec(**blueprint["composition"]),
        camera=CameraSpec(**blueprint["camera"]),
        lighting=LightingSpec(**blueprint["lighting"]),
        color_palette=blueprint.get("color_palette", []),
        atmosphere=blueprint.get("atmosphere", ""),
        style_keywords=blueprint.get("style_keywords", []),
        aspect_ratio=aspect_ratio,
        resolution=resolution,
        negative=blueprint.get("negative", []),
        character_reference_ids=used_ref_ids,
    )


def _build_kling_prompt(blueprint: dict[str, Any], image_prompt: ImagePrompt) -> VideoPrompt:
    motion = blueprint.get("kling_motion") or blueprint.get("scene_description", "")
    cam = image_prompt.camera
    style_tail = ", ".join(image_prompt.style_keywords[:6])
    full = (
        f"{motion} "
        f"Camera: {cam.type} with {cam.lens}, {cam.angle}, {cam.movement}. "
        f"Lighting: {image_prompt.lighting.setup}, {image_prompt.lighting.mood}. "
        f"Atmosphere: {image_prompt.atmosphere}. Style: {style_tail}."
    ).strip()

    return VideoPrompt(
        model="kling-2.1",
        prompt=full,
        negative_prompt=", ".join(image_prompt.negative) or None,
        duration_seconds=blueprint.get("duration_seconds", 5.0),
        aspect_ratio=image_prompt.aspect_ratio,
        camera_motion=cam.movement,
        motion_strength=0.6,
        extra={
            "mode": "pro",
            "cfg_scale": 0.5,
            "image_guided": True,
        },
    )


def _build_seedance_prompt(blueprint: dict[str, Any], image_prompt: ImagePrompt) -> VideoPrompt:
    motion = blueprint.get("seedance_motion") or blueprint.get("scene_description", "")
    cam = image_prompt.camera
    full = (
        f"{motion} "
        f"Shot on {cam.type}, {cam.lens}, {cam.shot_size}, {cam.movement}. "
        f"Lighting tone: {image_prompt.lighting.color_temperature}, {image_prompt.lighting.mood}. "
        f"Color palette: {', '.join(image_prompt.color_palette)}. "
        f"Mood: {image_prompt.atmosphere}."
    ).strip()

    return VideoPrompt(
        model="seedance-2",
        prompt=full,
        negative_prompt=", ".join(image_prompt.negative) or None,
        duration_seconds=blueprint.get("duration_seconds", 5.0),
        aspect_ratio=image_prompt.aspect_ratio,
        camera_motion=cam.movement,
        motion_strength=0.55,
        extra={
            "resolution": image_prompt.resolution,
            "physics_strength": 0.7,
            "image_guided": True,
        },
    )


async def compose_node(state: GraphState) -> dict:
    req = state.request
    ref_index = {r.id: r.image_url for r in req.references}

    shots: list[Shot] = []
    for bp in state.shot_blueprints:
        try:
            image_prompt = _build_image_prompt(
                bp, req.aspect_ratio.value, req.resolution.value, ref_index
            )
            shot = Shot(
                shot_id=bp.get("shot_id", f"S{bp.get('order', 0):02d}"),
                order=bp.get("order", len(shots) + 1),
                title=bp.get("title", "Untitled"),
                beat=bp.get("beat", ""),
                duration_seconds=bp.get("duration_seconds", 5.0),
                image_prompt=image_prompt,
                kling_prompt=_build_kling_prompt(bp, image_prompt),
                seedance_prompt=_build_seedance_prompt(bp, image_prompt),
            )
            shots.append(shot)
        except Exception as e:
            logger.exception("Failed to compose shot from blueprint: %s", bp.get("shot_id"))
            return {"errors": state.errors + [f"compose:{bp.get('shot_id')}: {e}"]}

    shots.sort(key=lambda s: s.order)
    return {"shots": shots}
