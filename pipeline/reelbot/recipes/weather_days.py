"""Does it rain more on <some kind of day> in <city>?

Data: Open-Meteo historical archive (ERA5 reanalysis), daily precipitation.
A "rainy day" uses the standard meteorological wet-day threshold of 1 mm.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

import holidays

from ..stats import format_p, two_proportion_test, verdict_for_claim
from .. import visuals
from . import RecipeResult, openmeteo, recipe

WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
SHORT = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]
NUMBER_WORDS = {5: "five", 10: "ten", 15: "fifteen", 20: "twenty", 25: "twenty-five", 30: "thirty"}


def _daily_rain(lat: float, lon: float, start: dt.date, end: dt.date) -> list[tuple[dt.date, float]]:
    return [(r["date"], r["precipitation_sum"]) for r in openmeteo.daily(lat, lon, start, end, ["precipitation_sum"])]


def _group(params: dict[str, Any], country: str, years: range):
    """Returns (predicate, singular label, plural label)."""
    group = params["group"].lower()
    if group == "weekend":
        return (lambda d: d.weekday() >= 5), "weekend day", "weekend days"
    if group in WEEKDAYS:
        idx = WEEKDAYS.index(group)
        name = group.capitalize()
        return (lambda d: d.weekday() == idx), name, f"{name}s"
    if group == "public_holidays":
        days = holidays.country_holidays(country, subdiv=params.get("subdiv"), years=years)
        label = params.get("holiday_label", "bank holiday")
        return (lambda d: d in days), label, f"{label}s"
    if group == "friday13":
        return (lambda d: d.weekday() == 4 and d.day == 13), "Friday the 13th", "Fridays the 13th"
    raise ValueError(f"Unknown group '{group}'")


@recipe(
    "weather_days",
    "Tests 'it rains more/less on <group> in <city>' using 10+ years of daily rainfall. "
    "params: city (str), country (ISO-2), group (weekend | monday..sunday | public_holidays | friday13), "
    "direction (more | less), years (int, default 10), optional subdiv (holiday region, e.g. ENG).",
)
def weather_days(params: dict[str, Any]) -> RecipeResult:
    years_n = int(params.get("years", 10))
    threshold = float(params.get("threshold_mm", 1.0))
    direction = 1 if params.get("direction", "more") == "more" else -1
    place = openmeteo.geocode(params["city"], params.get("country"))
    city = place["name"]
    country = place["country_code"]

    end = dt.date(dt.date.today().year - 1, 12, 31)
    start = dt.date(end.year - years_n + 1, 1, 1)
    days = _daily_rain(place["latitude"], place["longitude"], start, end)
    in_group, singular, plural = _group(params, country, range(start.year, end.year + 1))

    group_days = [(d, mm) for d, mm in days if in_group(d)]
    other_days = [(d, mm) for d, mm in days if not in_group(d)]
    if len(group_days) < 5:
        raise ValueError(f"Only {len(group_days)} {plural} in range; not enough to test")
    hits_g = sum(mm >= threshold for _, mm in group_days)
    hits_o = sum(mm >= threshold for _, mm in other_days)
    test = two_proportion_test(hits_g, len(group_days), hits_o, len(other_days))
    verdict, confidence = verdict_for_claim(test, direction)

    rate_g, rate_o = test.rate_a * 100, test.rate_b * 100
    diff_pts = abs(rate_g - rate_o)
    more_or_fewer = "more" if rate_g >= rate_o else "fewer"
    claim_word = "more" if direction == 1 else "less"
    years_word = NUMBER_WORDS.get(years_n, str(years_n))
    total_rainy = hits_g + hits_o
    others = "weekdays" if params["group"].lower() == "weekend" else "other days"

    # --- the chart: every weekday, or group vs everything else ---
    if params["group"].lower() == "weekend" or params["group"].lower() in WEEKDAYS:
        bars = []
        for i, short in enumerate(SHORT):
            sel = [mm for d, mm in days if d.weekday() == i]
            bars.append(
                {
                    "label": short,
                    "value": round(100 * sum(mm >= threshold for mm in sel) / len(sel), 1),
                    "highlight": in_group(start + dt.timedelta(days=(i - start.weekday()) % 7)),
                }
            )
        bars_headline = "Rainy days, *by weekday*"
    else:
        bars = [
            {"label": "THEM", "value": round(rate_g, 1), "highlight": True},
            {"label": "REST", "value": round(rate_o, 1)},
        ]
        bars_headline = f"*{plural.capitalize()}* vs every other day"

    if verdict in ("TRUE", "MOSTLY TRUE"):
        verdict_headline = f"{plural.capitalize()} *are* rainier." if direction == 1 else f"{plural.capitalize()} *are* drier."
        verdict_line = f"So yes. In {city}, {plural} really do get {more_or_fewer} rain."
    elif verdict == "MYTH":
        verdict_headline = f"{plural.capitalize()} are *not* {'rainier' if direction == 1 else 'drier'}."
        verdict_line = (
            f"Verdict: myth. The difference is {diff_pts:.1f} points, which is no bigger than random chance."
            if test.p_value >= 0.05
            else f"Verdict: myth. If anything, it's the other way round."
        )
    else:
        verdict_headline = "Not enough data *to say*."
        verdict_line = f"Verdict: inconclusive. There just aren't enough {plural} to be sure either way."

    # The signature visual for weekday claims: the last 3 years, day by day.
    calendar = None
    if params["group"].lower() == "weekend" or params["group"].lower() in WEEKDAYS:
        rain_by_date = dict(days)
        years_cal = []
        for y in range(end.year - 2, end.year + 1):
            jan1 = dt.date(y, 1, 1)
            grid = [[0] * 53 for _ in range(7)]
            d = jan1
            while d.year == y:
                week = (d.timetuple().tm_yday - 1 + jan1.weekday()) // 7
                grid[d.weekday()][week] = int(rain_by_date.get(d, 0) >= threshold)
                d += dt.timedelta(days=1)
            years_cal.append({"label": str(y), "days": grid})
        calendar = {
            "type": "calendar",
            "headline": f"Every day, *{end.year - 2}–{end.year}*",
            "years": years_cal,
            "highlightRows": [i for i in range(7) if in_group(start + dt.timedelta(days=(i - start.weekday()) % 7))],
            "filledLabel": "RAINY",
            "emptyLabel": "DRY",
            "note": f"HIGHLIGHTED ROWS = {plural.upper()}",
            "narration": f"Here are the last three years, day by day, with {plural} highlighted.",
        }

    hook_headline = params.get("hook") or f"Does it really rain {claim_word} *on {plural}* in {city}?"
    scenes: list[dict[str, Any]] = [
        {
            "type": "hook",
            "kicker": params.get("kicker", "The claim"),
            "headline": hook_headline,
            "narration": hook_headline.replace("*", ""),
        },
        {
            "type": "counters",
            "headline": f"We checked *{years_word} years* of {city} weather.",
            "items": [
                {"value": len(days), "label": "DAYS ANALYSED"},
                {"value": len(group_days), "label": plural.upper()},
                {"value": total_rainy, "label": f"RAINY DAYS (≥{threshold:g} MM)"},
            ],
            "narration": (
                f"We pulled {years_n} years of daily rainfall for {city}. "
                f"That's {len(days):,} days, including {len(group_days):,} {plural}."
            ),
        },
        {
            "type": "bars",
            "headline": bars_headline,
            "unit": "%",
            "decimals": 1,
            "bars": bars,
            "note": f"SHARE OF DAYS WITH {threshold:g} MM+ OF RAIN",
            "narration": (
                f"On {plural}, it rained {rate_g:.1f} percent of the time. "
                f"On every other day, {rate_o:.1f} percent."
            ),
        },
        {
            "type": "waffle",
            "headline": f"Out of *100 {plural}*",
            "total": 100,
            "filled": round(rate_g),
            "filledLabel": "RAINY",
            "emptyLabel": "DRY",
            "narration": f"Picture 100 {plural}. About {round(rate_g)} of them are wet.",
        },
        {
            "type": "stat",
            "headline": "The real difference?",
            "stat": {"value": round(diff_pts, 1), "decimals": 1, "suffix": " pts", "label": f"{more_or_fewer.upper()} RAINY DAYS THAN USUAL"},
            "narration": f"The gap is just {diff_pts:.1f} percentage points." if diff_pts < 3 else f"That's a gap of {diff_pts:.1f} percentage points.",
        },
        {
            "type": "verdict",
            "verdict": verdict,
            "confidence": confidence,
            "headline": verdict_headline,
            "sample": f"N = {len(days):,} DAYS · P = {format_p(test.p_value)}",
            "source": "OPEN-METEO HISTORICAL WEATHER (ERA5)",
            "narration": verdict_line,
        },
        {
            "type": "cta",
            "headline": "What should we *test next?*",
            "subline": "COMMENT A CLAIM BELOW ↓",
            "narration": "What should we test next? Drop a claim in the comments.",
        },
    ]

    facts = {
        "Location": f"{city}, {country} ({place['latitude']:.2f}, {place['longitude']:.2f})",
        "Period": f"{start} to {end}",
        "Days analysed": f"{len(days):,}",
        f"{plural.capitalize()}": f"{len(group_days):,} ({hits_g:,} rainy)",
        "Other days": f"{len(other_days):,} ({hits_o:,} rainy)"
        + (" — i.e. Monday to Friday" if params["group"].lower() == "weekend" else ""),
        f"Rainy rate, {plural}": f"{rate_g:.2f}%",
        "Rainy rate, other days": f"{rate_o:.2f}%",
        "Difference": f"{rate_g - rate_o:+.2f} pts",
        "p-value (two-proportion z)": format_p(test.p_value),
        "Min. detectable effect (80% power)": f"{test.mde * 100:.1f} pts",
        "Verdict / confidence": f"{verdict} / {confidence}",
        "Rainy-day threshold": f">= {threshold:g} mm",
    }
    raw = {
        "rain": days,
        "group": params["group"].lower(),
        "country": country,
        "subdiv": params.get("subdiv"),
        "threshold": threshold,
        "n_group": len(group_days),
        "rate_group": rate_g,
        "rate_other": rate_o,
        "p": test.p_value,
        "start": start,
        "end": end,
        "lat": place["latitude"],
        "lon": place["longitude"],
    }
    if calendar:  # the calendar says more than the 100-day grid for weekday claims
        scenes = [calendar if s["type"] == "waffle" else s for s in scenes]
    city_map = visuals.map_scene(city, country, place["latitude"], place["longitude"],
                                 f"We looked at the weather grid square over {city}, about 25 kilometres across.")
    if city_map:
        scenes.insert(1, city_map)
    return RecipeResult(
        raw=raw,
        theme="rain",
        place=f"{city}, {place.get('country', country)}",
        illustration=f"{city} city street in heavy rain at dusk, umbrellas, reflections on wet pavement",
        scenes=scenes,
        facts=facts,
        sources=[
            "Open-Meteo historical weather (ERA5), open-meteo.com",
            *(["Public holidays: python-holidays"] if params["group"] == "public_holidays" else []),
        ],
        verdict=verdict,
        confidence=confidence,
        summary=f"{rate_g:.1f}% of {plural} were rainy vs {rate_o:.1f}% of {others} ({len(days):,} days, {start.year}-{end.year}).",
        hashtags=["#weather", "#mythbusting", f"#{city.replace(' ', '').lower()}"],
        key_numbers=[
            f"{plural.capitalize()}: {rate_g:.1f}% rainy",
            f"{others.capitalize()}: {rate_o:.1f}% rainy",
            f"{len(days):,} days of data, {start.year}–{end.year}",
        ],
        method=[
            f"Daily rainfall for {city}, {start.year}–{end.year}",
            f"Rainy day = {threshold:g} mm of rain or more",
            f"{len(group_days):,} {plural} vs {len(other_days):,} {others}",
            f"Two-proportion z-test: p = {format_p(test.p_value)}"
            + (" (likely chance)" if test.p_value >= 0.05 else " (unlikely to be chance)"),
            f"Could detect a gap of {test.mde * 100:.1f} points or more",
            *(["Holiday dates from the python-holidays calendar"] if params["group"] == "public_holidays" else []),
        ],
        limitations=[
            "Grid data (~25 km), not a single rain gauge",
            "Counts rainy days, not how much it rained",
        ],
    )
