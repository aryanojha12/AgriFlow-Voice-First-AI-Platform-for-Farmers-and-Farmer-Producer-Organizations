"""Deterministic language helpers for Hindi / Hinglish / English farm commands.

This is NOT an LLM. It is a rule-based extractor used by the mock assistant, and it also serves as a
validation layer for a future Claude integration (Claude's tool arguments are re-checked here).
"""
import re
from datetime import date, timedelta

DEVANAGARI = re.compile(r"[ऀ-ॿ]")
DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

HINGLISH_MARKERS = {
    "maine", "mera", "meri", "mere", "mujhe", "hai", "hain", "kya", "kitna", "kitne", "diya", "diye", "dia",
    "aaj", "kal", "paisa", "paise", "ko", "ka", "ki", "ke", "bhai", "batao", "dikhao", "kab", "mila", "nahi",
    "fasal", "kheti", "khet", "becha", "jama", "kiya", "karo", "bhugtan", "parso", "hua", "abhi",
}

NUMBER_WORDS = {
    # Hinglish
    "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6, "che": 6,
    "saat": 7, "aath": 8, "nau": 9, "das": 10, "bees": 20, "tees": 30, "chalis": 40, "pachas": 50,
    "pachaas": 50, "saath": 60, "sattar": 70, "assi": 80, "nabbe": 90,
    # Hindi
    "एक": 1, "दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "सात": 7, "आठ": 8, "नौ": 9,
    "दस": 10, "बीस": 20, "तीस": 30, "चालीस": 40, "पचास": 50, "साठ": 60, "सत्तर": 70, "अस्सी": 80, "नब्बे": 90,
    # English
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
    "eighty": 80, "ninety": 90,
}
FRACTION_WORDS = {"dedh": 1.5, "डेढ़": 1.5, "डेढ": 1.5, "dhai": 2.5, "dhaai": 2.5, "ढाई": 2.5}
MULTIPLIERS = {"sau": 100, "सौ": 100, "hundred": 100, "hazar": 1000, "hazaar": 1000, "हज़ार": 1000,
               "हजार": 1000, "thousand": 1000}

UNITS = {  # unit word -> kg factor; None = ambiguous, must ask
    "kg": 1, "kgs": 1, "kilo": 1, "kilos": 1, "kilogram": 1, "kilograms": 1, "किलो": 1, "किग्रा": 1,
    "किलोग्राम": 1, "quintal": 100, "quintals": 100, "qtl": 100, "kwintal": 100, "kuntal": 100,
    "क्विंटल": 100, "कुंतल": 100, "ton": 1000, "tonne": 1000, "tons": 1000, "टन": 1000,
    "bori": None, "bora": None, "bag": None, "bags": None, "बोरी": None, "बोरा": None,
}


def detect_language(text: str, fallback: str = "hinglish") -> str:
    if DEVANAGARI.search(text):
        return "hi"
    words = set(tokens(text))
    if words & HINGLISH_MARKERS:
        return "hinglish"
    if re.search(r"[a-zA-Z]", text):
        return "en"
    return fallback


def tokens(text: str) -> list[str]:
    t = text.lower().translate(DEV_DIGITS)
    t = re.sub(r"(\d)([a-zऀ-ॿ])", r"\1 \2", t)  # "120kg" -> "120 kg"
    return [w for w in re.split(r"[^\wऀ-ॿ.]+", t) if w and w != "."]


def has_any(text: str, words) -> bool:
    toks = set(tokens(text))
    low = text.lower()
    return any((w in toks) if " " not in w else (w in low) for w in words)


def extract_quantity(text: str) -> dict | None:
    """Returns {'value': float, 'unit': str|None, 'kg': float|None, 'ambiguous_unit': bool} or None."""
    toks = tokens(text)
    for i, tok in enumerate(toks):
        value, consumed = _number_at(toks, i)
        if value is None:
            continue
        nxt = toks[i + consumed] if i + consumed < len(toks) else None
        is_word = not re.fullmatch(r"\d+(\.\d+)?", tok)
        if is_word and consumed == 1 and nxt not in UNITS:
            continue  # bare number words ("do", "one") are too ambiguous without a unit
        if nxt in UNITS:
            factor = UNITS[nxt]
            return {"value": value, "unit": nxt, "kg": value * factor if factor else None,
                    "ambiguous_unit": factor is None}
        # number without a unit: keep looking for a number that has one, else assume kg
        rest = extract_quantity(" ".join(toks[i + consumed:])) if i + consumed < len(toks) else None
        if rest and rest.get("unit"):
            return rest
        return {"value": value, "unit": None, "kg": value, "ambiguous_unit": False}
    return None


def _number_at(toks: list[str], i: int) -> tuple[float | None, int]:
    tok = toks[i]
    if re.fullmatch(r"\d+(\.\d+)?", tok):
        value, n = float(tok), 1
    elif tok in FRACTION_WORDS:
        value, n = FRACTION_WORDS[tok], 1
    elif tok in NUMBER_WORDS:
        value, n = float(NUMBER_WORDS[tok]), 1
    else:
        return None, 0
    if i + n < len(toks) and toks[i + n] in MULTIPLIERS:
        value *= MULTIPLIERS[toks[i + n]]
        n += 1
    return value, n


def extract_crop(text: str, crops: list) -> object | None:
    """crops: Crop rows with .aliases. Longest alias wins."""
    toks = set(tokens(text))
    low = text.lower()
    best, best_len = None, 0
    for c in crops:
        for alias in c.aliases + [c.code, c.name_en.lower(), c.name_hi]:
            a = alias.lower()
            if (a in toks or (len(a) > 3 and a in low)) and len(a) > best_len:
                best, best_len = c, len(a)
    return best


def extract_named(text: str, items: list, name_attrs=("name", "name_hi")) -> object | None:
    """Match DB rows with .aliases (input products, equipment) by longest alias found in the text."""
    toks = set(tokens(text))
    low = text.lower()
    best, best_len = None, 0
    for it in items:
        for alias in list(it.aliases) + [getattr(it, a) for a in name_attrs]:
            a = alias.lower()
            hit = a in toks or (" " in a and a in low) or (len(a) > 4 and a in low)
            if hit and len(a) > best_len:
                best, best_len = it, len(a)
    return best


def extract_count(text: str) -> float | None:
    """A plain count ('2 bag urea', 'do bori') for orders/bookings; unlike extract_quantity it accepts bag units."""
    toks = tokens(text)
    for i in range(len(toks)):
        v, n = _number_at(toks, i)
        if v is None:
            continue
        if re.fullmatch(r"\d+(\.\d+)?", toks[i]) or (i + n < len(toks) and toks[i + n] in UNITS | COUNT_UNITS):
            return v
    return None


COUNT_UNITS = {"bag", "bags", "bori", "bora", "बोरी", "बोरा", "packet", "packets", "पैकेट", "litre", "liter", "लीटर",
               "ghante", "ghanta", "घंटे", "घंटा", "hour", "hours", "acre", "acres", "एकड़", "din", "दिन", "day", "days",
               "kit", "kits"}


def extract_date(text: str, today: date, future: bool = False) -> tuple[date | None, str | None]:
    """Hindi 'kal'/'parso' mean both yesterday/tomorrow; `future` picks the direction
    (reports of what happened -> past; reminders, pickups, bookings -> future). Returns (date, matched_word)."""
    toks = set(tokens(text))
    sign = 1 if future else -1
    if toks & {"tomorrow"}:
        return today + timedelta(days=1), "tomorrow"
    if toks & {"yesterday"}:
        return today - timedelta(days=1), "yesterday"
    if future:  # "aaj 120 kg nikla, kal utha lo" -> the future word wins for a pickup/reminder date
        m = re.search(r"(\d+)\s*(din|दिन|days?)\s*(baad|बाद|later|mein|में)", text.lower().translate(DEV_DIGITS))
        if m:
            return today + timedelta(days=int(m.group(1))), "in n days"
    if future or not (toks & {"aaj", "today", "आज", "abhi", "अभी"}):
        if toks & {"parso", "parson", "परसों", "परसो"}:
            return today + timedelta(days=2 * sign), "parso"
        if toks & {"kal", "कल"}:
            return today + timedelta(days=sign), "kal"
    if toks & {"aaj", "today", "आज", "abhi", "अभी"}:
        return today, "today"
    m = re.search(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?\b", text.translate(DEV_DIGITS))
    if m:
        d, mo = int(m.group(1)), int(m.group(2))
        y = int(m.group(3)) if m.group(3) else today.year
        y = y + 2000 if y < 100 else y
        try:
            return date(y, mo, d), "explicit"
        except ValueError:
            return None, None
    return None, None
