"""Does it really get hotter after it rains in <city>?

Data: Open-Meteo historical archive (ERA5 reanalysis), daily rain, top temperature and top "feels like"
(apparent) temperature, which counts humidity. The test compares the day after a rainy day with the day
after a dry day, in the same months:

- Rainy day: at least `rain_mm` (default 5 mm, real rain, not a drizzle). Dry day: under 1 mm.
- Rain clusters in the coolest weeks of the monsoon, so a plain average would be skewed by the season.
  Each month is compared with itself, then months are weighted by how many rainy days they have; the
  chart's two bars are those weighted averages, so their gap is exactly the difference tested.
- p-value: shuffle "after rain" / "after dry" labels within each month (fixed seed) and count how often
  chance gives a gap at least as big.
"""

from __future__ import annotations

import datetime as dt
import random
from collections import defaultdict
from typing import Any

from .. import visuals
from ..stats import format_p
from . import RecipeResult, openmeteo, recipe

PERMUTATIONS = 2000
MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
               "November", "December"]
NUMBER_WORDS = {10: "ten", 15: "fifteen", 20: "twenty", 25: "twenty-five", 30: "thirty"}


def pairs(rows: list[dict[str, Any]], months: list[int], rain_mm: float, dry_mm: float) -> list[tuple[int, int, float, float]]:
    """(month, 1 after rain / 0 after dry, next-day top temperature, next-day top feels-like)."""
    by_date = {r["date"]: r for r in rows}
    out = []
    for r in rows:
        nxt = by_date.get(r["date"] + dt.timedelta(days=1))
        # Both days in the same month, so 30 June -> 1 July can't carry July's weather into June's comparison.
        if not nxt or r["date"].month not in months or nxt["date"].month != r["date"].month:
            continue
        rain = r["precipitation_sum"]
        if rain >= rain_mm or rain < dry_mm:
            out.append((r["date"].month, int(rain >= rain_mm), nxt["temperature_2m_max"], nxt["apparent_temperature_max"]))
    return out


def weighted_means(data: list[tuple[int, int, float, float]], col: int) -> tuple[float, float]:
    """(after rain, after dry): each month's averages, weighted by that month's rainy days."""
    sums: dict[tuple[int, int], list[float]] = defaultdict(list)
    for p in data:
        sums[(p[0], p[1])].append(p[col])
    months = [m for m in {p[0] for p in data} if sums.get((m, 1)) and sums.get((m, 0))]
    weights = {m: len(sums[(m, 1)]) for m in months}
    total = sum(weights.values())
    if not total:
        raise ValueError("No month has both rainy and dry days to compare")
    rain = sum(weights[m] * sum(sums[(m, 1)]) / len(sums[(m, 1)]) for m in months) / total
    dry = sum(weights[m] * sum(sums[(m, 0)]) / len(sums[(m, 0)]) for m in months) / total
    return rain, dry


def permutation_p(data: list[tuple[int, int, float, float]], col: int) -> float:
    """Two-sided: share of within-month relabellings with a gap at least as big as the real one."""
    r, d = weighted_means(data, col)
    observed = abs(r - d)
    rng = random.Random(7)  # fixed seed: the same data always gives the same p-value
    by_month: dict[int, list[tuple[int, int, float, float]]] = defaultdict(list)
    for p in data:
        by_month[p[0]].append(p)
    hits = 0
    for _ in range(PERMUTATIONS):
        shuffled = []
        for group in by_month.values():
            labels = [p[1] for p in group]
            rng.shuffle(labels)
            shuffled += [(p[0], lab, p[2], p[3]) for p, lab in zip(group, labels)]
        r2, d2 = weighted_means(shuffled, col)
        if abs(r2 - d2) >= observed - 1e-12:
            hits += 1
    return (hits + 1) / (PERMUTATIONS + 1)


def _verdict(diff: float, p: float) -> tuple[str, str]:
    """The claim: hotter after rain (on the thermometer)."""
    if p >= 0.05:
        return "INCONCLUSIVE", "LOW"
    confidence = "HIGH" if p < 0.001 and abs(diff) >= 0.5 else "MEDIUM" if p < 0.01 else "LOW"
    return ("TRUE" if diff > 0 else "MYTH"), confidence


def _span(months: list[int]) -> str:
    ms = sorted(months)
    return f"{MONTH_NAMES[ms[0] - 1]} to {MONTH_NAMES[ms[-1] - 1]}" if len(ms) > 1 else MONTH_NAMES[ms[0] - 1]


@recipe(
    "after_rain",
    "Tests 'it gets hotter after it rains in <city>': the day after a rainy day vs the day after a dry day, "
    "same months, on the thermometer and on the 'feels like' temperature (humidity). "
    "params: city (str), country (ISO-2), optional months (list, default [6,7,8,9]), years (default 20), rain_mm (default 5).",
)
def after_rain(params: dict[str, Any]) -> RecipeResult:
    years_n = int(params.get("years", 20))
    months = [int(m) for m in params.get("months", [6, 7, 8, 9])]
    rain_mm, dry_mm = float(params.get("rain_mm", 5.0)), 1.0
    place = openmeteo.geocode(params["city"], params.get("country"))
    city, country = place["name"], place["country_code"]
    end = dt.date(dt.date.today().year - 1, 12, 31)
    start = dt.date(end.year - years_n + 1, 1, 1)
    rows = openmeteo.daily(place["latitude"], place["longitude"], start, end,
                           ["precipitation_sum", "temperature_2m_max", "apparent_temperature_max"])
    data = pairs(rows, months, rain_mm, dry_mm)
    n_rain, n_dry = sum(p[1] for p in data), sum(1 - p[1] for p in data)
    if n_rain < 30 or n_dry < 30:
        raise ValueError(f"Too few days to compare ({n_rain} after rain, {n_dry} after dry)")

    t_rain, t_dry = weighted_means(data, 2)
    f_rain, f_dry = weighted_means(data, 3)
    t_diff, f_diff = t_rain - t_dry, f_rain - f_dry
    t_p, f_p = permutation_p(data, 2), permutation_p(data, 3)
    verdict, confidence = _verdict(round(t_diff, 1), t_p)
    feels_sig = f_p < 0.05

    span = _span(months)
    years_word = NUMBER_WORDS.get(years_n, str(years_n))
    warmer_cooler = "warmer" if t_diff > 0 else "cooler"
    feels_word = "hotter" if f_diff > 0 else "cooler"
    hook = params.get("hook") or f"Does it really get *hotter* after it rains in {city}?"

    if verdict == "MYTH":
        verdict_headline = "Not on the *thermometer*."
        verdict_line = f"Verdict: myth. The day after rain is {abs(t_diff):.1f} degrees cooler, not hotter."
    elif verdict == "TRUE":
        verdict_headline = "Yes, it *does* get hotter."
        verdict_line = f"Verdict: true. The day after rain is {t_diff:.1f} degrees warmer."
    else:
        verdict_headline = "No clear *difference*."
        verdict_line = "Verdict: inconclusive. The gap is too small to tell apart from chance."
    if feels_sig and (f_diff > 0) != (t_diff > 0):
        verdict_line += f" But it can feel {feels_word}: the feels-like temperature is {abs(f_diff):.1f} degrees {'higher' if f_diff > 0 else 'lower'}."

    def bars(rain_v: float, dry_v: float) -> list[dict[str, Any]]:
        return [{"label": "AFTER RAIN", "value": round(rain_v, 1), "highlight": True},
                {"label": "AFTER A DRY DAY", "value": round(dry_v, 1)}]

    scenes: list[dict[str, Any]] = [
        {"type": "hook", "kicker": params.get("kicker", "The claim"), "headline": hook, "narration": hook.replace("*", "")},
        {"type": "counters", "headline": f"*{years_word.capitalize()} years* of {span} in {city}",
         "items": [{"value": len(data), "label": "DAYS COMPARED"},
                   {"value": n_rain, "label": f"RAINY DAYS ({rain_mm:g} MM+)"},
                   {"value": n_dry, "label": "DRY DAYS (UNDER 1 MM)"}],
         "narration": f"We took {years_n} years of {span} weather in {city}: {n_rain:,} rainy days and {n_dry:,} dry days, "
                      f"and looked at the day after each."},
        {"type": "bars", "headline": "The next day's *top temperature*", "unit": "°C", "decimals": 1,
         "bars": bars(t_rain, t_dry),
         "note": "SAME-MONTH COMPARISON",
         "narration": f"The day after rain peaks at {t_rain:.1f} degrees. The day after a dry day: {t_dry:.1f}."},
        {"type": "bars", "headline": "But how hot does it *feel*?", "unit": "°C", "decimals": 1,
         "bars": bars(f_rain, f_dry),
         "note": "FEELS-LIKE: COUNTS HUMIDITY",
         "narration": f"Counting humidity, the feels-like peak is {f_rain:.1f} degrees after rain, and {f_dry:.1f} after a dry day."},
        {"type": "stat", "headline": "The real difference?",
         "stat": {"value": round(abs(t_diff), 1), "decimals": 1, "suffix": "°C",
                  "label": f"{warmer_cooler.upper()} THE DAY AFTER RAIN"},
         "narration": f"On the thermometer, the day after rain is {abs(t_diff):.1f} degrees {warmer_cooler}."},
        {"type": "verdict", "verdict": verdict, "confidence": confidence, "headline": verdict_headline,
         "sample": f"N = {len(data):,} DAYS · P = {format_p(t_p)}", "source": "OPEN-METEO HISTORICAL WEATHER (ERA5)",
         "narration": verdict_line},
        {"type": "cta", "headline": "What should we *test next?*", "subline": "COMMENT A CLAIM BELOW ↓",
         "narration": "What should we test next? Drop a claim in the comments."},
    ]
    city_map = visuals.map_scene(city, country, place["latitude"], place["longitude"],
                                 f"We looked at the weather grid square over {city}, about 25 kilometres across.")
    if city_map:
        scenes.insert(1, city_map)

    facts = {
        "Location": f"{city}, {country} ({place['latitude']:.2f}, {place['longitude']:.2f})",
        "Period": f"{start} to {end}, {span} only",
        "Days compared": f"{len(data):,}",
        f"Rainy days ({rain_mm:g} mm or more)": f"{n_rain:,}",
        "Dry days (under 1 mm)": f"{n_dry:,}",
        "Next-day top temperature after rain": f"{t_rain:.1f}°C",
        "Next-day top temperature after a dry day": f"{t_dry:.1f}°C",
        "Difference (temperature)": f"{t_diff:+.1f}°C, p = {format_p(t_p)}",
        "Next-day feels-like after rain": f"{f_rain:.1f}°C",
        "Next-day feels-like after a dry day": f"{f_dry:.1f}°C",
        "Difference (feels-like)": f"{f_diff:+.1f}°C, p = {format_p(f_p)}",
        "Verdict / confidence": f"{verdict} / {confidence} (on the thermometer)",
        "Method": "same-month comparison, months weighted by rainy days; within-month permutation test",
    }
    raw = {"rows": rows, "months": months, "rain_mm": rain_mm, "dry_mm": dry_mm,
           "t_rain": t_rain, "t_dry": t_dry, "f_rain": f_rain, "f_dry": f_dry, "n_rain": n_rain, "n_dry": n_dry}
    return RecipeResult(
        raw=raw,
        theme="rain",
        place=f"{city}, {place.get('country', country)}",
        illustration=f"{city} street just after monsoon rain, wet road shining, hazy sun breaking through, humid steam",
        scenes=scenes,
        facts=facts,
        sources=["Open-Meteo historical weather (ERA5), open-meteo.com"],
        verdict=verdict,
        confidence=confidence,
        summary=f"Day after rain: {t_rain:.1f}°C vs {t_dry:.1f}°C after a dry day ({span}, {start.year}–{end.year}).",
        hashtags=["#weather", "#monsoon", "#mythbusting", f"#{city.replace(' ', '').lower()}"],
        key_numbers=[
            f"Day after rain: {t_rain:.1f}°C top temperature (feels like {f_rain:.1f}°C)",
            f"Day after a dry day: {t_dry:.1f}°C (feels like {f_dry:.1f}°C)",
            f"{len(data):,} days, {span}, {start.year}–{end.year}",
        ],
        method=[
            f"Daily weather for {city}, {span}, {start.year}–{end.year}",
            f"Rainy day = {rain_mm:g} mm or more; dry day = under 1 mm",
            "Compared the next day's top temperature and top feels-like temperature",
            "Each month compared with itself, weighted by its rainy days (rain falls most in the coolest weeks)",
            f"Permutation test within months: p = {format_p(t_p)} (temperature), {format_p(f_p)} (feels-like)",
        ],
        limitations=[
            "Grid data (~25 km), not a single weather station",
            "Daily highs: the hours right after a shower can feel different from the day's peak",
            "Feels-like is a formula combining temperature, humidity and wind",
        ],
    )
