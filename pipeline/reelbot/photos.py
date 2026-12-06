"""Real pictures for a reel, like the pilot reel's airport map: the actual thing, filmed like a movie.

A story beat can ask for a photo by description ({"kind": "photo", "search": "veins on the back of a hand"}). This
finds candidates on Wikimedia Commons (public domain, CC0 or CC BY only, so a credit in the caption is all they
need), then Claude looks at them, picks the one that really shows the thing, and plans the shot: where the camera
pushes in, and up to three marks drawn onto the picture (circles, arrows, a traced line) with short labels.
Shots it can't fill are dropped, so a reel never shows a wrong picture.
"""

from __future__ import annotations

import html
import re
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any

import requests

from . import config
from .llm import LLMUnavailable, look_json

API = "https://commons.wikimedia.org/w/api.php"
HEADERS = {"User-Agent": "reelbot/1.0 (automated science explainer videos)"}
MAX_PHOTOS = 3
CANDIDATES = 6
OPEN_LICENSE = re.compile(r"^(public domain|pd\b|pd-|cc0|cc[ -]by[ -]\d)", re.I)

PICK_PROMPT = """You are the picture editor of a science reel. Some beats need a real picture of the thing they talk about,
shown full screen and filmed like a documentary: the camera slowly pushes in while circles, arrows and lines draw
themselves onto the picture.

The candidates are image files in the folder, named b<beat>_c<k>.jpg. Open every one with the Read tool.

{beats}

For each beat, pick the candidate that clearly and literally shows what that beat says (a real photograph, or a clean
scientific drawing). Reject: charts full of text, logos, collages, screenshots, blurry or tiny subjects, gore, and
pictures of a different thing that only shares a word. If none fits, pick null; a missing picture is better than a
wrong one.

For a picked picture, plan the shot. All coordinates are fractions of the picture: x 0 (left) to 1 (right), y 0 (top)
to 1 (bottom). Put marks exactly on the things they point at.
- "focus": [x, y], the spot the camera pushes in towards (what the beat is about).
- "marks": 1-3 marks that make the beat's point visible:
  {{"type": "circle", "points": [[x, y]], "r": 0.04-0.2, "label": "1-3 words"}}
  {{"type": "arrow", "points": [[x_from, y_from], [x_to, y_to]], "label": "1-3 words"}}
  {{"type": "path", "points": [[x, y], ... 3-8 points along the thing to trace], "label": "1-3 words"}}
  Labels are words only, no digits. Keep marks near the focus and inside the middle of the picture (x 0.15-0.85, y 0.15-0.8), so they stay on
  screen as the camera pushes in.

Return JSON: {{"beats": [{{"beat": <n>, "pick": <k or null>, "shows": "what the picked picture shows", "focus": [x, y],
"marks": [...]}}, ...]}}"""


def _plain(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()


STOP = set("a an the of on in at to and or with from under over into its your their this that for by as is are seen "
           "showing shows close up view photo picture image real".split())


def _queries(query: str) -> list[str]:
    """Titles say what a file shows far better than descriptions do, so the key words must be in the title first;
    the plain words come second."""
    words = [w for w in re.findall(r"[a-zA-Z]+", query.lower()) if w not in STOP and len(w) > 2]
    titled = " ".join(f"intitle:{w}" for w in words[:2]) + " " + " ".join(words[2:])
    return [q for q in (titled.strip(), " ".join(words)) if q]


def _pages(q: str) -> list[dict[str, Any]]:
    r = requests.get(API, headers=HEADERS, timeout=30, params={
        "action": "query", "format": "json", "generator": "search", "gsrsearch": f"{q} filetype:bitmap",
        "gsrnamespace": 6, "gsrlimit": 30, "prop": "imageinfo", "iiprop": "url|size|extmetadata|mime", "iiurlwidth": 1280})
    r.raise_for_status()
    return sorted((r.json().get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))


def _thumb(info: dict[str, Any]) -> str:
    """Wikimedia only serves files to tools in its standard thumbnail widths: 1280 when the file is that big,
    otherwise 960."""
    url = info.get("url", "")
    if info.get("width", 0) > 1280 and "thumbnail_unscaled" not in info.get("thumburl", ""):
        return info["thumburl"].split("?")[0]
    head, name = url.rsplit("/", 1)
    return f"{head.replace('/commons/', '/commons/thumb/', 1)}/{name}/960px-{name}"


def search(query: str, limit: int = CANDIDATES) -> list[dict[str, Any]]:
    """Openly licensed bitmaps on Wikimedia Commons for this description, best match first."""
    pages, seen = [], set()
    for q in _queries(query):
        for p in _pages(q):
            if p.get("title") not in seen:
                seen.add(p.get("title"))
                pages.append(p)
    out = []
    for p in pages:
        info = (p.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}
        lic = _plain(meta.get("LicenseShortName", {}).get("value", ""))
        if not OPEN_LICENSE.match(lic) or re.search(r"\b(sa|nc|nd)\b", lic, re.I):
            continue
        if info.get("mime") not in ("image/jpeg", "image/png") or info.get("width", 0) <= 960 or info.get("height", 0) < 700:
            continue
        artist = _plain(meta.get("Artist", {}).get("value", "")) or "unknown"
        out.append({"url": _thumb(info), "title": p.get("title", "").removeprefix("File:"),
                    "page": info.get("descriptionurl", ""), "license": lic, "artist": artist[:60]})
        if len(out) >= limit:
            break
    return out


def _download(url: str, dest: Path) -> tuple[int, int]:
    for wait in (4, 10, 0):  # Wikimedia answers bursts with "too many requests": wait and try again
        r = requests.get(url, headers=HEADERS, timeout=60)
        if r.status_code != 429 or not wait:
            break
        time.sleep(wait)
    r.raise_for_status()
    from PIL import Image  # only here: workflows that never fetch photos don't install Pillow

    tmp = dest.with_suffix(".part")
    tmp.write_bytes(r.content)
    with Image.open(tmp) as im:
        im = im.convert("RGB")
        im.thumbnail((1600, 1600))
        im.save(dest, "JPEG", quality=88)
        size = im.size
    tmp.unlink()
    return size


def _pt(v: Any) -> list[float] | None:
    try:
        x, y = float(v[0]), float(v[1])
    except (TypeError, ValueError, IndexError):
        return None
    return [min(1.0, max(0.0, x)), min(1.0, max(0.0, y))]


def _marks(raw: Any) -> list[dict[str, Any]]:
    out = []
    for m in raw or []:
        if len(out) >= 3:
            break
        if not isinstance(m, dict) or m.get("type") not in ("circle", "arrow", "path"):
            continue
        pts = [p for p in (_pt(v) for v in (m.get("points") or [])) if p]
        need = {"circle": 1, "arrow": 2, "path": 3}[m["type"]]
        if len(pts) < need:
            continue
        mark: dict[str, Any] = {"type": m["type"], "points": pts[: {"circle": 1, "arrow": 2, "path": 8}[m["type"]]]}
        if m["type"] == "circle":
            mark["r"] = min(0.25, max(0.03, float(m.get("r") or 0.08)))
        label = re.sub(r"\d", "", str(m.get("label") or "")).strip()[:24]
        if label:
            mark["label"] = label
        out.append(mark)
    return out


def resolve(draft_id: str, scenes: list[dict[str, Any]], sources: list[str], log: list[str]) -> list[dict[str, Any]]:
    """Fill every photo shot that asks for a picture by description; drop the ones that can't be filled."""
    wanted = [i for i, s in enumerate(scenes) if (s.get("shot") or {}).get("kind") == "photo" and s["shot"].get("search")]
    if not wanted:
        return scenes
    keep = set(wanted[:MAX_PHOTOS])
    scenes = [dict(s, shot=None) if i in wanted and i not in keep else s for i, s in enumerate(scenes)]
    found: dict[int, list[dict[str, Any]]] = {}
    work = Path(tempfile.mkdtemp(prefix="photos-"))
    try:
        for i in sorted(keep):
            try:
                cands = search(scenes[i]["shot"]["search"])
            except requests.RequestException as e:
                log.append(f"photos: search failed for beat {i}: {e}")
                continue
            for c in cands:
                try:
                    time.sleep(0.5)  # gently: Wikimedia refuses bursts
                    c["size"] = _download(c["url"], work / f"b{i}_c{len(found.get(i, []))}.jpg")
                    found.setdefault(i, []).append(c)
                except (requests.RequestException, OSError) as e:
                    log.append(f"photos: download failed ({c['title']}): {e}")
        picks: dict[int, dict[str, Any]] = {}
        if found:
            beats = "\n".join(f"beat {i}: candidates b{i}_c0..c{len(found[i]) - 1}. Narration: \"{scenes[i].get('narration', '')}\" "
                              f"| the picture should show: {scenes[i]['shot']['search']}" for i in sorted(found))
            try:
                answer = look_json(PICK_PROMPT.format(beats=beats), str(work))
                for b in (answer.get("beats") if isinstance(answer, dict) else []) or []:
                    picks[int(b.get("beat", -1))] = b
            except (LLMUnavailable, TypeError, ValueError) as e:
                log.append(f"photos: picking failed: {e}")
        run_dir = config.RUNS_DIR / draft_id
        run_dir.mkdir(parents=True, exist_ok=True)
        for i in sorted(keep):
            b = picks.get(i) or {}
            k = b.get("pick")
            cands = found.get(i, [])
            if not isinstance(k, int) or not 0 <= k < len(cands):
                log.append(f"photos: no fitting picture for beat {i} ({scenes[i]['shot']['search']}); beat keeps the set")
                scenes[i] = {key: v for key, v in scenes[i].items() if key != "shot"}
                continue
            c = cands[k]
            shutil.copy(work / f"b{i}_c{k}.jpg", run_dir / f"photo-{i}.jpg")
            shot = {"kind": "photo", "file": f"runs/{draft_id}/photo-{i}.jpg", "w": c["size"][0], "h": c["size"][1],
                    "credit": f"Photo: {c['artist'][:28]} · {c['license']}",
                    "focus": _pt(b.get("focus")) or [0.5, 0.5], "marks": _marks(b.get("marks"))}
            if scenes[i]["shot"].get("caption"):
                shot["caption"] = scenes[i]["shot"]["caption"]
            scenes[i] = dict(scenes[i], shot=shot)
            sources.append(f"Photo: {c['title']} by {c['artist']} ({c['license']}), Wikimedia Commons {c['page']}")
            log.append(f"photos: beat {i}: {b.get('shows', c['title'])}")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return [{k: v for k, v in s.items() if not (k == "shot" and v is None)} for s in scenes]
