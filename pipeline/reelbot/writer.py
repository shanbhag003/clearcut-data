"""Optional LLM pass that rewrites narration to sound less templated.

Guardrail: the rewrite is rejected scene-by-scene if it contains any number
that the template narration or scene data did not already contain.
"""

from __future__ import annotations

import json
import re
from typing import Any

from .llm import LLMUnavailable, complete_json

NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in NUM.findall(text)}


def _allowed_numbers(scene: dict[str, Any]) -> set[str]:
    allowed = _numbers(scene["narration"]) | _numbers(json.dumps(scene, ensure_ascii=False))
    # Rounded forms of allowed decimals are fine ("37.3" -> "37").
    for n in list(allowed):
        if "." in n:
            allowed.add(str(round(float(n))))
    return allowed


PROMPT = """You write voiceover for 45-second vertical data videos that test popular claims.
Rewrite each scene's narration so the whole thing flows as one punchy, curious, conversational story.

Rules:
- Keep the same facts and the same verdict. Do not add facts, numbers, causes or explanations that are not in the input.
- Use digits for numbers, never number words. Only use numbers that already appear in that scene.
- Write "percent" not "%". Max 25 words per scene. The first scene must stay a question.
- Return JSON: {{"narration": ["...", "..."]}} with exactly {n} strings, one per scene, in order.

Scenes:
{scenes}
"""


def polish(scenes: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[str]]:
    """Returns (scenes, notes). Falls back to template narration on any problem."""
    brief = [{"type": s["type"], "on_screen": s.get("headline", ""), "narration": s["narration"]} for s in scenes]
    try:
        out = complete_json(PROMPT.format(n=len(scenes), scenes=json.dumps(brief, indent=1, ensure_ascii=False)))
    except LLMUnavailable as e:
        return scenes, [f"LLM skipped ({e}); using template narration"]
    lines = out.get("narration") if isinstance(out, dict) else None
    if not isinstance(lines, list) or len(lines) != len(scenes):
        return scenes, ["LLM returned the wrong shape; using template narration"]

    notes, result = [], []
    for i, (scene, line) in enumerate(zip(scenes, lines)):
        line = str(line).strip()
        extra = _numbers(line) - _allowed_numbers(scene)
        if not line or extra or len(line.split()) > 40:
            reason = f"new numbers {sorted(extra)}" if extra else "empty or too long"
            notes.append(f"scene {i}: kept template ({reason})")
            result.append(scene)
        else:
            result.append({**scene, "narration": line})
    return result, notes
