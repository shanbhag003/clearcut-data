"""Abbreviations are spelled out on screen, in the voice and in the caption: viewers shouldn't need to know them."""

from __future__ import annotations

import re
from typing import Any

FULL_FORMS = {
    "WMO": "World Meteorological Organization",
    "NOAA": "US National Oceanic and Atmospheric Administration",
    "IPCC": "Intergovernmental Panel on Climate Change",
    "ACSM": "American College of Sports Medicine",
    "ONI": "Oceanic Nino Index",
    "RONI": "Relative Oceanic Nino Index",
    "SST": "sea surface temperature",
    "LPG": "cooking gas",
    "LNG": "liquefied natural gas",
    "IMD": "India Meteorological Department",
    "ISS": "International Space Station",
    "CEO": "chief executive",
    "CTO": "chief technology officer",
    "UN": "United Nations",
    "EU": "European Union",
    "BESS": "battery storage",
    "PSP": "pumped storage",
}
_PATTERN = re.compile(r"\b(" + "|".join(sorted(FULL_FORMS, key=len, reverse=True)) + r")\b")
# A label in capitals stays in capitals. "NOAA's" becomes "... Administration's", which the pattern handles.
TEXT_FIELDS = ("headline", "narration", "label", "body", "stamp", "note", "subline", "filledLabel", "emptyLabel", "legend", "title", "who", "sub", "question")


def spell_out(text: str) -> str:
    def full(m: re.Match) -> str:
        form = FULL_FORMS[m.group(1)]
        letters = re.sub(r"[^A-Za-z]", "", text)
        return form.upper() if len(letters) > 6 and letters.isupper() else form

    return _PATTERN.sub(full, text)


def spell_out_scene(value: Any) -> Any:
    """Every piece of text a viewer sees or hears in a scene, wherever it's nested. Source site names are left alone."""
    if isinstance(value, list):
        return [spell_out_scene(v) for v in value]
    if isinstance(value, dict):
        return {k: (spell_out(v) if isinstance(v, str) and k in TEXT_FIELDS else spell_out_scene(v) if isinstance(v, (dict, list)) else v)
                for k, v in value.items()}
    return value
