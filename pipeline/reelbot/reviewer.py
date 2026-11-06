"""Reviewer agent: a separate Claude call whose only job is to find problems.

It never sees the writer's reasoning, only the output and the fact sheet, and it
is told to fail anything misleading. Its issues go back to the writer as feedback.
The visual pass looks at one rendered frame per scene for layout problems.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .llm import LLMUnavailable, complete_json, look_json
from .recipes import RecipeResult
from .writer import Package

TEXT_PROMPT = """You are the strict fact-check and quality editor for clearcut.data, a channel whose whole reputation
is being trustworthy. Review this draft video script and caption against the fact sheet. Your job is to find
problems, but to be fair: a 45-second video cannot say everything. The caption carries the full method
(p-value, sample sizes, limits), so the narration does not need to.

BLOCKER (must be fixed before a human sees it):
1. A sentence states or implies something the fact sheet does not support (causes, trends, "always/never").
2. A number is used in the wrong context (e.g. one group's rate attributed to the other group).
3. The verdict or tone overstates the evidence (sounds certain when confidence is LOW, calls a
   non-significant gap "proof", or says two groups are "the same").
   For a TRADE-OFF (an explainer), taking a side is a blocker: calling one side right, wrong, greedy or
   reckless, or describing only one side's costs.

SUGGESTION (worth improving, but not wrong):
4. The hook is weak, the story does not flow, or wording is inconsistent.
5. The caption opening is vague or missing key search words (topic, place). The opening is ONLY the first
   line. Everything after it (verdict, key numbers, method, limits, source) is written by code and is
   shown in FULL CAPTION below: never ask for those details in the opening, and never ask for numbers there.
6. Hashtags are generic (#viral, #fyp), irrelevant, or not 3-5.

A fact-sheet line called "Caveat" is the researcher's plain-language caveat: narration or Limits that say
what it says are supported, anything beyond it is not. Lines marked "(wording, not a fact)" (an analogy,
a one-line summary) are the researcher's plain-language framing of the points: allow them and close
paraphrases of them; flag only a new factual claim that none of the points supports.
The channel explains things to a 5-year-old. Plain equivalents are accurate enough and never a blocker: "about every
6 years" for a median of 6, "the ocean has a fever" for an El Nino. Never ask for jargon like "median" or "anomaly".
Scene 0 (the opening question) is fixed by the channel owner: never raise issues about its wording.
List at most 5 issues, most important first. Do not raise an issue that is only a matter of taste.
Any number in a suggested fix must appear in the fact sheet exactly. Never compute new ones (no "45 years"
if the fact sheet says 46): the writer's text is rejected by code if it contains a number not in the data.

FACT SHEET
{facts}
VERDICT: {verdict} ({confidence} confidence)
METHOD
{method}

{followup}
DRAFT
{draft}

FULL CAPTION (the writer controls only the first line and the hashtags)
{caption}

Return JSON: {{"issues": [{{"severity": "blocker" | "suggestion", "where": "scene 2 narration" | "scene 0 headline" |
"opening" | "hashtags", "problem": "...", "fix": "a concrete instruction for the writer",
"plain": "the problem for the channel owner, plain English, max 14 words, no jargon like p-value or MDE",
"plain_fix": "what to change, plain English, max 16 words"}}]}}
"""

VISUAL_PROMPT = """You are checking the layout of a 1080x1920 vertical video about {place} before it is published. The files
{files} in the current folder are one frame per scene, after the animations finish. They are saved at HALF
size (540x960): double any size you measure (11px in the file = 22px in the video). Judge readability at
the real phone size, not the file size. Open each image with the
Read tool. Report only real problems a viewer would notice:
- text cut off, overflowing the frame, or overlapping other elements
- text too small or too low-contrast to read on a phone
- an empty-looking or broken scene (missing chart, blank area where content should be)
- anything inside the top 220px or bottom 420px (covered by Instagram's interface), apart from the small
  brand line and progress bar at the top

- scene 0 may open with an AI illustration. It must plausibly show {place}. A famous landmark from somewhere
  else (e.g. the Taj Mahal or Agra-style domes in a video about Mumbai) or any readable text in the art is a
  blocker with where = "scene 0 illustration".

The small subtitle line above the bottom area shows only the words being spoken at that moment, so a
sentence fragment there is expected: never report it.

Mark text that is cut off, overlapping or covered by the interface as "blocker"; readability concerns as "suggestion".
Return JSON: {{"issues": [{{"severity": "blocker" | "suggestion", "where": "scene N", "problem": "...",
"fix": "concrete change, e.g. shorten scene 2 headline to under 40 characters",
"plain": "the problem in plain English, max 14 words", "plain_fix": "what to change, max 16 words"}}]}}
"""


Review = tuple[bool, list[str], list[dict[str, str]]]


def _issues(out: Any) -> Review:
    """(passed, issues for the writer, structured items for the Telegram summary).
    Passed means no blockers; suggestions are still returned."""
    if not isinstance(out, dict):
        return True, [], []
    items = [
        {k: str(i.get(k, "")) for k in ("severity", "where", "problem", "fix", "plain", "plain_fix")}
        for i in out.get("issues", [])
        if isinstance(i, dict)
    ]
    issues = [f"[{i['severity'] or 'suggestion'}] {i['where']}: {i['problem']} -> {i['fix']}" for i in items]
    return not any(i["severity"] == "blocker" for i in items), issues, items


FOLLOWUP = """
THIS IS A FOLLOW-UP REVIEW. Last round you raised these issues and the writer revised the draft:
{previous}
Now report ONLY (a) earlier blockers that are still not fixed, and (b) NEW blockers the edits introduced.
Add at most one new suggestion. Do not re-litigate wording you did not object to before.
"""


def review_text(
    result: RecipeResult,
    scenes: list[dict[str, Any]],
    package: Package,
    previous_issues: list[str] | None = None,
    caption: str = "",
) -> Review:
    draft = {
        "scenes": [{"type": s["type"], "headline": s.get("headline", ""), "narration": s["narration"]} for s in scenes],
        "opening": package.opening,
        "hashtags": package.hashtags,
    }
    try:
        out = complete_json(
            TEXT_PROMPT.format(
                facts="\n".join(f"{k}: {v}" for k, v in result.facts.items()),
                verdict=result.verdict,
                confidence=result.confidence or "explainer, no",
                method="\n".join(f"- {m}" for m in result.method),
                followup=FOLLOWUP.format(previous="\n".join(previous_issues)) if previous_issues else "",
                draft=json.dumps(draft, indent=1, ensure_ascii=False),
                caption=caption or "(not built yet)",
            )
        )
    except LLMUnavailable as e:
        return True, [f"(text review skipped: {e})"], []
    return _issues(out)


ART_PROMPT = """Open {file} in the current folder with the Read tool. It is the opening illustration of a short
video about {place}. The intended scene: {subject}

Hard fails (only these three):
1. Wrong place: first name the real landmark the main structure most resembles (look at its distinguishing
   features, e.g. Delhi's India Gate is a plain flat-topped arch, Mumbai's Gateway of India has ornate domed
   turrets). Fail if that landmark is not in {place}.
2. Lettering: readable or clearly letter-like text, numbers or logos (a plain shape or texture is fine).
3. Composition: the main landmark cut off at the edge or pushed aside, or a single blank/blown-out shape
   (like a pure white disc) dominating the picture.

Also say in one line whether the mood ({mood}) comes across, but that alone never fails the image:
small details (exactly what people are doing, how strong the haze is) don't matter.

Return JSON: {{"resembles": "the real landmark it most looks like", "pass": true|false,
"problem": "the hard fail in one sentence, or empty", "mood": "one line"}}"""


def review_illustration(image: Path, place: str, subject: str, mood: str) -> tuple[bool, str]:
    try:
        out = look_json(ART_PROMPT.format(file=image.name, place=place, subject=subject, mood=mood), str(image.parent))
    except LLMUnavailable as e:
        return True, f"(illustration check skipped: {e})"
    if not isinstance(out, dict):
        return True, ""
    return bool(out.get("pass")), str(out.get("problem", ""))


def review_frames(frames_dir: Path, place: str = "a city") -> Review:
    files = sorted(p.name for p in frames_dir.glob("scene-*.png"))
    try:
        out = look_json(VISUAL_PROMPT.format(files=", ".join(files), place=place), str(frames_dir))
    except LLMUnavailable as e:
        return True, [f"(visual review skipped: {e})"], []
    return _issues(out)
