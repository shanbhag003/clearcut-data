"""Produce drafts: topic -> data -> writer/reviewer loop -> voice -> render -> visual check -> Telegram.

`make` starts a new draft from the next topic; `revise` rebuilds a draft from your
Telegram feedback. Both go through `produce`, so revisions get the same checks.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import subprocess
from dataclasses import asdict
from pathlib import Path
from typing import Any, Callable

from . import config, director, news, photos, sets, telegram, visuals
from .caption import build_caption
from .llm import LLMUnavailable, complete_json
from .recipes import RecipeResult, run_recipe
from .recipes.story import cover_line, myth_first, share_last, share_line
from .reviewer import review_frames, review_illustration, review_text
from .store import draft_key, get_store, video_key
from .topics import sync_topics
from .tts import learn_names, speak
from .verify import RecountMismatch, run_checks
from .wording import spell_out, spell_out_scene
from .writer import Package, default_package, write

# Visual animations need this long even if the narration is short.
MIN_SCENE_FRAMES = 75
REVIEW_ROUNDS = 3
MAX_REVISIONS = 5
MAX_NEWS_TRIES = 3  # events tried in one run before giving up for the day


def pick_topic(state: dict[str, Any], topic_id: str | None) -> dict[str, Any]:
    topics = state["topics"]
    if topic_id:
        if topic_id not in topics:
            raise SystemExit(f"Unknown topic '{topic_id}'")
        return topics[topic_id]
    today = dt.date.today().isoformat()
    # Higher priority first, then queue order; not_before holds a topic until its facts settle.
    for t in sorted(topics.values(), key=lambda t: -int(t.get("priority") or 0)):
        if t["status"] == "queued" and str(t.get("not_before") or "") <= today:
            return t
    raise SystemExit("No queued topics left. Add some to topics.yaml, /topic in Telegram, or run `ideas`.")


def next_topic(state: dict[str, Any], topic_id: str | None, fresh: list[dict[str, Any]] | None) -> tuple[dict[str, Any], list[dict[str, Any]] | None]:
    """(the topic to make, today's news still in hand). A topic the owner named or queued comes first; otherwise the
    day's reel explains a fresh news event. The news is searched once a run: if one fails its checks, the next is tried."""
    try:
        return pick_topic(state, topic_id), fresh
    except SystemExit:
        if topic_id or config.DAILY_THEME != "news":
            raise
    if fresh is None:
        fresh = news.find(state)[:MAX_NEWS_TRIES]
    if not fresh:
        raise SystemExit("No news event from the last two days passed the checks, so there's no reel today.")
    topic, *rest = fresh
    state["topics"][topic["id"]] = topic
    return topic, rest


def _label(state: dict[str, Any], result: RecipeResult, draft: dict[str, Any] | None) -> str:
    """Public numbering counts published reels only, so dropped drafts leave no gaps."""
    if draft and draft.get("label"):
        return draft["label"]
    store = get_store()
    published = sum(1 for did, s in state.get("drafts", {}).items() if s == "published"
                    and str((store.get_json(draft_key(did)) or {}).get("label", "TESTED")).startswith(result.format))
    return f"{result.format} #{published + 1:03d}"


def _voice(draft_id: str, scenes: list[dict[str, Any]]) -> None:
    run_dir = config.RUNS_DIR / draft_id
    for old in run_dir.glob("scene-*.wav"):  # keep the illustration; replace only the voice
        old.unlink()
    for i, scene in enumerate(scenes):
        frames = speak(scene["narration"], run_dir / f"scene-{i}.wav")
        scene["audio"] = f"runs/{draft_id}/scene-{i}.wav"
        # Story beats run at the voice's pace; template scenes need time for their animations.
        scene["durationInFrames"] = max(frames, 40 if scene["type"] == "beat" else MIN_SCENE_FRAMES)


def _render(storyboard: dict[str, Any], out_dir: Path, stills_only: bool = False) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    props = out_dir / "storyboard.json"
    props.write_text(json.dumps(storyboard, indent=2, ensure_ascii=False), encoding="utf-8")
    node = shutil.which("node") or "node"
    cmd = [node, "scripts/render.mjs", str(props), str(out_dir)] + (["--stills-only"] if stills_only else [])
    subprocess.run(cmd, cwd=config.VIDEO_DIR, check=True)


VARIANTS = {"counters": 2, "bars": 2, "stat": 2}


def _pick_variants(draft_id: str, scenes: list[dict[str, Any]]) -> None:
    """Same draft, same look (revisions don't jump around); different drafts, different layouts."""
    import hashlib

    for i, scene in enumerate(scenes):
        if scene["type"] in VARIANTS:
            h = int(hashlib.sha1(f"{draft_id}:{scene['type']}:{i}".encode()).hexdigest(), 16)
            scene["variant"] = h % VARIANTS[scene["type"]]


ART_ATTEMPTS = 4


def _draw_illustration(result: RecipeResult, hero: Path, log: list[str], feedback: str = "") -> None:
    """Draw, check, redraw: up to ART_ATTEMPTS images. Without a passing one, the video has no illustration."""
    for attempt in range(1, ART_ATTEMPTS + 1):
        subject = visuals.illustration_subject(result.place, result.illustration, feedback)
        # Phoenix draws landmarks far more faithfully but costs ~12x more: one try, then Flux redraws.
        model = "phoenix" if attempt == 1 and not feedback else "flux"
        if not visuals.illustrate(subject, hero, model) and not (model == "phoenix" and visuals.illustrate(subject, hero, "flux")):
            log.append(f"illustration skipped: {visuals.last_skip}")
            return
        ok, problem = review_illustration(hero, result.place, subject, result.illustration)
        log.append(f"illustration {attempt} ({model}): {'passed' if ok else 'rejected: ' + problem} ({subject})")
        if ok:
            return
        feedback = problem
    hero.unlink(missing_ok=True)
    log.append("illustration dropped: no attempt passed the check")


def _carry_wording(fresh: list[dict[str, Any]], previous: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep the last version's wording on top of freshly computed scene data."""
    fresh_by_type = {s["type"]: s for s in fresh}
    if len(fresh_by_type) != len(fresh) or any(s["type"] not in fresh_by_type for s in previous):
        return fresh
    out = []
    for old in previous:  # keep the last version's order and wording, with fresh data
        new = fresh_by_type[old["type"]]
        merged = dict(new, narration=old["narration"])
        if "headline" in new and "headline" in old:
            merged["headline"] = old["headline"]
        out.append(merged)
    # Scenes the fresh data adds (e.g. a chart whose facts now verify) keep their place, right after
    # the scene that precedes them in the fresh order; dropping them lost the battery chart once.
    kept = {s["type"] for s in previous}
    for i, new in enumerate(fresh):
        if new["type"] not in kept:
            before = next((fresh[j]["type"] for j in range(i - 1, -1, -1) if fresh[j]["type"] in kept), None)
            at = next((k + 1 for k, s in enumerate(out) if s["type"] == before), 0) if before else 0
            out.insert(at, new)
            kept.add(new["type"])
    return out


def produce(
    state: dict[str, Any],
    topic: dict[str, Any],
    draft_id: str,
    feedback: list[str] | None = None,
    previous: dict[str, Any] | None = None,
    params_changed: bool = False,
) -> tuple[dict[str, Any], Path]:
    topic["recipe"] = daily_recipe(topic)
    result = run_recipe(topic["recipe"], topic.get("params", {}))
    # Before any writing: recount the numbers independently (raises on mismatch) and
    # cross-check against real weather stations. Passing checks add a line to the caption.
    checks = run_checks(topic["recipe"], result)
    scenes = result.scenes
    package = default_package(topic, result)
    if previous:
        if not params_changed:
            scenes = _carry_wording(scenes, director.library_scenes(previous["storyboard"]["scenes"]))
        package = Package(**previous["package"])
    owner_feedback = list(feedback or [])
    owner_feedback += [f"Make this clear for a child, using only the facts you have: {g}" for g in (result.raw or {}).get("clarity_gaps", [])]
    log: list[str] = []

    # Writer <-> reviewer until the reviewer passes it (or we run out of rounds).
    round_feedback = owner_feedback
    issues: list[str] = []
    for rnd in range(1, REVIEW_ROUNDS + 1):
        scenes, package, notes = write(result, scenes, package, round_feedback or None)
        log += [f"round {rnd} writer: {n}" for n in notes]
        # From round 2 the reviewer checks its own earlier points instead of starting over.
        caption = build_caption(result, package, "TESTED #000")
        ok, issues, text_items = review_text(result, scenes, package, previous_issues=issues or None, caption=caption)
        log += [f"round {rnd} reviewer: {i}" for i in issues] or [f"round {rnd} reviewer: no issues"]
        if ok and (not issues or rnd > 1):
            break  # no blockers; suggestions get one pass, not an endless polish
        round_feedback = owner_feedback + issues
    else:
        log.append(f"⚠️ reviewer still flags blockers after {REVIEW_ROUNDS} rounds; read the notes before approving")

    # Full forms from here on: on screen, in the voice and in the caption.
    scenes = spell_out_scene(scenes)
    if result.world:
        scenes[0] = myth_first(scenes[0], result.raw.get("style", ""))  # the wording pass may not drop what's being tested
    scenes = share_last(scenes, share_line(result))
    result.method = [spell_out(x) for x in result.method]
    result.limitations = [spell_out(x) for x in result.limitations]
    result.key_numbers = [spell_out(x) for x in result.key_numbers]
    label = _label(state, result, previous)
    out_dir = config.OUT_DIR / draft_id
    shutil.rmtree(out_dir, ignore_errors=True)
    if not previous:  # a fresh draft gets a fresh illustration; revisions keep theirs
        shutil.rmtree(config.RUNS_DIR / draft_id, ignore_errors=True)
    # Names (Indian places, people, companies) said the local way, learned once and reused by every reel.
    log += learn_names([s["narration"] for s in scenes])
    _voice(draft_id, scenes)
    _pick_variants(draft_id, scenes)
    visuals.ensure_sfx()
    hero = config.RUNS_DIR / draft_id / "hero.jpg"
    if result.illustration and not hero.exists():
        _draw_illustration(result, hero, log)
    if result.illustration and hero.exists():
        for s in scenes:
            if s["type"] == "hook":
                s["image"] = f"runs/{draft_id}/hero.jpg"
        result.sources.append("Opening illustration: AI-generated (Cloudflare Workers AI)")
    for s in scenes:
        if s["type"] == "hook" and not s["kicker"].startswith(label):
            s["kicker"] = f"{label} · {s['kicker']}"
        if s["type"] == "cta":
            s["follow"] = f"FOLLOW {config.HANDLE.upper()}"
    storyboard = {"id": draft_id, "label": label, "brand": config.BRAND, "theme": result.theme, "sfx": True, "scenes": scenes}
    if result.world:
        storyboard.update(world=result.world, worldData=result.world_data, cover=cover_line(scenes[0]))
        kicker = {"news": "THE WORLD, EXPLAINED", "company": "NEW IPO, EXPLAINED"}.get(result.raw.get("style", ""))
        if kicker:  # the cover asks the question the reel answers
            storyboard.update(cover=topic["claim"], coverKicker=kicker)
    if result.world:  # real pictures the beats asked for, found and annotated now (or dropped)
        scenes = photos.resolve(draft_id, scenes, result.sources, log)
        storyboard["scenes"] = scenes
    built_set: dict[str, Any] = {}
    if result.world and sets.enabled(topic):
        # A 3D set written for this reel replaces the shared world; if it fails its checks, the world stays.
        def set_stills(name: str) -> Path:
            _render(dict(storyboard, world=name, worldFallback=result.world), out_dir, stills_only=True)
            return out_dir / "frames"

        all_shots = scenes
        scenes = sets.fewer_shots(scenes)  # the set tells the story; cards only where they add something
        storyboard["scenes"] = scenes
        built_set = sets.design(draft_id, scenes, topic["claim"], result.summary, str(result.raw.get("research", {}).get("analogy", "")),
                                set_stills, previous, log)
        if built_set.get("name"):
            storyboard.update(world=built_set["name"], worldFallback=result.world)
            for i in built_set.get("weak", []):  # the one beat the set didn't show well gets its card back
                if i < len(scenes) and all_shots[i].get("shot") and not scenes[i].get("shot"):
                    scenes[i] = dict(scenes[i], shot=all_shots[i]["shot"])
            storyboard["scenes"] = scenes
        else:  # no set after all: the cards it made room for come back
            scenes = [dict(s, shot=a["shot"]) if a.get("shot") and not s.get("shot") else s for s, a in zip(scenes, all_shots)]
            storyboard["scenes"] = scenes
    if result.world and (bed := ambience(scenes, built_set.get("code", ""))):
        storyboard["ambience"] = bed  # a storm, the sea or an indoor room, when that's what the reel is about

    # Look at the actual frames before spending minutes on the full render.
    _render(storyboard, out_dir, stills_only=True)
    visual_ok, issues, visual_items = review_frames(out_dir / "frames", result.place or "a city")
    log += [f"visual: {i}" for i in issues] or ["visual: passed"]
    art = [i for i in visual_items if i["severity"] == "blocker" and "illustration" in i["where"].lower()]
    if art and hero.exists():  # the frame check still found a problem in the art: redraw with that feedback
        _draw_illustration(result, hero, log, feedback=art[0]["problem"])
        visual_items = [i for i in visual_items if i not in art]
        visual_ok = not any(i["severity"] == "blocker" for i in visual_items)
        issues = [x for x in issues if "illustration" not in x.lower()]
    if not visual_ok:
        scenes, package, notes = write(result, scenes, package, owner_feedback + issues)
        log += [f"visual fix writer: {n}" for n in notes]
        _voice(draft_id, scenes)
        storyboard["scenes"] = scenes

    # The AI director swaps in animations designed for this topic; anything that fails its checks
    # stays as the template scene. Then the full render, with this reel's components in the bundle.
    def stills(candidate: list[dict[str, Any]]) -> Path:
        _render(dict(storyboard, scenes=candidate), out_dir, stills_only=True)
        return out_dir / "frames"

    directed: dict[str, Any] = {"idea": "", "scenes": {}}
    if not result.world:  # a story's world is already designed for it
        scenes, directed = director.direct(draft_id, scenes, topic["claim"], result.format, result.theme,
                                           state.get("director_history", []), stills, previous, log)
    storyboard["scenes"] = scenes
    try:
        _render(storyboard, out_dir)
    finally:
        director.cleanup()
        sets.cleanup()

    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    draft = {
        **(previous or {}),
        "id": draft_id,
        "topic_id": topic["id"],
        "status": "pending_review",
        "version": (previous or {}).get("version", 0) + 1,
        "created": (previous or {}).get("created", now),
        "updated": now,
        "title": topic["claim"],
        "label": label,
        "params": topic.get("params", {}),
        "package": asdict(package),
        "caption": build_caption(result, package, label),
        "caption_youtube": build_caption(result, package, label, full_links=True),
        "verdict": result.verdict,
        "confidence": result.confidence,
        "facts": result.facts,
        "method": result.method,
        "limitations": result.limitations,
        "sources": result.sources,
        "review_log": log,
        "review_summary": {
            "rounds": rnd,
            "text": text_items,
            "visual": visual_items,
            "visual_fix_tried": not visual_ok,
        },
        "key_numbers": result.key_numbers,
        "checks": checks,
        "storyboard": storyboard,
        "director": directed,
        "set": built_set,
    }
    return draft, out_dir


def update_state(store, change: Callable[[dict[str, Any]], None]) -> None:
    """Re-read state.json, apply one change, write it back. A render takes minutes; saving the copy
    read at the start would overwrite anything that happened meanwhile (e.g. a Drop tapped in Telegram)."""
    fresh = store.get_json("state.json", {})
    change(fresh)
    store.put_json("state.json", fresh)


def _save_and_send(store, draft: dict[str, Any], out_dir: Path, notify: bool,
                   change: Callable[[dict[str, Any]], None] | None = None) -> None:
    did = draft["id"]
    store.put_file(video_key(did), out_dir / "reel.mp4")
    store.put_file(f"videos/{did}-cover.jpg", out_dir / "cover.jpg")
    store.put_json(draft_key(did), draft)

    def apply(s: dict[str, Any]) -> None:
        s.setdefault("drafts", {})[did] = draft["status"]
        if change:
            change(s)

    update_state(store, apply)
    if notify and telegram.enabled():
        send_preview(draft, out_dir)
    print(f"Draft {did} v{draft['version']} ready: {out_dir / 'reel.mp4'}")


ALL_PLATFORMS = ("instagram", "youtube")


STORM_WORDS = re.compile(r"\b(storms?|lightning|thunder|rain|hurricanes?|cyclones?|tornado(es)?|monsoon)\b", re.I)
OCEAN_WORDS = re.compile(r"\b(oceans?|seas?|tides?|waves?|coral|reefs?|beach|shore)\b", re.I)
ROOM_WORDS = re.compile(r"\b(museum|gallery|lab|laboratory|classroom|room|studio)\b", re.I)


def ambience(scenes: list[dict[str, Any]], set_code: str = "") -> str | None:
    """The background sound for a story reel: a storm or the sea when that's what it's about, a quiet room when its set
    is indoors; otherwise None, and the world's own bed plays (space hum, high wind, heartbeat)."""
    words = " ".join(str(s.get("narration", "")) + " " + str(s.get("headline", "")) for s in scenes)
    storm, ocean = len(STORM_WORDS.findall(words)), len(OCEAN_WORDS.findall(words))
    if max(storm, ocean) >= 2:
        return "amb-storm" if storm >= ocean else "amb-ocean"
    plan = " ".join(re.findall(r"const PLAN[^;]*;", set_code, re.S))
    if len(ROOM_WORDS.findall(plan)) >= 2:
        return "amb-room"
    return None


def daily_recipe(topic: dict[str, Any]) -> str:
    """Science claims are told in story mode, unless they already have research in the older format.
    Data recipes, and explainers about people or companies, keep their own templates."""
    if topic["recipe"] == "sourced_claim" and not topic.get("params", {}).get("research"):
        return "story"
    return topic["recipe"]


def draft_waiting(now: dt.datetime | None = None) -> str | None:
    """Why the daily run should make nothing today, or None. One reel a day:
    - a draft was already made today (UTC), e.g. by a late GitHub backup run after the Cloudflare one;
    - a draft is approved but not posted yet;
    - a draft made in the last day is still waiting for review.
    A draft left in review for longer stays in Telegram to approve or drop, without stopping the schedule."""
    now = now or dt.datetime.now(dt.timezone.utc)
    store = get_store()
    for did, status in store.get_json("state.json", {}).get("drafts", {}).items():
        if status not in ("pending_review", "approved", "published"):
            continue
        draft = store.get_json(draft_key(did)) or {}
        try:
            made = dt.datetime.fromisoformat(draft.get("created", ""))
        except ValueError:
            made = now - dt.timedelta(days=30)
        if made.date() == now.date() or status == "approved" or (status == "pending_review" and now - made < dt.timedelta(days=1)):
            return did
    return None


def make(topic_id: str | None = None, notify: bool = True, platforms: tuple[str, ...] = ALL_PLATFORMS) -> dict[str, Any]:
    store = get_store()
    state = store.get_json("state.json", {})
    sync_topics(state)
    fresh: list[dict[str, Any]] | None = None
    while True:
        topic, fresh = next_topic(state, topic_id, fresh)
        print(f"Topic: {topic['id']} — {topic['claim']}")
        number = state.get("counter", 0) + 1
        draft_id = f"h{number:03d}"
        try:
            draft, out_dir = produce(state, topic, draft_id)
            draft["platforms"] = list(platforms)
            break
        except RecountMismatch as e:
            if telegram.enabled():
                telegram.send_message(f"🛑 {topic['id']} blocked: the independent recount disagrees with the recipe ({e}). "
                                      "Nothing was drafted. This needs a code fix.")
            raise
        except (LLMUnavailable, subprocess.CalledProcessError):
            raise
        except Exception as e:  # bad params from an idea, data API hiccup: skip, don't stall the day
            topic["status"], topic["error"] = "failed", str(e)
            tid, err = topic["id"], str(e)
            update_state(store, lambda s: s.setdefault("topics", {}).get(tid, {}).update(status="failed", error=err))
            print(f"  failed: {e}")
            if topic_id:
                raise
            if telegram.enabled():
                telegram.send_message(f"⚠️ Topic {topic['id']} failed: {e}\nTrying the next one.")
    def record(s: dict[str, Any]) -> None:
        s["counter"] = max(s.get("counter", 0), number)
        saved = s.setdefault("topics", {}).setdefault(topic["id"], topic)
        saved.update(status="drafted", draft=draft_id, recipe=topic["recipe"], params=topic.get("params", {}))  # incl. any research
        if draft.get("director", {}).get("idea"):  # so the next reels pick different ideas
            s["director_history"] = (s.get("director_history", []) + [
                {"draft": draft_id, "topic": topic["claim"], "idea": draft["director"]["idea"]}])[-director.HISTORY:]

    _save_and_send(store, draft, out_dir, notify, record)
    return draft


INTERPRET = """You turn a creator's feedback on a draft video into actions. The video tests the claim
"{claim}" using the recipe "{recipe}" with params {params}.
Recipe description: {catalog}

Feedback: "{feedback}"

Split it into:
- "wording": instructions for the script/caption/hashtag writer (list of strings; empty if none)
- "params": changed recipe params as an object with ONLY the keys that change (e.g. {{"years": 30}}), or null.
  Only use params the recipe description lists.
- "design": requests that need changes to the video template itself, like layout, colours, new chart types
  (list of strings; empty if none)
Return JSON: {{"wording": [...], "params": {{...}} | null, "design": [...]}}
"""


def revise(draft_id: str, feedback: str, notify: bool = True) -> dict[str, Any] | None:
    from .recipes import CATALOG

    store = get_store()
    state = store.get_json("state.json", {})
    previous = store.get_json(draft_key(draft_id))
    topic = state["topics"][previous["topic_id"]]
    if previous.get("version", 1) > MAX_REVISIONS:
        telegram.send_message(f"{draft_id}: reached {MAX_REVISIONS} revisions. Approve it or Drop it.")
        return None
    try:
        plan = complete_json(
            INTERPRET.format(
                claim=topic["claim"],
                recipe=topic["recipe"],
                params=json.dumps(topic.get("params", {})),
                catalog=CATALOG[topic["recipe"]],
                feedback=feedback,
            )
        )
    except LLMUnavailable:
        plan = {"wording": [feedback], "params": None, "design": []}
    wording = [str(w) for w in plan.get("wording") or []]
    design = [str(d) for d in plan.get("design") or []]
    new_params = plan.get("params") if isinstance(plan.get("params"), dict) else None

    if new_params:
        topic["params"] = {**topic.get("params", {}), **new_params}
    if design:
        state.setdefault("design_notes", []).extend(f"{draft_id}: {d}" for d in design)
    try:
        draft, out_dir = produce(state, topic, draft_id, feedback=wording, previous=previous, params_changed=bool(new_params))
    except RecountMismatch as e:
        telegram.send_message(f"🛑 {draft_id} blocked: the independent recount disagrees ({e}). Nothing changed.")
        raise
    except (LLMUnavailable, subprocess.CalledProcessError):
        raise
    except Exception as e:
        if new_params:  # the new data request didn't work; keep the old params
            topic["params"] = previous["params"]
        telegram.send_message(f"⚠️ {draft_id}: couldn't apply that ({e}). Try rewording the feedback.")
        return None
    draft.setdefault("feedback_history", []).append({"version": previous.get("version", 1), "feedback": feedback})
    draft["revision_plan"] = {"wording": wording, "params": new_params, "design": design}

    def record(s: dict[str, Any]) -> None:
        if new_params:
            s["topics"][topic["id"]]["params"] = topic["params"]
        if design:
            s.setdefault("design_notes", []).extend(f"{draft_id}: {d}" for d in design)

    _save_and_send(store, draft, out_dir, notify, record)
    return draft


def send_preview(draft: dict[str, Any], out_dir: Path) -> None:
    from .summary import review_message

    did = draft["id"]
    telegram.send_photo(out_dir / "cover.jpg", "Cover (what shows on your profile grid)")
    telegram.send_video(out_dir / "reel.mp4", f"{draft['label']} · {did} v{draft['version']}\n{draft['title']}")
    telegram.send_message("📝 <b>Caption</b> (exactly as it will be posted on Instagram; YouTube gets the same "
                          "with the full source links)\n\n" + telegram.esc(draft["caption"]), parse_mode="HTML")
    telegram.send_message(
        review_message(draft),
        telegram.buttons(
            [("✅ Approve", f"a:{did}"), ("🚀 Publish now", f"p:{did}")],
            [("✏️ Request changes", f"c:{did}"), ("🗑 Drop", f"d:{did}")],
            [("📋 Full agent notes", f"n:{did}")],
        ),
        parse_mode="HTML",
    )
