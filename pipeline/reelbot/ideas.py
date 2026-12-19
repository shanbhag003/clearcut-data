"""Ask the LLM for new claims the existing recipes can test, and send them to Telegram to pick."""

from __future__ import annotations

import json
import re

from . import config, telegram
from .llm import complete_json
from .topics import sync_topics
from .recipes import CATALOG
from .store import get_store

# The channel's niche. Instagram learns who to show a reel to from what an account keeps repeating, so every
# idea stays inside it: no city weather, no politics, no celebrity or business stories.
NICHE = """Myths about the universe, tested with science: space and black holes, Earth and its climate, physics,
time, the oceans, life and evolution, the human body and brain."""
NICHE_RECIPES = ("story",)

PROMPT = """You find popular beliefs about how the universe works that people repeat but rarely check, for a short-video
science channel. Its niche, and the only subject area you may propose from:
{niche}

Propose {n} NEW topics that can be tested with exactly one of these recipes (use its params exactly):

{catalog}

Pick the ones with a jaw-drop answer: things millions believe, a current event in science people are searching for,
or a question a curious 15-year-old would ask ("Do black holes really suck things in?", "Is there no gravity in space?").
Each must be settled by published science with numbers. Avoid these existing topic ids: {existing}

Return JSON: {{"topics": [{{"id": "kebab-case-id", "recipe": "...", "claim": "question as people would say it",
"params": {{...}}, "why": "one line on why people will argue about it"}}]}}
"""


def propose(n: int = 5) -> list[dict]:
    if config.DAILY_THEME == "news":  # the daily run finds its own event; weekly myth ideas would only pile up
        print("Skipped: the daily theme is news. Set DAILY_THEME=myths to get myth ideas again.")
        return []
    store = get_store()
    state = store.get_json("state.json", {})
    sync_topics(state)
    topics = state["topics"]
    catalog = "\n".join(f"- {name}: {desc}" for name, desc in CATALOG.items() if name in NICHE_RECIPES)
    out = complete_json(PROMPT.format(niche=NICHE, n=n, catalog=catalog, existing=", ".join(topics)))
    proposed = []
    for t in (out.get("topics") if isinstance(out, dict) else None) or []:
        tid = re.sub(r"[^a-z0-9-]", "", str(t.get("id", "")).lower())[:40]
        if not tid or tid in topics or t.get("recipe") not in NICHE_RECIPES or not isinstance(t.get("params"), dict):
            continue
        topic = {"id": tid, "recipe": t["recipe"], "claim": str(t["claim"]), "params": t["params"], "status": "proposed"}
        topics[tid] = topic
        proposed.append(topic)
        if telegram.enabled():
            telegram.send_message(
                f"💡 {topic['claim']}\n{t.get('why', '')}\n{json.dumps(topic['params'])}",
                telegram.buttons([("➕ Queue", f"q:{tid}"), ("Skip", f"s:{tid}")]),
            )
        else:
            print(f"proposed {tid}: {topic['claim']} {topic['params']}")
    store.put_json("state.json", state)
    return proposed
