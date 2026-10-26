"""Is <city> hotter (or getting more warm nights, or less snow) than when you were a kid?

Data: Open-Meteo historical archive (ERA5 reanalysis), daily max/min temperature or snowfall.
Compares the number of qualifying days per year in a "then" decade with the last 10 full years.

By default a qualifying day is defined by the city's own past, not a number we pick: hotter than
90% of days were in the "then" decade (the TX90p / TN90p climate indices). That works for any
city and can't be tuned after looking at the result. A fixed threshold can still be given.

Days are not independent (heatwaves cluster), so the test runs on yearly counts, not days:
a permutation test asks how often a random split of the 20 years would show a gap this big.
"""

from __future__ import annotations

import datetime as dt
import random
from statistics import mean
from typing import Any

from ..stats import format_p
from .. import visuals
from . import RecipeResult, openmeteo, recipe

METRICS = {
    # metric: (Open-Meteo variable, comparison, singular noun, plural noun, line name)
    "hot_days": ("temperature_2m_max", "ge", "hot day", "hot days", "max"),
    "warm_nights": ("temperature_2m_min", "ge", "warm night", "warm nights", "min"),
    "cold_days": ("temperature_2m_max", "le", "cold day", "cold days", "max"),
    "snow_days": ("snowfall_sum", "ge", "snowy day", "snowy days", "snow"),
}
PERMUTATIONS = 20000


def _permutation_p(then: list[float], now: list[float], direction: int) -> float:
    """One-sided: share of random relabellings of the years with a gap at least as big."""
    observed = (mean(now) - mean(then)) * direction
    pool, k = then + now, len(then)
    rng = random.Random(7)  # fixed seed: the same data always gives the same p-value
    hits = 0
    for _ in range(PERMUTATIONS):
        rng.shuffle(pool)
        if (mean(pool[k:]) - mean(pool[:k])) * direction >= observed:
            hits += 1
    return (hits + 1) / (PERMUTATIONS + 1)


def _verdict(p: float, supports: bool) -> tuple[str, str]:
    if p < 0.05 and supports:
        return "TRUE", "HIGH" if p < 0.001 else "MEDIUM" if p < 0.01 else "LOW"
    if not supports and p > 0.95:  # clearly the other way round
        return "MYTH", "MEDIUM"
    return "INCONCLUSIVE", "LOW"


@recipe(
    "climate_then_now",
    "Tests 'it's hotter / there are more warm nights / less snow in <city> than when you were a kid' by comparing "
    "days per year above or below a threshold in a past decade with the last 10 years. "
    "params: city (str), country (ISO-2), metric (hot_days | warm_nights | cold_days | snow_days), "
    "optional threshold (°C, or cm for snow_days; default: the then-decade's own 90th percentile, or 10th for cold_days), "
    "then_start (year, default 1980), direction (more | less, default more).",
)
def climate_then_now(params: dict[str, Any]) -> RecipeResult:
    metric = params.get("metric", "hot_days")
    variable, cmp, singular, plural, line = METRICS[metric]
    direction = 1 if params.get("direction", "more") == "more" else -1
    place = openmeteo.geocode(params["city"], params.get("country"))
    city, country = place["name"], place["country_code"]

    end_year = dt.date.today().year - 1
    now_years = list(range(end_year - 9, end_year + 1))
    # Default "then": the 10 years that end 30 years before the last 10 (e.g. 1986-1995 vs 2016-2025).
    then_start = int(params.get("then_start", end_year - 39))
    then_years = list(range(then_start, then_start + 10))
    if then_years[-1] >= now_years[0]:
        raise ValueError("The 'then' decade must end before the last 10 years start")
    rows = openmeteo.daily(place["latitude"], place["longitude"], dt.date(then_start, 1, 1), dt.date(end_year, 12, 31), [variable])

    then_values = sorted(r[variable] for r in rows if r["date"].year in then_years)
    relative = "threshold" not in params
    if relative:
        q = 0.9 if cmp == "ge" else 0.1
        threshold = round(then_values[int(q * (len(then_values) - 1))], 1)
    else:
        threshold = float(params["threshold"])

    def qualifies(value: float) -> bool:
        return value >= threshold if cmp == "ge" else value <= threshold

    per_year: dict[int, int] = {}
    for r in rows:
        per_year[r["date"].year] = per_year.get(r["date"].year, 0) + qualifies(r[variable])
    then = [per_year.get(y, 0) for y in then_years]
    now = [per_year.get(y, 0) for y in now_years]
    avg_then, avg_now = mean(then), mean(now)
    change = avg_now - avg_then
    p = _permutation_p([float(x) for x in then], [float(x) for x in now], direction)
    verdict, confidence = _verdict(p, change * direction > 0)
    ratio = avg_now / avg_then if avg_then else None
    unit = "cm of snow" if metric == "snow_days" else "°C"
    noun = "nights" if metric == "warm_nights" else "days"
    rule = f"{'at least' if cmp == 'ge' else 'at most'} {threshold:g}{' ' if metric == 'snow_days' else ''}{unit}"
    if relative:
        rule += f" ({'warmer' if cmp == 'ge' else 'colder'} than 90% of {noun} in {then_years[0]}–{then_years[-1]})"
    spoken_rule = (f"{'at least' if cmp == 'ge' else 'no more than'} {threshold:g} "
                   + ("centimetres of snow" if metric == "snow_days" else "degrees"))
    then_label = f"{then_years[0]} to {then_years[-1]}"  # spoken and written the same way
    span = f"{then_years[0]}–{then_years[-1]}"
    now_span = f"{now_years[0]}–{now_years[-1]}"

    # 10-year blocks counted back from the latest year, so the first bar IS "then" and the last
    # bar IS "now": every number on screen matches the narration.
    bars = []
    for start in range(end_year - 9, then_start - 1, -10):
        years = [y for y in range(start, start + 10) if y in per_year]
        if len(years) == 10:
            bars.insert(0, {"label": f"{start}–{str(start + 9)[2:]}", "value": round(mean(per_year[y] for y in years), 1)})
    bars[0]["highlight"] = bars[-1]["highlight"] = True

    # The signature visual: one row per year, one cell per week, value = share of qualifying days.
    by_date = {r["date"]: qualifies(r[variable]) for r in rows}
    stripes = []
    for y in range(then_start, end_year + 1):
        jan1 = dt.date(y, 1, 1)
        cells = []
        for w in range(52):
            week = [by_date[d] for d in (jan1 + dt.timedelta(days=w * 7 + i) for i in range(7)) if d in by_date]
            cells.append(round(sum(week) / len(week), 2) if week else 0)
        stripes.append({"label": str(y), "cells": cells})

    more_fewer = "more" if change >= 0 else "fewer"
    times = f"{ratio:.1f}" if ratio else None
    if verdict == "TRUE":
        verdict_headline = f"Yes: *{times}×* the {plural}." if ratio and ratio >= 1.5 else f"Yes, *{more_fewer}* {plural} now."
        verdict_line = (f"So yes. {city} now gets about {abs(change):.0f} {more_fewer} {plural} a year than from {then_label}."
                        + (f" That's {times} times as many." if ratio and ratio >= 1.5 else ""))
    elif verdict == "MYTH":
        verdict_headline = f"No: *{more_fewer}* {plural} now."
        verdict_line = f"Verdict: myth. {city} actually gets {more_fewer} {plural} now than from {then_label}."
    else:
        verdict_headline = "Not enough change *to say*."
        verdict_line = "Verdict: inconclusive. The years vary too much to call it a real change."

    hook = params.get("hook") or f"Is {city} *hotter* than {now_years[0] - then_years[0]} years ago?"

    # The years with the most qualifying days, as flip-in cards.
    top = sorted(per_year, key=lambda y: per_year[y] * (1 if cmp == "ge" else -1), reverse=True)[:4]
    recent = sum(y in now_years for y in top)
    icon = {"hot_days": "sun", "warm_nights": "thermometer", "cold_days": "snow", "snow_days": "snow"}[metric]
    cards = {
        "type": "cards",
        "headline": f"The years with the most *{plural}*",
        "cards": [{"title": str(y), "value": per_year[y], "unit": plural.upper(), "icon": icon, "highlight": y in now_years}
                  for y in top],
        "note": f"HIGHLIGHTED = IN {now_years[0]}–{now_years[-1]}",
        "narration": f"The years with the most {plural}: {', '.join(map(str, top[:-1]))} and {top[-1]}."
                     + (f" All {len(top)} are from the last 10 years." if recent == len(top)
                        else f" {recent} of the {len(top)} are from the last 10 years." if recent else ""),
    }
    city_map = visuals.map_scene(city, country, place["latitude"], place["longitude"],
                                 f"We looked at the weather grid square over {city}, about 25 kilometres across.")
    scenes: list[dict[str, Any]] = [
        {"type": "hook", "kicker": params.get("kicker", "The claim"), "headline": hook, "narration": hook.replace("*", "")},
        *([city_map] if city_map else []),
        {
            "type": "counters",
            "headline": f"We checked *{len(rows):,} days* of {city} weather.",
            "items": [
                {"value": end_year - then_start + 1, "label": "YEARS OF DATA"},
                {"value": len(rows), "label": "DAYS ANALYSED"},
                {"value": threshold, "decimals": 0 if threshold == int(threshold) else 1, "suffix": unit if metric != "snow_days" else " cm",
                 "label": f"{singular.upper()} = {'THIS OR HOTTER' if cmp == 'ge' else 'THIS OR COLDER'}"},
            ],
            "narration": (f"We pulled every day of {city} temperatures since {then_start}. "
                          + (f"A {singular} here means {'warmer' if cmp == 'ge' else 'colder'} than 9 in 10 {noun} "
                             f"were back then: {spoken_rule}." if relative else f"A {singular} here means {spoken_rule}.")),
        },
        {
            "type": "bars",
            "headline": f"{plural.capitalize()} per year, *30 years apart*" if end_year - 9 - then_start == 30
            else f"{plural.capitalize()} per year, *10 years at a time*",
            "unit": "",
            "decimals": 1,  # same precision as the narration (39.4, 75.5)
            "bars": bars,
            "note": f"AVERAGE DAYS PER YEAR · {threshold:g}{unit if metric != 'snow_days' else ' CM'} OR {'MORE' if cmp == 'ge' else 'LESS'}",
            "narration": f"From {then_label}, {city} averaged {avg_then:.0f} {plural} a year. From {now_years[0]} to {now_years[-1]}, {avg_now:.0f}.",
        },
        cards,
        {
            "type": "stripes",
            "headline": f"Every week *since {then_start}*",
            "rows": stripes,
            "legend": f"MORE {plural.upper()} THAT WEEK",
            "note": "EACH ROW IS A YEAR · EACH SQUARE IS A WEEK",
            "narration": f"Here's every week since {then_start}, one row per year. The brighter the square, the more {plural}.",
        },
        {
            "type": "stat",
            "headline": "The change?",
            "stat": {"value": round(abs(change)), "prefix": "+" if change >= 0 else "−", "suffix": " days",
                     "label": f"{more_fewer.upper()} {plural.upper()} A YEAR, ON AVERAGE"},
            "narration": f"That's about {abs(change):.0f} {more_fewer} {plural} a year, on average.",
        },
        {
            "type": "verdict",
            "verdict": verdict,
            "confidence": confidence,
            "headline": verdict_headline,
            "sample": f"20 YEARS COMPARED · P = {format_p(p)}",
            "source": "OPEN-METEO HISTORICAL WEATHER (ERA5)",
            "narration": verdict_line,
        },
        {
            "type": "cta",
            "headline": "Which city should we *test next?*",
            "subline": "COMMENT YOUR CITY BELOW ↓",
            "narration": "Which city should we test next? Tell us in the comments.",
        },
    ]

    hottest = max(per_year, key=lambda y: per_year[y] * (1 if cmp == "ge" else -1))
    facts = {
        "Location": f"{city}, {country} ({place['latitude']:.2f}, {place['longitude']:.2f})",
        "Then": f"{span} ({sum(then):,} {plural} in 10 years)",
        "Now": f"{now_span} ({sum(now):,} {plural} in 10 years)",
        f"Definition of a {singular}": f"daily {line} {rule}",
        f"{plural.capitalize()} per year, then": f"{avg_then:.1f}",
        f"{plural.capitalize()} per year, now": f"{avg_now:.1f}",
        "Change per year": f"{change:+.1f}",
        "Ratio now / then": f"{ratio:.2f}x" if ratio else "n/a (none then)",
        f"Year with the most {plural}": f"{hottest} ({per_year[hottest]})",
        "p-value (permutation test on yearly counts)": format_p(p),
        "Verdict / confidence": f"{verdict} / {confidence}",
        "Days analysed": f"{len(rows):,}",
        "Years of data": f"{end_year - then_start + 1} ({then_start}–{end_year})",
        "Gap between the two periods": f"{now_years[0] - then_years[0]} years",
        "Stripes chart": f"one row per year {then_start}–{end_year}, one square per week; brighter = more {plural} that week",
        f"Years with the most {plural}": ", ".join(f"{y} ({per_year[y]})" for y in top),
        f"Of those {len(top)} years, how many are in {now_years[0]}–{now_years[-1]}": f"{recent} of {len(top)}",
        "Map": f"{city} marked on {country}; one ~25 km weather grid square over the city",
        "Why this confidence": {
            "HIGH": "the rise is far bigger than normal year-to-year swings",
            "MEDIUM": "the rise is clear, but individual years swing a lot",
            "LOW": "the rise is real but years swing a lot, so the exact size is uncertain",
        }[confidence] if verdict == "TRUE" else "the change is small compared with normal year-to-year swings",
    }
    raw = {
        "values": [(r["date"], r[variable]) for r in rows],
        "then_years": then_years,
        "now_years": now_years,
        "threshold": threshold,
        "cmp": cmp,
        "relative": relative,
        "variable": variable,
        "metric": metric,
        "avg_then": avg_then,
        "avg_now": avg_now,
        "direction": direction,
        "lat": place["latitude"],
        "lon": place["longitude"],
    }
    return RecipeResult(
        raw=raw,
        theme="ice" if metric in ("cold_days", "snow_days") else "heat",
        place=f"{city}, {place.get('country', country)}",
        illustration=(f"{city} city skyline under a scorching sun, heat shimmer rising off the streets, people "
                      f"shading their eyes" if metric in ("hot_days", "warm_nights")
                      else f"{city} city skyline on a freezing winter day, frost and snow"),
        scenes=scenes,
        facts=facts,
        sources=["Open-Meteo historical weather (ERA5), open-meteo.com"],
        verdict=verdict,
        confidence=confidence,
        summary=f"{city} averaged {avg_then:.0f} {plural} a year in {span} and {avg_now:.0f} in {now_span}.",
        hashtags=["#climate", f"#{city.replace(' ', '').lower()}", "#weather"],
        key_numbers=[
            f"{span}: {avg_then:.0f} {plural} a year",
            f"{now_span}: {avg_now:.0f} {plural} a year",
            f"{len(rows):,} days of data, {then_start}–{end_year}",
        ],
        method=[
            f"Daily {line} temperature for {city}, {then_start}–{end_year}" if metric != "snow_days"
            else f"Daily snowfall for {city}, {then_start}–{end_year}",
            f"A {singular} = {rule}",
            f"Compared {span} with {now_span}, year by year",
            f"Permutation test on the 20 yearly counts: p = {format_p(p)}"
            + (" (unlikely to be chance)" if p < 0.05 else " (could be chance)"),
        ],
        limitations=[
            "Grid data (~25 km), not a single weather station",
            "Shows the change, not its causes",
        ],
    )
