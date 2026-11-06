"""Assets for the richer scenes: map outlines, the AI illustration and sound effects.

- Maps: Natural Earth 1:50m country outlines (public domain), projected and simplified into
  SVG paths, so the video can draw the country and zoom to the city.
- Illustration: one image per video from Cloudflare Workers AI (free daily allowance) through
  our own Worker. It never carries data: every number on screen is drawn by code on top of it.
- Sound effects: synthesised here (whoosh, tick, thud, pop), so there's no licensing question.
"""

from __future__ import annotations

import base64
import datetime as dt
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import requests
import soundfile as sf

from . import config

# 1:10m outlines: detailed enough for the zoomed-in coastline around the city. The India "point of view"
# edition draws borders as the Government of India does (all of Jammu & Kashmir, Ladakh and Arunachal
# Pradesh in India). The channel publishes from India, where maps must show the official boundary, so
# every map uses it, not only maps of India.
NATURAL_EARTH = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_10m_admin_0_countries_ind.geojson"
DETAIL_KM = 150  # full detail within this distance of the city; simplified further out
MAP_W, MAP_H = 912, 860
ILLUSTRATION_STYLE = ("flat vector editorial illustration, bold simple shapes, subtle grain texture, dark charcoal "
                      "background, limited palette, cinematic composition, clearly an illustration not a photo, "
                      "no text, no letters, no numbers, no logos, every sign and number plate left blank")

# ---------------------------------------------------------------- maps


_NE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/"
# Detail for the zoomed-in view: named towns, rivers and lakes (the outlines alone leave an inland city
# or a stretch of sea as a blank box with a dot).
PLACES = _NE + "ne_10m_populated_places_simple.geojson"
RIVERS = _NE + "ne_10m_rivers_lake_centerlines.geojson"
LAKES = _NE + "ne_10m_lakes.geojson"


def _geojson(url: str) -> list[dict[str, Any]]:
    path = config.MODELS_DIR / "maps" / url.rsplit("/", 1)[1]
    if not path.exists() or path.stat().st_size == 0:
        path.parent.mkdir(parents=True, exist_ok=True)
        r = requests.get(url, timeout=180)
        r.raise_for_status()
        path.write_bytes(r.content)
    return json.loads(path.read_text(encoding="utf-8"))["features"]


def _countries() -> list[dict[str, Any]]:
    return _geojson(NATURAL_EARTH)


def zoom_target(width: float, height: float, km_px: float | None) -> float:
    """How far the video zooms in; must match MapView in video/src/scenes/rich.tsx."""
    display = min(912 / width, 760 / height)
    if km_px:
        return min(26.0, max(2.4, 150 / (25 * km_px * display)))
    return 4.0


def _lines(geometry: dict[str, Any]) -> list[list[list[float]]]:
    t, c = geometry["type"], geometry["coordinates"]
    return {"LineString": [c], "MultiLineString": c, "Polygon": c, "MultiPolygon": [r for p in c for r in p]}.get(t, [])


def map_detail(project, width: float, height: float, centre: tuple[float, float], km_px: float, target: float,
               countries: list[tuple[str, dict[str, Any]]] = ()) -> dict[str, Any]:
    """Towns (named, biggest first, spaced so labels never overlap), rivers, lakes and country names in the
    final zoomed view, and a scale bar length. Coordinates are in the same map units as the outlines."""
    display = min(912 / width, 760 / height)
    screen = display * target  # map units -> pixels in the final view (the 912 x 760 box, centred on the place)
    half_w, half_h = 456 / screen, 380 / screen
    cx, cy = centre

    def in_view(x: float, y: float, margin: float = 1.0) -> bool:
        return abs(x - cx) <= half_w * margin and abs(y - cy) <= half_h * margin

    def clear_of_boxes(x: float, y: float) -> bool:
        """Not under the place-name box (bottom left) or the scale bar (bottom right)."""
        sx, sy = 456 + (x - cx) * screen, 380 + (y - cy) * screen
        return not (sx < 420 and sy > 560) and not (sx > 640 and sy > 640)

    places = []
    candidates = []
    for f in _geojson(PLACES):
        p = f["properties"]
        x, y = project([p.get("longitude") or f["geometry"]["coordinates"][0], p.get("latitude") or f["geometry"]["coordinates"][1]])
        name = p.get("name", "")
        fits = 456 + (x - cx) * screen + 26 + 15 * len(name) < 900  # the whole label stays inside the frame
        if in_view(x, y, 0.92) and math.hypot(x - cx, y - cy) * screen > 60 and clear_of_boxes(x, y) and fits:  # not the place itself
            candidates.append((p.get("pop_max") or 0, name, x, y))
    for pop, name, x, y in sorted(candidates, reverse=True):
        if all(math.hypot(x - a, y - b) * screen > 170 for _, a, b in places) and len(places) < 7:
            places.append((name, x, y))

    def paths(url: str, closed: bool) -> list[str]:
        out = []
        for f in _geojson(url):
            for line in _lines(f["geometry"]):
                pts = [project(q) for q in line]
                if len(pts) >= 2 and any(in_view(x, y, 1.6) for x, y in pts):
                    out.append("M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + ("Z" if closed else ""))
        return out

    # Country names, placed over the part of each country that's in view (its own label point may be off-screen).
    # A grid over the view; each country's name goes at the middle of its grid points (its land in view),
    # so names sit inland, not bunched on the coast near the marker.
    grid = [(cx + (i / 15 - 0.5) * 1.7 * half_w, cy + (j / 11 - 0.5) * 1.7 * half_h) for i in range(16) for j in range(12)]

    def inside(x: float, y: float, rings: list[list[tuple[float, float]]]) -> bool:
        hit = False
        for ring in rings:
            for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
                if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
                    hit = not hit
        return hit

    labels = []
    scored = []
    for name, feature in countries:
        rings = [[project(q) for q in ring] for ring in _rings(feature["geometry"])]
        rings = [r for r in rings if any(in_view(x, y, 2.0) for x, y in r[::5]) or len(r) > 2000]
        if not rings:
            continue
        pts = [(x, y) for x, y in grid if clear_of_boxes(x, y) and inside(x, y, rings)]
        if len(pts) >= 3:
            scored.append((len(pts), name, sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts)))
    def fits(name: str, lx: float, ly: float) -> bool:
        far_from_place = math.hypot(lx - cx, ly - cy) * screen > 70
        clear_of_towns = all(abs(lx - a) * screen > 40 + 9 * len(name) + 8 * len(t) or abs(ly - b) * screen > 40
                             for t, a, b in places)  # name boxes don't overlap town labels
        return (far_from_place and clear_of_towns and clear_of_boxes(lx, ly) and in_view(lx, ly, 0.85)
                and all(math.hypot(lx - a, ly - b) * screen > 150 for _, a, b in labels))

    step = 70 / screen  # nudge a name off a town label rather than dropping it
    for _, name, lx, ly in sorted(scored, reverse=True):  # biggest share of the view first
        spot = next(((x, y) for x, y in ((lx, ly), (lx, ly - step), (lx, ly + step), (lx - 2 * step, ly), (lx + 2 * step, ly),
                                        (lx, ly - 2 * step)) if fits(name, x, y)), None)
        if spot:
            labels.append((name, *spot))

    view_km = 2 * half_w / km_px
    scale_km = next((s for s in (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000) if s >= view_km / 6), 1000)
    return {"places": [{"name": n, "x": round(x, 1), "y": round(y, 1)} for n, x, y in places],
            "countryLabels": [{"name": n.upper(), "x": round(x, 1), "y": round(y, 1)} for n, x, y in labels[:4]],
            "rivers": paths(RIVERS, False), "lakes": paths(LAKES, True), "scaleKm": scale_km, "unitsPerKm": round(km_px, 5)}


def _iso(props: dict[str, Any]) -> str:
    # Natural Earth marks a few countries (France, Norway) -99 in ISO_A2; the _EH field fixes that.
    code = props.get("ISO_A2")
    return props.get("ISO_A2_EH", code) if code in (None, "-99") else code


def _rings(geometry: dict[str, Any]) -> list[list[list[float]]]:
    polys = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
    return [ring for poly in polys for ring in poly]


def _simplify(points: list[tuple[float, float]], tol: float) -> list[tuple[float, float]]:
    """Douglas-Peucker on projected pixels."""
    if len(points) < 3:
        return points
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        a, b = stack.pop()
        (x1, y1), (x2, y2) = points[a], points[b]
        dx, dy = x2 - x1, y2 - y1
        norm = math.hypot(dx, dy)
        best, idx = 0.0, None
        for i in range(a + 1, b):
            x, y = points[i]
            # Closed rings start and end on the same point: use plain distance from it.
            d = abs(dy * x - dx * y + x2 * y1 - y2 * x1) / norm if norm > 1e-9 else math.hypot(x - x1, y - y1)
            if d > best:
                best, idx = d, i
        if idx is not None and best > tol:
            keep[idx] = True
            stack += [(a, idx), (idx, b)]
    return [p for p, k in zip(points, keep) if k]


def _simplify_near(points: list[tuple[float, float]], centre: tuple[float, float], radius: float) -> list[tuple[float, float]]:
    """Fine detail near `centre` (where the camera zooms in), coarse elsewhere."""
    near = [math.hypot(x - centre[0], y - centre[1]) <= radius for x, y in points]
    out: list[tuple[float, float]] = []
    start = 0
    for i in range(1, len(points) + 1):
        if i == len(points) or near[i] != near[start]:
            run = points[max(0, start - 1):i + 1]  # overlap one point so runs join up
            simplified = _simplify(run, 0.08 if near[start] else 0.9)
            out.extend(simplified if not out else simplified[1:])
            start = i
    return out


def country_map(country: str, lat: float, lon: float, with_square: bool = True) -> dict[str, Any]:
    """SVG paths for `country` (bright) and its neighbours in view (faint), plus the city's position."""
    features = _countries()
    target = [f for f in features if _iso(f["properties"]) == country.upper()]
    if not target:
        raise ValueError(f"No map outline for country {country}")
    # Fit the view to the landmass the city is on (or the largest one), so Alaska or far-off
    # islands don't shrink the map.
    rings = sorted(_rings(target[0]["geometry"]), key=len, reverse=True)

    def contains(ring: list[list[float]]) -> bool:
        xs, ys = [q[0] for q in ring], [q[1] for q in ring]
        return min(xs) - 1 <= lon <= max(xs) + 1 and min(ys) - 1 <= lat <= max(ys) + 1

    main = next((r for r in rings if contains(r) and len(r) > 20), rings[0])
    lons = [p[0] for p in main] + [lon]
    lats = [p[1] for p in main] + [lat]
    lon0, lon1, lat0, lat1 = min(lons), max(lons), min(lats), max(lats)
    pad_lon, pad_lat = (lon1 - lon0) * 0.08, (lat1 - lat0) * 0.08
    lon0, lon1, lat0, lat1 = lon0 - pad_lon, lon1 + pad_lon, lat0 - pad_lat, lat1 + pad_lat
    kx = math.cos(math.radians((lat0 + lat1) / 2))
    scale = min(MAP_W / ((lon1 - lon0) * kx), MAP_H / (lat1 - lat0))
    width, height = round((lon1 - lon0) * kx * scale), round((lat1 - lat0) * scale)

    def project(p: list[float]) -> tuple[float, float]:
        return ((p[0] - lon0) * kx * scale, (lat1 - p[1]) * scale)

    centre = project([lon, lat])
    detail_radius = DETAIL_KM * scale / 111.32

    def to_path(feature: dict[str, Any]) -> str:
        parts = []
        for ring in _rings(feature["geometry"]):
            pts = _simplify_near([project(p) for p in ring], centre, detail_radius)
            if len(pts) >= 3 and any(-50 <= x <= width + 50 and -50 <= y <= height + 50 for x, y in pts):
                parts.append("M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + "Z")
        return "".join(parts)

    neighbours = [to_path(f) for f in features if f is not target[0]]
    cx, cy = project([lon, lat])
    km_px = scale / 111.32
    out = {
        "width": width,
        "height": height,
        "country": to_path(target[0]),
        "neighbours": [p for p in neighbours if p],
        "city": [round(cx, 1), round(cy, 1)],
        "kmPx": round(km_px, 4),  # map units per km, for drawing the 25 km grid square
        "countryName": target[0]["properties"].get("NAME", country),
    }
    try:  # the detail is a bonus: a map without it is still a map
        # Short names on the map: "U.A.E.", not "United Arab Emirates".
        named = [((p["NAME"] if len(p["NAME"]) <= 12 else p.get("ABBREV") or p["NAME"]), f) for f in features if (p := f["properties"]).get("NAME")]
        out.update(map_detail(project, width, height, (cx, cy), km_px, zoom_target(width, height, km_px if with_square else None), named))
    except Exception as e:
        print(f"  map detail skipped: {e}")
    return out


def map_scene(city: str, country: str, lat: float, lon: float, narration: str,
              square_km: float | None = 25) -> dict[str, Any] | None:
    """The "zoom to the place" scene, or None if there's no outline for the country. With square_km the
    weather grid square is drawn at true scale; without it the map just marks the place."""
    try:
        m = country_map(country, lat, lon, with_square=square_km is not None)
    except Exception as e:
        print(f"  map skipped: {e}")
        return None
    if square_km is None:
        m.pop("kmPx", None)
    ns, ew = ("N" if lat >= 0 else "S"), ("E" if lon >= 0 else "W")
    return {
        "type": "map",
        "headline": f"Zooming in on *{city}*",
        "map": m,
        "cityLabel": city,
        "coordLabel": f"{abs(lat):.2f}°{ns} · {abs(lon):.2f}°{ew}",
        "note": "ONE ~25 KM WEATHER GRID SQUARE OVER THE CITY" if square_km else None,
        "narration": narration,
    }


# ---------------------------------------------------------------- story-mode worlds


def world_data(world: str, values: dict[str, float], research: dict[str, Any]) -> dict[str, Any]:
    """Geography and verified numbers for a world in video/src/worlds."""
    return {"PacificBasin": _pacific}.get(world, lambda *_: {})(values, research)


def _pacific(values: dict[str, float], research: dict[str, Any]) -> dict[str, Any]:
    """The tropical Pacific as a 1040 x 560 board, from India round to South America."""
    lon0, lon1, lat0, lat1, w, h = 62.0, 292.0, 40.0, -40.0, 1040, 560

    def xy(lon: float, lat: float) -> tuple[float, float]:
        return ((lon % 360 - lon0) / (lon1 - lon0) * w, (lat0 - lat) / (lat0 - lat1) * h)

    land = []
    for f in _countries():
        for ring in _rings(f["geometry"]):
            if len(ring) < 12:
                continue
            lons = [p[0] % 360 for p in ring]
            lats = [p[1] for p in ring]
            if max(lats) < lat1 or min(lats) > lat0 or max(lons) - min(lons) > 200:  # off the board, or wraps the world
                continue
            if max(lons) < lon0 or min(lons) > lon1:
                continue
            step = max(1, len(ring) // 260)
            land.append("M" + "L".join(f"{x:.0f},{y:.0f}" for x, y in (xy(*p) for p in ring[::step])) + "Z")
    towers = [t for t in research.get("pillars", []) if t.get("ref") in values]
    return {
        "land": land,
        "pins": [{"id": str(p["id"]), "x": round(xy(float(p["lon"]), float(p["lat"]))[0]), "y": round(xy(float(p["lon"]), float(p["lat"]))[1]),
                  "label": str(p.get("label", "")), "sub": str(p.get("sub", ""))} for p in research.get("pins", [])],
        # In a row across the open eastern Pacific, front to back as the camera sees them.
        "pillars": [{"label": str(t.get("label", "")), "value": round(values[t["ref"]], 1), "x": 400 + 190 * i, "y": 360 - 18 * i} for i, t in enumerate(towers)],
    }


# ---------------------------------------------------------------- illustration

SUBJECT_PROMPT = """Write the subject of an illustration that opens a short video about {place}.
Mood and scene: {mood}

Rules:
- Show 1-2 landmarks or street scenes that are unmistakably {place} and could not be mistaken for another city.
- Describe them by their look, not by names an image model could confuse with a different landmark (never
  names with "Taj" for Mumbai). Spell out the features that tell the landmark apart from look-alikes elsewhere,
  e.g. Mumbai's Gateway of India: "a honey-coloured basalt archway crowned by four ornate turrets with small
  domes and lattice stonework" (a plain flat-topped arch would read as Delhi's India Gate).
- Nothing from other cities. No text, signs, letters or numbers.
- Leave out things image models cover in lettering: vehicles (taxis, buses, boats), shops, billboards,
  street signs, flags. Build the scene from architecture, skyline, sea, sky, light and people in silhouette.
- Make the mood unmistakable in the sky and light (e.g. a blazing golden sun and heat haze for heat).
- Composition: the main landmark centred and fully in frame, filling the middle; the sun (or sky element)
  smaller, behind or above it, warm-coloured rather than pure white.
- One sentence, at most 45 words.
{feedback}
Return JSON: {{"subject": "..."}}"""


def illustration_subject(place: str, mood: str, feedback: str = "") -> str:
    """Claude picks what makes `place` recognisable; falls back to the recipe's generic mood."""
    from .llm import LLMUnavailable, complete_json

    try:
        out = complete_json(SUBJECT_PROMPT.format(place=place, mood=mood, feedback=f"Fix this problem: {feedback}" if feedback else ""))
        subject = str(out.get("subject", "")).strip()
        return subject if 20 <= len(subject) <= 400 else mood
    except LLMUnavailable:
        return mood


# Workers AI gives 10,000 free "neurons" a day. Going over locks image generation for hours past
# midnight UTC (it blocked the 27 Oct morning run), so we stay well under it. Costs measured from
# Cloudflare's usage analytics: a Phoenix image ~3,100, a Flux image ~250.
NEURONS = {"phoenix": 3200, "flux": 260}
DAILY_NEURONS = 8000
BUDGET_KEY = "ai-budget.json"
last_skip = ""  # why the latest illustrate() call drew nothing, for the Telegram note


def _budget(spend: int = 0, exhausted: bool = False) -> int:
    """Neurons left today (UTC); records spending. Kept in its own R2 file, apart from state.json."""
    from .store import get_store

    store = get_store()
    today = dt.datetime.now(dt.timezone.utc).date().isoformat()
    b = store.get_json(BUDGET_KEY) or {}
    if b.get("date") != today:
        b = {"date": today, "used": 0}
    if spend or exhausted:
        b["used"] = DAILY_NEURONS if exhausted else b["used"] + spend
        store.put_json(BUDGET_KEY, b)
    return DAILY_NEURONS - b["used"]


def illustrate(subject: str, dest: Path, model: str = "phoenix") -> Path | None:
    """One AI illustration via our Worker: "phoenix" (Leonardo, follows prompts closely, ~2 a day within
    budget) or "flux" (Flux Schnell, ~30 a day). Phoenix falls back to Flux when the budget is short.
    Returns None (the video goes without) on any failure, with the reason in `last_skip`."""
    global last_skip
    secret = config.env("TELEGRAM_WEBHOOK_SECRET")
    if not secret:
        last_skip = "no Worker secret set"
        return None
    try:
        left = _budget()
        if model == "phoenix" and left < NEURONS["phoenix"]:
            model = "flux"
        if left < NEURONS[model]:
            last_skip = "today's free image allowance is used up (it refills tomorrow)"
            return None
    except Exception as e:  # no budget file reachable: draw anyway
        print(f"  image budget unavailable: {e}")
    try:
        r = requests.post(
            f"{config.env('WORKER_URL', 'https://clearcut-bot.kshanbhag231.workers.dev')}/illustrate",
            headers={"X-Clearcut-Secret": secret},
            json={"prompt": f"{subject}, {ILLUSTRATION_STYLE}", "model": model},
            timeout=120,
        )
        if "4006" in r.text:  # Cloudflare's "daily free allocation used up"
            _budget(exhausted=True)
            last_skip = "Cloudflare's free image allowance is used up (it refills tomorrow)"
            return None
        r.raise_for_status()
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(base64.b64decode(r.json()["image"]))
        try:
            _budget(spend=NEURONS[model])
        except Exception:
            pass
        return dest
    except Exception as e:  # the illustration is decoration; never block a draft on it
        print(f"  illustration skipped: {e}")
        last_skip = f"the image service failed ({str(e)[:80]})"
        return None


# ---------------------------------------------------------------- sound effects

RATE = 44100


def _env(n: int, attack: float, decay: float) -> np.ndarray:
    t = np.arange(n) / RATE
    return np.minimum(1, t / max(attack, 1e-4)) * np.exp(-t / decay)


def _whoosh() -> np.ndarray:
    n = int(0.45 * RATE)
    noise = np.random.default_rng(1).standard_normal(n)
    # Sweep a simple low-pass upwards by blending smoothed and raw noise.
    smooth = np.convolve(noise, np.ones(40) / 40, mode="same")
    mix = np.linspace(0, 1, n) ** 2
    t = np.arange(n) / RATE
    swell = np.sin(np.pi * t / t[-1]) ** 2
    return 0.35 * swell * ((1 - mix) * smooth * 4 + mix * noise * 0.3)


def _tick() -> np.ndarray:
    n = int(0.06 * RATE)
    t = np.arange(n) / RATE
    return 0.4 * np.sin(2 * np.pi * 1800 * t) * _env(n, 0.001, 0.012)


def _thud() -> np.ndarray:
    n = int(0.6 * RATE)
    t = np.arange(n) / RATE
    freq = 90 * np.exp(-t * 4) + 45
    body = np.sin(2 * np.pi * np.cumsum(freq) / RATE) * _env(n, 0.002, 0.18)
    click = np.random.default_rng(2).standard_normal(n) * _env(n, 0.0005, 0.01) * 0.3
    return 0.8 * (body + click)


def _pop() -> np.ndarray:
    n = int(0.12 * RATE)
    t = np.arange(n) / RATE
    return 0.45 * np.sin(2 * np.pi * (600 + 900 * np.exp(-t * 40)) * t) * _env(n, 0.001, 0.035)


SOUNDS = {"whoosh": _whoosh, "tick": _tick, "thud": _thud, "pop": _pop}


def ensure_sfx() -> None:
    """Writes video/public/sfx/<name>.wav once."""
    folder = config.VIDEO_DIR / "public" / "sfx"
    folder.mkdir(parents=True, exist_ok=True)
    for name, make in SOUNDS.items():
        path = folder / f"{name}.wav"
        if not path.exists():
            sf.write(path, np.clip(make(), -1, 1).astype(np.float32), RATE)
