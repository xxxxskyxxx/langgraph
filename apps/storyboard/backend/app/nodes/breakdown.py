"""Story → shot blueprints via Claude."""

from __future__ import annotations

import json
import logging
import os
import re

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage

from ..prompts import DIRECTOR_SYSTEM, SHOT_BREAKDOWN_USER
from ..schemas import FormatPreset, GraphState

logger = logging.getLogger(__name__)

_DEFAULT_SHOT_COUNTS = {
    FormatPreset.CF: 5,
    FormatPreset.SHORTS: 6,
    FormatPreset.MUSIC_VIDEO: 10,
    FormatPreset.MOVIE: 12,
}


def _format_references(refs) -> str:
    if not refs:
        return "(none)"
    lines = []
    for r in refs:
        desc = r.description or ""
        lines.append(f"- id={r.id} | name={r.name} | role={r.role} | desc={desc}")
    return "\n".join(lines)


def _strip_code_fence(text: str) -> str:
    text = text.strip()
    fence = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, re.DOTALL)
    if fence:
        return fence.group(1).strip()
    return text


async def breakdown_node(state: GraphState) -> dict:
    req = state.request
    shot_count = req.shot_count or _DEFAULT_SHOT_COUNTS[req.format_preset]

    user = SHOT_BREAKDOWN_USER.format(
        story=req.story,
        format_preset=req.format_preset.value,
        aspect_ratio=req.aspect_ratio.value,
        resolution=req.resolution.value,
        style_notes=req.style_notes or "(none)",
        shot_count=shot_count,
        references_block=_format_references(req.references),
    )

    model = ChatAnthropic(
        model=os.getenv("ANTHROPIC_MODEL", "claude-opus-4-7"),
        temperature=0.7,
        max_tokens=8000,
    )

    response = await model.ainvoke(
        [SystemMessage(content=DIRECTOR_SYSTEM), HumanMessage(content=user)]
    )
    raw = response.content if isinstance(response.content, str) else str(response.content)
    raw = _strip_code_fence(raw)

    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as e:
        logger.error("Director model returned non-JSON: %s", raw[:500])
        raise ValueError(f"Shot breakdown parse failed: {e}") from e

    return {
        "logline": parsed.get("logline", ""),
        "shot_blueprints": parsed.get("shots", []),
    }
