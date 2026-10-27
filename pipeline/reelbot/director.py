"""The AI director: designs each reel's own animations on top of the scene library.

After the recipe, writer and reviewers have settled the facts and wording, Claude picks a visual idea
that fits the topic (rain filling jars, a thermometer over a skyline) and writes up to MAX_CUSTOM scenes
as Remotion components. Each one draws the same data as the template scene it replaces: the numbers
are passed in by code, so the director designs motion and never types a number.

Every custom scene has to pass, in order: a code check (allowed imports only, no typed numbers), the
TypeScript compiler, a render, and a look at the rendered frame. One fix attempt at each step; a scene
that still fails goes back to its template scene. A broken component at render time also falls back
(an error boundary in video/src/scenes/custom.tsx), so a reel is never blocked by the director.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable

from . import config
from .llm import LLMUnavailable, complete_json, look_json, write_code

MAX_CUSTOM = 3
HISTORY = 8  # recent reels whose ideas the director must not repeat
ELIGIBLE = {"counters", "bars", "stat", "cards", "stripes", "calendar", "waffle", "ledger", "voices", "point"}
CUSTOM_DIR = config.VIDEO_DIR / "src" / "custom"
# video/src/custom/index.ts as committed. Kept here, not read from disk, so a run that died mid-render
# (leaving a filled-in registry behind) can't make it the new "empty" one.
EMPTY_REGISTRY = '''// Scenes the AI director wrote for the reel being rendered. The pipeline rewrites this file and
// adds one .tsx per custom scene before a render, then puts this empty version back afterwards.
import type React from "react";
import type { Scene } from "../types";

export type CustomProps = {
  /** The template scene this one replaces: every number and label on screen comes from here. */
  data: Exclude<Scene, { type: "custom" }>;
  /** Length of the scene in frames (30 fps). */
  frames: number;
};

export const CUSTOM: Record<string, React.FC<CustomProps>> = {};
'''

PLAN_PROMPT = """You are the motion designer for clearcut.data, a channel of 45-second vertical data videos
(dark warm-black background, cream text, one accent colour, clean editorial style like a good newspaper's
graphics desk). The facts and narration are final. Your job: make THIS video look designed for its topic,
not like a template.

Topic: {topic}
Format: {format}. Accent theme: {theme}.

The video's scenes (n, template type, on-screen data, voiceover):
{scenes}

Recent videos used these ideas. Do not reuse their metaphors or layouts:
{history}

Pick ONE visual idea for the whole video (a metaphor that fits this topic: e.g. rain filling seven jars for
weekday rain, a thermometer rising over a skyline for heat, a camera pulling up to orbit for "visible from
space"). Then choose up to {max_custom} scenes to replace with custom animations that carry that idea. Only
these types can be replaced: {eligible}. Keep a scene as the template when the template already says it best.

For each custom scene write a brief for the animator: what is drawn, how it moves over the scene, and which
data fields it shows. Everything must be drawable with SVG shapes and text (no photos, no icons from files).
Use only the data already in that scene: no new facts, no new numbers, no new words of claim.

Return JSON: {{"idea": "one line", "custom": [{{"scene": n, "brief": "3-5 sentences"}}]}}"""

SCENE_PROMPT = """Write one Remotion scene component (React + TypeScript) for a 1080x1920 vertical video at 30 fps.

THE BRIEF
{brief}
The video's overall idea: {idea}

THE DATA (passed in as the prop `data`; its TypeScript type is below)
{data_json}

{data_type}

The scene lasts `frames` frames (prop). Have the main motion finish by frame `frames - 24` and hold,
so the last frame shows everything clearly (that frame is checked).

FILE CONTRACT
- Start with exactly these imports (use only what you need, nothing else):
    import React from "react";
    import {{ AbsoluteFill, Easing, interpolate, random, spring, useCurrentFrame, useVideoConfig }} from "remotion";
    import {{ colors, fonts, SAFE, WIDTH, HEIGHT }} from "../theme";
    import {{ Content, counterText, formatNumber, Headline, Mono }} from "../components/common";
    import type {{ CustomProps }} from "./index";
- Export: `export const Scene: React.FC<CustomProps> = ({{ data, frames }}) => {{ ... }}`
- Narrow the type first: `const d = data as {type_name};` (or check `data.type`).

LOOK
- Background is already drawn: render on transparent. Colours: colors.ink (#F3EEE3 text), colors.muted,
  colors.faint (thin lines), colors.panel (#181A14 cards), colors.accent (the topic colour, use for the
  key thing), colors.false (#FF6B57, for loss/negative), colors.unsure (#FFC145).
  Fonts: fonts.display (headlines, numbers: weight 700) and fonts.mono (small labels, uppercase).
- Keep everything inside x from SAFE.side to WIDTH - SAFE.side and y from SAFE.top to SAFE.bottom
  (300 to 1380). Below 1380 is reserved for subtitles, and anything drawn there is clipped away.
  Safest layout: make <Content justify="flex-start"> the root (it is exactly that box, a flex column),
  put the headline first, then your drawing as an <svg> with a fixed height, then any text. Budget the
  height: headline ~200px, drawing at most 560px, text below at most 4 lines at 40px.
- Show the scene's headline at the top with <Headline text={{d.headline}} size={{84}} /> inside
  <Content justify="flex-start"> or place it yourself; *asterisks* in it mark the accent phrase.
- Text sizes: numbers 64-140px, labels at least 28px. Readable on a phone.
- Motion: purposeful and smooth (spring/interpolate with clamp); a few elements, not clutter. Deterministic:
  use remotion's random("seed") never Math.random.

DATA RULES (checked by code)
- Every number and label on screen must come from `d` (use counterText / formatNumber for numbers).
  Never type a number or a fact into the text yourself. Short generic words like "VS" are fine.
- No fetch, window, document, timers, images, staticFile or other imports.
{fix}"""

REVIEW_PROMPT = """These are frames from a 1080x1920 vertical data video, saved at HALF size (540x960, double any
size you measure). Open each listed file with the Read tool. Each is the last frame of a custom-animated scene.

{scenes}

For each scene, fail it only for real problems a viewer would notice:
- text cut off, overlapping, or too small/faint to read on a phone (labels under ~26px real size)
- content outside the safe area (top 300px, bottom 540px of the real frame), apart from the subtitle line
- the subtitle (one line of bold white text near the bottom, about y 720 in the half-size file) touching or
  overlapping any of the scene's own text or shapes: there must be a clear gap above it
- content cut off by the safe-area clip (a line of text or a shape sliced flat at the bottom)
- a number on screen that is not in that scene's allowed numbers, or data shown wrongly (wrong label on a value)
- a broken, empty or confusing picture (the idea doesn't read)

Return JSON: {{"scenes": [{{"file": "scene-N.png", "pass": true|false, "problem": "one sentence or empty",
"fix": "concrete change for the animator, or empty"}}]}}"""

ALLOWED_IMPORTS = {"react", "remotion", "../theme", "../components/common", "./index"}
BANNED = re.compile(r"\b(fetch|XMLHttpRequest|window|document|globalThis|eval|Function|require|localStorage|"
                    r"sessionStorage|process|staticFile|Img|Audio|Video|OffthreadVideo|IFrame|setTimeout|setInterval)\b"
                    r"|Math\.random|import\s*\(")
# Digits in JSX text between tags, e.g. <div>45 days</div>: numbers must come from the data.
TYPED_NUMBER = re.compile(r"(?<=[\w\"'}])>([^<>{}]*\d[^<>{}]*)<")


def check_code(code: str) -> list[str]:
    """Problems that rule a component out before it is compiled."""
    problems = []
    imports = set(re.findall(r"^\s*import\b[^;]*?from\s+[\"']([^\"']+)[\"']", code, re.M))
    if extra := imports - ALLOWED_IMPORTS:
        problems.append(f"imports not allowed: {', '.join(sorted(extra))}")
    if m := BANNED.search(code):
        problems.append(f"uses {m.group(0)!r}, which is not allowed")
    if "export const Scene" not in code:
        problems.append("must export `const Scene`")
    for m in TYPED_NUMBER.finditer(code):
        if m.group(1).strip():
            problems.append(f"types a number into the text ({m.group(1).strip()[:40]!r}); take it from `d`")
            break
    return problems


def _numbers_in(data: Any) -> list[str]:
    """Numbers a scene may show: every number in its data, as typed and as displayed."""
    out: set[str] = set()

    def walk(x: Any, key: str = "") -> None:
        if isinstance(x, dict):
            for k, v in x.items():
                if k not in ("audio", "durationInFrames", "variant"):
                    walk(v, k)
        elif isinstance(x, list):
            for v in x:
                walk(v, key)
        elif isinstance(x, (int, float)) and not isinstance(x, bool):
            out.update({f"{x:g}", f"{x:,.0f}", f"{x:,.1f}"})
        elif isinstance(x, str):
            out.update(re.findall(r"\d[\d,.]*", x))

    walk(data)
    return sorted(out)


def _type_text(scene_type: str) -> tuple[str, str]:
    """The TypeScript type for a template scene, copied from video/src/types.ts."""
    types = (config.VIDEO_DIR / "src" / "types.ts").read_text(encoding="utf-8")
    name = {"cta": "CtaScene"}.get(scene_type, scene_type[0].upper() + scene_type[1:] + "Scene")
    # One-line types end at ";", multi-line ones at the closing "};".
    m = re.search(rf"export type {name} = (?:[^\n]*;\n|.*?\n\}};\n)", types, re.S)
    base = re.search(r"type SceneBase = \{.*?\n\};", types, re.S)
    counter = re.search(r"export type Counter = \{.*?\n\};", types, re.S)
    text = "\n".join(x.group(0) for x in (base, counter, m) if x)
    return name, text


def _brief_scenes(scenes: list[dict[str, Any]]) -> str:
    lines = []
    for n, s in enumerate(scenes):
        data = {k: v for k, v in s.items() if k not in ("narration", "audio", "durationInFrames", "variant", "type", "image")}
        lines.append(f"{n}. [{s['type']}] {json.dumps(data, ensure_ascii=False)[:500]}\n   voiceover: {s['narration']}")
    return "\n".join(lines)


def _write_registry(names: list[str]) -> None:
    imports = "".join(f'import {{ Scene as {n} }} from "./{n}";\n' for n in names)
    body = EMPTY_REGISTRY.replace("export const CUSTOM: Record<string, React.FC<CustomProps>> = {};",
                                  "export const CUSTOM: Record<string, React.FC<CustomProps>> = { " + ", ".join(names) + " };")
    (CUSTOM_DIR / "index.ts").write_text(body.replace("import type { Scene } from \"../types\";\n",
                                                      "import type { Scene } from \"../types\";\n" + imports), encoding="utf-8")


def cleanup() -> None:
    """Put the empty registry back and remove this reel's components (they live in the draft)."""
    for f in CUSTOM_DIR.glob("c_*.tsx"):
        f.unlink()
    if EMPTY_REGISTRY:
        (CUSTOM_DIR / "index.ts").write_text(EMPTY_REGISTRY, encoding="utf-8")


def _compile_errors(names: list[str]) -> dict[str, str]:
    """tsc over the whole template; errors grouped by custom component."""
    npx = shutil.which("npx") or "npx"
    proc = subprocess.run([npx, "tsc", "--noEmit", "-p", "."], cwd=config.VIDEO_DIR, capture_output=True,
                          text=True, encoding="utf-8", timeout=240, shell=False)
    errors: dict[str, list[str]] = {}
    for line in (proc.stdout + proc.stderr).splitlines():
        for n in names:
            if f"custom/{n}.tsx" in line.replace("\\", "/"):
                errors.setdefault(n, []).append(line.split(": error ", 1)[-1][:200])
    if proc.returncode and not errors:  # something else broke: treat every custom scene as suspect
        return {n: (proc.stdout + proc.stderr)[-400:] for n in names}
    return {n: "\n".join(e[:6]) for n, e in errors.items()}


def _write_scene(spec: dict[str, Any], idea: str, fix: str = "") -> str:
    data = spec["data"]
    name, type_text = _type_text(data["type"])
    shown = {k: v for k, v in data.items() if k not in ("audio", "durationInFrames", "variant")}
    return write_code(SCENE_PROMPT.format(
        brief=spec["brief"], idea=idea, data_json=json.dumps(shown, ensure_ascii=False, indent=1),
        data_type=type_text, type_name=name,
        fix=f"\nTHE PREVIOUS VERSION FAILED. Fix this and keep everything else:\n{fix}" if fix else "",
    ))


def direct(
    draft_id: str,
    scenes: list[dict[str, Any]],
    topic: str,
    fmt: str,
    theme: str,
    history: list[dict[str, Any]],
    render_stills: Callable[[list[dict[str, Any]]], Path],
    previous: dict[str, Any] | None = None,
    log: list[str] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Returns (scenes with custom ones swapped in, record for the draft). Never raises: any failure
    leaves the template scenes in place."""
    log = log if log is not None else []
    record: dict[str, Any] = {"idea": "", "scenes": {}}
    try:
        specs, idea = _plan(draft_id, scenes, topic, fmt, theme, history, previous, log)
        if not specs:
            return scenes, record
        record["idea"] = idea
        CUSTOM_DIR.mkdir(parents=True, exist_ok=True)
        # 1. Write (or reuse from the previous version) and check the code.
        for spec in specs:
            spec["code"] = spec.get("code") or _write_scene(spec, idea)
            problems = check_code(spec["code"])
            if problems:
                spec["code"] = _write_scene(spec, idea, "; ".join(problems))
                problems = check_code(spec["code"])
            spec["ok"] = not problems
            if problems:
                log.append(f"director: scene {spec['scene']} dropped at code check ({'; '.join(problems)})")
        # 2. Compile; one fix round per failing scene.
        live = [s for s in specs if s["ok"]]
        for attempt in (1, 2):
            for s in live:
                (CUSTOM_DIR / f"{s['name']}.tsx").write_text(s["code"], encoding="utf-8")
            _write_registry([s["name"] for s in live])
            errors = _compile_errors([s["name"] for s in live])
            if not errors:
                break
            for s in live:
                if s["name"] in errors:
                    if attempt == 1:
                        s["code"] = _write_scene(s, idea, "TypeScript errors:\n" + errors[s["name"]])
                        if check_code(s["code"]):
                            s["ok"] = False
                    else:
                        s["ok"] = False
                        log.append(f"director: scene {s['scene']} dropped (doesn't compile: {errors[s['name']][:160]})")
            live = [s for s in live if s["ok"]]
            if attempt == 2:
                _rewrite(live)
        # 3. Render and look; one redesign round, then failures go back to the template.
        for attempt in (1, 2):
            if not live:
                break
            frames = render_stills(_swap(scenes, live))
            verdicts = _review(frames, live)
            failed = [s for s in live if not verdicts.get(s["scene"], (True, ""))[0]]
            for s in live:
                ok, problem = verdicts.get(s["scene"], (True, ""))
                log.append(f"director: scene {s['scene']} look check {attempt}: {'passed' if ok else 'failed: ' + problem}")
            if not failed:
                break
            for s in failed:
                if attempt == 1:
                    code = _write_scene(s, idea, "The rendered frame was rejected: " + verdicts[s["scene"]][1])
                    if not check_code(code):
                        s["code"] = code
                        continue
                s["ok"] = False
            live = [s for s in live if s["ok"]]
            _rewrite(live)
            if live and _compile_errors([s["name"] for s in live]):
                log.append("director: a redesign didn't compile; using the template scenes")
                live = []
                _rewrite(live)
        out = _swap(scenes, live)
        record["scenes"] = {s["key"]: {"brief": s["brief"], "code": s["code"]} for s in live}
        log.append(f"director: idea \"{idea}\"; custom scenes {[s['scene'] for s in live] or 'none'}")
        return out, record
    except (LLMUnavailable, subprocess.SubprocessError, OSError, ValueError, KeyError) as e:
        log.append(f"director skipped ({str(e)[:160]}); template scenes used")
        cleanup()
        return scenes, record


def _rewrite(live: list[dict[str, Any]]) -> None:
    for f in CUSTOM_DIR.glob("c_*.tsx"):
        f.unlink()
    for s in live:
        (CUSTOM_DIR / f"{s['name']}.tsx").write_text(s["code"], encoding="utf-8")
    _write_registry([s["name"] for s in live])


def _name(draft_id: str, n: int) -> str:
    """A valid TypeScript identifier whatever the draft id ("parag-preview" -> c_parag_preview_3)."""
    return "c_" + re.sub(r"\W", "_", draft_id) + f"_{n}"


def _key(scenes: list[dict[str, Any]], n: int) -> str:
    """Stable across revisions even if scenes move: type + how many of that type came before."""
    t = scenes[n]["type"]
    return f"{t}#{sum(1 for s in scenes[:n] if s['type'] == t)}"


def _plan(draft_id, scenes, topic, fmt, theme, history, previous, log) -> tuple[list[dict[str, Any]], str]:
    prior = (previous or {}).get("director") or {}
    if prior.get("scenes"):  # a revision keeps the look it had: same idea, same components
        specs = []
        for n, s in enumerate(scenes):
            k = _key(scenes, n)
            if k in prior["scenes"]:
                specs.append({"scene": n, "key": k, "data": s, "name": _name(draft_id, n),
                              "brief": prior["scenes"][k]["brief"], "code": prior["scenes"][k]["code"]})
        return specs, prior.get("idea", "")
    past = "\n".join(f"- {h.get('topic', '')}: {h.get('idea', '')}" for h in history[-HISTORY:]) or "- (none yet)"
    out = complete_json(PLAN_PROMPT.format(topic=topic, format=fmt, theme=theme, scenes=_brief_scenes(scenes),
                                           history=past, max_custom=MAX_CUSTOM, eligible=", ".join(sorted(ELIGIBLE))))
    if not isinstance(out, dict):
        return [], ""
    specs, seen = [], set()
    for c in out.get("custom", [])[:MAX_CUSTOM]:
        n = c.get("scene")
        if isinstance(n, int) and 0 <= n < len(scenes) and scenes[n]["type"] in ELIGIBLE and n not in seen and c.get("brief"):
            seen.add(n)
            specs.append({"scene": n, "key": _key(scenes, n), "data": scenes[n], "name": _name(draft_id, n), "brief": str(c["brief"])})
    return specs, str(out.get("idea", ""))


def _swap(scenes: list[dict[str, Any]], live: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_scene = {s["scene"]: s for s in live}
    out = []
    for n, s in enumerate(scenes):
        if n in by_scene:
            fallback = {k: v for k, v in s.items() if k not in ("audio",)}
            out.append({"type": "custom", "component": by_scene[n]["name"], "fallback": fallback,
                        "narration": s["narration"], **{k: s[k] for k in ("audio", "durationInFrames") if k in s}})
        else:
            out.append(s)
    return out


def _review(frames_dir: Path, live: list[dict[str, Any]]) -> dict[int, tuple[bool, str]]:
    lines = [f"- scene-{s['scene']}.png: brief: {s['brief']}\n  allowed numbers: {', '.join(_numbers_in(s['data'])) or 'none'}"
             for s in live]
    try:
        out = look_json(REVIEW_PROMPT.format(scenes="\n".join(lines)), str(frames_dir))
    except LLMUnavailable:
        return {}
    verdicts = {}
    for item in (out or {}).get("scenes", []) if isinstance(out, dict) else []:
        m = re.search(r"scene-(\d+)", str(item.get("file", "")))
        if m:
            problem = " ".join(x for x in (str(item.get("problem", "")), str(item.get("fix", ""))) if x)
            verdicts[int(m.group(1))] = (bool(item.get("pass", True)), problem)
    return verdicts


def library_scenes(scenes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The template scenes behind a storyboard (custom ones unwrapped, with their final narration)."""
    return [dict(s["fallback"], narration=s["narration"]) if s["type"] == "custom" else s for s in scenes]
