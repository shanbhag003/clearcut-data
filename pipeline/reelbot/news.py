"""The daily topic: one event from the last two days that's worth explaining ("The world, explained").

Claude searches the news and shortlists a few events; code then checks what it can: the date is recent, the story is
new to the channel, and at least two independent source pages open for our fact checker. The story recipe does the
real fact-checking afterwards, word for word. Nothing is posted without the owner's approval.
"""

from __future__ import annotations

import concurrent.futures
import datetime as dt
import re
from typing import Any
from urllib.parse import urlparse

from .recipes.sourced_claim import _page_text, _research

MAX_AGE_DAYS = 2
MIN_SOURCES = 2
# Stories the owner says are done, whatever their past reels were titled.
ALSO_COVERED = ["The Strait of Hormuz, and ships or oil there (done: no more reels on it)"]

PICK_PROMPT = """You are the editor of "The world, explained": one 50-second reel a day that explains a recent world event in
plain words to a curious general audience, many of them in India.
{brief}

Search the news and shortlist the 5 best events that HAPPENED in the last 48 hours, best first. Check each one's date:
an old event with a new article about it doesn't count. Mix subjects: economy, science, space, technology, climate,
health, sport, culture, world affairs.

A good pick:
- is being talked about, and touches ordinary people or makes them ask "wait, why?"
- is confirmed by at least two independent major outlets or an official source, and its main facts are settled
- has one clear idea to explain, and something real to show in 3D or on a map (a place, a machine, an animal, a building)
Leave out: gore, individual crimes, private people, celebrity gossip, rumours, claims only one side of a war makes,
anything that needs the channel to take a political side, and stock, crypto or medical tips.

Already covered, so don't pick the same story or a small update to it:
{claim}

Return JSON only: {{"events": [{{"id": "kebab-case-id", "event_date": "YYYY-MM-DD",
"question": "the question the reel answers, as people would say it, under 80 characters",
"subject": "what the story is about, in 2-4 words",
"brief": "4-6 sentences: what happened and when, the idea to explain, why now, why it matters to ordinary people, what is
still disputed or unknown, and the real thing to show",
"sources": ["https://... the exact article or official page", ...3-5 pages on different sites]}}, ...]}}"""


def _loads(url: str) -> bool:
    try:
        return len(_page_text(url)) > 1500
    except Exception:
        return False


def _recent(value: Any, today: dt.date) -> bool:
    try:
        age = (today - dt.date.fromisoformat(str(value)[:10])).days
    except ValueError:
        return False
    return -1 <= age <= MAX_AGE_DAYS  # -1: already tomorrow somewhere in the world


def usable(events: Any, taken: dict[str, Any], today: dt.date, loads=_loads) -> tuple[list[dict[str, Any]], list[str]]:
    """(topics ready for the story recipe, why the others were left out)."""
    topics, notes = [], []
    for e in events if isinstance(events, list) else []:
        if not isinstance(e, dict):
            continue
        question = " ".join(str(e.get("question") or "").split())
        tid = "news-" + re.sub(r"[^a-z0-9-]", "", str(e.get("id") or "").lower())[:34].strip("-")
        if not question or not e.get("brief") or tid == "news-":
            notes.append(f"{question or tid}: incomplete")
            continue
        if tid in taken or tid in {t["id"] for t in topics}:
            notes.append(f"{question}: already used")
            continue
        if not _recent(e.get("event_date"), today):
            notes.append(f"{question}: not from the last two days ({e.get('event_date')})")
            continue
        urls = list(dict.fromkeys(u for u in e.get("sources") or [] if isinstance(u, str) and u.startswith("https://")))[:6]
        with concurrent.futures.ThreadPoolExecutor(6) as pool:
            good = [u for u, ok in zip(urls, pool.map(loads, urls)) if ok]
        if len({urlparse(u).netloc.lower().removeprefix("www.") for u in good}) < MIN_SOURCES:
            notes.append(f"{question}: fewer than {MIN_SOURCES} sources open for the fact checker")
            continue
        brief = (f"{e['brief']} It happened on {e['event_date']}. Verify every figure. Pages known to load: {' , '.join(good)}. "
                 "Some news sites block our checker: if a page can't be opened, quote another one.")
        topics.append({"id": tid, "recipe": "story", "claim": question, "status": "queued",
                       "params": {"claim": question, "style": "news", "brief": brief}})
    return topics, notes


def find(state: dict[str, Any], today: dt.date | None = None) -> list[dict[str, Any]]:
    """Today's candidates, best first."""
    today = today or dt.datetime.now(dt.timezone.utc).date()
    taken = state.get("topics", {})
    covered = [t.get("claim", "") for t in taken.values() if t.get("status") in ("drafted", "failed")][-60:] + ALSO_COVERED
    out = _research("\n".join(f"- {c}" for c in covered) or "- nothing yet", f"today is {today.isoformat()} (UTC).", PICK_PROMPT)
    topics, notes = usable(out.get("events") if isinstance(out, dict) else None, taken, today)
    for n in notes:
        print(f"news: left out: {n}")
    return topics
