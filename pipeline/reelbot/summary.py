"""The review message you read on Telegram: what to check, in plain words, before you tap a button.

The agents' raw notes are long and technical; they stay available behind "Full agent notes".
"""

from __future__ import annotations

import re
from typing import Any

from .caption import verdict_line
from .telegram import esc

SCENE_NAMES = {
    "hook": "Opening question",
    "counters": "Data intro",
    "bars": "Chart",
    "waffle": "100-day grid",
    "stat": "The gap",
    "verdict": "Verdict",
    "ledger": "Lost vs gained",
    "voices": "Who says what",
    "point": "Explainer point",
    "custom": "Custom animation",
    "map": "Map",
    "cards": "Cards",
    "cta": "Ending",
}


def _place(where: str, scenes: list[dict[str, Any]]) -> str:
    """'scene 5 narration' -> 'Verdict (voiceover)'."""
    w = where.lower()
    if "opening" in w and "scene" not in w:
        return "Caption first line"
    if "hashtag" in w:
        return "Hashtags"
    m = re.search(r"scene\s*(\d+)", w)
    if not m or int(m.group(1)) >= len(scenes):
        return where or "General"
    name = SCENE_NAMES.get(scenes[int(m.group(1))]["type"], f"Scene {m.group(1)}")
    part = " (voiceover)" if "narration" in w else " (on-screen text)" if "headline" in w else ""
    return name + part


def _item(n: int, item: dict[str, str], scenes: list[dict[str, Any]]) -> str:
    problem = item.get("plain") or item.get("problem", "")
    fix = item.get("plain_fix") or item.get("fix", "")
    line = f"{n}. <b>{esc(_place(item.get('where', ''), scenes))}</b>: {esc(problem)}"
    return line + (f"\n    <i>Fix:</i> {esc(fix)}" if fix else "")


def review_message(draft: dict[str, Any]) -> str:
    scenes = draft["storyboard"]["scenes"]
    summary = draft.get("review_summary") or {}
    text_items = summary.get("text", [])
    visual_items = summary.get("visual", [])
    checks = draft.get("checks") or []
    station_fail = [{"severity": "blocker", "where": "Data", "plain": c["summary"],
                     "plain_fix": "Don't post until this is understood. Reply here and we'll look at the data."}
                    for c in checks if c["status"] == "fail"]
    blockers = station_fail + [i for i in text_items + visual_items if i.get("severity") == "blocker"]
    polish = [i for i in text_items + visual_items if i.get("severity") != "blocker"]

    lines = [
        f"<b>{esc(draft['label'])} · {draft['id']} v{draft['version']}</b>",
        esc(draft["title"]),
        esc(verdict_line(draft["verdict"], draft["confidence"])),
        "",
    ]
    if blockers:
        lines.append(f"⚠️ <b>Check {len(blockers)} thing{'s' if len(blockers) > 1 else ''} before posting</b>")
        lines += [_item(n, i, scenes) for n, i in enumerate(blockers, 1)]
        lines.append("<i>Tap ✏️ Request changes and say \"fix these\", or fix it in your own words.</i>")
    else:
        lines.append("✅ <b>Ready to post.</b> The fact-checker found nothing wrong.")
    skipped = [l.removeprefix("illustration skipped: ") for l in draft.get("review_log", []) if l.startswith("illustration skipped: ")]
    if skipped:
        lines += ["", f"🖼 <b>No opening illustration:</b> {esc(skipped[-1])}. The video opens on the title card."]
    if polish:
        lines += ["", f"💡 <b>Optional polish</b> ({len(polish)})"]
        lines += [_item(n, i, scenes) for n, i in enumerate(polish[:3], 1)]
        if len(polish) > 3:
            lines.append(f"…and {len(polish) - 3} more in Full agent notes")

    if checks:
        icon = {"pass": "✅", "warn": "⚠️", "fail": "❌", "skip": "➖"}
        lines += ["", "🔎 <b>Data checks</b>"] + [f"{icon.get(c['status'], '•')} {esc(c['summary'])}" for c in checks]

    key = draft.get("key_numbers") or []
    if key:
        lines += ["", "📊 <b>Key numbers</b>"] + [f"• {esc(k)}" for k in key]

    plan = draft.get("revision_plan")
    if plan:
        changed = plan["wording"] + ([f"data: {plan['params']}"] if plan["params"] else [])
        lines += ["", "🔁 <b>What changed in this version</b>"] + [f"• {esc(c)}" for c in changed]
        if plan["design"]:
            lines.append("• Needs a template change (noted, not done automatically): " + esc("; ".join(plan["design"])))

    platforms = draft.get("platforms") or ["instagram", "youtube"]
    if set(platforms) != {"instagram", "youtube"}:
        names = " + ".join(p.capitalize() if p != "youtube" else "YouTube" for p in platforms)
        lines += ["", f"📤 <b>Posts to: {esc(names)} only</b>"]

    rounds = summary.get("rounds")
    if rounds:
        lines += ["", f"<i>Checked by the fact-check agent ({rounds} round{'s' if rounds > 1 else ''}) and the layout agent.</i>"]
    return "\n".join(lines)


def full_notes(draft: dict[str, Any]) -> list[str]:
    """Fact sheet + raw agent log, split into Telegram-sized messages."""
    facts = "\n".join(f"{k}: {v}" for k, v in draft["facts"].items())
    text = f"FACT SHEET · {draft['id']} v{draft['version']}\n{facts}\n\nAGENT LOG\n" + "\n\n".join(draft.get("review_log", []))
    return [text[i:i + 4000] for i in range(0, len(text), 4000)]
