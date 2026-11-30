"""Understanding layer for the manager voice agent: utterance -> Command (intent + entities).

Deterministic and offline. It looks for concepts and database entities (farmers, crops, villages,
buyers, record codes, dates) instead of fixed phrases. It never reads or changes business data
beyond looking up names, and it never decides to execute anything: see manager_provider.py.
"""
import difflib
import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import today
from ..models import Buyer, Crop, Farmer
from . import nlp
from .manager_lexicon import (ALL_CONCEPT_WORDS, STOPWORDS, concepts_of, norm, romanize, sound_key, tokenize)


@dataclass
class Command:
    text: str = ""
    intent: str = "help"
    concepts: set = field(default_factory=set)
    tokens: list = field(default_factory=list)
    farmer_id: int | None = None
    farmer_choices: list = field(default_factory=list)  # several farmers match
    unknown_farmer: str | None = None                   # a name was said, but nobody is registered under it
    suggestions_ids: list = field(default_factory=list)
    crop_id: int | None = None
    buyer_id: int | None = None
    village: str | None = None
    grade: str | None = None
    codes: dict = field(default_factory=dict)           # {"PAY": "PAY-0031"}
    date_from: date | None = None
    date_to: date | None = None
    period: str | None = None                           # today | yesterday | day | week | month | range | all
    qty: dict | None = None
    weighed: float | None = None
    moisture: float | None = None
    foreign: float | None = None
    reason: str | None = None
    vehicle_hint: str | None = None
    status: str | None = None
    all_items: bool = False
    negated: bool = False
    question: bool = False      # asks about something ("kya ... hua?")
    past: bool = False          # describes a state ("ho gaya", "approved hua") without ordering it
    page: str | None = None
    followup: bool = False

    @property
    def understood(self) -> bool:
        return self.intent != "help" or bool(self.concepts & {"HELP", "GREET"})


# ------------------------------------------------------------------ entities
VILLAGE_HI = {"ichhawar": "इछावर", "ashta": "आष्टा", "budhni": "बुधनी", "nasrullaganj": "नसरुल्लागंज"}
GENERIC_NAME_PARTS = {"bai", "devi", "singh", "lal", "ji", "kumar", "बाई", "देवी", "सिंह", "लाल", "जी", "कुमार"}
MONTHS = {m: i for i, names in enumerate([
    "january jan जनवरी", "february feb फरवरी", "march mar मार्च", "april apr अप्रैल", "may मई", "june jun जून",
    "july jul जुलाई", "august aug अगस्त", "september sep sept सितंबर सितम्बर", "october oct अक्टूबर अक्तूबर",
    "november nov नवंबर नवम्बर", "december dec दिसंबर दिसम्बर"], start=1) for m in tokenize(names)}

CODE_PATTERNS = [
    # prefix, spoken words that may precede the number, digits
    ("PAY", r"pay|payment number|payment no|payment|पे|भुगतान नंबर|पेमेंट नंबर|भुगतान|पेमेंट", 4),
    ("DSP", r"dsp|डीएसपी|डी एस पी|dispatch|डिस्पैच|proposal|प्रस्ताव|प्रपोजल", 4),
    ("ORD", r"ord|order|ऑर्डर|ओर्डर", 4),
    ("COL", r"col|collection|कलेक्शन", 4),
    ("INP", r"inp|input order|input|इनपुट", 4),
    ("MCH", r"mch|booking|बुकिंग", 4),
    ("HRV", r"hrv|harvest|हार्वेस्ट", 4),
    ("F", r"f|farmer number|farmer no|member number|member no|किसान नंबर", 3),
]
_NOT_A_CODE_AFTER = (r"(?!\s*(?:din|days?|दिन|kg|kilo|किलो|quintal|क्विंटल|percent|%|hafte|हफ्ते|\.\d|st\b|nd\b|rd\b|th\b|tarikh|तारीख|"
                     r"jan|feb|mar(?:ch)?\b|apr|may\b|jun|jul|aug|sep|oct|nov|dec|जनवरी|फरवरी|मार्च|अप्रैल|मई|जून|जुलाई|अगस्त|सितंबर|अक्टूबर|नवंबर|दिसंबर))")


def extract_codes(text: str) -> tuple[dict, str]:
    """Finds record codes however they are spoken ('PAY-0031', 'pay 31', 'डिस्पैच 2').
    Returns the codes and the text with them removed, so their digits are not read as quantities."""
    t = norm(text)
    codes = {}
    for prefix, words, width in CODE_PATTERNS:
        pat = rf"(?<![a-zऀ-ॿ])(?:{norm(words)})\s*[-#]?\s*0*(\d{{1,{width}}})(?!\d){_NOT_A_CODE_AFTER}"
        m = re.search(pat, t)
        if m:
            codes[prefix] = f"{prefix}-{int(m.group(1)):0{width}d}"
            t = t[:m.start()] + f" {prefix.lower()}code " + t[m.end():]
    return codes, t


def _phrase_in(tokens: list, phrase: str) -> bool:
    p = tokenize(phrase)
    return any(tokens[i:i + len(p)] == p for i in range(len(tokens) - len(p) + 1))


def match_crop(db: Session, tokens: list) -> Crop | None:
    crops = list(db.scalars(select(Crop)))
    toks = set(tokens)
    best, length = None, 0
    for c in crops:
        for alias in list(c.aliases) + [c.code, c.name_en, c.name_hi]:
            a = tokenize(alias)
            if not a:
                continue
            hit = (a[0] in toks) if len(a) == 1 else _phrase_in(tokens, alias)
            if hit and len(alias) > length:
                best, length = c, len(alias)
    return best


def match_village(db: Session, tokens: list) -> str | None:
    villages = sorted({v for v in db.scalars(select(Farmer.village))})
    keys = {sound_key(t): t for t in tokens if len(t) > 3}
    for v in villages:
        forms = [v] + ([VILLAGE_HI[v.lower()]] if v.lower() in VILLAGE_HI else [])
        if any(_phrase_in(tokens, f) for f in forms) or sound_key(v) in keys:
            return v
    return None


def match_buyer(db: Session, tokens: list) -> int | None:
    toks = {sound_key(t) for t in tokens if len(t) > 2}
    generic = {sound_key(w) for w in "demo traders mills agro grain oil retail processors green".split()}
    for b in db.scalars(select(Buyer)):
        words = [w for w in tokenize(b.name) if w != "demo"]
        distinctive = sound_key(words[0])
        if words[:2] == ["green", "basket"]:
            if {sound_key("green"), sound_key("basket")} <= toks or sound_key("basket") in toks:
                return b.id
            continue
        if distinctive in toks and distinctive not in generic:
            return b.id
    hi = {"मालवा": "Malwa", "नर्मदा": "Narmada"}
    for word, key in hi.items():
        if norm(word) in tokens:
            return next((b.id for b in db.scalars(select(Buyer)) if b.name.startswith(key)), None)
    return None


def _name_vocab(db: Session) -> frozenset:
    """Words that must never be mistaken for a farmer's name."""
    words = set(ALL_CONCEPT_WORDS) | set(STOPWORDS) | set(MONTHS)
    for c in db.scalars(select(Crop)):
        for alias in list(c.aliases) + [c.code, c.name_en, c.name_hi]:
            words.update(tokenize(alias))
    for v in db.scalars(select(Farmer.village)):
        words.update(tokenize(v))
    words.update(tokenize(" ".join(VILLAGE_HI.values())))
    for b in db.scalars(select(Buyer)):
        words.update(tokenize(b.name))
    words.update(tokenize("payment dispatch paycode dspcode ordcode colcode inpcode mchcode hrvcode fcode मालवा नर्मदा भोपाल"))
    return frozenset(words)


def match_farmers(db: Session, tokens: list, vocab: frozenset) -> list[tuple[float, Farmer]]:
    """Scored farmers mentioned in the utterance, best first. Tolerates small recognition errors."""
    cand = [(t, sound_key(t)) for t in tokens if t not in vocab and not t.isdigit() and len(t) > 1]
    generic_said = {t for t in tokens if t in GENERIC_NAME_PARTS}
    out = []
    for f in db.scalars(select(Farmer).order_by(Farmer.id)):
        score, strong = 0.0, False
        parts_en, parts_hi = tokenize(f.name), tokenize(f.name_hi or "")
        for i in range(max(len(parts_en), len(parts_hi))):
            forms = [p[i] for p in (parts_en, parts_hi) if i < len(p)]
            if any(p in GENERIC_NAME_PARTS for p in forms):
                if any(p in generic_said for p in forms):
                    score += 0.4
                continue
            keys = {sound_key(p) for p in forms}
            best = 0.0
            for tok, key in cand:
                if tok in forms:
                    best = max(best, 1.0)
                elif key in keys:
                    best = max(best, 0.95)
                elif len(key) >= 4:
                    r = max(difflib.SequenceMatcher(None, key, k).ratio() for k in keys)
                    if r >= 0.83:
                        best = max(best, r * 0.9)
                    elif not tok.isascii() or not forms[0].isascii():
                        # Hindi spellings differ mostly in vowels: compare consonant skeletons too
                        skel = re.sub(r"[aeiou]", "", key)
                        if len(skel) >= 3 and any(re.sub(r"[aeiou]", "", k) == skel for k in keys):
                            best = max(best, 0.8)
            if best:
                strong = True
                score += 2 * best
        if strong:
            out.append((round(score, 2), f))
    if not out and generic_said:
        for f in db.scalars(select(Farmer).order_by(Farmer.id)):
            if set(tokenize(f.name) + tokenize(f.name_hi or "")) & generic_said:
                out.append((0.4, f))
    return sorted(out, key=lambda x: -x[0])


NAME_MARKERS_AFTER = set(tokenize("ka ki ke ko ne का की के को ने"))
NAME_MARKERS_BEFORE = set(tokenize("of for farmer kisan किसान"))


def find_unknown_name(raw: str, tokens: list, vocab: frozenset) -> str | None:
    def candidate(t):
        return t not in vocab and not t.isdigit() and len(t) > 2 and not t.endswith("code") and (
            t.isascii() or len(romanize(t)) > 2)

    for i, t in enumerate(tokens):
        if not candidate(t):
            continue
        after = tokens[i + 1] if i + 1 < len(tokens) else ""
        before = tokens[i - 1] if i else ""
        if after in NAME_MARKERS_AFTER or before in NAME_MARKERS_BEFORE:
            return t
    possessive = re.search(r"\b([A-Za-z]{3,})['’]s\b", raw)
    if possessive and candidate(possessive.group(1).lower()):
        return possessive.group(1).lower()
    for word in re.findall(r"(?<!^)\b([A-Z][a-z]{2,})\b", raw.strip()):
        if candidate(word.lower()):
            return word.lower()
    return None


def closest_farmers(db: Session, name: str, limit: int = 3) -> list[int]:
    """'Did you mean' suggestions. These are never selected automatically."""
    key = sound_key(name)
    scored = []
    for f in db.scalars(select(Farmer).order_by(Farmer.id)):
        first = sound_key(tokenize(f.name)[0])
        prefix = 0
        while prefix < min(len(key), len(first)) and key[prefix] == first[prefix]:
            prefix += 1
        score = difflib.SequenceMatcher(None, key, first).ratio() + 0.15 * prefix
        if score >= 0.8:
            scored.append((score, f.id))
    return [i for _, i in sorted(scored, reverse=True)[:limit]]


# ------------------------------------------------------------------ dates & numbers
DAY_COUNTS = {norm(w): n for w, n in {
    **nlp.NUMBER_WORDS, "pandrah": 15, "pandhra": 15, "fifteen": 15, "पंद्रह": 15, "पन्द्रह": 15, "fourteen": 14, "chaudah": 14,
    "चौदह": 14, "सत": 7, "छः": 6, "gyarah": 11, "barah": 12, "बारह": 12, "twelve": 12}.items()}


def parse_period(tokens: list, text_norm: str) -> tuple[date | None, date | None, str | None]:
    tokens = [str(DAY_COUNTS[tok]) if tok in DAY_COUNTS and i + 1 < len(tokens) and tokens[i + 1] in ("din", "dino", "dinon", "days", "day", "दिन", "दिनों")
              else tok for i, tok in enumerate(tokens)]
    text_norm = " ".join(tokens) if any(tok.isdigit() for tok in tokens) and not re.search(r"\d", text_norm) else text_norm
    t, toks = today(), set(tokens)
    has = lambda s: bool(toks & set(tokenize(s)))  # noqa: E731
    m = re.search(r"(?:last|past|pichhle|pichle|पिछले)?\s*(\d{1,3})\s*(?:din|days?|दिन|दिनों)(?![ऀ-ॿ])", text_norm)
    if m and int(m.group(1)) > 0:
        return t - timedelta(days=int(m.group(1)) - 1), t, "range"
    for i, tok in enumerate(tokens):
        if tok in MONTHS:
            for j in (i - 1, i + 1):
                if 0 <= j < len(tokens):
                    d = re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)?", tokens[j])
                    d = d or (re.fullmatch(r"(\d{1,2})", tokens[j - 1]) if j > 0 and tokens[j] in ("st", "nd", "rd", "th") else None)
                    if d:
                        try:
                            day = date(t.year, MONTHS[tok], int(d.group(1)))
                            if day > t:
                                day = day.replace(year=t.year - 1)
                            return day, day, "day"
                        except ValueError:
                            pass
    m = re.search(r"\b(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?\b", text_norm)
    if m:
        y = int(m.group(3) or t.year)
        try:
            day = date(y + 2000 if y < 100 else y, int(m.group(2)), int(m.group(1)))
            return day, day, "day"
        except ValueError:
            pass
    m = re.search(r"(?<!\d)(\d{1,2})\s*(?:tarikh|तारीख)", text_norm)
    if m:
        try:
            day = t.replace(day=int(m.group(1)))
            if day > t:  # a later date number means last month
                day = (t.replace(day=1) - timedelta(days=1)).replace(day=int(m.group(1)))
            return day, day, "day"
        except ValueError:
            pass
    last = has("last pichhle pichle past पिछले पिछली")
    if has("week hafte hafta saptah हफ्ते हफ्ता सप्ताह वीक"):
        return t - timedelta(days=6), t, "week"
    if has("month mahine mahina महीने महीना मंथ"):
        first = t.replace(day=1)
        if last:
            end = first - timedelta(days=1)
            return end.replace(day=1), end, "range"
        return first, t, "month"
    if has("aaj aj today आज टुडे"):
        return t, t, "today"
    if has("parso parson परसों परसो"):
        return t - timedelta(days=2), t - timedelta(days=2), "day"
    if has("kal yesterday कल"):
        return t - timedelta(days=1), t - timedelta(days=1), "yesterday"
    if _phrase_in(tokens, "ab tak") or _phrase_in(tokens, "अब तक") or _phrase_in(tokens, "all time") or has("overall"):
        return None, None, "all"
    return None, None, None


_SKIP = set(tokenize("kg kgs kilo kilos kilogram किलो percent pratishat प्रतिशत फीसदी hai है is of ka ki का की matter content "
                     "foreign aur and और"))


def without_dates(text_norm: str) -> str:
    """Removes date expressions so '17 November' or 'last 7 days' is never read as a quantity."""
    month = "|".join(sorted(map(re.escape, MONTHS), key=len, reverse=True))
    day = r"\d{1,2}(?:\s*(?:st|nd|rd|th))?"
    t = re.sub(rf"{day}\s*(?:{month})(?![a-z\u0900-\u097f])|(?<![a-z\u0900-\u097f])(?:{month})\s*{day}(?!\d)", " ", text_norm)
    t = re.sub(r"\d{1,3}\s*(?:din|dinon|days?|दिन|दिनों|tarikh|तारीख)(?![\u0900-\u097f])|\b\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?\b", " ", t)
    return t


def reading_after_keywords(tokens: list, keywords: dict) -> dict:
    """keywords: {field: set(words)}. Reads 'weight 258 moisture 9' and '258 kilo weight, 9 nami' alike."""
    positions = []
    for i, tok in enumerate(tokens):
        for name, words in keywords.items():
            if tok in words and name not in [p[1] for p in positions]:
                positions.append((i, name))

    def scan(i, step):
        j = i + step
        while 0 <= j < len(tokens):
            if re.fullmatch(r"\d+(\.\d+)?", tokens[j]):
                return j
            if tokens[j] not in _SKIP and not (tokens[j] in keywords.get("moisture", ()) and step > 0):
                return None
            j += step
        return None

    after = {n: scan(i, 1) for i, n in positions}
    before = {n: scan(i, -1) for i, n in positions}
    count = lambda d: len({v for v in d.values() if v is not None})  # noqa: E731
    primary, other = (after, before) if count(after) >= count(before) else (before, after)
    out, used = {}, set()
    for source in (primary, other):
        for _, n in positions:
            j = source.get(n)
            if n not in out and j is not None and j not in used:
                out[n] = float(tokens[j])
                used.add(j)
    return out


# ------------------------------------------------------------------ confirmation (never delegated to an LLM)
_STRONG = set(tokenize("confirm confirmed कन्फर्म कंफर्म पुष्टि"))
_YES = set(tokenize("yes haan haa han ha ji yeah yep ok okay theek thik sahi हां हाँ जी ठीक सही ओके यस"))
_DOIT = set(tokenize("karo kardo kar kijiye kijie karein karen do dijiye proceed go ahead approve execute kar करो कर कीजिए करें दीजिए दो अप्रूव"))
_FILLER = set(tokenize("hai bhai please sir madam it this that the action payment payments dispatch abhi now ab main i yeh ye isko ise इसे इसको "
                       "यह ये है भाई अब अभी प्लीज पेमेंट डिस्पैच भुगतान de dena देना"))
_STOP = set(tokenize("no nahi nahin cancel stop ruko ruk mat radd abort dont never नहीं मत रद्द कैंसल कैंसिल रुको रुकिए"))


def read_confirmation(text: str) -> str:
    """'confirm' | 'cancel' | 'weak' (a bare yes: not enough to execute) | 'other'."""
    toks = tokenize(text)
    s = set(toks)
    if not toks:
        return "other"
    if s & _STOP and len(toks) <= 8:
        return "cancel"
    if s <= (_STRONG | _YES | _DOIT | _FILLER):
        if s & _STRONG or (s & _YES and s & (_DOIT - {"do", "दो"} | ({"do", "दो"} if s & {"kar", "कर"} else set()))):
            return "confirm"
        if s & _YES:
            return "weak"
    return "other"


# ------------------------------------------------------------------ questions vs orders
_IMPERATIVE = set(tokenize("karo kardo karde kijiye kijie kariye karein karen kar do mark करो कीजिए कीजिये करें करिए कर"))
_PAST = set(tokenize("hua hui hue huwa gaya gayi gaye chuka chuki chuke been हुआ हुई हुए गया गई गए चुका चुकी चुके"))
_AUX = {"has", "have", "had", "is", "are", "was", "were", "did", "does", "do", "am"}
_POLITE = set(tokenize("please kripya कृपया"))


def question_form(raw: str, tokens: list) -> tuple[bool, bool]:
    """(is a question, merely reports a state). Orders such as "approve karo" or "can you approve" are neither."""
    toks = set(tokens)
    if toks & _IMPERATIVE or toks & _POLITE or tokens[:2] in (["can", "you"], ["could", "you"], ["will", "you"]):
        return False, False
    asks = raw.strip().endswith("?") or bool(toks & set(tokenize("kya क्या kab कब kyu kyun क्यों"))) or (
        bool(tokens) and tokens[0] in _AUX and not (tokens[0] == "do" and "not" in toks))
    return asks, bool(toks & _PAST)


# ------------------------------------------------------------------ pages
PAGES = [("payments", {"PAY"}), ("dispatch", {"DISPATCH", "PROPOSAL", "VEHICLE", "MATCH"}), ("orders", {"ORDER", "BUYER"}),
         ("inventory", {"STOCK"}), ("reports", {"REPORT"}), ("requests", {"REQUEST", "INPUT"}),
         ("collections", {"COLLECT", "GRADE", "WEIGH"}), ("farmers", {"FARMER"}), ("overview", {"HOME"}), ("voice", {"ASSIST"})]


# ------------------------------------------------------------------ entry point
def understand(db: Session, text: str, ctx: dict | None = None) -> Command:
    ctx = ctx or {}
    codes, stripped = extract_codes(text)
    tokens = tokenize(stripped)
    cmd = Command(text=text, tokens=tokens, codes=codes)
    vocab = _name_vocab(db)
    cmd.concepts, _ = concepts_of(tokens, protected=vocab - ALL_CONCEPT_WORDS)
    c = cmd.concepts

    crop = match_crop(db, tokens)
    cmd.crop_id = crop.id if crop else None
    cmd.village = match_village(db, tokens)
    cmd.buyer_id = match_buyer(db, tokens)
    cmd.date_from, cmd.date_to, cmd.period = parse_period(tokens, stripped)
    cmd.all_items = "ALL" in c
    cmd.negated = "NEG" in c
    cmd.question, cmd.past = question_form(text, tokens)

    m = re.search(r"(?:grade|ग्रेड)\s*([abc]|ए|बी|सी)(?![a-zऀ-ॿ])", stripped)
    if m:
        cmd.grade = {"a": "A", "b": "B", "c": "C", "ए": "A", "बी": "B", "सी": "C"}[m.group(1)]

    farmers = match_farmers(db, tokens, vocab)
    if "F" in codes:
        f = db.scalar(select(Farmer).where(Farmer.code == codes["F"]))
        if f:
            farmers = [(10.0, f)]
        else:
            cmd.unknown_farmer = codes["F"]
    if farmers:
        top = farmers[0][0]
        close = [f for s, f in farmers if s >= top - 0.3]
        if len(close) == 1 and top >= 1.5:
            cmd.farmer_id = close[0].id
        else:
            cmd.farmer_choices = [f.id for f in close[:6]]
    elif not cmd.unknown_farmer and not codes:
        name = find_unknown_name(text, tokens, vocab)
        if name:
            cmd.unknown_farmer = name
            cmd.suggestions_ids = closest_farmers(db, name)

    readings = reading_after_keywords(tokens, {
        "weighed": set(tokenize("weight weigh weighed weighment taul tol wazan vajan vazan wajan तौल तोल वजन वेट")),
        "moisture": set(tokenize("moisture nami नमी मॉइस्चर")),
        "foreign": set(tokenize("foreign kachra kachara mitti impurity fm कचरा मिट्टी अशुद्धि"))})
    cmd.weighed, cmd.moisture, cmd.foreign = readings.get("weighed"), readings.get("moisture"), readings.get("foreign")
    qty = nlp.extract_quantity(without_dates(stripped))
    if qty and (qty["unit"] or "COLLECT" in c or "SUBMIT" in c or "WEIGH" in c):
        cmd.qty = qty

    m = re.search(r"(?:reason|because|kyunki|kyonki|kyuki|कारण|क्योंकि)\s*(?:is|hai|है|:)?\s+(.{3,})", norm(text))
    if m:
        cmd.reason = m.group(1).strip(" .")
    m = re.search(r"(?:gaadi|gadi|vehicle|truck|गाड़ी|गाडी|ट्रक|mp\s*37)[^\d]{0,8}(?:\d{2}\s*[a-z]?\s*)??(\d{4})\b", stripped)
    if m:
        cmd.vehicle_hint = m.group(1)

    if "PAIDW" in c and "PAY" in c and "PEND" not in c:
        cmd.status = "paid"
    elif "PEND" in c:
        cmd.status = "pending"
    elif "APPROVAL" in c:
        cmd.status = "approved"

    classify(cmd, ctx)
    return cmd


# ------------------------------------------------------------------ intent rules
def classify(cmd: Command, ctx: dict) -> None:
    c, codes, toks = cmd.concepts, cmd.codes, set(cmd.tokens)
    last = ctx.get("last") or {}
    imperative = "KARO" in c or "CONFIRM" in c
    asking = bool(c & {"HOWMANY", "STATUS"}) or ("SHOW" in c and not imperative) or bool(toks & set(tokenize("kya क्या ya या karne करने वाले wale")) and "SHOW" in c)
    asking = asking or cmd.question
    farmerish = bool(cmd.farmer_id or cmd.farmer_choices or cmd.unknown_farmer)
    if "PRONOUN" in c and not farmerish and last.get("farmer_id"):
        cmd.farmer_id, farmerish = last["farmer_id"], True

    def to(intent):
        cmd.intent = intent

    # 1. open a page
    if "OPEN" in c and not codes and not farmerish and not (c & {"HOWMANY", "APPROVE", "PREPARE", "REPORT"} and "HOME" not in c):
        for page, keys in PAGES:
            if c & keys:
                cmd.page = page
                return to("navigate")

    # 2. actions that change records (every one of these only PREPARES; execution needs confirmation)
    wants_approve = "APPROVE" in c or ("APPROVAL" in c and bool(toks & set(tokenize("do dedo de dijiye दो दे दीजिए"))))
    if "CONFIRM" in c and (c & {"DISPATCH", "PROPOSAL", "PAY"} or "DSP" in codes or "PAY" in codes or "MCH" in codes):
        wants_approve = True
    wants_release = "RELEASE" in c or bool("PAY" in c | set(codes) and toks & set(tokenize("pay"))) and imperative
    if "PAY" in codes and toks & set(tokenize("bhejo release transfer भेजो रिलीज")):
        wants_release = True
    wants_reject = "REJECT" in c
    wants_accept = "ACCEPT" in c
    acting = wants_approve or wants_release or wants_reject or wants_accept
    reporting = cmd.question or cmd.past
    if acting and (cmd.question or cmd.past or (asking and not codes)):
        acting = False
        wants_approve = wants_release = wants_reject = wants_accept = False
    if acting and cmd.negated:
        return to("noop")

    if "INP" in codes and (acting or c & {"DELIVERED", "COMPLETE"}):
        cmd.status = "rejected" if wants_reject else "delivered" if "DELIVERED" in c else "ready" if "COMPLETE" in c else "approved"
        return to("input_status")
    if "MCH" in codes and (acting or "COMPLETE" in c):
        cmd.status = "rejected" if wants_reject else "completed" if "COMPLETE" in c else "confirmed"
        return to("booking_status")
    if "HRV" in codes and (wants_accept or c & {"COLLECT", "DELIVERED"}):
        return to("receive_harvest")
    if reporting and wants_accept is False and "ACCEPT" in c and farmerish:
        return to("farmer_submissions")
    if cmd.weighed is not None and cmd.moisture is not None or (cmd.moisture is not None and ("COL" in codes or farmerish)):
        return to("record_weighment")
    ordering = imperative or bool(toks & set(tokenize("record enter save add log darj दर्ज")))
    if "WEIGH" in c and ordering and ("COL" in codes or farmerish) and not asking:
        return to("record_weighment")

    transit = "TRANSIT" in c and ("DSP" in codes or (imperative and "DISPATCH" in c) or toks & set(tokenize("mark transit ट्रांजिट")))
    delivered = "DELIVERED" in c and ("DSP" in codes or imperative or toks & set(tokenize("mark")))
    if (transit or delivered) and not asking and not cmd.past and not (c & {"PAY", "COLLECT"}):
        cmd.status = "delivered" if delivered else "in_transit"
        return to("advance_dispatch")

    if acting:
        domain = None
        if "PAY" in codes:
            domain = "payment"
        elif "DSP" in codes:
            domain = "dispatch"
        elif "COL" in codes:
            domain = "collection"
        elif c & {"DISPATCH", "PROPOSAL"}:
            domain = "dispatch"
        elif "PAY" in c:
            domain = "payment"
        elif c & {"COLLECT", "WEIGH"}:
            domain = "collection"
        elif farmerish:
            domain = "collection" if wants_accept else "payment"
        else:
            domain = {"payments": "payment", "dispatch": "dispatch", "collections": "collection"}.get(last.get("view"))
        if domain == "dispatch":
            return to("reject_dispatch" if wants_reject else "approve_dispatch")
        if domain == "payment":
            if wants_reject:
                return to("reject_payment")
            return to("release_payment" if wants_release and not wants_approve else "approve_payment")
        if domain == "collection":
            return to("reject_collection" if wants_reject else "accept_collection")
        return to("ask_action_domain")

    # 3. procurement entry ("Ramlal se 120 kg soybean aaya")
    if cmd.qty and not asking and "ORDER" not in c and (c & {"COLLECT", "SUBMIT"} or (farmerish and cmd.crop_id)):
        return to("procurement_entry")

    # 4. specific records
    if "DSP" in codes:
        return to("dispatch_status")
    if "PAY" in codes:
        return to("payment_records")
    if "COL" in codes:
        return to("collection_record")
    if "ORD" in codes:
        return to("propose_dispatch" if c & {"PREPARE", "PROPOSAL"} and not asking else "orders")
    if c & {"MCH", "INP"} or set(codes) & {"INP", "MCH", "HRV"}:
        return to("farmer_requests")

    # 5. reports
    if "REPORT" in c and not farmerish:
        if "PAY" in c:
            return to("report_payments")
        if "STOCK" in c:
            return to("report_inventory")
        if "COLLECT" in c:
            return to("report_collection")
        if cmd.crop_id and "DAILY" not in c:
            return to("report_inventory")
        return to("daily_report")

    # 6. dispatch planning, matching, shortages
    if "MATCH" in c:
        return to("match_orders")
    if (c & {"PROPOSAL", "DISPATCH"} and "PREPARE" in c and not asking) or ("PROPOSAL" in c and not asking and "PEND" not in c):
        return to("propose_dispatch")
    stockish = bool(c & {"STOCK", "ORDER", "BUYER"} or cmd.crop_id)
    if ("SHORT" in c and "PAY" not in c and (stockish or not farmerish)) or ("COMPARE" in c and c & {"STOCK", "ORDER", "BUYER"}) or (
            "STOCK" in c and c & {"ORDER", "BUYER"}):
        return to("stock_vs_orders")

    # 7. domains
    if c & {"DISPATCH", "PROPOSAL"}:
        return to("dispatch_status")
    if "VEHICLE" in c and not c & {"FARMER", "PAY"}:
        return to("vehicles")
    if "INPUT" in c and c & {"ORDER", "REQUEST", "PEND", "SHOW"}:
        return to("farmer_requests")
    if c & {"ORDER", "BUYER"} and "PAY" not in c:
        return to("orders")
    if "TXN" in c and not farmerish and "PAY" not in c and toks & set(tokenize("hisab hisaab हिसाब")):
        return to("daily_report")
    if "PAY" in c or "TXN" in c or ("PAIDW" in c and (farmerish or c & {"HOWMANY", "SHOW"})):
        if farmerish:
            return to("farmer_payment")
        if cmd.status == "paid" or (c & {"TXN", "PAIDW"} or cmd.period in ("day", "yesterday", "week", "range")) and "PEND" not in c:
            return to("payment_records")
        return to("payments")
    if "REQUEST" in c:
        return to("farmer_requests")
    if "MISSING" in c or ("PEND" in c and c & {"INFO", "REGISTER"}):
        if farmerish and "FARMER" not in c:
            return to("farmer_details")
        return to("farmers_pending_info")
    if c & {"GRADE", "WEIGH"}:
        return to("grading_records")
    if farmerish:
        if "TXN" in c:
            return to("farmer_payment")
        if c & {"COLLECT", "SUBMIT"}:
            return to("farmer_submissions")
        if c & {"REGISTER", "INFO", "SHOW", "STATUS", "CHECK", "FARMER", "HOWMANY"} or "F" in codes:
            return to("farmer_details")
    if "COLLECT" in c or ("SUBMIT" in c and cmd.crop_id):
        return to("collection_summary")
    if "STOCK" in c:
        return to("inventory")
    if "FARMER" in c or "REGISTER" in c or cmd.village:
        return to("farmers_list")
    if "TODO" in c or "PEND" in c or "APPROVAL" in c:
        return to("pending_work")
    if "HOME" in c or "ASSIST" in c:
        cmd.page = "overview" if "HOME" in c else "voice"
        return to("navigate")

    # 8. follow-ups that carry only a new entity: "aur wheat?", "aur kal ka?", "Sunita?"
    meaningful = c - {"SHOW", "HOWMANY", "ALL", "PRONOUN", "KARO", "CHECK", "NEG", "STATUS"}
    if not meaningful and (cmd.crop_id or cmd.period or farmerish or cmd.village or cmd.grade):
        prev = last.get("intent")
        if farmerish and not cmd.crop_id:
            keep = prev if prev in ("farmer_payment", "farmer_submissions", "farmer_details") else None
            keep = keep or ("farmer_payment" if prev == "payments" else "farmer_details")
            cmd.followup = bool(prev)
            return to(keep)
        if prev in ("collection_summary", "report_collection", "inventory", "orders", "stock_vs_orders", "grading_records"):
            cmd.followup = True
            cmd.crop_id = cmd.crop_id or last.get("crop_id")
            if not cmd.period and last.get("period"):
                cmd.period = last["period"]
                cmd.date_from = date.fromisoformat(last["date_from"]) if last.get("date_from") else None
                cmd.date_to = date.fromisoformat(last["date_to"]) if last.get("date_to") else None
            return to(prev)
        if cmd.crop_id and cmd.period:
            return to("collection_summary")
        if cmd.crop_id:
            return to("inventory")
        if cmd.grade:
            return to("grading_records")
    to("help")
