"""EXPLAINED: a decision with real costs on both sides, e.g. "Why clear a Western Ghats forest for clean power?"

No MYTH or TRUE stamp. The video lays out what is lost and what is gained, who says what (quotes
checked word for word on their pages), how the alternatives compare, and the question the numbers
can't settle. It reuses sourced_claim's research, citation checks and safe calculator, so every
number is still a verified fact or a formula over facts.
"""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from . import RecipeResult, recipe
from .sourced_claim import _caveat, _domains, _fmt, _research, _short, _verified, safe_eval, verify_quote

RESEARCH_PROMPT = """You research a contested decision for a short, strictly neutral explainer video.
Question: "{claim}"
{brief}
Use web search. Prefer primary sources (government orders, clearance documents, company filings, regulator
reports, peer-reviewed studies), then established newspapers. For each fact give the page URL and a SHORT
exact quote copied word for word from that page that contains the number.

Find:
- what is lost (e.g. forest area, trees, habitat) and what is gained (e.g. capacity, energy stored, homes served)
- the official reason, in the decision-maker's own words, and the main objection, in the critics' own words
- how realistic alternatives compare on ONE shared measure (cost, land, emissions...) with sources
- where sources disagree (e.g. on dates, distances or clearance status): report it, don't pick a side

Rules:
- Every number must be a fact with a quote, or a formula over facts. Unit conversions may use plain constants.
- Labels are short (at most 32 characters) and say whose number it is: "Trees cleared (permit)", "Torrent's capacity".
- Formulas may use fact/calculation ids, numbers, + - * / **, parentheses, and min, max, abs, sqrt.
- Voices are quotes, not paraphrases: 8-30 words copied exactly from the page.
- Never conclude which side is right.

Return JSON only:
{{"facts": [{{"id": "snake_case", "label": "short label", "value": number, "unit": "ha", "url": "https://...", "quote": "exact words"}}],
 "calculations": [{{"id": "snake_case", "label": "short label", "formula": "...", "unit": "..."}}],
 "lost": ["id", ...2-3], "gained": ["id", ...2-3],
 "voices": [{{"who": "WHO (short, e.g. TORRENT POWER)", "side": "for" | "against", "url": "https://...", "quote": "exact words"}}],
 "alternatives": {{"title": "short title", "unit": "...", "items": [{{"label": "SHORT LABEL", "ref": "id"}}]}},
 "alternatives_note": "one plain sentence on why the comparison is not like-for-like, with no numbers",
 "disputed": ["one short sentence per point sources disagree on, with no numbers"],
 "open_question": "the one question the numbers can't settle, with no numbers, ending in ?",
 "location": {{"country": "ISO-2", "lat": number, "lon": number, "label": "place name"}} or null,
 "mood": "what an opening illustration should show (no text, no people's faces)",
 "theme": "lime" | "heat" | "rain" | "ice" | "money",
 "hashtags": ["#..."]}}"""

QUOTE_CHARS = 150


def _speaker(who: Any) -> str:
    """"Local residents (as reported)" -> "Local residents": no asides, whole words, at most 30 characters."""
    name = re.sub(r"\s*\(.*?(\)|$)", "", str(who)).strip()
    return _short(name, 30) if len(name) > 30 else name


def _voice_checks(r: dict[str, Any]) -> list[dict[str, Any]]:
    """Each side's quote, checked word for word on its page."""
    out = []
    for v in r.get("voices", [])[:4]:
        ok, why = verify_quote(v.get("url", ""), v.get("quote", ""))
        out.append({"id": f"voice:{v.get('who', '')}", "label": f"Quote from {v.get('who', '?')}",
                    "url": v.get("url", ""), "ok": ok, "why": why})
    return out


def _clip(quote: str, limit: int = QUOTE_CHARS) -> str:
    """Long quotes are cut at a word with an ellipsis, so what's shown is still word for word."""
    q = " ".join(str(quote).split())
    if q[:1].islower():  # starts mid-sentence: show it's an excerpt
        q = "…" + q
    if len(q) <= limit:
        return q
    return q[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"


@recipe(
    "tradeoff",
    "EXPLAINED (no verdict stamp): a contested decision with costs on both sides, e.g. clearing forest for a "
    "hydro project, a new airport, a dam. Lays out what is lost vs gained, who says what (verified quotes), and "
    "how alternatives compare. params: claim (the question, str), optional hook, optional brief.",
)
def tradeoff(params: dict[str, Any]) -> RecipeResult:
    question = params["claim"]
    if not params.get("research"):
        params["research"] = _research(question, params.get("brief", ""), RESEARCH_PROMPT)  # saved with the topic
    r = params["research"]
    facts, checks = _verified(r)
    voice_checks = _voice_checks(r)
    # Quotes count too: a side whose quote fails drops the whole "who says what" scene.
    failed = [c for c in checks + voice_checks if not c["ok"]]
    if failed and not params.get("research_retried"):
        fix = "These could not be verified (quote not found on that page; some pages only show a headline to " \
              "automated readers). Find each on a different, plain-HTML source and copy the quote exactly: " + \
              "; ".join(f"{c['label']} ({c['why']}, {c['url']})" for c in failed)
        retry = _research(question, (params.get("brief", "") + " " + fix).strip(), RESEARCH_PROMPT)
        params["research_retried"] = True
        facts2, checks2 = _verified(retry)
        # Merge, don't replace: the facts (and the chart built on them) come from whichever research
        # verified more of them; the quotes are every verified quote from both, one per speaker.
        base = retry if len(facts2) > len(facts) else r
        quotes, seen = [], set()
        for research in (r, retry):
            for v, c in zip(research.get("voices", [])[:4], _voice_checks(research)):
                if c["ok"] and str(v.get("who", "")).upper() not in seen:
                    seen.add(str(v.get("who", "")).upper())
                    quotes.append(v)
        merged = {**base, "voices": quotes}
        params["research"], r = merged, merged
        facts, checks = (facts2, checks2) if base is retry else (facts, checks)
        voice_checks = _voice_checks(r)
    values: dict[str, float] = {k: float(v["value"]) for k, v in facts.items()}
    calcs = {}
    for c in r.get("calculations", []):
        try:
            values[c["id"]] = safe_eval(c["formula"], values)
            calcs[c["id"]] = c
        except Exception:
            continue  # depends on a dropped fact
    unit_of = {**{k: v.get("unit", "") for k, v in facts.items()}, **{k: v.get("unit", "") for k, v in calcs.items()}}
    label_of = {**{k: v["label"] for k, v in facts.items()}, **{k: v["label"] for k, v in calcs.items()}}

    def counter(ref: str) -> dict[str, Any]:
        v = values[ref]
        decimals = 0 if abs(v) >= 100 else 1 if abs(v) >= 1 else 2
        return {"value": round(v, decimals), "decimals": decimals, "suffix": f" {unit_of.get(ref, '')}".rstrip(),
                "label": _short(label_of[ref].upper(), 60)}  # wraps to two lines; never cut mid-phrase

    def said(ref: str) -> str:
        return f"{label_of[ref]}: {_fmt(values[ref])} {unit_of.get(ref, '')}".strip()

    lost = [k for k in r.get("lost", []) if k in values][:3]
    gained = [k for k in r.get("gained", []) if k in values][:3]
    if not lost or not gained:
        raise ValueError("Couldn't verify numbers for both sides of the trade-off "
                         f"({', '.join(c['label'] + ': ' + c['why'] for c in checks if not c['ok']) or 'none listed'})")

    voices = []
    for v, c in zip(r.get("voices", [])[:4], voice_checks):
        if c["ok"]:
            voices.append({"who": _speaker(v["who"]).upper(), "name": _speaker(v["who"]), "side": v.get("side", "for"), "says": _clip(v["quote"]),
                           "source": urlparse(v["url"]).netloc.removeprefix("www.").upper(), "url": v["url"]})
    # Both sides or neither: one side quoted alone would tilt the video.
    if not ({v["side"] for v in voices} >= {"for", "against"}):
        voices = []
    # One voice per side, so the cards fit above the subtitles and neither side outnumbers the other.
    # The "for" side prefers an official (government) speaker: their stated reason is what's being tested.
    official = re.compile(r"minister|government|ministry|department|state|official|authority|cm", re.I)
    fors = sorted((v for v in voices if v["side"] == "for"), key=lambda v: not official.search(v["name"]))
    againsts = [v for v in voices if v["side"] == "against"]
    voices = fors[:1] + againsts[:1] if fors and againsts else []
    quote_sources = {f"{v['name']} quote: {v.pop('url')}" for v in voices}
    names = {v["who"]: v.pop("name") for v in voices}  # "Rohit Pawar, NCP-SP", not .title()'s "Ncp-Sp"

    alt = r.get("alternatives") or {}
    bars = [{"label": _short(i["label"]), "value": round(values[i["ref"]], 2), "highlight": n == 0}
            for n, i in enumerate(i for i in alt.get("items", []) if i.get("ref") in values)]
    alt_note = _caveat(r.get("alternatives_note"))
    open_q = _caveat(r.get("open_question")) or "Which cost matters more?"
    hook = params.get("hook") or question.rstrip(".?") + "?"

    scenes: list[dict[str, Any]] = [
        {"type": "hook", "kicker": params.get("kicker", "The question"), "headline": hook, "narration": hook.replace("*", "")},
        {"type": "ledger", "headline": "What's *lost*, what's *gained*", "lostLabel": "LOST", "gainedLabel": "GAINED",
         "lost": [counter(k) for k in lost], "gained": [counter(k) for k in gained],
         "narration": "Lost: " + "; ".join(said(k) for k in lost) + ". Gained: " + "; ".join(said(k) for k in gained) + "."},
    ]
    if voices:
        scenes.append({"type": "voices", "headline": "Who says *what*", "voices": voices,
                       "narration": " ".join(f"{names[v['who']]} says: {v['says'].rstrip('…')}." for v in voices)})
    if len(bars) >= 2:
        scenes.append({
            "type": "bars", "headline": alt.get("title", "The *alternatives*"), "unit": f" {alt.get('unit', '')}".rstrip(),
            "decimals": 0 if max(b["value"] for b in bars) >= 100 else 1, "bars": bars,
            "narration": " ".join(f"{said(i['ref'])}." for i in alt.get("items", []) if i.get("ref") in values)
            + (f" {alt_note}" if alt_note else ""),
        })
    scenes += [
        {"type": "verdict", "verdict": "TRADE-OFF", "confidence": "MEDIUM", "kicker": "THE BOTTOM LINE",
         "headline": "It's a *trade-off*.",
         "sample": f"{len(facts)} SOURCED FACTS · {len(voices)} VERIFIED QUOTES",
         "source": _domains(f["url"] for f in facts.values()),
         "narration": f"It's a trade-off. The numbers show what each side gives up. They can't answer this: {open_q}"},
        {"type": "cta", "headline": "What should we *explain next?*", "subline": "COMMENT A TOPIC BELOW ↓",
         "narration": "What should we explain next? Tell us in the comments."},
    ]

    disputed = [d for d in (_caveat(x) for x in r.get("disputed", [])) if d][:3]
    fact_sheet = {f"{v['label']} ({v.get('unit', '')})".replace(" ()", ""): f"{_fmt(values[k])} — {urlparse(v['url']).netloc}"
                  for k, v in facts.items()}
    fact_sheet.update({f"{c['label']} ({c.get('unit', '')})".replace(" ()", ""): f"{_fmt(values[k])} = {c['formula']}"
                       for k, c in calcs.items()})
    for v in voices:
        fact_sheet[f"Quote ({v['who']}, {v['side']})"] = f"\"{v['says']}\" — {v['source'].lower()}"
    if alt_note:
        fact_sheet["Caveat"] = alt_note
    if disputed:
        fact_sheet["Sources disagree on"] = " ".join(disputed)
    fact_sheet["Open question"] = open_q
    fact_sheet["Framing"] = "Neutral explainer: no side is declared right"
    all_checks = checks + voice_checks
    fact_sheet["Sources verified"] = f"{sum(c['ok'] for c in all_checks)} of {len(all_checks)}"

    loc = r.get("location") or None
    if loc:
        from .. import visuals

        m = visuals.map_scene(loc.get("label", ""), loc["country"], float(loc["lat"]), float(loc["lon"]),
                              f"This is {loc.get('label', 'the place')}.", square_km=None)
        if m:
            scenes.insert(1, m)

    sources = {f"{v['label']}: {v['url']}" for v in facts.values()} | quote_sources
    return RecipeResult(
        scenes=scenes,
        facts=fact_sheet,
        sources=sorted(sources),
        verdict="TRADE-OFF",
        confidence="",
        summary=open_q,
        hashtags=[h for h in r.get("hashtags", []) if isinstance(h, str)][:4] or ["#explained", "#tradeoff"],
        key_numbers=["Lost: " + "; ".join(said(k) for k in lost), "Gained: " + "; ".join(said(k) for k in gained)],
        method=[f"{v['label']}: {_fmt(values[k])} {v.get('unit', '')} ({urlparse(v['url']).netloc.removeprefix('www.')})".replace("  ", " ")
                for k, v in facts.items()]
        + [f"{c['label']} = {c['formula']} → {_fmt(values[k])} {c.get('unit', '')}".rstrip() for k, c in calcs.items()]
        + ([f"Quotes from both sides checked word for word on their pages ({len(voices)})"] if voices else []),
        limitations=disputed + ([alt_note] if alt_note else []) + [
            "This explains the trade-off; it doesn't say which side is right.",
            "Figures are the published ones at the time of posting and may change as the decision moves on.",
        ],
        format="EXPLAINED",
        theme=r.get("theme", "lime") if r.get("theme") in ("lime", "heat", "rain", "ice", "money") else "lime",
        illustration=r.get("mood"),
        place=(loc or {}).get("label", "") or question,
        raw={"research": r, "values": values, "checks": all_checks},
    )
