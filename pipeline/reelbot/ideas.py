"""Ask the LLM for new claims the existing recipes can test, and send them to Telegram to pick."""

from __future__ import annotations

import json
import re

from . import telegram
from .llm import complete_json
from .topics import sync_topics
from .recipes import CATALOG
from .store import get_store

PROMPT = """You find popular beliefs that people repeat but rarely check, for a short-video channel that tests claims with data.
Propose {n} NEW topics that can be tested with exactly one of these recipes (use its params exactly):

{catalog}

Mix data recipes with "sourced_claim" myths (famous "facts" about science, space, the body, history, animals).
Prefer claims with a strong cultural hook (sayings, stereotypes about cities, things people argue about),
spread across different countries. Avoid these existing topic ids: {existing}

Return JSON: {{"topics": [{{"id": "kebab-case-id", "recipe": "...", "claim": "question as people would say it",
"params": {{...}}, "why": "one line on why people will argue about it"}}]}}
In params you may add "hook": the claim as a short headline with the key phrase wrapped in *asterisks*.
"""


def propose(n: int = 5) -> list[dict]:
    store = get_store()
    state = store.get_json("state.json", {})
    sync_topics(state)
    topics = state["topics"]
    catalog = "\n".join(f"- {name}: {desc}" for name, desc in CATALOG.items())
    out = complete_json(PROMPT.format(n=n, catalog=catalog, existing=", ".join(topics)))
    proposed = []
    for t in (out.get("topics") if isinstance(out, dict) else None) or []:
        tid = re.sub(r"[^a-z0-9-]", "", str(t.get("id", "")).lower())[:40]
        if not tid or tid in topics or t.get("recipe") not in CATALOG or not isinstance(t.get("params"), dict):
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
