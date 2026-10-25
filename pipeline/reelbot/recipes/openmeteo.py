"""Open-Meteo (free, no key): city lookup and ERA5 historical daily weather from 1940 on.

The free tier allows roughly 10,000 calls a day, where a long date range counts as
several calls. A run makes one or two requests, so a short wait-and-retry on HTTP 429
is all the rate limiting needed.
"""

from __future__ import annotations

import datetime as dt
import time
from typing import Any

import requests

ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
GEOCODE = "https://geocoding-api.open-meteo.com/v1/search"


def _get(url: str, params: dict[str, Any], timeout: int = 90) -> dict[str, Any]:
    for attempt in range(4):
        r = requests.get(url, params=params, timeout=timeout)
        if r.status_code != 429:
            r.raise_for_status()
            return r.json()
        time.sleep(20 * (attempt + 1))
    raise RuntimeError("Open-Meteo rate limit: try again in an hour")


def geocode(city: str, country: str | None) -> dict[str, Any]:
    results = _get(GEOCODE, {"name": city, "count": 10, "language": "en"}, timeout=30).get("results") or []
    if country:
        results = [x for x in results if x.get("country_code", "").upper() == country.upper()]
    if not results:
        raise ValueError(f"Could not find city '{city}' ({country})")
    return max(results, key=lambda x: x.get("population") or 0)


def daily(lat: float, lon: float, start: dt.date, end: dt.date, variables: list[str]) -> list[dict[str, Any]]:
    """One row per day: {"date": date, <variable>: value, ...}; days with any missing value are dropped."""
    data = _get(
        ARCHIVE,
        {
            "latitude": lat,
            "longitude": lon,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "daily": ",".join(variables),
            "timezone": "auto",
        },
    )["daily"]
    rows = []
    for i, t in enumerate(data["time"]):
        row = {"date": dt.date.fromisoformat(t), **{v: data[v][i] for v in variables}}
        if all(row[v] is not None for v in variables):
            rows.append(row)
    return rows
