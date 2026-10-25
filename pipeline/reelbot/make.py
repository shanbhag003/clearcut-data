"""Produce one draft reel: topic -> data -> narration -> voice -> render -> review queue."""

from __future__ import annotations

import datetime as dt
import json
import shutil
import subprocess
from typing import Any

from . import config, telegram
from .recipes import run_recipe
from .store import draft_key, get_store, video_key
from .topics import sync_topics
from .tts import speak
from .writer import polish

# Visual animations need this long even if the narration is short.
MIN_SCENE_FRAMES = 75


def pick_topic(state: dict[str, Any], topic_id: str | None) -> dict[str, Any]:
    topics = state["topics"]
    if topic_id:
        if topic_id not in topics:
            raise SystemExit(f"Unknown topic '{topic_id}'")
        return topics[topic_id]
    for t in topics.values():
        if t["status"] == "queued":
            return t
    raise SystemExit("No queued topics left. Add some to topics.yaml or run `ideas`.")


def build_caption(topic: dict[str, Any], result, label: str) -> str:
    sources = "\n".join(f"• {s}" for s in result.sources)
    tags = " ".join(dict.fromkeys(result.hashtags + ["#datascience", "#facts", "#explained"]))
    return (
        f"{topic['claim']}\n\n"
        f"Verdict: {result.verdict} ({result.confidence.lower()} confidence)\n"
        f"{result.summary}\n\n"
        f"Data:\n{sources}\n\n"
        f"{label} · Narration is AI-generated; every number comes from the data above.\n\n{tags}"
    )


def render(draft_id: str, storyboard: dict[str, Any]) -> Any:
    run_dir = config.RUNS_DIR / draft_id
    props = run_dir / "storyboard.json"
    props.write_text(json.dumps(storyboard, indent=2, ensure_ascii=False), encoding="utf-8")
    out = config.OUT_DIR / f"{draft_id}.mp4"
    npx = shutil.which("npx") or "npx"
    subprocess.run(
        [npx, "remotion", "render", "src/index.ts", "MythTest", str(out), f"--props={props}"],
        cwd=config.VIDEO_DIR,
        check=True,
    )
    return out


def make(topic_id: str | None = None, use_llm: bool = True, notify: bool = True) -> dict[str, Any]:
    store = get_store()
    state = store.get_json("state.json", {})
    sync_topics(state)
    while True:
        topic = pick_topic(state, topic_id)
        print(f"Topic: {topic['id']} — {topic['claim']}")
        try:
            result = run_recipe(topic["recipe"], topic.get("params", {}))
            break
        except Exception as e:  # bad params from an idea, data API hiccup: skip, don't stall the day
            topic["status"], topic["error"] = "failed", str(e)
            store.put_json("state.json", state)
            print(f"  failed: {e}")
            if topic_id:
                raise
            if telegram.enabled():
                telegram.send_message(f"⚠️ Topic {topic['id']} failed: {e}\nTrying the next one.")
    number = state.get("counter", 0) + 1
    draft_id = f"h{number:03d}"
    label = f"{result.format} #{number:03d}"

    scenes, notes = polish(result.scenes) if use_llm else (result.scenes, ["LLM disabled"])
    for n in notes:
        print("  writer:", n)

    run_dir = config.RUNS_DIR / draft_id
    shutil.rmtree(run_dir, ignore_errors=True)
    for i, scene in enumerate(scenes):
        frames = speak(scene["narration"], run_dir / f"scene-{i}.wav")
        scene["audio"] = f"runs/{draft_id}/scene-{i}.wav"
        scene["durationInFrames"] = max(frames, MIN_SCENE_FRAMES)

    storyboard = {"id": draft_id, "label": label, "brand": config.BRAND, "scenes": scenes}
    video = render(draft_id, storyboard)

    draft = {
        "id": draft_id,
        "topic_id": topic["id"],
        "status": "pending_review",
        "created": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "title": topic["claim"],
        "caption": build_caption(topic, result, label),
        "verdict": result.verdict,
        "confidence": result.confidence,
        "facts": result.facts,
        "sources": result.sources,
        "writer_notes": notes,
        "storyboard": storyboard,
    }
    store.put_file(video_key(draft_id), video)
    store.put_json(draft_key(draft_id), draft)
    state["counter"] = number
    topic["status"] = "drafted"
    topic["draft"] = draft_id
    state.setdefault("drafts", {})[draft_id] = "pending_review"
    store.put_json("state.json", state)

    if notify and telegram.enabled():
        send_for_review(draft, video)
    print(f"Draft {draft_id} ready: {video}")
    return draft


def send_for_review(draft: dict[str, Any], video) -> None:
    did = draft["id"]
    telegram.send_video(
        video,
        f"{draft['storyboard']['label']}\n{draft['title']}\nVerdict: {draft['verdict']} ({draft['confidence']})",
    )
    facts = "\n".join(f"{k}: {v}" for k, v in draft["facts"].items())
    narration = "\n".join(f"{i}. {s['narration']}" for i, s in enumerate(draft["storyboard"]["scenes"]))
    telegram.send_message(
        f"FACT SHEET — {did}\n{facts}\n\nNARRATION\n{narration}\n\nWRITER\n" + "\n".join(draft["writer_notes"]),
        telegram.buttons(
            [("✅ Approve", f"a:{did}"), ("🚀 Publish now", f"p:{did}")],
            [("🔁 Redo", f"g:{did}"), ("❌ Reject", f"r:{did}")],
        ),
    )
