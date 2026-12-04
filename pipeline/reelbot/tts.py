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


_AMOUNT = r"(\d[\d,]*(?:\.\d+)?(?: (?:thousand|million|billion|trillion|lakh|crore))?)"
# Currency symbols and codes, said as words after the amount: "Rs 4.7" -> "4.7 rupees".
_CURRENCY = [
    (re.compile(r"(?:₹|\bRs\.?|\bINR)\s?" + _AMOUNT), r"\1 rupees"),
    (re.compile(r"\$\s?" + _AMOUNT), r"\1 dollars"),
    (re.compile(r"(?:€)\s?" + _AMOUNT), r"\1 euros"),
    (re.compile(r"(?:£)\s?" + _AMOUNT), r"\1 pounds"),
    (re.compile(_AMOUNT + r"\s?(?:USD|US dollars)\b"), r"\1 dollars"),
    (re.compile(_AMOUNT + r"\s?(?:INR|Rs\.?)(?![\w/])"), r"\1 rupees"),
]
# Units and codes with no number right before them ("per kWh", "in MW", "Rs per unit").
_BARE_UNITS = {u: UNITS[u] for u in ("kWh", "MWh", "GWh", "MW", "GW", "kW", "km", "km²", "ha", "INR")}
_BARE_UNITS.update({"Rs": ("rupee", "rupees"), "USD": ("dollar", "dollars")})
_BARE = re.compile(r"(?<![\w/])(" + "|".join(map(re.escape, sorted(_BARE_UNITS, key=len, reverse=True))) + r")(?![\w/²])")
_SYMBOLS = [(re.compile(r"\s*&\s*"), " and "), (re.compile(r"~\s?"), "about "), (re.compile(r"\bvs\.?(?=\s)"), "versus"),
            (re.compile(r"\be\.g\.,?"), "for example"), (re.compile(r"\bi\.e\.,?"), "that is"), (re.compile(r"\betc\."), "et cetera"),
            (re.compile(r"(?<=\d)\s?[-–]\s?(?=\d)"), " to "), (re.compile(r"[“”\"]"), ""), (re.compile(r"/(?=\s|$)"), "")]
# Abbreviations said as words, not spelled out. Anything else in capitals (2-4 letters) is spelled.
SAY_AS_WORD = {"NASA", "ISRO", "NATO", "OPEC", "COVID", "SEBI", "NITI", "UNESCO", "UNICEF", "LASER", "RADAR", "SIM", "PIN",
               "OK", "TV"}
_ACRONYM = re.compile(r"\b([A-Z]{2,4})(s?)\b")
LETTER_NAMES = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "eigh bee see dee ee ef jee aitch eye jay kay el em en oh pee cue "
                                                        "ar ess tee you vee double-you ex why zed".split()))
_SINGULAR = re.compile(r"\b(per|a|an|each|every)\s$")
_CAMEL = re.compile(r"\b([A-Z][a-z]+)([A-Z][a-z]+)\b")  # CareEdge -> Care Edge


def speakable(text: str) -> str:
    """Symbols, currencies and abbreviations as a narrator would say them. Runs before units and numbers."""
    for pattern, repl in _CURRENCY:
        text = pattern.sub(repl, text)
    for pattern, repl in _SYMBOLS:
        text = pattern.sub(repl, text)
    text = say_units(text)
    # "per kWh" / "a MW" take the singular, "in MW" the plural.
    text = _BARE.sub(lambda m: _BARE_UNITS[m.group(1)][0 if _SINGULAR.search(text[:m.start()]) else 1], text)
    text = re.sub(r"\b([A-Z]{2,4})-([A-Z]{1,4})\b", r"\1 \2", text)  # NCP-SP -> NCP SP
    text = _CAMEL.sub(lambda m: m.group(0) if m.group(0) in PRONUNCIATIONS else f"{m.group(1)} {m.group(2)}", text)

    def letters(m: re.Match) -> str:
        word, plural = m.group(1), m.group(2)
        if word in SAY_AS_WORD or word in PRONUNCIATIONS:
            return m.group(0)
        # Letter names as words: a lone "A" would be read as the article "uh". "APIs" -> "ay pee eyes".
        names = [LETTER_NAMES[c] for c in word]
        if plural:
            names[-1] += "es" if names[-1].endswith(("ss", "x", "ch")) else "s"
        return " ".join(names)

    return re.sub(r"\s{2,}", " ", _ACRONYM.sub(letters, text)).strip()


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
    "Niño": "nˈiːnjoʊ",  # NEEN-yo (default: NIGH-no)
    "Niña": "nˈiːnjə",  # NEEN-yuh
    "Ghats": "ɡˈɑts",  # GAATS, as in the Western Ghats (default: gats, rhyming with hats)
    "Ghat": "ɡˈɑt",
    "Sahyadri": "səhjˈɑdɹi",  # suh-HYAA-dree
    "Sahyadris": "səhjˈɑdɹiz",
}
_tokenizer = None
_lexicon_cache: tuple[int, re.Pattern | None] = (-1, None)


def _lexicon() -> re.Pattern | None:
    """A listed word, optionally possessive ("Agrawal's" -> the listed sound + z). Rebuilt when names are learned."""
    global _lexicon_cache
    if _lexicon_cache[0] != len(PRONUNCIATIONS):
        words = sorted(PRONUNCIATIONS, key=len, reverse=True)
        _lexicon_cache = (len(PRONUNCIATIONS), re.compile(r"\b(" + "|".join(map(re.escape, words)) + r")(?:'s|’s)?\b") if words else None)
    return _lexicon_cache[1]


def _tok():
    global _tokenizer
    if _tokenizer is None:
        from kokoro_onnx.tokenizer import Tokenizer

        _tokenizer = Tokenizer()
    return _tokenizer


NAMES_PROMPT = """These lines will be read aloud by an American-English text-to-speech voice for an Indian audience:
{text}

List every name or non-English word in them that this voice would say wrongly if it read the spelling the
English way: Indian (and other non-English) people, places, rivers, mountains, foods, festivals.
Say them the way people from that place say them (Indian names as Indians say them).
Never include: ordinary English words, even inside a name (Parallel, Torrent, Power, Web, Systems); well-known
English names (Twitter, Elon Musk); units, currencies or abbreviations (Rs, ha, crore, kWh, NCP, CEO), which
are handled separately; and these, already handled: {known}. An empty list is a fine answer.

Give each as phonemes in this exact IPA style (stress mark ˈ before the stressed syllable):
  Mumbai: mˈʊmbaɪ   Agrawal: ˈʌɡɹəwɑl   Bhimashankar: bˈiməʃˌʌŋkəɹ   Karjat: kˈʌɹʤʌt   Ghats: ɡˈɑts
Use only these symbols: {symbols}
The word must be spelled exactly as in the lines (one word, no spaces).

Return JSON: {{"words": {{"Word": "phonemes"}}}}"""
LEARNED_KEY = "pronunciations.json"
# English words that turn up capitalised in names; never re-pronounced.
NOT_NAMES = {"parallel", "torrent", "power", "web", "systems", "energy", "minister", "western", "sanctuary",
             "wildlife", "project", "state", "national", "park", "river", "valley", "lake", "temple", "fort"}


def learn_names(lines: list[str]) -> list[str]:
    """Adds pronunciations for names in `lines` before they are voiced: ones learned in earlier reels (kept in
    R2 so every reel says a name the same way), then any new ones Claude spots. Returns notes for the log."""
    from .llm import LLMUnavailable, complete_json
    from .store import get_store

    notes = []
    try:
        store = get_store()
        learned = store.get_json(LEARNED_KEY) or {}
    except Exception as e:  # no store: the built-in list still applies
        return [f"pronunciations: shared list unavailable ({str(e)[:80]})"]
    for word, ipa in learned.items():
        PRONUNCIATIONS.setdefault(word, ipa)
    text = "\n".join(lines)
    vocab = set(_tok().vocab)
    try:
        out = complete_json(NAMES_PROMPT.format(text=text, known=", ".join(sorted(PRONUNCIATIONS)),
                                                symbols="".join(sorted(c for c in vocab if not c.isascii() or c.isalpha()))))
    except LLMUnavailable as e:
        return [f"pronunciations: no new names checked ({e})"]
    words = out.get("words", {}) if isinstance(out, dict) else {}
    new = {}
    for word, ipa in words.items():
        word, ipa = str(word).strip(), str(ipa).strip()
        # Names only: capitalised, letters only, not an abbreviation; and phonemes the voice can say.
        if (re.fullmatch(r"[A-Z][a-z]{2,}(?:[A-Z][a-z]+)*", word) and word not in PRONUNCIATIONS
                and word.lower() not in NOT_NAMES and re.search(rf"\b{re.escape(word)}\b", text)
                and ipa and all(c in vocab for c in ipa)):
            new[word] = ipa
    if new:
        PRONUNCIATIONS.update(new)
        learned.update(new)
        try:
            store.put_json(LEARNED_KEY, learned)
        except Exception:
            pass
        notes.append("pronunciations learned: " + ", ".join(f"{w} /{p}/" for w, p in new.items()))
    return notes


def to_phonemes(text: str) -> str | None:
    """Phonemes for `text` with the pronunciation list applied, or None if no listed word appears."""
    lexicon = _lexicon()
    if not lexicon or not lexicon.search(text):
        return None
    tok = _tok()
    out = []
    pos = 0
    for m in lexicon.finditer(text):
        if text[pos:m.start()].strip():
            out.append(tok.phonemize(text[pos:m.start()], "en-us"))
        out.append(PRONUNCIATIONS[m.group(1)] + ("z" if m.end() > m.end(1) else ""))
        pos = m.end()
    if text[pos:].strip():
        out.append(tok.phonemize(text[pos:], "en-us"))
    return " ".join(p.strip() for p in out if p.strip())


def speak(text: str, dest: Path, voice: str | None = None, speed: float = 0.95) -> int:  # unhurried: viewers lost the thread at 1.08
    """Writes `dest` and returns its length in frames."""
    spoken = spell_numbers(speakable(text))
    phonemes = to_phonemes(spoken)
    samples, rate = _kokoro().create(
        phonemes or spoken, voice=voice or config.TTS_VOICE, speed=speed, lang="en-us", is_phonemes=bool(phonemes)
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    sf.write(dest, samples, rate)
    return math.ceil(len(samples) / rate * config.FPS)
