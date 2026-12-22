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

The reel is 11-13 short beats, each 3-5 seconds when spoken slowly, one idea per beat, told in this order:
1. THE MYTH (1 beat): what people believe.
2. WHAT'S TRUE (3-5 beats): the real science, one small step per beat, each step shown on screen before the next one
   uses it. Explain every cause in everyday words with something you can picture. Never use a word or idea you haven't
   explained yet: if you will say "the push", first show what pushes and why.
3. WHY THE MYTH FAILS (2-4 beats): where the myth goes wrong, using only what you've already explained.
4. WHAT REALLY HAPPENS (1-3 beats): what actually decides it, the answer a viewer can repeat to a friend.
5. THE VERDICT (1 beat): with its stamp.
Every beat follows from the one before. A 10-year-old who watched once must be able to retell it in three sentences.
A beat changes the headline every time: short, concrete, one idea per beat. Be accurate above all: if the honest
answer is "partly", say so.

Rules:
- Explain it like you're talking to a 5-year-old: short everyday words, one simple picture running through the whole reel ("the ocean has a fever"), no jargon. Stay accurate: simple words, never wrong ones.
- Spell out every abbreviation (World Meteorological Organization, not WMO).
- narration: at most 12 words, one simple idea. headline: at most 7 words, with one *accent* phrase in asterisks. No sentence fragments
  that only make sense with sound off.
- Every factual beat has "url" and "quote": 8-30 words copied exactly from that page that support the beat. A beat with
  no factual claim (the opening question) sets "open": true instead.
- Quote whole sentences from a page's text, never a table row or fact-sheet line: tables can't be checked, and a fact
  that can't be checked is dropped along with its beats. Give each fact's value exactly as its quote prints it
  (91,400,000 miles in the quote means value 91400000, unit miles).
- Every number in a beat must be a fact it lists in "refs", or appear in its own quote. Facts have a short exact quote
  containing the number. Formulas may use fact ids, numbers, + - * / and parentheses.
- stamp: optional, at most 3 words, used on at most 3 beats, for the moments that should land hardest.


Pick the one world the whole reel happens in, and direct it: "world" on each beat says what's on screen. Change it on
every beat, so the camera is always going somewhere. Show what the narration is talking about.
A callout names something on screen. Use at most 4 in a reel, never on a beat with a stat or stamp, and never repeat the
headline in it.
- "RealEarth" (the first choice for anything about Earth, weather, storms, oceans, day and night, Earth's spin): the
  real planet from NASA's satellite map, like a documentary. Fields: lon, lat (what faces the camera), zoom (1 whole
  planet, up to 4 close), clouds 0-1, night 0-1 (city lights on the dark side), spin 0-1 (the planet visibly turning),
  axis 0-1 (an arrow across the planet showing which way Earth turns), equator 0-1 (the equator, North and South),
  deflect 0-1 (two winds curving the way Earth's spin bends them), storms [{{"lat": 20, "lon": -60, "size": 11}}]
  (spiral storms, each spinning the right way for its half of the world), pins [{{"lat", "lon", "label", "sub"}}],
  callout {{"label": "...", "sub": "2-4 words"}}.
- "EarthGlobe" (a stylised globe, only for climate stories that need its heat masses or spikes). Fields: lon, lat, zoom (0.95 whole planet to 1.8 close), heat 0-1 and
  warm 0-1 (a heat mass on the equator, 0 = west Pacific, 1 = South America), cool 0-1 (cold tongue in the east
  Pacific), winds 0-1, spikes (how many of "pillars" stand), pins (ids from "pins"), highlight (a country's English name).
- "Cosmos" (space, gravity, time, light, physics). Fields: focus (sun | mercury | venus | earth | moon | mars | jupiter |
  saturn | blackhole), zoom (1 = solar system, 4 = close up), orbits 0-1, grid 0-1 (warped space-time around the focus),
  pull 0-1 (matter falling in), swap 0-1 (the Sun replaced by a black hole of the same weight), probe 0-1 (a spacecraft falling into the
  focus: glowing on entry, then on a parachute; use it whenever the narration talks about a probe or lander), callout {{"label": "...", "sub": "2-4 words"}}.
- "HumanBody" (the body, brain, health, life). Fields: focus (whole | brain | eyes | heart | lungs | gut | muscle | bone |
  blood | skin), flow 0-1 (blood moving), lens 0 or 1 (a microscope lens opens over the body; set one of these to show what's in
  it: red 1 for red blood cells, bacteria 1, neurons 1, or red and bacteria together to compare them), callout {{"label": "...", "sub": "2-4 words"}}.

- "Studio" (a plain dark backdrop, for companies and money, where the shots tell the story: give every beat a shot
  or a stat). No fields.
Make it feel like a motion-graphics explainer, not one camera move: something new must happen on every beat.
Every beat moves the world. At least 5 beats also set "shot", an explainer that takes over the middle of the screen
while the world dims behind: never two world-only beats in a row after the opening, never the same shot kind twice
in a row, at least 4 different kinds in a reel, and never a "stat" on a beat with a shot. Shot beats need sources
like any other beat, so give a compare or count the same "url" and "quote" as the facts it uses. Pick the shot that shows the idea best:
- {{"kind": "compare", "mode": "bars" | "sizes" | "race", "items": [{{"label": "Light", "ref": "fact_id", "prefix": "",
  "suffix": " km/s", "icon": "lightning"}}, ...2-3 items]}}: bars for amounts, sizes for how big things are (circle
  areas), race for speeds.
- {{"kind": "count", "groups": [{{"label": "Your cells", "ref": "fact_id", "suffix": " trillion", "icon": "cell"}}, ...2
  groups], "unit": "trillion"}}: dots that pop in, to compare two counts ("10 germs for 1 cell").
- {{"kind": "timeline", "points": [{{"year": "1982", "label": "2-4 words"}}, ...3-5], "now": index to highlight}}.
- {{"kind": "steps", "items": [{{"icon": "...", "label": "2-4 words"}}, ...2-4]}}: cause and effect, in order.
- {{"kind": "cards", "items": [{{"icon": "...", "tag": "1-2 words", "label": "2-4 words"}}, ...1-6]}}: things side by side.
  When a beat names a list ("the five senses", "the four seasons"), show every item in it, never a few of them.
- {{"kind": "person", "name": "...", "role": "what they do, where", "note": "2-5 words"}}: the scientist or explorer
  behind a finding, named in a source you cite.
- {{"kind": "layers", "body": "jupiter" | "saturn" | "earth" | "mars" | "moon" | "sun", "items": [{{"label": "outside"}},
  ...2-5 going inwards], "name": "Jupiter"}}: the real planet, cut open to show its insides (gas giants show gas
  thickening into liquid, with a fuzzy core). Only for something that really has layers inside it; never for steps.
- {{"kind": "tilt", "light": "north" | "south" | "both"}}: Earth's tilt and the Sun's light (seasons, day length).
- {{"kind": "photo", "search": "what the picture shows, 3-8 plain words", "caption": "optional, 2-6 words"}}: a real
  picture of the actual thing, filling the screen like a documentary: the camera pushes in and circles and arrows draw
  onto it (veins on the back of a hand, a lightning bolt over a city, Saturn's rings from a spacecraft, a red blood
  cell under a microscope). Use 2-3 per reel, on the beats where seeing the real thing makes the point. The search
  words describe something that exists in a real photo, never an idea. Or a ready photo: "photo": "<id>" from
  {photos}.
Icons: lightning, sound, eye, ear, nose, tongue, hand, brain, heart, cell, bacteria, moon, star, sun, rocket, water,
clock, scale, bulb, atom, fire, leaf, calendar, ruler, diamond, wind, magnet, planet, earth, globe, question, check,
cross, car, plane, snail, thermometer, rain, snow, person, building, money.
Numbers in a shot only come from "ref" (a fact or calculation); years and labels follow the same rules as narration.
"pop": optional comic sound word for a dramatic moment, e.g. "BOOM!", "SPLASH!", "WHOOSH!": at most 2 in a reel,
never on a beat with a shot.

Return JSON only:
{{"world": "EarthGlobe" | "Cosmos" | "HumanBody",
 "facts": [{{"id": "snake_case", "label": "short label", "value": number, "unit": "...", "url": "https://...", "quote": "exact words"}}],
 "calculations": [{{"id": "snake_case", "label": "short label", "formula": "...", "unit": "..."}}],
 "beats": [{{"chapter": "THE QUESTION", "tag": "one word for where we are: a year, place, or body part", "headline": "...", "narration": "...", "refs": ["fact_id"],
            "url": "https://...", "quote": "exact words", "open": false,
            "stat": {{"ref": "id", "label": "SHORT LABEL", "prefix": "", "suffix": "", "decimals": 0}} or null,
            "stamp": "..." or null, "world": {{...what the world shows during this beat...}},
            "shot": {{...}} or null, "pop": "..." or null}}],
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


# A recent event explained (params "style": "news"): the same rules and shots, with its own opening and order.
NEWS_HEAD = """You write the script of a clear, gripping 50-second reel that explains a recent news event to a curious general
audience that knows nothing about it.
Topic: "{claim}"
{brief}
Use web search. Prefer the official source of the news and major news outlets; use explainers for the background.

This is news, not a myth: never use the word "myth" and never invent a false belief to knock down. State what happened
and when, plainly. Take no side, predict nothing, and give no advice on money, health or voting. If sources disagree,
leave the point out or say who claims it.

The reel is 11-13 short beats, each 3-5 seconds when spoken slowly, one idea per beat, told in this order:
1. THE NEWS (1 beat): the surprising fact at the heart of it, in words anyone gets. Its chapter is "THE NEWS".
2. WHAT HAPPENED (2-3 beats): who did what, where and when.
3. HOW IT WORKS (3-4 beats): the idea needed to understand it, one small step per beat, with an everyday example.
   Never use a word or idea you haven't explained yet.
4. WHY NOW (1-3 beats): what caused it.
5. WHY IT MATTERS (1-2 beats): how it can touch an ordinary person's life, and the answer a viewer can repeat.
No stamp says MYTH, TRUE or ONLY PARTLY. "share" in the closing is "Send this to a friend who ..." fitting the news.
"""


# A company whose IPO is open now, explained from its own offer document (params "style": "company").
COMPANY_HEAD = """You write the script of a clear, gripping 50-second reel that explains a company whose IPO is open right now: it
is selling its shares to the public for the first time, to be listed on India's National Stock Exchange. The audience
is curious and has never heard of the company.
Topic: "{claim}"
{brief}
Use web search. Take every figure from the company's offer document as reported on the pages you quote, and use the
company's own words for what it does and for its risks.

This is for learning, not investing. Never say or hint whether to buy, sell, hold or apply; never mention the share
price, price band, lot size, listing gains, grey market premium, subscription numbers, valuation verdicts or
forecasts; never call the
company good, bad, cheap or costly. Explain what it is, how it earns money, and what its own numbers say, and give its
strengths and its own stated risks equal weight. Write money in crore rupees, said as "crore rupees".

The reel is 10-12 short beats, each 3-5 seconds when spoken slowly, one idea per beat, at most one number per beat.
Say money rounded to whole crore ("2,579 crore rupees", not "2,578.60 crore"). Told in this order:
1. NEW IPO (1 beat): say plainly that this company is selling its shares to the public for the first time (its IPO,
   open now), and one surprising, plain fact about what it makes or does. Its chapter is "NEW IPO".
2. WHAT IT DOES (2-3 beats): the real product, who uses it, where it is made, explained with an everyday example.
3. HOW IT EARNS (2 beats): where its money comes from.
4. THE NUMBERS (2-3 beats): sales and profit over the years in the documents, one number per beat, and anything
   unusual about them (a one-time gain, a loss year, debt) stated plainly.
5. WHY THE IPO (1-2 beats): what the new money will be used for, and which owners are selling some of their shares.
6. WHAT TO WATCH (1 beat): one risk the company itself lists.
No stamp says MYTH, TRUE or ONLY PARTLY, and no "pop" words. "share" in the closing is "Send this to a friend who ..."
that fits, e.g. "applies for every IPO".
"""
EXPLAINERS = {"news": NEWS_HEAD, "company": COMPANY_HEAD}
FIRST_CHAPTER = {"news": "THE NEWS", "company": "NEW IPO"}
CLOSING = {  # headline, default question, default hashtags
    "news": ("Follow for *the world, explained*", "What should we explain next?", ["#explained"]),
    "company": ("Follow for *companies, explained*", "Which company should we explain next?", ["#ipo", "#businessexplained"]),
}


def _prompt(style: str = "") -> str:
    """The research prompt with the photo library filled in (the rest is filled in by _research)."""
    base = RESEARCH_PROMPT
    if style in EXPLAINERS:
        base = EXPLAINERS[style] + base[base.index("Every beat follows from the one before."):]
        base = base.replace("true to the verdict", "true to the facts").replace(
            "(fit the answer: 'still believes it' for a myth, 'doesn't believe it' if it's true)", "(e.g. 'keeps asking about this')")
    return base.replace("{photos}", "; ".join(f"{k} ({v})" for k, v in PHOTOS.items()))


WORLDS = ("EarthGlobe", "Cosmos", "HumanBody", "RealEarth", "Studio")  # video/src/worlds
MIN_BEATS = 10  # fewer verified beats than this leaves gaps in the story: research again
CLARITY_PROMPT = """You check a short science video's script for one thing: could a curious 10-year-old follow it, watching
once? Topic: "{topic}"

THE BEATS (headline / narration), in order:
{beats}

Fail it for any of these, and say exactly where and what's missing:
- a word or idea used before it is explained (a "push", "the effect", a scientific term), or never explained
- a jump: a beat that doesn't follow from the one before
- it never says what is actually true or what really decides it (only that the myth is wrong)
- jargon or a long sentence a child wouldn't get
Return JSON: {{"ok": true|false, "gaps": ["beat N: what's missing and the concrete fix", ...]}}"""
MAX_CALLOUTS = 4
MAX_POPS = 2
SHOT_ICONS = {"lightning", "sound", "eye", "ear", "nose", "tongue", "hand", "brain", "heart", "cell", "bacteria", "moon", "star",
              "sun", "rocket", "water", "clock", "scale", "bulb", "atom", "fire", "leaf", "calendar", "ruler", "diamond", "wind",
              "magnet", "planet", "earth", "globe", "question", "check", "cross", "car", "plane", "snail", "thermometer", "rain",
              "snow", "person", "building", "money", "robot", "search", "link", "spark"}  # video/src/story/Shots.tsx
MAX_DOTS = 60
PLANETS = ("sun", "mercury", "venus", "earth", "moon", "mars", "jupiter", "saturn")  # video/src/worlds/planets.tsx
# Real photographs a shot can show (video/public/photos, all public domain), with what each one is.
PHOTOS = {
    "hurricane-north": "Hurricane Isabel from the space station: a northern storm, spinning anticlockwise",
    "cyclone-south": "Cyclone Catarina from the space station: a southern storm, spinning clockwise",
}


def _nice(v: float) -> str:
    """30 not 30.0, 0.343 not 0.34."""
    s = f"{v:.3g}" if abs(v) < 1 else _fmt(v)
    return s[:-2] if s.endswith(".0") else s


def _txt(x: Any, limit: int = 40) -> str:
    """Short text for a shot, cut at a whole word ("Karolinska Institutet", never "Swede")."""
    s = " ".join(str(x or "").split())
    if len(s) <= limit:
        return s
    return (s[:limit + 1].rsplit(" ", 1)[0] or s[:limit]).rstrip(" ,;:-")


def _icon(x: Any) -> str:
    return str(x) if str(x) in SHOT_ICONS else "spark"


def _shot(raw: Any, values: dict[str, float], allowed_numbers: set[str]) -> dict[str, Any] | None:
    """A shot from the research, checked like the narration: its numbers come only from verified facts (via "ref"),
    and any number in its words must already be allowed for the beat. Anything malformed means no shot, not a broken one."""
    if not isinstance(raw, dict):
        return None
    kind = raw.get("kind")

    def num(item: dict[str, Any]) -> tuple[float, str] | None:
        if item.get("ref") not in values:
            return None
        v = values[item["ref"]]
        suffix = str(item.get("suffix") or "")[:14].rstrip()
        if suffix and suffix[0].isalnum():
            suffix = " " + suffix  # "38 trillion", but "40%" stays together
        return v, f"{_txt(item.get('prefix'), 6)}{_nice(v)}{suffix}"

    try:
        if kind == "compare":
            items = []
            for it in (raw.get("items") or [])[:3]:
                got = num(it)
                if not got:
                    return None
                items.append({"label": _txt(it.get("label"), 24), "value": got[0], "text": got[1], "icon": _icon(it.get("icon"))})
            mode = raw.get("mode") if raw.get("mode") in ("bars", "sizes", "race") else "bars"
            shot = {"kind": "compare", "mode": mode, "items": items} if len(items) >= 2 else None
        elif kind == "count":
            groups = []
            for g in (raw.get("groups") or [])[:2]:
                got = num(g)
                if not got:
                    return None
                groups.append({"label": _txt(g.get("label"), 20), "value": got[0], "text": got[1],
                               **({"icon": _icon(g["icon"])} if g.get("icon") else {})})
            if len(groups) != 2:
                return None
            top = max(abs(g["value"]) for g in groups)
            each = next(m * 10 ** k for k in range(-3, 16) for m in (1, 2, 5) if top / (m * 10 ** k) <= MAX_DOTS)
            for g in groups:
                g["n"] = max(1, round(abs(g.pop("value")) / each))
            unit = _txt(raw.get("unit"), 16)
            shot = {"kind": "count", "groups": groups, **({"each": f"each dot = {_nice(each)} {unit}".strip()} if each != 1 or unit else {})}
        elif kind == "timeline":
            points = [{"year": _txt(p.get("year"), 12), "label": _txt(p.get("label"), 28)} for p in (raw.get("points") or [])[:5]]
            now = raw.get("now")
            shot = {"kind": "timeline", "points": points, **({"now": now} if isinstance(now, int) and 0 <= now < len(points) else {})} \
                if len(points) >= 2 else None
        elif kind in ("steps", "cards"):
            items = [{"icon": _icon(it.get("icon")), "label": _txt(it.get("label"), 30), **({"tag": _txt(it.get("tag"), 16)} if kind == "cards" and it.get("tag") else {})}
                     for it in (raw.get("items") or [])[: (4 if kind == "steps" else 6)]]
            shot = {"kind": kind, "items": items} if len(items) >= (2 if kind == "steps" else 1) else None
        elif kind == "person":
            shot = {"kind": "person", "name": _txt(raw.get("name"), 30), "role": _txt(raw.get("role"), 44),
                    **({"note": _txt(raw.get("note"), 34)} if raw.get("note") else {})} if raw.get("name") and raw.get("role") else None
        elif kind == "layers":
            items = [{"label": _txt(it.get("label"), 22)} for it in (raw.get("items") or [])[:5]]
            body = str(raw.get("body") or "").lower()
            shot = {"kind": "layers", "items": items, **({"name": _txt(raw.get("name"), 20)} if raw.get("name") else {}),
                    **({"body": body} if body in PLANETS else {})} if len(items) >= 2 else None
        elif kind == "photo":
            cap = {"caption": _txt(raw.get("caption"), 40)} if raw.get("caption") else {}
            if raw.get("photo") in PHOTOS:
                shot = {"kind": "photo", "photo": raw.get("photo"), **cap}
            else:  # found and placed by reelbot.photos before the render, or dropped
                shot = {"kind": "photo", "search": _txt(raw.get("search"), 70), **cap} if raw.get("search") else None
        elif kind == "tilt":
            shot = {"kind": "tilt", "light": raw.get("light") if raw.get("light") in ("north", "south", "both") else "north"}
        else:
            return None
    except (AttributeError, TypeError, ValueError):
        return None
    if not shot:
        return None
    # Words carry no numbers of their own: every one must be a verified fact or in the beat's quote.
    words = " ".join(str(v) for k, v in _walk(shot) if k in ("label", "year", "tag", "note", "role", "name"))
    return shot if _numbers(words) <= allowed_numbers else None


def _walk(x: Any, key: str = "") -> list[tuple[str, Any]]:
    if isinstance(x, dict):
        return [kv for k, v in x.items() for kv in _walk(v, k)]
    if isinstance(x, list):
        return [kv for v in x for kv in _walk(v, key)]
    return [(key, x)]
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
    if not (line.lower().startswith("send this to a friend") and len(line.split()) <= 14 and not re.search(r"\d", line)):
        return ""
    return line if line[-1] in ".!?" else line + "."


def myth_first(scene: dict[str, Any], style: str = "") -> dict[str, Any]:
    """The first thing on screen says what's being tested, whatever the research or the writer called it."""
    if style in FIRST_CHAPTER:
        return {**scene, "chapter": FIRST_CHAPTER[style]}
    head = str(scene.get("headline", ""))
    if "myth" not in head.lower():
        head = "The myth: " + head.rstrip(" ?")
    return {**scene, "chapter": "THE MYTH", "headline": head}


def cover_line(scene: dict[str, Any]) -> str:
    """The cover's myth as one plain sentence ("The myth: summer is hot because Earth moves closer to the Sun."),
    not the opening headline's fragment. Taken from the opening narration, with the headline's key phrase highlighted."""
    said = " ".join(str(scene.get("narration", "")).split())
    m = re.search(r"the myth\s*:\s*(.+?[.!?])(?:\s|$)", said, re.I) or re.search(r"the myth\s*:\s*(.+)$", said, re.I)
    body = (m.group(1) if m else re.split(r"(?<=[.!?])\s", said)[0]).strip()
    if not body:
        return str(scene.get("headline", ""))
    if body[-1] not in ".!?":
        body += "."
    accent = re.search(r"\*([^*]+)\*", str(scene.get("headline", "")))
    if accent and (hit := re.search(re.escape(accent.group(1).strip()), body, re.I)):
        body = body[:hit.start()] + "*" + hit.group(0) + "*" + body[hit.end():]
    return f"The myth: {body}"


def _tidy_world(scenes: list[dict[str, Any]]) -> None:
    """Labels only where they add something: none over a stat or stamp, a few at most. A tag that never changes says nothing."""
    left = MAX_CALLOUTS
    for s in scenes:
        if not s["world"].get("callout"):
            continue
        if left and not s.get("stat") and not s.get("stamp") and not s.get("shot"):  # a label would ghost through behind a shot
            left -= 1
        else:
            s["world"] = {k: v for k, v in s["world"].items() if k != "callout"}
    if len({s["tag"] for s in scenes}) == 1:
        for s in scenes:
            s["tag"] = ""


def _clarity(topic: str, beats: list[dict[str, Any]]) -> list[str]:
    """What a 10-year-old couldn't follow in these beats ([] if it's clear, or if the check can't run)."""
    if not beats:
        return []
    from ..llm import LLMUnavailable, complete_json

    lines = "\n".join(f"{i}: {str(b.get('headline', '')).replace('*', '')} / {b.get('narration', '')}" for i, b in enumerate(beats))
    try:
        out = complete_json(CLARITY_PROMPT.format(topic=topic, beats=lines))
    except LLMUnavailable:
        return []
    if not isinstance(out, dict) or out.get("ok", True):
        return []
    return [str(g) for g in out.get("gaps", [])][:6]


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
    "params: claim (the myth or question, str), optional brief, allowed_domains, style (\"company\" for a newly listed company, \"news\" when the claim is about a recent "
    "news event to explain, not a myth to test).",
)
def story(params: dict[str, Any]) -> RecipeResult:
    from .. import visuals

    topic = params["claim"]
    style = str(params.get("style") or "")
    prompt = _prompt(style)
    allowed = params.get("allowed_domains")
    # Only these sites count for this topic: say so up front, or every beat quoted elsewhere is thrown away.
    sites = (" Quote ONLY pages on these sites (and their subdomains): " + ", ".join(allowed) + ". Any other site is rejected.") if allowed else ""
    if not params.get("research"):
        params["research"] = _research(topic, (params.get("brief", "") + sites).strip(), prompt)  # saved with the topic
    r = params["research"]
    facts, checks, calcs, values, beats, beat_checks = _check(r, allowed)
    failed = [c for c in checks + beat_checks if not c["ok"]]
    gaps = _clarity(topic, beats)
    if (failed or gaps or len(beats) < MIN_BEATS) and not params.get("research_retried"):
        fix = "These could not be verified (quote not found on that page, not an allowed site, or a number with no source). " \
              "Keep everything else the same, and find each on a different plain-HTML allowed page, copying the quote exactly: " + \
              "; ".join(f"{c['label']} ({c['why']}, {c['url']})" for c in failed)
        if len(beats) < MIN_BEATS:
            fix += f" Only {len(beats)} beats held up, which leaves holes in the story: write 11-13 beats, each on a page you can quote exactly."
        if gaps:
            fix += " A child couldn't follow the story. Fix these: " + "; ".join(gaps)
        retry = _research(topic, (params.get("brief", "") + sites + " " + fix).strip(), prompt)
        params["research_retried"] = True
        again = _check(retry, allowed)
        again_gaps = _clarity(topic, again[4])
        if len(again[4]) >= len(beats) or (len(again[4]) >= MIN_BEATS and len(again_gaps) < len(gaps)):
            params["research"], r = retry, retry
            facts, checks, calcs, values, beats, beat_checks = again
            gaps = again_gaps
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
        allowed_numbers = _allowed([values[x] for x in b.get("refs", []) if x in values]) | _numbers(str(b.get("quote") or ""))
        shot = _shot(b.get("shot"), values, allowed_numbers)
        if shot:
            scene["shot"] = shot
        pop = re.sub(r"[^A-Z!?' ]", "", str(b.get("pop") or "").upper())[:12].strip()
        if pop and not shot and sum("pop" in s for s in scenes) < MAX_POPS:
            scene["pop"] = pop
        st = b.get("stat") or {}
        if st.get("ref") in values and not shot:
            scene["stat"] = {"value": round(values[st["ref"]], int(st.get("decimals") or 0)), "decimals": int(st.get("decimals") or 0),
                             "prefix": str(st.get("prefix") or ""), "suffix": str(st.get("suffix") or ""), "label": str(st.get("label", "")).upper()}
        scenes.append(scene)
    for s in scenes:  # "25.0 percent" is said "25 percent"
        for k in ("narration", "headline"):
            s[k] = re.sub(r"(?<![\d.])(\d+)\.0(?![\d.])", r"\1", str(s.get(k) or ""))
    scenes[0] = myth_first(scenes[0], style)
    _tidy_world(scenes)
    close = r.get("closing") or {}
    # The closing beat flies back to the opening shot, so the reel loops seamlessly.
    last_world = {k: v for k, v in scenes[0]["world"].items() if k != "callout"}
    share = _share(close) or (SHARE_OTHER if style in CLOSING else SHARE_MYTH)
    ending = " ".join(x for x in (_pass_on(close, str(_caveat(r.get("one_liner")) or "")), share, "Or comment below.") if x)
    scenes.append({"type": "beat", "chapter": "PASS IT ON", "tag": "NEXT", "headline": CLOSING[style][0] if style in CLOSING else "Follow for more *science myths*",
                   "narration": ending,
                   "card": {"question": str(close.get("question") or (CLOSING[style][1] if style in CLOSING else "Which myth should we test next?")),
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
        hashtags=[h for h in r.get("hashtags", []) if isinstance(h, str)][:4] or (CLOSING[style][2] if style in CLOSING else ["#science", "#mythbusting"]),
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
        raw={"style": style, "research": r, "values": values, "checks": all_checks, "clarity_gaps": gaps},
    )
