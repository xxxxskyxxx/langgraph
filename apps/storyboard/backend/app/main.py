"""FastAPI entrypoint for the storyboard generator."""

from __future__ import annotations

import base64
import logging
import os
import uuid
from typing import Any

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import ValidationError

from .graph import graph
from .schemas import (
    AspectRatio,
    CharacterRef,
    FormatPreset,
    GraphState,
    Resolution,
    StoryboardRequest,
    StoryboardResponse,
)

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("storyboard")

app = FastAPI(title="Storyboard Generator", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "*").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/options")
async def options() -> dict[str, list[str]]:
    return {
        "aspect_ratios": [a.value for a in AspectRatio],
        "resolutions": [r.value for r in Resolution],
        "formats": [f.value for f in FormatPreset],
    }


@app.post("/uploads", response_model=CharacterRef)
async def upload_reference(
    name: str = Form(...),
    role: str = Form("character"),
    description: str = Form(""),
    file: UploadFile = File(...),
) -> CharacterRef:
    """Convert an uploaded image into a data URL the graph can pass to Higgsfield."""
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(400, detail="Only image uploads are supported.")
    raw = await file.read()
    if len(raw) > 8 * 1024 * 1024:
        raise HTTPException(413, detail="Image too large (max 8MB).")
    encoded = base64.b64encode(raw).decode("ascii")
    data_url = f"data:{file.content_type};base64,{encoded}"
    return CharacterRef(
        id=f"ref_{uuid.uuid4().hex[:8]}",
        name=name.strip(),
        role="product" if role == "product" else "character",
        description=description.strip() or None,
        image_url=data_url,
    )


@app.post("/storyboard", response_model=StoryboardResponse)
async def create_storyboard(payload: dict[str, Any]) -> StoryboardResponse:
    try:
        request = StoryboardRequest.model_validate(payload)
    except ValidationError as e:
        raise HTTPException(422, detail=e.errors()) from e

    initial = GraphState(request=request)
    try:
        final = await graph.ainvoke(initial)
    except Exception as e:
        logger.exception("Graph execution failed")
        raise HTTPException(500, detail=f"Graph error: {e}") from e

    # final is a dict-like state from LangGraph; rebuild typed state.
    final_state = GraphState.model_validate(final)
    if final_state.errors:
        logger.warning("Graph completed with errors: %s", final_state.errors)

    return StoryboardResponse(
        project_id=f"sb_{uuid.uuid4().hex[:10]}",
        format_preset=request.format_preset,
        aspect_ratio=request.aspect_ratio,
        resolution=request.resolution,
        logline=final_state.logline or "",
        shots=final_state.shots,
    )


def run() -> None:
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
        reload=bool(os.getenv("RELOAD", "")),
    )


if __name__ == "__main__":
    run()
