"""The set designer: a detailed 3D scene built for one reel, like a model on a table, that changes on every beat.

The shared worlds (globe, solar system, body) look the same in every reel on their subject. A set is written
for one topic: Claude designs it from the reel's beats and writes it as a Remotion component with the kit in
video/src/sets/kit.tsx (isometric boxes, houses, water, trees, paths that draw themselves, pinned labels).
Every beat must change something in it, and the camera glides between beats.

A set has to pass, in order: a code check (allowed imports only, no numbers typed into text), the TypeScript
compiler, a render, and a look at the rendered frames. One fix round at each step; if it still fails, the
reel keeps its shared world. A set that throws at render time also falls back (video/src/worlds/view.tsx).
Sets are off for daily reels until switched on (config SETS or a topic's params "set": true).
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable

from . import config
from .llm import LLMUnavailable, look_json, write_code

SETS_DIR = config.VIDEO_DIR / "src" / "sets"
EMPTY_REGISTRY = '''// Sets the set designer wrote for the reel being rendered. The pipeline rewrites this file and adds one
// .tsx per set before a render, then puts this empty version back afterwards.
import type React from "react";
import type { WorldProps } from "../worlds";

export const SETS: Record<string, React.FC<WorldProps>> = {};
'''

SET_PROMPT = """You are the production designer for clearcut.data, an explainer channel of vertical 9:16 reels. Build the
ONE detailed 3D set this reel happens in, as a Remotion component, using the isometric kit below.

THE STANDARD (a top channel we're matching): the whole reel happens on one beautifully detailed model of THE
SUBJECT ITSELF, big, filling the screen, seen from above at an angle like a model on a table (a slab with a thick
edge). Nothing else is in the picture: no room around it, no museum, no lab, no desk, no screens or display panels
that show the subject second-hand. In the reference, the old fort map IS the whole picture, and the story happens on
it: walls get built, water fills a moat, the city glows red when it burns, gates slam shut, buildings fall, a route
draws itself. The camera glides to where the action is. Labels are pinned to exact spots ("Moat", "Church Gate").
It is rich: dozens of objects of several kinds, not five boxes. It never looks like a slide or a chart.

IT MOVES LIKE A MOVIE: something is moving on screen in every frame of every beat. Each beat's event plays out over
the whole beat (a light ray travels in, blood flows along the vein, the bolt grows down, rain falls, a wave rolls),
never a change that snaps in and then sits still. Use `frame` for things that keep going (flows, pulses, spinning,
drifting clouds, travelling dots) and `into` for the beat's event (grow over 20-60 frames, then keep it alive).

TOPIC: {topic}
THE ANSWER: {answer}
THE PICTURE THE SCRIPT USES: {analogy}

THE BEATS (index: chapter | headline | narration | what else is on screen):
{beats}

Notes on the beats:
- Beats marked [SHOT] cover the middle of the screen with a real photo while your set is dimmed behind it:
  keep the camera calm there, nothing important needs to happen.
- Beats marked [STAT] or [STAMP] put a big number or stamp over the upper middle: keep the action lower.
- The last beat is the ending: fly back to the first beat's camera, so the reel loops.

DESIGN IT
1. The set IS the story's actual subject, built as a detailed miniature: what the narration talks about, so a
   viewer connects it instantly. Never a metaphor or a stand-in (a town standing for the body confuses people).
   - the whole body or the senses: iso.human, the kit's finished anatomical figure, big in the frame on a plain
     stand (no room around it). Light up the organ each beat is about (lit), send a nerve signal from it to the
     brain (signals). Pin labels on organs with iso.labelAt(iso.organAt(...)). Never build a person from rounded
     parts or boxes.
   - one part of the body (skin, veins, blood, an eye, a tooth, bones): that part itself as a giant cut-away block
     filling the frame, the way a textbook model does: layers of skin as thick slabs, a vein as an iso.tube running
     through them with blood cells flowing, light rays entering and going deep or shallow. Not a picture on a panel.
   - seasons: a tabletop model of the Sun and a tilted Earth on its orbit, with the sunlit half and the seasons.
   - lightning and thunder: a storm cloud over a landscape, the bolt, the town and a house far away.
   - Jupiter: Jupiter itself, cut open, with a probe falling through its cloud bands.
   - the Earth itself (its spin, storms, oceans, day and night): EarthBackdrop, the realistic planet from NASA's
     satellite map, on the beats that happen at the scale of the planet (give those beats a view; storms spin the
     right way by themselves; axis shows which way Earth turns; deflect shows winds bending). It is the ONLY Earth:
     never draw the Earth yourself (no iso.planet("earth"), no rounded globe). Use your own detailed model for the
     human-scale beats and fade it out while the Earth is shown. Decide beat by beat from the words: a beat that
     talks about the sink (or the house, the field...) shows that model, a beat about the planet, storms or winds
     shows EarthBackdrop. Never show the planet on a beat about the sink.
     A beat about a country or city always gets a pin on it (pins: [{{ lat, lon, label, sub }}], label = the place's
     name) and zoom 2.2 to 3 for a country, 1.5 to 2 for a continent, so a viewer sees at once where it is.
   - space: iso.planet gives the Sun, the Moon and the planets with their real looks; never
     build a planet from rounded shapes. Put them over a dark table or in orbit rings, with the action around them.
   - money, banks, loans and prices: the real places and things: a grand central bank building cut open to its vault,
     coins and notes moving along paths to houses, shops and a market that light up or go quiet. EarthBackdrop on the
     beats about countries. Never arrows or bars floating on their own.
   - a company: the product itself, big and detailed (a stent inside an artery, a shipping container, a paper roll),
     and the place it's made, cut open; sales and profit as real stacks of coins or notes growing, never floating bars.
   - everyday things (water draining, a cup, a sink, a kitchen): the real objects, built in detail, at the scale
     where the story happens, next to the big picture if the story compares the two.
   Use real places, organs, planets and machines; a metaphor only if the subject itself can never be shown (time).
   No towns, streets or city blocks unless the story is about a place. Never abstract pads, plain cubes, floating
   icons or game pieces. (The example below is a river valley only because that story is about a place.)
2. One hero centrepiece, big and detailed, in the middle of the model (the anatomical figure, the dam, the Earth),
   with everything else arranged around it with intent.
3. Plan every beat: what changes in the model and where the camera goes. Something new must happen on every beat
   that isn't [SHOT]: things get built or switched on, fill, glow, move along a path, change colour, fall down.
4. Density: the wide shot is full of real detail (at least 60 objects): for places use iso.city, iso.tower,
   iso.scatter, iso.hill, iso.lamp, iso.figure; for bodies use iso.human with lit organs and signals,
   iso.panel cut-aways with fine drawings, and a believable room around it (benches, lamps, display stands,
   instruments only when the story is about them); for organs, planets and machines use iso.ellipsoid parts,
   iso.tube with pulses, glows.
   A close-up must still be full of detail.
5. Fill the tall frame: the first and last beats frame the hero centrepiece so it fills the scene area: declare
   `const HERO: Bounds` around the centrepiece alone and use `fitCam(HERO, yaw)` (not the whole board). Other
   beats move closer to the detail they are about. Never show a small model in a big empty frame.
6. Look: a dark slate or deep green board, warm cream and terracotta buildings, lit windows, one accent colour for
   the action (glows, paths, highlights), soft drop shadows. Rich, calm, premium, like an architectural model.

THE KIT (video/src/sets/kit.tsx, the only helpers you have):
```tsx
{kit}
```

A COMPLETE EXAMPLE SET (a different topic; match its structure and quality, never its content):
```tsx
{example}
```

PLAN FIRST: start the file with `const PLAN: string[] = [...]`, one line per beat in order, saying what the screen
shows on that beat and why it matches the words, e.g. "beat 6: close-up of the bathroom sink, water swirling down the
drain". Read each beat's narration: the picture shows the thing the words talk about (the sink when it says sink, the
planet when it says Earth or storms). Then build the set so each beat looks exactly like its PLAN line.

FILE CONTRACT
- Imports, exactly these and nothing else (use what you need):
    import React from "react";
    import {{ interpolate, random }} from "remotion";
    import type {{ WorldProps }} from "../worlds";
    import {{ beatCam, type Bounds, type Cam, EarthBackdrop, ease, fitCam, grow, makeIso, mix, shade, since, Stage, until }} from "./kit";
  (the figure and its organs come through `iso`: iso.human, iso.organAt, iso.labelAt)
- Export: `export const Set: React.FC<WorldProps> = ({{ beats, index, into, frame }}) => {{ ... }}`
- `CAMS` has exactly {n} cameras, one per beat; the last one equals the first.
- Draw everything inside <Stage>; it fades out anything above y 410 or below y 1350 (headline above, captions below).
- Declare `const BOUNDS: Bounds = {{ x0, x1, y0, y1, z1 }}` (your model's extent) and frame wide shots, the first beat
  and the last beat with `fitCam(BOUNDS, yaw)`, which fits the whole model in the scene area. Close-ups set their own
  camera on the spot that matters (zoom 1.6 to 3 times the wide zoom, keeping cx/cy from the wide camera); cropping
  the model at the sides in a close-up is fine.
- Labels: `iso.label` with WORDS only (no digits anywhere in text you put on screen), at most 2 visible at once,
  short (1-3 words, sub 1-3 words).
- Deterministic and pure: no Math.random, Date, fetch, window, document, timers, images or other imports.
- Smooth: things appear with `since`/`grow` over 20-60 frames, never pop. Keep gentle life in still beats
  (water glints, glows pulsing with frame, slight movement).
{fix}"""

REVIEW_PROMPT = """These are frames from a 9:16 science reel, saved at HALF size (540x960). Open each listed file with the Read tool.
Each is the last frame of one beat. The middle of each frame is a 3D set built for this reel: {idea}

{beats}

Judge the set the way a viewer would. Fail it only for real problems:
- you can't tell what the model is meant to be, or it looks like random boxes
- (the last beat has a question card over the lower middle: labels there may sit behind it, that's fine)
- a beat shows the wrong scale: it talks about the sink (or another everyday thing) but shows the planet, or it
  talks about the planet but shows the everyday model. Check every beat's words against its picture.
- two different Earths in one reel (a drawn globe and the realistic satellite one): only the realistic one is allowed
- the set doesn't show what its beat says (judge beats without [SHOT]; [SHOT] beats have a card on top)
- it doesn't show the story's actual subject (a stand-in or metaphor, like a town for the body), so a viewer
  wouldn't connect the picture with what is being said
- the subject is small inside a room, museum, lab or on a desk, or shown on a screen or display panel, instead of
  being the big model itself that fills the frame
- it looks sparse, abstract or cheap: plain cubes, flat pads, floating icons or game pieces instead of a detailed
  miniature of real things (buildings, people, water, trees), or big empty areas of plain board
- the wide shot leaves most of the scene area empty (a small model in the middle of a big dark frame)
- a WIDE shot with the model cut off (close-ups that crop the model at the sides are fine and intended; the
  model fades out near the headline and captions by design)
- labels unreadable, overlapping each other, or any number written in the set
- broken drawing: shapes in the wrong order (far things over near ones), stray polygons, empty frames

Then check EVERY beat on its own, one by one: say what you actually see in its frame, and whether it shows what that
beat's words (and its plan line) are about. A beat whose picture is about something else does not match, even if the
picture is nice. A beat that shows the right subject with one small detail missing (a label, a map pin, one item of a
list) is "partly": name the missing detail in "fix", but don't fail the set for it. ([SHOT] beats have a card on top: say "card" and they match.)

Return JSON: {{"beats": [{{"beat": 0, "shows": "what is in the frame, in a few words", "matches": true|"partly"|false,
"fix": "if it doesn't match: what this beat must show"}}, ... one per frame],
"pass": true|false, "problems": ["beat N: problem and the concrete fix", ...], "praise": "what works"}}"""

ALLOWED_IMPORTS = {"react", "remotion", "../worlds", "./kit"}
BANNED = re.compile(r"\b(fetch|XMLHttpRequest|window|document|globalThis|eval|Function|require|localStorage|sessionStorage|"
                    r"process|staticFile|Img|Audio|Video|OffthreadVideo|IFrame|setTimeout|setInterval|Date)\b|Math\.random|import\s*\(")
# Text written between tags on one line, e.g. <text>5 senses</text>; code that spans lines is not text.
TYPED_NUMBER = re.compile(r"(?<=[\w\"'}])>([^<>{}\n();=]*\d[^<>{}\n();=]*)<")
LABEL_DIGITS = re.compile(r"\b(?:text|sub)\s*:\s*[\"'`][^\"'`]*\d[^\"'`]*[\"'`]")


def enabled(topic: dict[str, Any]) -> bool:
    return bool(topic.get("params", {}).get("set")) or os.environ.get("SETS", "").lower() in ("1", "true", "on")


def check_code(code: str, n_beats: int) -> list[str]:
    problems = []
    imports = set(re.findall(r"^\s*import\b[^;]*?from\s+[\"']([^\"']+)[\"']", code, re.M))
    if extra := imports - ALLOWED_IMPORTS:
        problems.append(f"imports not allowed: {', '.join(sorted(extra))}")
    if m := BANNED.search(code):
        problems.append(f"uses {m.group(0)!r}, which is not allowed")
    if "export const Set" not in code:
        problems.append("must export `const Set`")
    for rx in (TYPED_NUMBER, LABEL_DIGITS):
        if m := rx.search(code):
            if m.group(0).strip(" ><"):
                problems.append(f"puts a number on screen ({m.group(0).strip()[:50]!r}); the set shows words only")
                break
    cams = re.search(r"const CAMS\s*:\s*Cam\[\]\s*=\s*\[(.*?)\n\];", code, re.S)
    if not cams:
        problems.append("needs `const CAMS: Cam[] = [ ... ];` with one camera per beat")
    # Not counted: the count can't be read reliably from code, and a short list is harmless (the camera holds its
    # last position). An earlier strict count threw away a good set over a miscount (h038).
    return problems


def _beats(scenes: list[dict[str, Any]]) -> str:
    out = []
    for i, s in enumerate(scenes):
        marks = " ".join(m for m, on in (("[SHOT]", s.get("shot")), ("[STAT]", s.get("stat")), ("[STAMP]", s.get("stamp")),
                                         ("[ENDING]", i == len(scenes) - 1)) if on)
        shot = f" (card: {s['shot'].get('kind')})" if s.get("shot") else ""
        out.append(f"{i}: {s.get('chapter', '')} | {str(s.get('headline', '')).replace('*', '')} | {s.get('narration', '')} {marks}{shot}".rstrip())
    return "\n".join(out)


# With a set, everything moves like a film: the story is told in the model, and the only cut-aways are real
# pictures, filmed with a push-in and marks that draw themselves. Flat explainer cards (icons, lists) are dropped;
# the set shows what they said instead.
MAX_SHOTS_WITH_SET = 3


def fewer_shots(scenes: list[dict[str, Any]], keep: int = MAX_SHOTS_WITH_SET) -> list[dict[str, Any]]:
    photos = [i for i, s in enumerate(scenes) if (s.get("shot") or {}).get("kind") == "photo"][:keep]
    return [s if i in photos or not s.get("shot") else {k: v for k, v in s.items() if k != "shot"} for i, s in enumerate(scenes)]


def _name(draft_id: str) -> str:
    return "s_" + re.sub(r"\W", "_", draft_id)


def _write_registry(name: str | None) -> None:
    if not name:
        (SETS_DIR / "index.ts").write_text(EMPTY_REGISTRY, encoding="utf-8")
        return
    body = EMPTY_REGISTRY.replace('import type { WorldProps } from "../worlds";\n',
                                  f'import type {{ WorldProps }} from "../worlds";\nimport {{ Set as {name} }} from "./{name}";\n')
    (SETS_DIR / "index.ts").write_text(body.replace("= {};", f"= {{ {name} }};"), encoding="utf-8")


def cleanup() -> None:
    for f in SETS_DIR.glob("s_*.tsx"):
        f.unlink()
    _write_registry(None)


SET_TIMEOUT = 900


def _write(topic: str, answer: str, analogy: str, scenes: list[dict[str, Any]], fix: str = "") -> str:
    return write_code(timeout=SET_TIMEOUT, model=config.SET_MODEL, prompt=SET_PROMPT.format(
        topic=topic, answer=answer or "(see the beats)", analogy=analogy or "(none)", beats=_beats(scenes), n=len(scenes),
        kit=(SETS_DIR / "kit.tsx").read_text(encoding="utf-8"), example=(SETS_DIR / "Example.tsx").read_text(encoding="utf-8"),
        fix=fix,
    ))


def design(
    draft_id: str,
    scenes: list[dict[str, Any]],
    topic: str,
    answer: str,
    analogy: str,
    render_stills: Callable[[str], Path],
    previous: dict[str, Any] | None = None,
    log: list[str] | None = None,
) -> dict[str, Any]:
    """Returns {"name", "code"} for a set that passed every check, or {} to keep the shared world. Never raises.
    `render_stills(name)` renders the reel's still frames with that set as its world and returns the folder."""
    log = log if log is not None else []
    name = _name(draft_id)
    prior = (previous or {}).get("set") or {}
    try:
        code = prior.get("code") or _write(topic, answer, analogy, scenes)
        fixes = 0

        def rewrite(problem: str) -> str:
            nonlocal fixes
            fixes += 1
            return write_code(timeout=SET_TIMEOUT, model=config.SET_MODEL, prompt=SET_PROMPT.format(
                topic=topic, answer=answer or "(see the beats)", analogy=analogy or "(none)", beats=_beats(scenes), n=len(scenes),
                kit=(SETS_DIR / "kit.tsx").read_text(encoding="utf-8"), example=(SETS_DIR / "Example.tsx").read_text(encoding="utf-8"),
                fix=f"\nTHE PREVIOUS VERSION FAILED. Fix this, keep everything that worked:\n{problem}\n\nTHE PREVIOUS VERSION:\n```tsx\n{code}\n```"))

        # 1. Code check.
        if problems := check_code(code, len(scenes)):
            code = rewrite("; ".join(problems))
            if problems := check_code(code, len(scenes)):
                log.append(f"set: dropped at code check ({'; '.join(problems)})")
                return {"failed_code": code}
        # 2. Compile.
        for attempt in (1, 2):
            (SETS_DIR / f"{name}.tsx").write_text(code, encoding="utf-8")
            _write_registry(name)
            errors = _compile(name)
            if not errors:
                break
            if attempt == 2:
                log.append(f"set: dropped (doesn't compile: {errors[:200]})")
                cleanup()
                return {}
            code = rewrite("TypeScript errors:\n" + errors)
            if problems := check_code(code, len(scenes)):
                log.append(f"set: dropped after a fix ({'; '.join(problems)})")
                cleanup()
                return {}
        # 3. Render and look.
        for attempt in (1, 2):
            frames = render_stills(name)
            verdict = _review(frames, scenes, topic, code)
            ok = bool(verdict.get("pass", True))
            problems = [str(p) for p in verdict.get("problems", [])][:10]
            log.append(f"set: look check {attempt}: {'passed' if ok else 'failed: ' + '; '.join(problems)[:300]}")
            if ok:
                return {"name": name, "code": code, "praise": str(verdict.get("praise", ""))[:200]}
            if attempt == 2:
                if (weak := kept_with_one_weak_beat(verdict, problems)) is not None:
                    log.append(f"set: kept; beat {weak[0]} shows a card instead" if weak else "set: kept")
                    return {"name": name, "code": code, "weak": weak, "praise": str(verdict.get("praise", ""))[:200]}
                break
            new = rewrite("The rendered frames were rejected:\n- " + "\n- ".join(problems))
            if check_code(new, len(scenes)):
                break
            code = new
            (SETS_DIR / f"{name}.tsx").write_text(code, encoding="utf-8")
            if _compile(name):
                break
        log.append("set: didn't pass its checks; the reel keeps its shared world")
        cleanup()
        return {"failed_code": code}
    except (LLMUnavailable, subprocess.SubprocessError, OSError, ValueError, KeyError) as e:
        log.append(f"set skipped ({str(e)[:160]}); the reel keeps its shared world")
        cleanup()
        return {}


def _compile(name: str) -> str:
    """TypeScript errors in this set's file, or "" if it compiles."""
    npx =shutil.which("npx") or "npx"
    proc = subprocess.run([npx, "tsc", "--noEmit", "-p", "."], cwd=config.VIDEO_DIR, capture_output=True, text=True,
                          encoding="utf-8", timeout=240, shell=False)
    lines = [ln.split(": error ", 1)[-1][:200] for ln in (proc.stdout + proc.stderr).splitlines() if f"sets/{name}.tsx" in ln.replace("\\", "/")]
    if proc.returncode and not lines:
        return (proc.stdout + proc.stderr)[-400:]
    return "\n".join(lines[:8])


def plan_lines(code: str) -> list[str]:
    """The set's own beat-by-beat plan (const PLAN = [...]), so the review can hold each frame to it."""
    m = re.search(r"const PLAN\s*(?::\s*string\[\])?\s*=\s*\[(.*?)\];", code, re.S)
    return [x.strip() for x in re.findall(r"\"((?:[^\"\\]|\\.)*)\"|`([^`]*)`", m.group(1)) for x in x if x] if m else []


def mismatched(verdict: dict[str, Any], scenes: list[dict[str, Any]]) -> list[str]:
    """Beats (without a card on top) whose picture is about something other than their words: a hard failure."""
    out = []
    for b in verdict.get("beats") or []:
        try:
            i = int(b.get("beat"))
        except (TypeError, ValueError):
            continue
        if 0 <= i < len(scenes) and not scenes[i].get("shot") and b.get("matches") is False:
            out.append(f"beat {i}: shows {b.get('shows', '?')}, but its words are about something else; "
                       f"{b.get('fix') or 'show what the narration talks about'}")
    return out


def kept_with_one_weak_beat(verdict: dict[str, Any], problems: list[str]) -> list[int] | None:
    """After two tries, a set whose problems are all in one beat is kept (that beat gets a card on top): losing the
    whole set over one scene left reels with nothing but cards (Sagar Defence, 22 Dec 2026). None = drop the set."""
    weak = sorted({int(b["beat"]) for b in verdict.get("beats") or []
                   if b.get("matches") is False and str(b.get("beat", "")).lstrip("-").isdigit()})
    if len(weak) > 1 or not problems:
        return None
    if not weak:
        return None  # it failed for something that isn't one beat (cheap look, broken drawing): drop it
    return weak if all(p.lower().startswith(f"beat {weak[0]}") for p in problems) else None


def _review(frames_dir: Path, scenes: list[dict[str, Any]], topic: str, code: str = "") -> dict[str, Any]:
    plan = plan_lines(code)
    lines = []
    for i, s in enumerate(scenes):
        mark = " [SHOT]" if s.get("shot") else ""
        planned = f"\n  plan: {plan[i]}" if i < len(plan) else ""
        lines.append(f"- scene-{i}.png: beat {i}{mark}: {str(s.get('headline', '')).replace('*', '')} / {s.get('narration', '')}{planned}")
    try:
        out = look_json(REVIEW_PROMPT.format(idea=topic, beats="\n".join(lines)), str(frames_dir))
    except LLMUnavailable:
        return {"pass": True, "problems": []}
    if not isinstance(out, dict):
        return {"pass": True, "problems": []}
    wrong = mismatched(out, scenes)
    if wrong:  # a single beat with the wrong picture fails the set, whatever the overall verdict said
        out["pass"] = False
        out["problems"] = wrong + [str(p) for p in out.get("problems", [])]
    return out
