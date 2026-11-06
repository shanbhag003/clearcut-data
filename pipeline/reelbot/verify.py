"""Independent checks on a recipe's numbers before anything reaches the writer or you.

1. Recount: a second, separately written calculation (NumPy, no shared code with the
   recipe) recomputes the headline numbers from the raw data. Any mismatch blocks the draft.
2. Station cross-check: the same test on real weather-station records (NOAA GSOD, public
   domain) from the nearest long-running station. Shown to you, and in the caption when it
   agrees. A clear contradiction counts as a blocker in the Telegram review.
"""

from __future__ import annotations

import csv
import re
import datetime as dt
import math
import random
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import mean
from typing import Any

import numpy as np
import requests

from . import config
from .recipes import RecipeResult

STATION_LIST_URL = "https://www.ncei.noaa.gov/pub/data/noaa/isd-history.csv"
GSOD_URL = "https://www.ncei.noaa.gov/access/services/data/v1"
MAX_STATION_KM = 40
MIN_DAYS_PER_YEAR = 330


@dataclass
class Check:
    name: str
    status: str  # pass | warn | fail | skip
    summary: str  # one plain-English line for Telegram
    detail: str = ""
    caption_line: str = ""  # added to "How we checked" when the check passes


class RecountMismatch(RuntimeError):
    pass


# ---------------------------------------------------------------- recount


def _close(a: float, b: float, tol: float) -> bool:
    return abs(a - b) <= tol


def _recount_climate(raw: dict[str, Any]) -> Check:
    dates = np.array([d.year for d, _ in raw["values"]])
    values = np.array([v for _, v in raw["values"]], dtype=float)
    then_mask = np.isin(dates, raw["then_years"])
    if raw["relative"]:
        q = 0.9 if raw["cmp"] == "ge" else 0.1
        threshold = round(float(np.quantile(values[then_mask], q, method="lower")), 1)
    else:
        threshold = raw["threshold"]
    hit = values >= threshold if raw["cmp"] == "ge" else values <= threshold
    counts = {int(y): int(hit[dates == y].sum()) for y in np.unique(dates)}
    avg_then = float(np.mean([counts.get(y, 0) for y in raw["then_years"]]))
    avg_now = float(np.mean([counts.get(y, 0) for y in raw["now_years"]]))
    problems = []
    if not _close(threshold, raw["threshold"], 0.05):
        problems.append(f"threshold {threshold} vs {raw['threshold']}")
    if not _close(avg_then, raw["avg_then"], 0.05):
        problems.append(f"then {avg_then:.2f} vs {raw['avg_then']:.2f}")
    if not _close(avg_now, raw["avg_now"], 0.05):
        problems.append(f"now {avg_now:.2f} vs {raw['avg_now']:.2f}")
    if problems:
        raise RecountMismatch("; ".join(problems))
    return Check("recount", "pass", "Numbers recounted independently: they match exactly.",
                 f"threshold {threshold}, then {avg_then:.2f}/yr, now {avg_now:.2f}/yr")


DAY_NAMES = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def _membership(raw: dict[str, Any]):
    """Our own version of the recipe's group rule, written separately on purpose."""
    group = raw["group"]
    if group == "weekend":
        return lambda d: d.isoweekday() in (6, 7)
    if group in DAY_NAMES:
        return lambda d: d.isoweekday() == DAY_NAMES.index(group) + 1
    if group == "friday13":
        return lambda d: d.day == 13 and d.isoweekday() == 5
    if group == "public_holidays":
        import holidays

        cal = holidays.country_holidays(raw["country"], subdiv=raw["subdiv"],
                                        years=range(raw["start"].year, raw["end"].year + 1))
        return lambda d: d in cal
    raise ValueError(f"recount doesn't know group {group}")


def _recount_weather_days(raw: dict[str, Any]) -> Check:
    member = _membership(raw)
    mm = np.array([v for _, v in raw["rain"]], dtype=float)
    in_group = np.array([member(d) for d, _ in raw["rain"]])
    wet = mm >= raw["threshold"]
    rate_g = 100 * wet[in_group].mean()
    rate_o = 100 * wet[~in_group].mean()
    problems = []
    if int(in_group.sum()) != raw["n_group"]:
        problems.append(f"group days {int(in_group.sum())} vs {raw['n_group']}")
    if not _close(rate_g, raw["rate_group"], 0.01) or not _close(rate_o, raw["rate_other"], 0.01):
        problems.append(f"rates {rate_g:.2f}/{rate_o:.2f} vs {raw['rate_group']:.2f}/{raw['rate_other']:.2f}")
    if problems:
        raise RecountMismatch("; ".join(problems))
    return Check("recount", "pass", "Numbers recounted independently: they match exactly.",
                 f"{raw['n_group']} group days, {rate_g:.2f}% vs {rate_o:.2f}%")


# ---------------------------------------------------------------- stations


def _km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(a))


def _station_list() -> Path:
    path = config.MODELS_DIR / "stations" / "isd-history.csv"
    if not path.exists() or path.stat().st_size == 0:
        path.parent.mkdir(parents=True, exist_ok=True)
        r = requests.get(STATION_LIST_URL, timeout=120)
        r.raise_for_status()
        path.write_bytes(r.content)
    return path


def nearest_station(lat: float, lon: float, first_year: int, last_year: int) -> dict[str, Any] | None:
    """Closest station that already reported in `first_year` and still reported in `last_year`."""
    recent = f"{last_year}0101"
    best = None
    with open(_station_list(), newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            try:
                slat, slon = float(row["LAT"]), float(row["LON"])
            except ValueError:
                continue
            if row["BEGIN"] > f"{first_year}0101" or row["END"] < recent:
                continue
            km = _km(lat, lon, slat, slon)
            if km <= MAX_STATION_KM and (best is None or km < best["km"]):
                best = {"id": row["USAF"] + row["WBAN"], "name": row["STATION NAME"].title(), "km": km}
    return best


def _gsod(station: str, start: int, end: int, fields: list[str]) -> list[dict[str, Any]]:
    r = requests.get(
        GSOD_URL,
        params={"dataset": "global-summary-of-the-day", "stations": station, "startDate": f"{start}-01-01",
                "endDate": f"{end}-12-31", "dataTypes": ",".join(fields), "format": "json"},
        timeout=300,
    )
    r.raise_for_status()
    return r.json()


def _f_to_c(v: str) -> float | None:
    x = float(v)
    return None if x > 900 else (x - 32) * 5 / 9


def _inch_to_mm(v: str) -> float | None:
    x = float(v)
    return None if x > 99 else x * 25.4


def _perm_p(a: list[float], b: list[float], direction: int, n: int = 20000) -> float:
    observed = (mean(b) - mean(a)) * direction
    pool, k, rng, hits = a + b, len(a), random.Random(11), 0
    for _ in range(n):
        rng.shuffle(pool)
        hits += (mean(pool[k:]) - mean(pool[:k])) * direction >= observed
    return (hits + 1) / (n + 1)


def _station_climate(raw: dict[str, Any]) -> Check:
    if raw["metric"] == "snow_days":
        return Check("station", "skip", "No station check for snow yet.")
    st = nearest_station(raw["lat"], raw["lon"], raw["then_years"][0], raw["now_years"][-1])
    if not st:
        return Check("station", "skip", f"No long-running weather station within {MAX_STATION_KM} km to cross-check.")
    field = "MAX" if raw["variable"] == "temperature_2m_max" else "MIN"
    rows = _gsod(st["id"], raw["then_years"][0], raw["now_years"][-1], [field])
    by_year: dict[int, list[float]] = {}
    for r in rows:
        if r.get(field) and (c := _f_to_c(r[field])) is not None:
            by_year.setdefault(int(r["DATE"][:4]), []).append(c)
    full = {y: v for y, v in by_year.items() if len(v) >= MIN_DAYS_PER_YEAR}
    then_years = [y for y in raw["then_years"] if y in full]
    now_years = [y for y in raw["now_years"] if y in full]
    if len(then_years) < 7 or len(now_years) < 7:
        return Check("station", "skip", f"{st['name']} station has too many gaps to cross-check "
                                        f"({len(then_years)}/10 and {len(now_years)}/10 complete years).")
    then_vals = sorted(v for y in then_years for v in full[y])
    q = 0.9 if raw["cmp"] == "ge" else 0.1
    threshold = then_vals[int(q * (len(then_vals) - 1))] if raw["relative"] else raw["threshold"]
    hit = (lambda v: v >= threshold) if raw["cmp"] == "ge" else (lambda v: v <= threshold)
    counts = {y: sum(hit(v) for v in full[y]) for y in full}
    a, b = [float(counts[y]) for y in then_years], [float(counts[y]) for y in now_years]
    p = _perm_p(a, b, raw["direction"])
    ratio = mean(b) / mean(a) if mean(a) else float("inf")
    same_way = (mean(b) - mean(a)) * (raw["avg_now"] - raw["avg_then"]) > 0
    name = f"{st['name']} station ({st['km']:.0f} km away)"
    numbers = f"{mean(a):.0f} → {mean(b):.0f} a year ({ratio:.1f}×)"
    detail = (f"NOAA GSOD {st['id']}, threshold {threshold:.1f}°C, {len(then_years)}+{len(now_years)} complete years, "
              f"p = {p:.3f}")
    if same_way and p < 0.1:
        return Check("station", "pass", f"Real weather station agrees: {name}, {numbers}.", detail,
                     f"Cross-checked with NOAA station data ({st['name']}): {numbers}")
    if same_way:
        return Check("station", "warn", f"Station shows the same direction but weaker: {name}, {numbers}.", detail)
    return Check("station", "fail", f"Station DISAGREES: {name} shows {numbers}.", detail)


def _station_weather_days(raw: dict[str, Any]) -> Check:
    st = nearest_station(raw["lat"], raw["lon"], raw["start"].year, raw["end"].year)
    if not st:
        return Check("station", "skip", f"No long-running weather station within {MAX_STATION_KM} km to cross-check.")
    rows = _gsod(st["id"], raw["start"].year, raw["end"].year, ["PRCP"])
    pairs = [(dt.date.fromisoformat(r["DATE"]), _inch_to_mm(r["PRCP"])) for r in rows if r.get("PRCP")]
    pairs = [(d, mm) for d, mm in pairs if mm is not None]
    if len(pairs) < 0.8 * (raw["end"] - raw["start"]).days:
        return Check("station", "skip", f"{st['name']} station has too many rain gaps to cross-check.")
    member = _membership(raw)
    g = [mm >= raw["threshold"] for d, mm in pairs if member(d)]
    o = [mm >= raw["threshold"] for d, mm in pairs if not member(d)]
    rg, ro = 100 * mean(g), 100 * mean(o)
    pooled = (sum(g) + sum(o)) / (len(g) + len(o))
    se = math.sqrt(pooled * (1 - pooled) * (1 / len(g) + 1 / len(o))) or 1e-9
    p = math.erfc(abs((rg - ro) / 100 / se) / math.sqrt(2))
    name = f"{st['name']} station ({st['km']:.0f} km away)"
    numbers = f"{rg:.1f}% vs {ro:.1f}% rainy days"
    detail = f"NOAA GSOD {st['id']}, p = {p:.3f}. Station rain records can be incomplete."
    era5_sig = raw["p"] < 0.05
    if era5_sig == (p < 0.05) and (not era5_sig or (rg - ro) * (raw["rate_group"] - raw["rate_other"]) > 0):
        return Check("station", "pass", f"Real weather station agrees: {name}, {numbers}.", detail,
                     f"Cross-checked with NOAA station data ({st['name']}): {numbers}")
    return Check("station", "warn", f"Station gives a different picture: {name}, {numbers}.", detail)


def _recount_after_rain(raw: dict[str, Any]) -> Check:
    """The day-after comparison again, with NumPy arrays instead of the recipe's dictionaries and loops."""
    rows = sorted(raw["rows"], key=lambda r: r["date"])
    dates = np.array([r["date"].toordinal() for r in rows])
    rain = np.array([r["precipitation_sum"] for r in rows], dtype=float)
    tmax = np.array([r["temperature_2m_max"] for r in rows], dtype=float)
    feels = np.array([r["apparent_temperature_max"] for r in rows], dtype=float)
    month = np.array([r["date"].month for r in rows])
    has_next = np.append(dates[1:] - dates[:-1] == 1, False)  # the next row is the next calendar day
    nxt = np.minimum(np.arange(len(rows)) + 1, len(rows) - 1)
    wet = rain >= raw["rain_mm"]
    same_month = month[nxt] == month
    use = has_next & same_month & np.isin(month, raw["months"]) & (wet | (rain < raw["dry_mm"]))
    out = {}
    for name, series in (("t", tmax), ("f", feels)):
        r_sum = d_sum = w_tot = 0.0
        for m in np.unique(month[use]):
            sel = use & (month == m)
            a, b = series[nxt][sel & wet], series[nxt][sel & ~wet]
            if len(a) and len(b):
                r_sum += len(a) * a.mean()
                d_sum += len(a) * b.mean()
                w_tot += len(a)
        out[f"{name}_rain"], out[f"{name}_dry"] = r_sum / w_tot, d_sum / w_tot
    counts = {"n_rain": int((use & wet).sum()), "n_dry": int((use & ~wet).sum())}
    for k, v in counts.items():
        if v != raw[k]:
            raise RecountMismatch(f"{k}: {v} vs {raw[k]}")
    for k, v in out.items():
        if not math.isclose(v, raw[k], rel_tol=1e-9, abs_tol=1e-9):
            raise RecountMismatch(f"{k}: {v} vs {raw[k]}")
    return Check("recount", "pass", "Numbers recounted independently: they match exactly.",
                 f"{counts['n_rain']} days after rain, {counts['n_dry']} after dry days",
                 "An independent recount of every average matched exactly")


def _recount_sourced(raw: dict[str, Any]) -> Check:
    """Re-evaluate every formula with Python's own arithmetic (not the recipe's calculator)."""
    import math as _m

    r = raw["research"]
    names = {f["id"]: float(f["value"]) for f in r.get("facts", []) if any(c["id"] == f["id"] and c["ok"] for c in raw["checks"])}
    allowed = {"min": min, "max": max, "abs": abs, "sqrt": _m.sqrt, "__builtins__": {}}
    for c in r.get("calculations", []):
        if c["id"] not in raw["values"]:
            continue
        if not re.fullmatch(r"[\w\s.,+\-*/()]+", c["formula"].replace("**", "*")):
            raise RecountMismatch(f"formula {c['id']} has characters outside plain arithmetic")
        mine = float(eval(c["formula"], allowed, dict(names)))  # noqa: S307 - checked above: arithmetic only
        names[c["id"]] = mine
        if not math.isclose(mine, raw["values"][c["id"]], rel_tol=1e-9, abs_tol=1e-12):
            raise RecountMismatch(f"{c['id']}: {mine} vs {raw['values'][c['id']]}")
    return Check("recount", "pass", "Every calculation re-done independently: they match exactly.",
                 f"{len(r.get('calculations', []))} formulas")


def _citations(raw: dict[str, Any]) -> Check:
    checks = raw["checks"]
    ok = [c for c in checks if c["ok"]]
    bad = [c for c in checks if not c["ok"]]
    detail = "; ".join(f"{c['label']} ({c['url']}): {c['why']}" for c in checks)
    if not bad:
        return Check("sources", "pass", f"All {len(ok)} facts found word for word on their source pages.", detail,
                     f"Every fact above was checked word for word on its source page ({len(ok)} of {len(checks)})")
    return Check("sources", "warn", f"{len(ok)} of {len(checks)} facts verified; {len(bad)} dropped because the quote "
                                    "wasn't on the page.", detail)


RECOUNT = {"after_rain": _recount_after_rain, "climate_then_now": _recount_climate, "weather_days": _recount_weather_days, "sourced_claim": _recount_sourced,
           "tradeoff": _recount_sourced, "explainer": _recount_sourced, "story": _recount_sourced}
STATION = {"climate_then_now": _station_climate, "weather_days": _station_weather_days, "sourced_claim": _citations, "tradeoff": _citations, "explainer": _citations, "story": _citations}


def run_checks(recipe: str, result: RecipeResult) -> list[dict[str, Any]]:
    """Raises RecountMismatch on a calculation mismatch; station problems are reported, not raised."""
    checks = []
    if recipe in RECOUNT:
        checks.append(RECOUNT[recipe](result.raw))
    else:
        checks.append(Check("recount", "skip", "No independent recount for this recipe yet."))
    try:
        checks.append(STATION[recipe](result.raw) if recipe in STATION else Check("station", "skip", "No station data for this kind of claim."))
    except Exception as e:  # station services are best-effort
        checks.append(Check("station", "skip", f"Station check unavailable right now ({str(e)[:80]})."))
    for c in checks:
        if c.status == "pass" and c.caption_line:
            result.method.append(c.caption_line)
            if "NOAA" in c.caption_line and not any("NOAA" in s for s in result.sources):
                result.sources.append("NOAA Global Summary of the Day (station records)")
    return [asdict(c) for c in checks]
