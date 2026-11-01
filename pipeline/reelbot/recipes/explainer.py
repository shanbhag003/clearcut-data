"""EXPLAINED: a person, company or idea in plain words, e.g. "Who is Parag Agrawal, and what is Parallel?"

A research agent finds 3-5 simple points, each backed by a quote that code finds word for word on its
source page, plus the key numbers (each a verified fact). Points that don't verify are dropped; a point
may only use numbers from the facts it cites. No verdict: the video ends on a one-line summary.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from . import RecipeResult, recipe
from .sourced_claim import _allowed_source, _caveat, _domains, _fmt, _research, _short, _verified, verify_quote

RESEARCH_PROMPT = """You research a short explainer video for a general audience (think: a curious 15-year-old).
Topic: "{claim}"
{brief}
Use web search. Prefer primary and established sources (company pages and filings, official bios, major
newspapers, Wikipedia). Explain it simply: what it is, why it matters, how it works, using plain words
and one everyday analogy. Be strictly factual and neutral about people: no praise, no gossip, no guesses.

Rules:
- Every number must be a fact with a SHORT quote copied word for word from its page (with the number).
- Fact labels say exactly whose number it is and what it counts, in at most 32 characters
  (e.g. "Parallel's funding raised", not "Earlier funding raised"). Units: "USD", "employees", "users"...
- key_numbers are amounts (money raised, users, staff), never years: years belong inside the points.
- Each point is one plain sentence (max 22 words) and cites a page with a quote (8-30 words copied exactly)
  that supports it. A point may contain only numbers that are facts it lists in "refs".
- The analogy and the one-liner may not contain numbers or facts beyond the points.

Return JSON only:
{{"facts": [{{"id": "snake_case", "label": "short label", "value": number, "unit": "", "url": "https://...", "quote": "exact words"}}],
 "points": [{{"title": "2-5 Word Title", "text": "one plain sentence", "refs": ["fact_id"], "icon": "person" | "building" | "money" | "globe" | "robot" | "search" | "link" | "spark",
             "url": "https://...", "quote": "exact words supporting the point"}}],
 "key_numbers": ["fact_id", ...2-3],
 "analogy": "Think of it like ... (one sentence, no numbers)",
 "one_liner": "the whole thing in one plain sentence, no numbers",
 "location": {{"country": "ISO-2", "lat": number, "lon": number, "label": "place name"}} or null,
 "theme": "lime" | "heat" | "rain" | "ice" | "money",
 "hashtags": ["#..."]}}"""

ICONS = {"person", "building", "money", "globe", "robot", "search", "link", "spark"}


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def _allowed(values: list[float]) -> set[str]:
    out = set()
    for v in values:
        out |= {f"{v:g}", f"{v:.0f}", f"{v:.1f}", _fmt(v).replace(",", "")}
    return out


def _title(title: str) -> str:
    """Research writes Title Case; only shouting all-caps is softened (keeping AI, IIT, CEO...)."""
    t = " ".join(str(title).split())
    small = {"A", "AN", "THE", "OF", "TO", "IN", "ON", "FOR", "AND", "AT", "BY"}
    words = [w.capitalize() if w in small or len(w) > 4 else w for w in t.split()] if t.isupper() else t.split()
    return " ".join(words)


def _check(r: dict[str, Any], allowed: list[str] | None = None) -> tuple[dict, list, dict, list, list]:
    """(facts, fact checks, values, points, point checks): what verifies on its source page.
    `allowed` limits sources to listed sites (e.g. established news outlets for a war)."""
    facts, checks = _verified(r, allowed)
    values = {k: float(v["value"]) for k, v in facts.items()}
    points, point_checks = [], []
    for p in r.get("points", [])[:5]:
        refs = [x for x in p.get("refs", []) if x in values]
        if not _allowed_source(p.get("url", ""), allowed):
            ok, why = False, "not an allowed source for this topic"
        else:
            ok, why = verify_quote(p.get("url", ""), p.get("quote", ""))
        # A number may come from a verified fact it cites, or from its own quote (checked on the page above),
        # so dates like "28 February" don't each need a separate fact.
        if ok and not _numbers(p.get("text", "")) <= _allowed([values[x] for x in refs]) | _numbers(p.get("quote", "")):
            ok, why = False, "uses a number that isn't one of its verified facts"
        point_checks.append({"id": f"point:{p.get('title', '')}", "label": f"Point: {p.get('title', '?')}",
                             "url": p.get("url", ""), "ok": ok, "why": why})
        if ok:
            points.append(p)
    return facts, checks, values, points, point_checks


@recipe(
    "explainer",
    "EXPLAINED (no verdict): a person, company, technology or idea in plain words, e.g. 'Who is Parag Agrawal "
    "and what is Parallel Web Systems?'. Every point is checked word for word on a source page. "
    "params: claim (the topic as a question, str), optional hook, optional brief.",
)
def explainer(params: dict[str, Any]) -> RecipeResult:
    topic = params["claim"]
    if not params.get("research"):
        params["research"] = _research(topic, params.get("brief", ""), RESEARCH_PROMPT)  # saved with the topic
    r = params["research"]
    allowed = params.get("allowed_domains")
    facts, checks, values, points, point_checks = _check(r, allowed)
    failed = [c for c in checks + point_checks if not c["ok"]]
    if failed and not params.get("research_retried"):
        # One more search, told exactly what failed, before dropping it (a dropped point can take the
        # story's key link with it, e.g. "he founded Parallel").
        fix = "These could not be verified (quote not found on that page, or a number not among the facts). " \
              "Find each on a different, plain-HTML source and copy the quote exactly: " + \
              "; ".join(f"{c['label']} ({c['why']}, {c['url']})" for c in failed)
        retry = _research(topic, (params.get("brief", "") + " " + fix).strip(), RESEARCH_PROMPT)
        params["research_retried"] = True
        again = _check(retry, allowed)
        if len(again[0]) + len(again[3]) > len(facts) + len(points):
            params["research"], r = retry, retry
            facts, checks, values, points, point_checks = again
    if len(points) < 2:
        raise ValueError("Fewer than two points could be verified on their source pages "
                         f"({'; '.join(c['label'] + ': ' + c['why'] for c in point_checks if not c['ok'])})")

    def money(unit: str) -> tuple[str, str] | None:
        """("$", " billion") for units like "USD billion", so it shows and is said as "$25 billion"."""
        m = re.fullmatch(r"(?:USD|US\$|\$)\s*(million|billion|trillion)?|(million|billion|trillion)\s*(?:USD|US\$|\$)", unit.strip())
        return ("$", f" {m.group(1) or m.group(2)}" if (m.group(1) or m.group(2)) else "") if m else None

    def counter(ref: str) -> dict[str, Any]:
        v, unit = values[ref], facts[ref].get("unit", "")
        decimals = 0 if abs(v) >= 100 or v == int(v) else 1
        prefix, suffix = money(unit) or ("", "%" if unit.strip() == "%" else f" {unit}".rstrip())
        return {"value": round(v, decimals), "decimals": decimals, "prefix": prefix, "suffix": suffix.upper() if prefix else suffix,
                "label": _short(facts[ref]["label"].upper(), 40)}

    def said(ref: str) -> str:
        """How the voice reads a number: "60%", "$25 billion", no trailing ".0"."""
        v, unit = _fmt(values[ref]).removesuffix(".0"), facts[ref].get("unit", "")
        m = money(unit)
        return f"{m[0]}{v}{m[1]}" if m else f"{v}{unit}" if unit == "%" else f"{v} {unit}".strip()

    hook = params.get("hook") or topic.rstrip(".?") + "?"
    def is_year(k: str) -> bool:  # "2,005 year" on a counter reads as an amount; years stay in the points
        unit = str(facts[k].get("unit", "")).lower()
        return unit.startswith("year") or ("year" in facts[k]["label"].lower() and 1800 <= values[k] <= 2100)

    key = [k for k in r.get("key_numbers", []) if k in values and not is_year(k)][:3]
    analogy = _caveat(r.get("analogy"))
    one_liner = _caveat(r.get("one_liner")) or points[0]["text"]

    scenes: list[dict[str, Any]] = [
        {"type": "hook", "kicker": params.get("kicker", "Explained simply"), "headline": hook, "narration": hook.replace("*", "")},
    ]
    for n, p in enumerate(points):
        scenes.append({"type": "point", "kicker": f"{n + 1} / {len(points)}", "headline": _title(p["title"]),
                       "body": p["text"], "icon": p.get("icon") if p.get("icon") in ICONS else "spark",
                       "source": urlparse(p["url"]).netloc.removeprefix("www.").upper(), "narration": p["text"]})
        if n == 0 and len(key) >= 2:  # the numbers right after the first point, while the viewer is hooked
            scenes.append({"type": "counters", "headline": "By the *numbers*", "items": [counter(k) for k in key],
                           "narration": " ".join(f"{facts[k]['label']}: {said(k)}." for k in key)})
    if analogy:
        scenes.append({"type": "point", "kicker": "THINK OF IT LIKE THIS", "headline": "In *everyday* terms",
                       "body": analogy, "icon": "spark", "source": "", "narration": analogy})
    scenes += [
        {"type": "verdict", "verdict": "EXPLAINED", "confidence": "MEDIUM", "kicker": "IN ONE LINE",
         "headline": one_liner, "sample": " · ".join([f"{len(points)} POINTS"] + ([f"{len(facts)} FACTS"] if facts else []) + ["ALL CHECKED AT SOURCE"]),
         "source": _domains([p["url"] for p in points] + [f["url"] for f in facts.values()]),
         "narration": one_liner},
        {"type": "cta", "headline": "What should we *explain next?*", "subline": "COMMENT A TOPIC BELOW ↓",
         "narration": "What should we explain next? Tell us in the comments."},
    ]
    loc = r.get("location") or None
    if loc:  # e.g. the Strait of Hormuz, right after the opening question
        from .. import visuals

        m = visuals.map_scene(loc.get("label", ""), loc["country"], float(loc["lat"]), float(loc["lon"]),
                              f"This is {loc.get('label', 'where it happens')}.", square_km=None)
        if m:
            scenes.insert(1, m)

    fact_sheet = {f"{v['label']} ({v.get('unit', '')})".replace(" ()", ""): f"{_fmt(values[k])} — {urlparse(v['url']).netloc}"
                  for k, v in facts.items()}
    for p in points:
        fact_sheet[f"Point: {p['title']}"] = f"{p['text']} — supported by \"{p['quote']}\" ({urlparse(p['url']).netloc})"
    if analogy:
        fact_sheet["Analogy (wording, not a fact)"] = analogy
    fact_sheet["One-liner (wording, not a fact)"] = one_liner
    fact_sheet["Framing"] = "Neutral explainer about real people and companies: no praise, no criticism, no guesses"
    all_checks = checks + point_checks
    fact_sheet["Sources verified"] = f"{sum(c['ok'] for c in all_checks)} of {len(all_checks)}"

    sources = {f"{v['label']}: {v['url']}" for v in facts.values()} | {f"{_title(p['title'])}: {p['url']}" for p in points}
    return RecipeResult(
        scenes=scenes,
        facts=fact_sheet,
        sources=sorted(sources),
        verdict="EXPLAINED",
        confidence="",
        summary=one_liner,
        hashtags=[h for h in r.get("hashtags", []) if isinstance(h, str)][:4] or ["#explained", "#tech"],
        key_numbers=[f"{facts[k]['label']}: {_fmt(values[k])} {facts[k].get('unit', '')}".strip() for k in key],
        method=[f"{_title(p['title'])}: checked word for word on {urlparse(p['url']).netloc.removeprefix('www.')}" for p in points]
        + [f"{v['label']}: {_fmt(values[k])} {v.get('unit', '')} ({urlparse(v['url']).netloc.removeprefix('www.')})".replace("  ", " ")
           for k, v in facts.items()],
        limitations=[
            "A short explainer leaves things out; the sources above have the full story.",
            "Figures are the published ones at the time of posting; private companies share few numbers.",
        ],
        format="EXPLAINED",
        theme=r.get("theme", "lime") if r.get("theme") in ("lime", "heat", "rain", "ice", "money") else "lime",
        illustration=None,  # real people: no AI-drawn likenesses
        place=topic,
        raw={"research": {**r, "calculations": []}, "values": values, "checks": all_checks},
    )
