"""LLM prompt templates used by graph nodes."""

from __future__ import annotations

DIRECTOR_SYSTEM = """You are an award-winning commercial director and DP collaborating with a
storyboard generator. Your job is to translate a brief into a shot list with
cinematic specificity. Every shot must read as if it came from a top-tier
CF / film / shorts production: deliberate composition, motivated camera, and
lighting that supports emotion. Reuse the same physical descriptions for
recurring characters/products to maintain consistency across shots.

You always answer with strict JSON matching the requested schema. No prose,
no markdown fences, no commentary."""


SHOT_BREAKDOWN_USER = """STORY:
{story}

FORMAT: {format_preset}
ASPECT RATIO: {aspect_ratio}
TARGET RESOLUTION: {resolution}
DIRECTOR NOTES: {style_notes}
SHOT COUNT: {shot_count}

REFERENCES (people / products that recur — keep visual continuity):
{references_block}

Return JSON of shape:
{{
  "logline": "<one sentence pitch>",
  "shots": [
    {{
      "shot_id": "S01",
      "order": 1,
      "title": "<3-6 word slug>",
      "beat": "<story purpose of the shot>",
      "duration_seconds": 4.0,
      "subjects": [
        {{"name": "<exact ref name or 'Crowd'>", "ref_id": "<id from references or null>",
          "action": "<physical action>"}}
      ],
      "scene_description": "<2-4 sentence vivid description, present tense>",
      "composition": {{
        "framing": "<e.g. medium close-up>",
        "rule": "<e.g. rule of thirds, centered symmetry, leading lines>",
        "depth_of_field": "<e.g. shallow f/2.0, deep focus>"
      }},
      "camera": {{
        "type": "<specific body, e.g. ARRI Alexa 35, RED V-Raptor, Sony FX6>",
        "lens": "<focal length + character, e.g. 35mm anamorphic T2.0>",
        "angle": "<low angle / eye-level / overhead / dutch>",
        "movement": "<static / slow dolly-in / handheld / crane up / whip pan>",
        "shot_size": "<wide / medium / close-up / extreme close-up>"
      }},
      "lighting": {{
        "setup": "<key light direction, fill, rim, practicals>",
        "color_temperature": "<e.g. 3200K tungsten + 5600K window>",
        "mood": "<e.g. moody chiaroscuro, soft luminous>"
      }},
      "color_palette": ["#hex", "#hex", "#hex"],
      "atmosphere": "<haze, rain, neon, dust, breath, etc.>",
      "style_keywords": ["cinematic", "film grain", "anamorphic flare", ...],
      "negative": ["blurry", "low quality", "extra fingers", ...],
      "kling_motion": "<one paragraph describing motion for Kling AI: subject motion + camera move + duration cues>",
      "seedance_motion": "<one paragraph for Seedance 2: emphasize physics, choreography, transitions>"
    }}
  ]
}}

RULES:
- Match shot count to format: CF=4-6, shorts=5-8, music_video=8-12, movie=10-15. Respect override if provided.
- Every shot referencing a known person/product must include their ref_id.
- Use specific gear names (no generic "DSLR"); choose lenses appropriate to shot size.
- Keep wardrobe / lighting era / color palette continuous across the storyboard unless the story requires a shift.
- Aspect ratio {aspect_ratio} must be respected in framing choices."""
