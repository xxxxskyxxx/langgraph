"""Generate images for each shot via Higgsfield Nano Banana 2 in parallel."""

from __future__ import annotations

import asyncio
import logging

from ..clients.higgsfield import HiggsfieldClient
from ..schemas import GraphState, Shot

logger = logging.getLogger(__name__)


async def _render_one(client: HiggsfieldClient, shot: Shot, ref_lookup: dict[str, str]) -> Shot:
    ref_urls = [ref_lookup[rid] for rid in shot.image_prompt.character_reference_ids if rid in ref_lookup]
    try:
        url = await client.generate(
            prompt_json=shot.image_prompt.model_dump(),
            character_reference_urls=ref_urls,
            aspect_ratio=shot.image_prompt.aspect_ratio,
            resolution=shot.image_prompt.resolution,
        )
        shot.image_url = url
    except Exception as e:
        logger.exception("Image generation failed for %s", shot.shot_id)
        shot.image_error = str(e)
    return shot


async def render_node(state: GraphState) -> dict:
    client = HiggsfieldClient()
    ref_lookup = {r.id: r.image_url for r in state.request.references}

    rendered = await asyncio.gather(
        *[_render_one(client, shot, ref_lookup) for shot in state.shots]
    )
    return {"shots": list(rendered)}
