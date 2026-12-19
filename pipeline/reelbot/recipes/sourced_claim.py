"""Any claim that published facts plus arithmetic can settle, e.g. "The Great Wall is visible from space".

1. A research agent (Claude with web search) gathers the facts, each with a source URL and the
   exact quote it came from, and writes the test as formulas over those facts.
2. Code opens every source page and checks the quote, and the number in it, are really there.
   Unverified facts are dropped; if the test needs one, the claim is INCONCLUSIVE, never guessed.
3. Code evaluates the formulas (a small safe calculator, no AI) and decides the verdict.

The research is saved into the topic's params on first use, so revisions and re-renders reuse the
same verified facts instead of searching again.
"""

from __future__ import annotations

import ast
import html
import json
import math
import operator
import re
import shutil
import subprocess
from typing import Any
from urllib.parse import urlparse

import requests

from .. import config
from . import RecipeResult, recipe

RESEARCH_PROMPT = """You research a popular claim for a short video that tests it with facts and simple maths.
Claim: "{claim}"
{brief}
Use web search. Find the few facts that settle it, from reliable sources (space agencies, universities,
encyclopaedias, official statistics). For each fact give the page URL and a SHORT exact quote copied
word for word from that page that contains the number. Then write the test as formulas.

Rules:
- Every number the video uses must be a fact with a quote, or a formula over facts. Unit conversions may use
  plain constants (e.g. 1000 m per km, 3437.75 arcminutes per radian).
- Formulas may use fact/calculation ids, numbers, + - * / **, parentheses, and min, max, abs, sqrt.
- "test" compares two ids. Say which verdict a true comparison means for the claim.
- Pick 2-4 items for a bar chart that share one unit and make the comparison obvious.

Return JSON only:
{{"facts": [{{"id": "snake_case", "label": "short label", "value": number, "unit": "m", "url": "https://...", "quote": "exact words"}}],
 "calculations": [{{"id": "snake_case", "label": "short label", "formula": "...", "unit": "..."}}],
 "test": {{"left": "id", "op": "<" | ">" | "~", "right": "id", "if_true": "MYTH" | "TRUE",
           "tolerance": 0.15 (only for "~": the two are "about the same" if within this share of the larger),
           "explain": "one plain sentence; any number in it must be the stat value exactly as shown (e.g. 19.4, not about 20)"}},
 "chart": {{"title": "short title", "unit": "m", "items": [{{"label": "SHORT LABEL", "ref": "id"}}]}},
 "pairs": [{{"title": "10 WEEKS", "left": "id", "left_label": "MEN", "right": "id", "right_label": "WOMEN", "unit": "% STRENGTH"}}]
          (only for comparisons across several sources: one entry per source, 2-3 entries; otherwise []),
 "stat": {{"ref": "id", "label": "SHORT UPPERCASE LABEL", "suffix": " unit or ×"}},
 "context": {{"text": "one plain sentence, no numbers, on where the claim comes from or who really said it (null if not relevant)",
             "url": "https://...", "quote": "8-30 words copied exactly from that page that support it"}} or null,
 "nuance": "one honest caveat sentence with NO numbers and NO facts beyond the ones above: say what this test does
            not cover (e.g. 'This is about the naked eye; zoomed photos are a different question.')",
 "location": {{"country": "ISO-2", "lat": number, "lon": number, "label": "place name"}} or null,
 "mood": "what an opening illustration should show (no text)",
 "theme": "lime" | "heat" | "rain" | "ice" | "money",
 "hashtags": ["#..."]}}"""

OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
       ast.Pow: operator.pow, ast.USub: operator.neg}
FUNCS = {"min": min, "max": max, "abs": abs, "sqrt": math.sqrt}


def safe_eval(formula: str, names: dict[str, float]) -> float:
    """Arithmetic only: numbers, known names, + - * / **, and min/max/abs/sqrt."""
    def ev(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.Name) and node.id in names:
            return float(names[node.id])
        if isinstance(node, ast.BinOp) and type(node.op) in OPS:
            return OPS[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
            return OPS[type(node.op)](ev(node.operand))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in FUNCS:
            return float(FUNCS[node.func.id](*[ev(a) for a in node.args]))
        raise ValueError(f"not allowed in a formula: {ast.dump(node)[:60]}")

    return ev(ast.parse(formula, mode="eval"))


def _research(claim: str, brief: str, prompt: str = RESEARCH_PROMPT) -> dict[str, Any]:
    exe = shutil.which("claude")
    if not exe:
        raise RuntimeError("Claude Code CLI not installed")
    request = prompt.format(claim=claim, brief=f"Guidance: {brief}" if brief else "")
    reply = ""
    # After a long web search the agent sometimes ends with a prose summary instead of the JSON: ask again once.
    for attempt in (1, 2):
        proc = subprocess.run(
            [exe, "-p", "--output-format", "json", "--tools", "WebSearch,WebFetch", "--allowedTools", "WebSearch,WebFetch",
             "--no-session-persistence", "--model", config.CLAUDE_MODEL],
            input=request + ("" if attempt == 1 else "\n\nIMPORTANT: your whole reply must be the JSON object only, "
                                                     "starting with { and ending with }."),
            capture_output=True, text=True, encoding="utf-8", timeout=600,
        )
        try:
            out = json.loads(proc.stdout)
        except json.JSONDecodeError:
            reply = (proc.stderr or proc.stdout)[:200]
            continue
        if out.get("is_error"):
            raise RuntimeError(str(out.get("result"))[:300])
        reply = str(out.get("result", ""))
        try:
            return json.loads(reply[reply.find("{"):reply.rfind("}") + 1])
        except json.JSONDecodeError:
            continue
    raise RuntimeError(f"The research agent didn't return its findings as JSON (twice). It said: {reply[:1200]}")


_page_cache: dict[str, str] = {}


def _allowed_source(url: str, allowed: list[str] | None) -> bool:
    """Health and science topics can be limited to e.g. PubMed and journals: a blog's copy of a number doesn't count."""
    if not allowed:
        return True
    host = urlparse(url).netloc.lower().removeprefix("www.")
    return any(host == d or host.endswith("." + d) for d in allowed)


def _verified(r: dict[str, Any], allowed: list[str] | None = None) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    facts, checks = {}, []
    for f in r.get("facts", []):
        if not _allowed_source(f.get("url", ""), allowed):
            checks.append({"id": f["id"], "label": f["label"], "url": f["url"], "ok": False,
                           "why": "not an allowed source for this topic"})
            continue
        ok, why = verify_fact(f)
        checks.append({"id": f["id"], "label": f["label"], "url": f["url"], "ok": ok, "why": why})
        if ok:
            facts[f["id"]] = f
    return facts, checks


_PMC_ID = re.compile(r"(?:pmc\.ncbi\.nlm\.nih\.gov/articles/|ncbi\.nlm\.nih\.gov/pmc/articles/)(PMC\d+)", re.I)


def _fetch(url: str) -> str:
    """The page's HTML. PMC refuses automated readers (403), so its open-access papers are read through
    Europe PMC, the official mirror, which serves the same full text to scripts."""
    headers = {"User-Agent": "clearcut.data fact-check (clearcut.data.003@gmail.com)"}
    # PubMed answers scripts with a "cookies must be enabled" page, intermittently; NCBI's service is reliable.
    pm = re.search(r"pubmed\.ncbi\.nlm\.nih\.gov/(\d+)", url)
    if pm:
        r = requests.get(f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pubmed&id={pm.group(1)}&rettype=abstract&retmode=text",
                         timeout=45, headers=headers)
        if r.ok and len(r.text) > 200:
            return r.text
    m = _PMC_ID.search(url)
    if m:
        pmc = m.group(1).upper()
        for api in (f"https://www.ebi.ac.uk/europepmc/webservices/rest/{pmc}/fullTextXML",
                    # NCBI's own E-utilities: the official way for scripts to read PMC papers
                    f"https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pmc&id={pmc[3:]}&rettype=xml"):
            r = requests.get(api, timeout=45, headers=headers)
            if r.ok and len(r.text) > 2000:
                return r.text
    r = requests.get(url, timeout=45, headers=headers)
    r.raise_for_status()
    return r.text


def _page_text(url: str) -> str:
    if url not in _page_cache:
        text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", _fetch(url), flags=re.S | re.I)
        text = html.unescape(re.sub(r"<[^>]+>", " ", text))
        _page_cache[url] = _normalise(text)
    return _page_cache[url]


def _normalise(text: str) -> str:
    text = text.replace(" ", " ").replace("\xa0", " ").replace("‑", "-").replace("–", "-").replace("—", "-")
    text = text.replace("‘", "'").replace("’", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", text).strip().lower()


WINDOW = 6  # consecutive words that must appear on the page, including the number


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9][a-z0-9.,%'-]*", re.sub(r"\[\d+\]", " ", text))


def verify_fact(fact: dict[str, Any]) -> tuple[bool, str]:
    """A run of WINDOW consecutive words from the quote, containing the fact's number, must be on the page.
    (Pages format quotes slightly differently: spacing, footnote marks, line breaks.)"""
    try:
        page = " ".join(_words(_page_text(fact["url"])))
    except Exception as e:
        return False, f"page didn't load ({str(e)[:60]})"
    words = _words(_normalise(str(fact.get("quote", ""))))
    value = float(fact["value"])
    shown = {f"{value:g}", f"{value:,.0f}", f"{value:.0f}", f"{value:.1f}", f"{value:,g}"}
    def same(w: str) -> bool:  # "4.80" on the page is the fact 4.8
        w = w.strip(".,%").replace(",", "")
        if any(w == x.replace(",", "") for x in shown):
            return True
        try:
            return math.isclose(float(w), value, rel_tol=1e-9)
        except ValueError:
            return False

    hits = [i for i, w in enumerate(words) if same(w)]
    if not hits:
        return False, f"the number {value:g} isn't in the quote"
    for i in hits:
        for start in range(max(0, i - WINDOW + 1), min(i, len(words) - WINDOW) + 1):
            if " ".join(words[start:start + WINDOW]) in page:
                return True, "verified"
    if len(words) < WINDOW and " ".join(words) in page:
        return True, "verified"
    return False, "quote not found on the page"


def verify_quote(url: str, quote: str) -> tuple[bool, str]:
    """A statement (no number needed): some WINDOW consecutive words of it must be on the page."""
    try:
        page = " ".join(_words(_page_text(url)))
    except Exception as e:
        return False, f"page didn't load ({str(e)[:60]})"
    words = _words(_normalise(quote))
    if len(words) < WINDOW:
        return (" ".join(words) in page, "verified") if words else (False, "empty quote")
    hits = sum(" ".join(words[i:i + WINDOW]) in page for i in range(len(words) - WINDOW + 1))
    # Most of the quote must match, not just one stock phrase from it.
    if hits >= max(1, (len(words) - WINDOW + 1) * 0.6):
        return True, "verified"
    return False, "quote not found on the page"


def _fmt(value: float) -> str:
    if 1 <= abs(value) < 10 and round(value, 2) == value and round(value, 1) != value:
        return f"{value:.2f}"  # a rate of 2.75 is not 2.8
    return f"{value:,.0f}" if abs(value) >= 100 else f"{value:.1f}" if abs(value) >= 1 else f"{value:.2g}"


def _short(label: str, limit: int = 24) -> str:
    """Bar labels: whole words only, never a cut-off word like EYE'S LIMI."""
    out = ""
    for word in str(label).split():
        if len(out) + len(word) + (1 if out else 0) > limit:
            break
        out = f"{out} {word}".strip()
    return out or str(label)[:limit]


def _domains(urls: Any, limit: int = 60) -> str:
    """Source sites for the verdict card: whole names only, "+2 MORE" when they don't fit."""
    names = sorted({urlparse(u).netloc.removeprefix("www.").upper() for u in urls})
    shown: list[str] = []
    for n in names:
        if len(", ".join([*shown, n])) > limit and shown:
            break
        shown.append(n)
    more = len(names) - len(shown)
    return ", ".join(shown) + (f" +{more} MORE" if more else "")


def _stat_line(explain: str, value: float, suffix: str) -> str:
    """The stat scene is locked from the writer, so its narration may only use the number on screen."""
    shown = f"{value:.1f}".removesuffix(".0")  # "10", not "10.0"

    def exact(m: re.Match) -> str:  # "about 20" for 19.4 becomes "19.4"; any other number rules the sentence out
        return shown if abs(float(m.group(2)) - value) <= 0.15 * abs(value) else m.group(0)

    explain = re.sub(r"(about |around |roughly |nearly |almost )?(\d+(?:\.\d+)?)", exact, explain or "")
    if explain and set(re.findall(r"\d+(?:\.\d+)?", explain)) <= {shown, shown.removesuffix(".0")}:
        return explain
    return f"That's a factor of {shown}." if "×" in suffix or not suffix.strip() else f"That's {shown}{suffix}."


def _caveat(nuance: Any) -> str:
    """The caveat is wording, not a sourced fact, so it may not carry numbers of its own."""
    text = str(nuance or "").strip()
    if not text or re.search(r"\d|\b(thousands?|millions?|hundreds?|dozens?)\b", text, re.I):
        return ""
    return text


@recipe(
    "sourced_claim",
    "Any claim that published facts plus simple maths can settle (sizes, distances, speeds, physics, history "
    "with numbers), e.g. 'The Great Wall is visible from space'. A research agent finds sourced facts; code "
    "verifies every quote on its page and does the maths. params: claim (str), optional hook, optional brief.",
)
def sourced_claim(params: dict[str, Any]) -> RecipeResult:
    claim = params["claim"]
    if not params.get("research"):
        params["research"] = _research(claim, params.get("brief", ""))  # saved with the topic by make()
    r = params["research"]
    allowed = params.get("allowed_domains")  # e.g. PubMed and journals only, for health topics
    facts, checks = _verified(r, allowed)
    needed = {r["test"]["left"], r["test"]["right"]}
    failed = [c for c in checks if not c["ok"]]
    if failed and not params.get("research_retried"):
        # One more search, told exactly which facts failed, before giving up on them.
        fix = "These facts could not be verified (quote not found on that page). Find each on a different, " \
              "plain-HTML source and copy the quote exactly: " + "; ".join(f"{c['id']} ({c['why']}, {c['url']})" for c in failed)
        retry = _research(claim, (params.get("brief", "") + " " + fix).strip())
        params["research_retried"] = True
        facts2, checks2 = _verified(retry, allowed)
        if len(facts2) > len(facts) or needed <= set(facts2):
            params["research"], r, facts, checks = retry, retry, facts2, checks2
    values: dict[str, float] = {k: float(v["value"]) for k, v in facts.items()}
    calcs = {}
    for c in r.get("calculations", []):
        try:
            values[c["id"]] = safe_eval(c["formula"], values)
            calcs[c["id"]] = c
        except Exception:
            continue  # a calculation that depends on a dropped fact is dropped too

    test = r["test"]
    unit_of = {**{k: v.get("unit", "") for k, v in facts.items()}, **{k: v.get("unit", "") for k, v in calcs.items()}}
    label_of = {**{k: v["label"] for k, v in facts.items()}, **{k: v["label"] for k, v in calcs.items()}}
    if test["left"] not in values or test["right"] not in values:
        raise ValueError("The facts needed for the test could not be verified on their source pages "
                         f"({', '.join(c['label'] + ': ' + c['why'] for c in checks if not c['ok'])})")
    left, right = values[test["left"]], values[test["right"]]
    if test["op"] == "~":
        # "About the same": within `tolerance` of each other (default 15%). A near-tie is the finding here, so
        # confidence comes from how many independent sources agree, not from the size of a gap.
        tolerance = float(test.get("tolerance", 0.15))
        holds = abs(left - right) <= tolerance * max(abs(left), abs(right))
        sources = len({urlparse(f["url"]).netloc + urlparse(f["url"]).path for f in facts.values()})
        all_ok = all(c["ok"] for c in checks)
        confidence = "HIGH" if sources >= 3 and all_ok else "MEDIUM" if sources >= 2 else "LOW"
    else:
        holds = left < right if test["op"] == "<" else left > right
        margin = max(left, right) / max(min(left, right), 1e-12)
        confidence = "HIGH" if margin >= 3 and all(c["ok"] for c in checks) else "MEDIUM" if margin >= 1.5 else "LOW"
    verdict = test["if_true"] if holds else ("TRUE" if test["if_true"] == "MYTH" else "MYTH")
    test["shown_op"] = "≈" if test["op"] == "~" else test["op"]

    def show(ref: str) -> dict[str, Any]:
        v = values[ref]
        decimals = 0 if abs(v) >= 100 else 1 if abs(v) >= 1 else 2
        return {"value": round(v, decimals), "decimals": decimals, "suffix": f" {unit_of.get(ref, '')}".rstrip(),
                "label": label_of[ref].upper()}

    hook = params.get("hook") or claim.rstrip(".?") + "?"
    key_facts = list(facts)[:3]
    chart = r.get("chart") or {}
    bars = [{"label": _short(i["label"]), "value": round(values[i["ref"]], 2), "highlight": i["ref"] in (test["left"], test["right"])}
            for i in chart.get("items", []) if i.get("ref") in values]
    if bars and not any(b["highlight"] for b in bars):
        bars[0]["highlight"] = True  # the subject of the claim, so the chart never looks all grey
    stat = r.get("stat") or {}
    stat_ref = stat.get("ref") if stat.get("ref") in values else None

    # Comparison claims (men vs women, then vs now) show each source as a pair: one row of two cards per study.
    pairs = [p for p in r.get("pairs", []) if p.get("left") in values and p.get("right") in values][:3]
    if len(pairs) >= 2:
        cards = []
        for p in pairs:
            for side in ("left", "right"):
                v = values[p[side]]
                decimals = 0 if abs(v) >= 100 else 1  # rounding 11.6 vs 11.8 to "12 vs 12" would hide the comparison
                cards.append({"title": str(p.get(side + "_label", side.upper())).upper()[:12],
                              "value": round(v, decimals), "decimals": decimals,
                              "unit": _short(f"{p.get('unit', unit_of.get(p[side], ''))} · {p.get('title', '')}".strip(" ·").upper(), 44),
                              "icon": "spark", "highlight": side == "right"})
        sources_scene = {"type": "cards", "headline": "What the *studies* found", "cards": cards,
                         # Normal case: the voice spells short capitalised words as letters ("MEN" -> "em ee en").
                         "narration": " ".join(f"{str(p.get('title', 'One study')).capitalize()}: {str(p.get('left_label', 'left')).lower()} "
                                               f"{_fmt(values[p['left']]).removesuffix('.0')}, {str(p.get('right_label', 'right')).lower()} {_fmt(values[p['right']]).removesuffix('.0')}."
                                               for p in pairs)}
    else:
        sources_scene = {
            "type": "counters",
            "headline": "What the *sources* say",
            "items": [show(k) for k in key_facts],
            "narration": " ".join(f"{facts[k]['label']}: {_fmt(values[k])} {facts[k].get('unit', '')}.".replace(" .", ".") for k in key_facts),
        }
    scenes: list[dict[str, Any]] = [
        {"type": "hook", "kicker": params.get("kicker", "The claim"), "headline": hook, "narration": hook.replace("*", "")},
        sources_scene,
    ]
    if len(bars) >= 2:
        scenes.append({
            "type": "bars", "headline": chart.get("title", "The *comparison*"), "unit": f" {chart.get('unit', '')}".rstrip(),
            "decimals": 0 if max(b["value"] for b in bars) >= 100 else 1, "bars": bars,
            "narration": " ".join(f"{label_of[i['ref']]}: {_fmt(values[i['ref']])} {unit_of.get(i['ref'], '')}.".replace(" .", ".")
                                  for i in chart.get("items", []) if i.get("ref") in values),
        })
    if stat_ref:
        scenes.append({
            "type": "stat", "headline": "The gap?",
            "stat": {"value": round(values[stat_ref], 0 if abs(values[stat_ref]) >= 100 else 1), "decimals": 0 if abs(values[stat_ref]) >= 100 or float(values[stat_ref]).is_integer() else 1, "suffix": stat.get("suffix", ""), "label": stat.get("label", label_of[stat_ref].upper())},
            "narration": _stat_line(test.get("explain", ""), values[stat_ref], stat.get("suffix", "")),
        })
    nuance = _caveat(r.get("nuance"))
    # Context ("who said it, where it came from"): a fact without a number, so it must be a quote found
    # word for word on its page. It replaces the caveat in the verdict line when it checks out.
    ctx = r.get("context") or {}
    ctx_ok = (bool(ctx.get("text")) and not re.search(r"\d", str(ctx.get("text")))
              and _allowed_source(ctx.get("url", ""), allowed) and verify_quote(ctx.get("url", ""), ctx.get("quote", ""))[0])
    ctx_text = str(ctx["text"]).strip() if ctx_ok else ""
    verdict_line = {"MYTH": "Verdict: myth.", "TRUE": "Verdict: true."}[verdict] + " " + (ctx_text or nuance)
    # Points: the distinction a claim mixes up (bodies vs goals, thermometer vs feel), in plain words.
    # No numbers, and each must be a quote found word for word on an allowed page, as in the explainers.
    points = []
    for p in (r.get("points") or [])[:2]:
        text = str(p.get("text", "")).strip()
        if (text and not re.search(r"\d", text) and _allowed_source(p.get("url", ""), allowed)
                and verify_quote(p.get("url", ""), p.get("quote", ""))[0]):
            points.append(p)
            scenes.append({"type": "point", "kicker": str(p.get("kicker", "THE DIFFERENCE")).upper()[:28],
                           "headline": str(p.get("title", "The *real* difference")), "body": text,
                           "icon": p.get("icon", "spark") if p.get("icon") in ("person", "building", "money", "globe", "robot",
                                                                               "search", "link", "spark") else "spark",
                           "source": urlparse(p["url"]).netloc.removeprefix("www.").upper(), "narration": text})
    scenes += [
        {"type": "verdict", "verdict": verdict, "confidence": confidence,
         "headline": "It's a *myth*." if verdict == "MYTH" else "It's *true*.",
         "sample": f"{len(facts)} SOURCED FACTS · {len(calcs)} CALCULATIONS",
         "source": _domains(f["url"] for f in facts.values()),
         "narration": verdict_line.strip()},
        {"type": "cta", "headline": "What should we *test next?*", "subline": "COMMENT A CLAIM BELOW ↓",
         "narration": "What should we test next? Drop a claim in the comments."},
    ]

    fact_sheet = {f"{v['label']} ({v.get('unit', '')})".replace(" ()", ""): f"{_fmt(values[k])} — {urlparse(v['url']).netloc}"
                  for k, v in facts.items()}
    fact_sheet.update({f"{c['label']} ({c.get('unit', '')})".replace(" ()", ""): f"{_fmt(values[k])} = {c['formula']}"
                       for k, c in calcs.items()})
    fact_sheet["Test"] = f"{label_of[test['left']]} {test['shown_op']} {label_of[test['right']]} → {verdict}"
    if nuance:
        fact_sheet["Caveat"] = nuance
    if ctx_text:
        fact_sheet["Context (checked word for word)"] = f"{ctx_text} — \"{ctx['quote']}\" ({urlparse(ctx['url']).netloc})"
    for p in points:
        fact_sheet[f"Point: {p.get('title', '').replace('*', '')} (checked word for word)"] = \
            f"{p['text']} — \"{p['quote']}\" ({urlparse(p['url']).netloc})"
    fact_sheet["Sources verified"] = f"{sum(c['ok'] for c in checks)} of {len(checks)}"
    if any(not c["ok"] for c in checks):
        fact_sheet["Dropped (not verified)"] = "; ".join(f"{c['label']}: {c['why']}" for c in checks if not c["ok"])

    loc = r.get("location") or None
    if loc:
        from .. import visuals

        m = visuals.map_scene(loc.get("label", ""), loc["country"], float(loc["lat"]), float(loc["lon"]),
                              f"Here's {loc.get('label', 'the place')}.", square_km=None)
        if m:
            scenes.insert(1, m)

    return RecipeResult(
        scenes=scenes,
        facts=fact_sheet,
        sources=sorted({f"{v['label']}: {v['url']}" for v in facts.values()}
                       | {f"{str(p.get('title', 'Point')).replace('*', '')}: {p['url']}" for p in points}
                       | ({f"Context: {ctx['url']}"} if ctx_text else set())),
        verdict=verdict,
        confidence=confidence,
        summary=test.get("explain", ""),
        hashtags=[h for h in r.get("hashtags", []) if isinstance(h, str)][:4] or ["#mythbusting", "#facts"],
        key_numbers=[f"{label_of[k]}: {_fmt(values[k])} {unit_of.get(k, '')}".strip() for k in [*key_facts[:2], *([stat_ref] if stat_ref else [])]],
        method=[f"{v['label']}: {_fmt(values[k])} {v.get('unit', '')} ({urlparse(v['url']).netloc.removeprefix('www.')})".replace("  ", " ")
                for k, v in facts.items()]
        + [f"{c['label']} = {c['formula']} → {_fmt(values[k])} {c.get('unit', '')}".rstrip() for k, c in calcs.items()]
        + [f"Test: {label_of[test['left']]} {test['shown_op']} {label_of[test['right']]}"],
        limitations=([nuance] if nuance else []) + [
            "Each input is one published figure; real values vary with place, person and conditions.",
            "Every fact was checked word for word on its source page, and the maths is listed above so you can redo it.",
        ],
        theme=r.get("theme", "lime") if r.get("theme") in ("lime", "heat", "rain", "ice", "money") else "lime",
        illustration=r.get("mood"),
        place=(loc or {}).get("label", "") or claim,
        raw={"research": r, "values": values, "checks": checks, "test": test},
    )
