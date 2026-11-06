"""Story mode: a reel told in short beats over one world that stays on screen (see video/src/story).

A research agent writes the beats. As in the other recipes, code decides what survives: every beat that
states a fact must carry a quote found word for word on an allowed page, and every number on screen or in
the voiceover must be a verified fact, a formula over facts, or in that beat's own checked quote.
Beats that fail are dropped; if too many fail, the research runs once more.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from .. import config
from . import RecipeResult, recipe
from .explainer import _allowed, _numbers
from .sourced_claim import _allowed_source, _caveat, _fmt, _research, _verified, safe_eval, verify_quote

RESEARCH_PROMPT = """You write the script of a fast, gripping 50-second science reel for a curious general audience.
Topic: "{claim}"
{brief}
Use web search. Prefer primary sources (NOAA, NASA, WMO, IPCC, peer-reviewed papers), then Wikipedia and major outlets.

The first beat must state the myth outright, in words anyone gets: its chapter is "THE MYTH", its headline starts "The
myth:" and so does its narration. Viewers must know from the first second what is being tested. The last factual beat answers it, with a stamp: MYTH, TRUE or ONLY PARTLY.

The reel is 12-16 short beats, each 2-4 seconds when spoken. A beat changes the headline every time, so write like a
great documentary trailer: short, concrete, one idea per beat, each making you want the next. Group beats into 4-6
chapters. Lead with the surprise. Be accurate above all: if the honest answer is "partly", say so.

Rules:
- Explain it like you're talking to a 5-year-old: short everyday words, one simple picture running through the whole reel ("the ocean has a fever"), no jargon. Stay accurate: simple words, never wrong ones.
- Spell out every abbreviation (World Meteorological Organization, not WMO).
- narration: at most 14 words. headline: at most 7 words, with one *accent* phrase in asterisks. No sentence fragments
  that only make sense with sound off.
- Every factual beat has "url" and "quote": 8-30 words copied exactly from that page that support the beat. A beat with
  no factual claim (the opening question) sets "open": true instead.
- Every number in a beat must be a fact it lists in "refs", or appear in its own quote. Facts have a short exact quote
  containing the number. Formulas may use fact ids, numbers, + - * / and parentheses.
- stamp: optional, at most 3 words, used on at most 3 beats, for the moments that should land hardest.


Pick the one world the whole reel happens in, and direct it: "world" on each beat says what's on screen. Change it on
every beat, so the camera is always going somewhere. Show what the narration is talking about.
A callout names something on screen. Use at most 4 in a reel, never on a beat with a stat or stamp, and never repeat the
headline in it.
- "EarthGlobe" (Earth, climate, oceans, places). Fields: lon, lat, zoom (0.95 whole planet to 1.8 close), heat 0-1 and
  warm 0-1 (a heat mass on the equator, 0 = west Pacific, 1 = South America), cool 0-1 (cold tongue in the east
  Pacific), winds 0-1, spikes (how many of "pillars" stand), pins (ids from "pins"), highlight (a country's English name).
- "Cosmos" (space, gravity, time, light, physics). Fields: focus (sun | mercury | venus | earth | moon | mars | jupiter |
  saturn | blackhole), zoom (1 = solar system, 4 = close up), orbits 0-1, grid 0-1 (warped space-time around the focus),
  pull 0-1 (matter falling in), swap 0-1 (the Sun replaced by a black hole of the same weight), callout {{"label": "...", "sub": "2-4 words"}}.
- "HumanBody" (the body, brain, health, life). Fields: focus (whole | brain | eyes | heart | lungs | gut | muscle | bone |
  blood | skin), flow 0-1 (blood moving), lens 0 or 1 (a microscope lens opens over the body; set one of these to show what's in
  it: red 1 for red blood cells, bacteria 1, neurons 1, or red and bacteria together to compare them), callout {{"label": "...", "sub": "2-4 words"}}.

Return JSON only:
{{"world": "EarthGlobe" | "Cosmos" | "HumanBody",
 "facts": [{{"id": "snake_case", "label": "short label", "value": number, "unit": "...", "url": "https://...", "quote": "exact words"}}],
 "calculations": [{{"id": "snake_case", "label": "short label", "formula": "...", "unit": "..."}}],
 "beats": [{{"chapter": "THE QUESTION", "tag": "one word for where we are: a year, place, or body part", "headline": "...", "narration": "...", "refs": ["fact_id"],
            "url": "https://...", "quote": "exact words", "open": false,
            "stat": {{"ref": "id", "label": "SHORT LABEL", "prefix": "", "suffix": "", "decimals": 0}} or null,
            "stamp": "..." or null, "world": {{...what the world shows during this beat...}}}}],
 "subject": "the topic in 1-3 plain words people would search for, e.g. Black hole",
 "closing": {{"pass_on": "one short, surprising line about the answer that people will want to repeat to a friend, no numbers, true to the verdict",
             "share": "Send this to a friend who ... (fit the answer: 'still believes it' for a myth, 'doesn't believe it' if it's true)",
             "question": "a question that invites comments", "options": ["short", "short", "short"]}},
 "pillars": [{{"label": "SHORT", "ref": "id"}}],
 "pins": [{{"id": "short_id", "lat": number, "lon": number, "label": "place", "sub": "2-4 words, no numbers"}}],
 "analogy": "the one simple picture the reel uses, e.g. the ocean has a fever",
 "one_liner": "the honest answer in one plain sentence, no numbers",
 "limitations": ["one short honest caveat", "another"],
 "theme": "lime" | "heat" | "rain" | "ice" | "money",
 "hashtags": ["#..."]}}"""


WORLDS = ("EarthGlobe", "Cosmos", "HumanBody")  # video/src/worlds
MAX_CALLOUTS = 4
SHARE_MYTH = "Send this to a friend who still believes it."
SHARE_TRUE = "Send this to a friend who doesn't believe it."
SHARE_OTHER = "Send this to a friend who should see this."


def share_line(result: RecipeResult) -> str:
    """The ask at the end of a reel, which has to make sense with its answer."""
    if result.share:
        return result.share
    if result.world or result.verdict == "MYTH":
        return SHARE_MYTH
    return SHARE_TRUE if result.verdict in ("TRUE", "MOSTLY TRUE") else SHARE_OTHER


def share_last(scenes: list[dict[str, Any]], line: str) -> list[dict[str, Any]]:
    """Every reel ends by asking people to pass it on, whatever the wording pass did to the ending."""
    last = scenes[-1]
    if last.get("type") not in ("beat", "cta"):
        return scenes
    words = line.rstrip(".").split(" who ", 1)
    head = f"{words[0]} *who {words[1]}*" if len(words) == 2 else f"*{line.rstrip('.')}*"
    said = str(last.get("narration", ""))
    return [*scenes[:-1], {**last, "headline": head, "narration": said if "send this" in said.lower() else f"{line} Or comment below."}]


def _pass_on(close: dict[str, Any], one_liner: str) -> str:
    """A line worth repeating. Closings aren't source-checked, so they can't carry numbers."""
    for line in (str(close.get("pass_on") or "").strip(), one_liner.strip()):
        if line and len(line.split()) <= 14 and not re.search(r"\d", line):
            return line
    return ""


def _share(close: dict[str, Any]) -> str:
    line = str(close.get("share") or "").strip()
    return line if line.lower().startswith("send this to a friend") and len(line.split()) <= 14 and not re.search(r"\d", line) else ""


def myth_first(scene: dict[str, Any]) -> dict[str, Any]:
    """The first thing on screen says what's being tested, whatever the research or the writer called it."""
    head = str(scene.get("headline", ""))
    if "myth" not in head.lower():
        head = "The myth: " + head.rstrip(" ?")
    return {**scene, "chapter": "THE MYTH", "headline": head}


def _tidy_world(scenes: list[dict[str, Any]]) -> None:
    """Labels only where they add something: none over a stat or stamp, a few at most. A tag that never changes says nothing."""
    left = MAX_CALLOUTS
    for s in scenes:
        if not s["world"].get("callout"):
            continue
        if left and not s.get("stat") and not s.get("stamp"):
            left -= 1
        else:
            s["world"] = {k: v for k, v in s["world"].items() if k != "callout"}
    if len({s["tag"] for s in scenes}) == 1:
        for s in scenes:
            s["tag"] = ""


def _check(r: dict[str, Any], allowed: list[str] | None) -> tuple[dict, list, dict, dict, list, list]:
    """(facts, fact checks, calculations, values, beats that hold up, beat checks)."""
    facts, checks = _verified(r, allowed)
    values: dict[str, float] = {k: float(v["value"]) for k, v in facts.items()}
    calcs = {}
    for c in r.get("calculations", []):
        try:
            values[c["id"]] = safe_eval(c["formula"], values)
            calcs[c["id"]] = c
        except Exception:
            continue  # depends on a dropped fact
    beats, beat_checks = [], []
    for b in r.get("beats", []):
        words = " ".join(str(b.get(k) or "") for k in ("headline", "narration", "stamp"))
        known = _allowed([values[x] for x in b.get("refs", []) if x in values])
        if b.get("open"):
            ok, why = not _numbers(words) - known - _numbers(str(b.get("quote", ""))), "a number with no source"
            beats += [b] if ok else []
            if not ok:
                beat_checks.append({"id": f"beat:{b.get('headline', '')}", "label": f"Beat: {b.get('headline', '?')}", "url": "", "ok": False, "why": why})
            continue
        if not _allowed_source(b.get("url", ""), allowed):
            ok, why = False, "not an allowed source for this topic"
        else:
            ok, why = verify_quote(b.get("url", ""), b.get("quote", ""))
        if ok and not _numbers(words) <= known | _numbers(str(b.get("quote", ""))):
            ok, why = False, "uses a number that isn't one of its verified facts"
        stat = b.get("stat") or {}
        if ok and stat and stat.get("ref") not in values:
            ok, why = False, "its stat isn't a verified fact"
        beat_checks.append({"id": f"beat:{b.get('headline', '')}", "label": f"Beat: {str(b.get('headline', '?')).replace('*', '')}",
                            "url": b.get("url", ""), "ok": ok, "why": why})
        if ok:
            beats.append(b)
    return facts, checks, calcs, values, beats, beat_checks


@recipe(
    "story",
    "A science myth told in short beats over one 3D world that stays on screen (Earth, space or the human body), e.g. "
    "'Do black holes suck things in?'. Every beat is checked word for word at its source. "
    "params: claim (the myth or question, str), optional brief, allowed_domains.",
)
def story(params: dict[str, Any]) -> RecipeResult:
    from .. import visuals

    topic = params["claim"]
    allowed = params.get("allowed_domains")
    if not params.get("research"):
        params["research"] = _research(topic, params.get("brief", ""), RESEARCH_PROMPT)  # saved with the topic
    r = params["research"]
    facts, checks, calcs, values, beats, beat_checks = _check(r, allowed)
    failed = [c for c in checks + beat_checks if not c["ok"]]
    if failed and not params.get("research_retried"):
        fix = "These could not be verified (quote not found on that page, not an allowed site, or a number with no source). " \
              "Keep everything else the same, and find each on a different plain-HTML allowed page, copying the quote exactly: " + \
              "; ".join(f"{c['label']} ({c['why']}, {c['url']})" for c in failed)
        retry = _research(topic, (params.get("brief", "") + " " + fix).strip(), RESEARCH_PROMPT)
        params["research_retried"] = True
        again = _check(retry, allowed)
        if len(again[4]) >= len(beats):
            params["research"], r = retry, retry
            facts, checks, calcs, values, beats, beat_checks = again
    if len(beats) < 6:
        raise ValueError("Too few beats could be verified on their source pages "
                         f"({'; '.join(c['label'] + ': ' + c['why'] for c in beat_checks if not c['ok'])})")

    scenes: list[dict[str, Any]] = []
    for b in beats:
        scene: dict[str, Any] = {"type": "beat", "chapter": str(b.get("chapter", "")), "tag": str(b.get("tag", "")),
                                 "headline": str(b.get("headline", "")), "narration": str(b.get("narration", "")),
                                 "world": b.get("world") or {}}
        if b.get("stamp"):
            scene["stamp"] = str(b["stamp"]).upper()
        st = b.get("stat") or {}
        if st.get("ref") in values:
            scene["stat"] = {"value": round(values[st["ref"]], int(st.get("decimals") or 0)), "decimals": int(st.get("decimals") or 0),
                             "prefix": str(st.get("prefix") or ""), "suffix": str(st.get("suffix") or ""), "label": str(st.get("label", "")).upper()}
        scenes.append(scene)
    scenes[0] = myth_first(scenes[0])
    _tidy_world(scenes)
    close = r.get("closing") or {}
    # The closing beat flies back to the opening shot, so the reel loops seamlessly.
    last_world = {k: v for k, v in scenes[0]["world"].items() if k != "callout"}
    share = _share(close) or SHARE_MYTH
    ending = " ".join(x for x in (_pass_on(close, str(_caveat(r.get("one_liner")) or "")), share, "Or comment below.") if x)
    scenes.append({"type": "beat", "chapter": "PASS IT ON", "tag": "NEXT", "headline": "Follow for more *science myths*",
                   "narration": ending,
                   "card": {"question": str(close.get("question") or "Which myth should we test next?"),
                            "options": [str(o) for o in (close.get("options") or [])][:3], "follow": f"FOLLOW {config.HANDLE.upper()}"},
                   "world": last_world})

    world = params.get("world") or r.get("world")
    if world not in WORLDS:
        world = "Cosmos"
    world_data = visuals.world_data(world, values, r) if world else {}

    fact_sheet = {f"{v['label']} ({v.get('unit', '')})".replace(" ()", ""): f"{_fmt(values[k])} — {urlparse(v['url']).netloc}" for k, v in facts.items()}
    fact_sheet.update({f"{c['label']} ({c.get('unit', '')})".replace(" ()", ""): f"{_fmt(values[k])} = {c['formula']}" for k, c in calcs.items()})
    for b in beats:
        if not b.get("open"):
            fact_sheet[f"Beat: {str(b.get('headline', '')).replace('*', '')}"] = f"{b.get('narration', '')} — \"{b.get('quote', '')}\" ({urlparse(b['url']).netloc})"
    if _caveat(r.get("analogy")):
        fact_sheet["Analogy (wording, not a fact)"] = _caveat(r.get("analogy"))
    one_liner = _caveat(r.get("one_liner")) or ""
    if one_liner:
        fact_sheet["One-liner (wording, not a fact)"] = one_liner
    all_checks = checks + beat_checks
    fact_sheet["Sources verified"] = f"{sum(c['ok'] for c in all_checks)} of {len(all_checks)}"

    theme = r.get("theme", "lime") if r.get("theme") in ("lime", "heat", "rain", "ice", "money") else "lime"
    stats = [s["stat"] for s in scenes if s.get("stat")][:3]
    return RecipeResult(
        scenes=scenes,
        facts=fact_sheet,
        sources=sorted({f"{v['label']}: {v['url']}" for v in facts.values()}
                       | {f"{str(b.get('headline', '')).replace('*', '')}: {b['url']}" for b in beats if not b.get("open")}),
        verdict="EXPLAINED",
        confidence="",
        summary=one_liner,
        hashtags=[h for h in r.get("hashtags", []) if isinstance(h, str)][:4] or ["#science", "#mythbusting"],
        key_numbers=([one_liner] if one_liner else []) + [f"{s['label'].capitalize()}: {s['prefix']}{s['value']:.{s['decimals']}f}{s['suffix']}" for s in stats],
        method=[f"{v['label']}: {_fmt(values[k])} {v.get('unit', '')} ({urlparse(v['url']).netloc.removeprefix('www.')})".replace("  ", " ") for k, v in facts.items()]
        + [f"{c['label']} = {c['formula']} → {_fmt(values[k])} {c.get('unit', '')}".rstrip() for k, c in calcs.items()]
        + [f"Every statement in the video was checked word for word on its source page ({sum(c['ok'] for c in beat_checks)} of {len(beat_checks)})"],
        limitations=[str(x) for x in (r.get("limitations") or []) if not re.search(r"\d", str(x))][:3]
        + ["Figures are the published ones at the time of posting" + ("; forecasts can change." if "forecast" in str(beats).lower() else ".")],
        format="EXPLAINED",
        theme=theme,
        illustration=None,  # the world is the visual
        place=topic,
        world=world,
        world_data=world_data,
        subject=str(r.get("subject") or "").strip(),
        share=share,
        raw={"research": r, "values": values, "checks": all_checks},
    )
