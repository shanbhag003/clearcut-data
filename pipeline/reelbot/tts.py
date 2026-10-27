"""Kokoro TTS (Apache-2.0, runs on CPU): one WAV per scene, so scene length follows the voice."""

from __future__ import annotations

import math
import re
from pathlib import Path

import requests
import soundfile as sf

from . import config

MODEL_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.int8.onnx"
VOICES_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin"

_engine = None


def _download(url: str, dest: Path) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)
    tmp.replace(dest)
    return dest


def _kokoro():
    global _engine
    if _engine is None:
        from kokoro_onnx import Kokoro

        model = _download(MODEL_URL, config.MODELS_DIR / "kokoro-v1.0.int8.onnx")
        voices = _download(VOICES_URL, config.MODELS_DIR / "voices-v1.0.bin")
        _engine = Kokoro(str(model), str(voices))
    return _engine


ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
SCALES = [(10**9, "billion"), (10**6, "million"), (1000, "thousand")]
# "1,044", "37.3" and "12000" get spelled out. Counts always carry a comma (1,044), so a bare
# 4-digit number from 1100 to 2099 is a year and is said like one: 1986 -> "nineteen eighty-six".
SPOKEN_NUMBER = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{3})+|\d+\.\d+|\d{5,})(?![\w])")
YEAR = re.compile(r"(?<![\w.,])(1[1-9]\d\d|20\d\d)(s?)(?![\w.,]\d|\d)")


def _under_1000(n: int) -> str:
    hundreds, rest = divmod(n, 100)
    words = [f"{ONES[hundreds]} hundred"] if hundreds else []
    if rest:
        if hundreds:
            words.append("and")
        words.append(ONES[rest] if rest < 20 else TENS[rest // 10] + (f"-{ONES[rest % 10]}" if rest % 10 else ""))
    return " ".join(words)


def number_to_words(n: int) -> str:
    """British style, as narrators say it: 1044 -> "one thousand and forty-four"."""
    if n == 0:
        return "zero"
    parts = []
    for size, name in SCALES:
        if n >= size:
            parts.append(f"{_under_1000(n // size)} {name}")
            n %= size
    if n:
        parts.append(("and " if parts and n < 100 else "") + _under_1000(n))
    return " ".join(parts)


def _two_digits(n: int) -> str:
    return ONES[n] if n < 20 else TENS[n // 10] + (f"-{ONES[n % 10]}" if n % 10 else "")


def year_to_words(year: int, plural: bool = False) -> str:
    """1986 -> nineteen eighty-six, 1905 -> nineteen oh five, 2005 -> two thousand and five,
    2016 -> twenty sixteen, 1980 + s -> nineteen eighties."""
    century, rest = divmod(year, 100)
    if 2000 <= year <= 2009:
        words = "two thousand" + (f" and {ONES[rest]}" if rest else "")
    elif rest == 0:
        words = f"{_two_digits(century)} hundred"
    elif rest < 10:
        words = f"{_two_digits(century)} oh {ONES[rest]}"
    else:
        words = f"{_two_digits(century)} {_two_digits(rest)}"
    if plural:  # decades: "eighty" -> "eighties", "twenty" -> "twenties"
        words = words[:-1] + "ies" if words.endswith("y") else words + "s"
    return words


# Unit symbols after a number, said in full: "6.0 m" -> "6.0 metres". (singular, plural)
UNITS: dict[str, tuple[str, str]] = {
    "km²": ("square kilometre", "square kilometres"), "km/h": ("kilometre per hour", "kilometres per hour"),
    "m/s": ("metre per second", "metres per second"), "INR/kWh": ("rupee per kilowatt hour", "rupees per kilowatt hour"),
    "km": ("kilometre", "kilometres"), "cm": ("centimetre", "centimetres"), "mm": ("millimetre", "millimetres"),
    "m": ("metre", "metres"), "ha": ("hectare", "hectares"), "kg": ("kilogram", "kilograms"),
    "kWh": ("kilowatt hour", "kilowatt hours"), "MWh": ("megawatt hour", "megawatt hours"),
    "GWh": ("gigawatt hour", "gigawatt hours"), "MW": ("megawatt", "megawatts"), "GW": ("gigawatt", "gigawatts"),
    "kW": ("kilowatt", "kilowatts"), "arcsec": ("arcsecond", "arcseconds"), "arcmin": ("arcminute", "arcminutes"),
    "°C": ("degree Celsius", "degrees Celsius"), "°F": ("degree Fahrenheit", "degrees Fahrenheit"),
    "pts": ("point", "points"), "INR": ("rupee", "rupees"), "%": ("percent", "percent"), "×": ("times", "times"),
}
_UNIT = re.compile(r"(\d[\d,]*(?:\.\d+)?(?: (?:thousand|million|billion|lakh|crore))?)\s?(" + "|".join(map(re.escape, sorted(UNITS, key=len, reverse=True)))
                   + r")(?![\w/²])")


def say_units(text: str) -> str:
    """Only right after a number, so a stray "m" or "ha" in a sentence is left alone."""
    def full(m: re.Match) -> str:
        one, many = UNITS[m.group(2)]
        return f"{m.group(1)} {one if m.group(1) in ('1', '1.0') else many}"

    return _UNIT.sub(full, text)


def spell_numbers(text: str) -> str:
    def say(m: re.Match) -> str:
        whole, _, frac = m.group(1).replace(",", "").partition(".")
        spoken = number_to_words(int(whole))
        return spoken + (" point " + " ".join(ONES[int(d)] for d in frac) if frac else "")

    text = SPOKEN_NUMBER.sub(say, text)
    return YEAR.sub(lambda m: year_to_words(int(m.group(1)), plural=bool(m.group(2))), text)


# Words the voice gets wrong, with the phonemes it should use (IPA, as Kokoro writes them;
# ˈ marks the stressed syllable). Checked against how locals say them.
PRONUNCIATIONS: dict[str, str] = {
    "Mumbai": "mˈʊmbaɪ",  # MUM-bye, stress on the first syllable (Kokoro default: moom-BYE)
    # Indian names, said the Indian way rather than as English spellings.
    "Parag": "pˈʌɹʌɡ",  # PUH-rug (default: puh-RAG)
    "Agrawal": "ˈʌɡɹəwɑl",  # UG-ruh-waal (default: AG-ruh-wall)
    "Bhimashankar": "bˈiməʃˌʌŋkəɹ",  # BHEE-muh-shun-kur
    "Karjat": "kˈʌɹʤʌt",  # KUR-jut
    "Saidongar": "sˈaɪdˌɔŋɡəɹ",  # SAI-dong-ur
    "Raigad": "ɹˈaɪɡʌd",  # RAI-gud
    "Pawar": "pəwˈɑɹ",  # puh-WAAR
    "Ghats": "ɡˈɑts",  # GAATS, as in the Western Ghats (default: gats, rhyming with hats)
    "Ghat": "ɡˈɑt",
    "Sahyadri": "səhjˈɑdɹi",  # suh-HYAA-dree
    "Sahyadris": "səhjˈɑdɹiz",
}
# A listed word, optionally possessive ("Agrawal's" -> the listed sound + z).
_LEXICON = re.compile(r"\b(" + "|".join(map(re.escape, PRONUNCIATIONS)) + r")(?:'s|’s)?\b") if PRONUNCIATIONS else None
_tokenizer = None


def to_phonemes(text: str) -> str | None:
    """Phonemes for `text` with the pronunciation list applied, or None if no listed word appears."""
    global _tokenizer
    if not _LEXICON or not _LEXICON.search(text):
        return None
    if _tokenizer is None:
        from kokoro_onnx.tokenizer import Tokenizer

        _tokenizer = Tokenizer()
    out = []
    pos = 0
    for m in _LEXICON.finditer(text):
        if text[pos:m.start()].strip():
            out.append(_tokenizer.phonemize(text[pos:m.start()], "en-us"))
        out.append(PRONUNCIATIONS[m.group(1)] + ("z" if m.end() > m.end(1) else ""))
        pos = m.end()
    if text[pos:].strip():
        out.append(_tokenizer.phonemize(text[pos:], "en-us"))
    return " ".join(p.strip() for p in out if p.strip())


def speak(text: str, dest: Path, voice: str | None = None, speed: float = 1.08) -> int:
    """Writes `dest` and returns its length in frames."""
    spoken = spell_numbers(say_units(text))
    phonemes = to_phonemes(spoken)
    samples, rate = _kokoro().create(
        phonemes or spoken, voice=voice or config.TTS_VOICE, speed=speed, lang="en-us", is_phonemes=bool(phonemes)
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    sf.write(dest, samples, rate)
    return math.ceil(len(samples) / rate * config.FPS)
