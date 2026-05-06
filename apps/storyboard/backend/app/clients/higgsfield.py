"""Higgsfield Nano Banana 2 client.

Higgsfield's public API surface is referenced via env vars so it can be
swapped without code changes. The client expects a JSON image prompt plus
a list of character reference image URLs and returns a generated image URL.

If `HIGGSFIELD_API_KEY` is unset the client runs in stub mode and returns
a placeholder URL — useful for local development of the orchestration
layer without burning credits.
"""

from __future__ import annotations

import logging
import os
from typing import Any

import httpx

logger = logging.getLogger(__name__)

_RESOLUTION_TO_PIXELS = {
    "1080p": 1920,
    "2K": 2560,
    "4K": 3840,
}

_ASPECT_TO_DIMS = {
    "1:1": (1, 1),
    "4:5": (4, 5),
    "9:16": (9, 16),
    "16:9": (16, 9),
    "2.39:1": (239, 100),
}


def resolution_to_dimensions(aspect_ratio: str, resolution: str) -> tuple[int, int]:
    """Compute (width, height) for the longest side at the chosen resolution."""
    long_side = _RESOLUTION_TO_PIXELS.get(resolution, 2560)
    a, b = _ASPECT_TO_DIMS.get(aspect_ratio, (16, 9))
    if a >= b:
        width = long_side
        height = int(long_side * b / a)
    else:
        height = long_side
        width = int(long_side * a / b)
    # Round to nearest multiple of 8 (model-friendly)
    return (width - width % 8, height - height % 8)


class HiggsfieldClient:
    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str = "nano-banana-2",
        timeout: float = 120.0,
    ):
        self.api_key = api_key or os.getenv("HIGGSFIELD_API_KEY")
        self.base_url = (
            base_url or os.getenv("HIGGSFIELD_BASE_URL") or "https://api.higgsfield.ai/v1"
        ).rstrip("/")
        self.model = model
        self.timeout = timeout

    @property
    def stub_mode(self) -> bool:
        return not self.api_key

    async def generate(
        self,
        prompt_json: dict[str, Any],
        character_reference_urls: list[str],
        aspect_ratio: str,
        resolution: str,
    ) -> str:
        """Return a URL to the generated image."""
        width, height = resolution_to_dimensions(aspect_ratio, resolution)

        if self.stub_mode:
            logger.warning("HIGGSFIELD_API_KEY missing — returning placeholder image URL")
            seed = abs(hash(str(prompt_json))) % 10_000
            return (
                f"https://picsum.photos/seed/{seed}/{width}/{height}"
            )

        payload = {
            "model": self.model,
            "prompt": prompt_json,
            "character_references": character_reference_urls,
            "width": width,
            "height": height,
            "aspect_ratio": aspect_ratio,
            "preserve_character_consistency": True,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                f"{self.base_url}/images/generate", json=payload, headers=headers
            )
            resp.raise_for_status()
            data = resp.json()

        # Higgsfield returns either {"image_url": "..."} or {"images": [{"url": "..."}]}
        if "image_url" in data:
            return data["image_url"]
        if "images" in data and data["images"]:
            return data["images"][0].get("url") or data["images"][0].get("image_url")
        raise RuntimeError(f"Unexpected Higgsfield response shape: {data}")
