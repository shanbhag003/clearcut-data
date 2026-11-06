"""A recipe turns a topic (claim + parameters) into tested facts and a draft storyboard.

Recipes are deterministic code: they fetch data, run the test and write the
template narration. The LLM may only reword narration afterwards (see writer.py).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class RecipeResult:
    scenes: list[dict[str, Any]]
    # Human-readable fact sheet shown at review time: label -> value.
    facts: dict[str, str]
    sources: list[str]
    verdict: str
    confidence: str
    summary: str
    hashtags: list[str] = field(default_factory=list)
    # The two or three numbers that settle the claim, shown under the verdict.
    key_numbers: list[str] = field(default_factory=list)
    # "How we checked": every step and its numbers, written by code so the caption
    # can be defended line by line. Short lines: they are read on a phone.
    method: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)
    # Corner label: TESTED for claim checks, EXPLAINED for explainers (numbered separately).
    format: str = "TESTED"
    # Accent colour for the video: lime | heat | rain | ice | money (see video/src/theme.ts).
    theme: str = "lime"
    # What the opening illustration shows (AI-generated, never contains data). None = no illustration.
    illustration: str | None = None
    # The place the claim is about, e.g. "Mumbai, India", so the illustration and its check get it right.
    place: str = ""
    # Story mode: the world that stays on screen (video/src/worlds) and its data.
    world: str | None = None
    world_data: dict[str, Any] = field(default_factory=dict)
    # What people would search for ("Black hole"), and the reel's ask to pass it on.
    subject: str = ""
    share: str = ""
    # Raw inputs for the independent checks in verify.py. Never saved with the draft.
    raw: dict[str, Any] = field(default_factory=dict, repr=False)


Recipe = Callable[[dict[str, Any]], RecipeResult]

_REGISTRY: dict[str, Recipe] = {}
# One-line descriptions the idea generator uses to propose valid topics.
CATALOG: dict[str, str] = {}


def recipe(name: str, description: str) -> Callable[[Recipe], Recipe]:
    def register(fn: Recipe) -> Recipe:
        _REGISTRY[name] = fn
        CATALOG[name] = description
        return fn

    return register


def run_recipe(name: str, params: dict[str, Any]) -> RecipeResult:
    if name not in _REGISTRY:
        raise KeyError(f"Unknown recipe '{name}'. Known: {', '.join(_REGISTRY)}")
    return _REGISTRY[name](params)


from . import after_rain, climate_then_now, explainer, sourced_claim, story, tradeoff, weather_days  # noqa: E402,F401  (register themselves)
