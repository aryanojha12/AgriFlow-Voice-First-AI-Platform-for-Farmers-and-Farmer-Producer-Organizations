"""Vocabulary and text normalisation for the FPO manager voice agent (Hindi, Hinglish, English).

Speech recognisers write the same word in different ways: "payment", "पेमेंट", "bhugtan", "भुगतान".
Every spelling is mapped to one CONCEPT, so intent detection works on meaning and word order does not
matter. To teach the agent a new word, add it to the matching line below.
"""
import difflib
import re
import unicodedata

DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
_TOKEN_SPLIT = re.compile(r"[^a-z0-9ऀ-ॣ०-ॿ.]+")


def norm(text: str) -> str:
    """Lower-case, ASCII digits, and Devanagari spelling variants folded (nukta, chandrabindu)."""
    t = unicodedata.normalize("NFD", text or "").lower().translate(DEV_DIGITS)
    t = t.replace("़", "").replace("ँ", "ं").replace("‌", "").replace("‍", "")
    t = t.replace("ॉ", "ो").replace("ऑ", "ओ")  # candra o -> o (ऑर्डर = ओर्डर)
    t = re.sub(r"(?<=\d),(?=\d)", "", t)          # 1,200 -> 1200
    t = t.replace("'s ", " ").replace("’s ", " ").replace("'", "").replace("’", "")
    t = re.sub(r"(\d)([a-zऀ-ॿ])", r"\1 \2", t)  # 120kg -> 120 kg
    t = re.sub(r"([a-zऀ-ॿ])(\d)", r"\1 \2", t)
    return unicodedata.normalize("NFC", t)


def tokenize(text: str) -> list[str]:
    return [w.strip(".") for w in _TOKEN_SPLIT.split(norm(text)) if w.strip(".")]


def _words(s: str) -> frozenset:
    return frozenset(tokenize(s))


CONCEPT_WORDS = {
    "PAY": "payment payments pement paisa paise paisay paiso bhugtan bhugtaan bhugatan rupaye rupay rupees rupee amount rakam utr money cash पेमेंट पेमेंट्स पैमेंट भुगतान पैसा पैसे पैसों रुपये रुपए रुपया रकम",
    "TXN": "transaction transactions history lenden hisab hisaab passbook लेनदेन हिसाब ट्रांजैक्शन ट्रांजेक्शन इतिहास",
    "PAIDW": "paid chukaya chuka mila mili चुकाया चुका पेड मिला मिली",
    "PEND": "pending pendin baki baaki bakaya bakaaya remaining outstanding unpaid due awaiting waiting lambit atka atke पेंडिंग बाकी बकाया लंबित अटका अटके",
    "STATUS": "status stithi sthiti halat haalat position kahan kaha where track स्टेटस स्थिति हालत कहां",
    "STOCK": "stock stocks stok inventory godown godam warehouse maal saman available availability upalabdh uplabdh bhandar स्टॉक स्टाक इन्वेंटरी इन्वेंट्री गोदाम माल उपलब्ध भंडार सामान अवेलेबल",
    "ORDER": "order orders ordar demand maang mang requirement ऑर्डर आर्डर ऑर्डर्स ऑर्डरों मांग डिमांड",
    "BUYER": "buyer buyers kharidar khareedar vyapari vyaapari customer customers खरीदार खरीददार बायर बायर्स व्यापारी ग्राहक",
    "DISPATCH": "dispatch dispatches dispach despatch dispatched shipment shipments delivery deliveries डिस्पैच डिस्पेच डिलीवरी डिलिवरी शिपमेंट",
    "PROPOSAL": "proposal proposals draft drafts prastav प्रस्ताव प्रपोजल प्रपोज़ल प्रोपोजल ड्राफ्ट",
    "PREPARE": "prepare prepared create make banao banaiye banaye banayein banado bana banani taiyar taiyaar tayyar tayar plan arrange तैयार बनाओ बनाइए बनाएं बना बनानी प्लान प्रिपेयर क्रिएट",
    "SHORT": "shortage shortages short shortfall kami kamee kam ghata gap deficit insufficient poora pura enough sufficient kaafi kafi शॉर्टेज कमी कम घाटा पूरा पूरे काफी पर्याप्त",
    "COMPARE": "compare comparison tulna versus vs against तुलना कंपेयर मुकाबले",
    "MATCH": "match matching milan milao allocate allocation allot मिलान मिलाओ मैच एलोकेट आवंटन आवंटित",
    "COLLECT": "collection collections collect collected jama jamaa aamad avak aawak procurement procured received receive aaya aayi aaye aya laya laaya कलेक्शन कलेक्ट कलेक्टेड कलेक्शंस जमा आवक आमद खरीद आया आई आए लाया प्राप्त",
    "GRADE": "grade grades grading graded quality gunvatta gunwatta ग्रेड ग्रेडिंग क्वालिटी गुणवत्ता",
    "WEIGH": "weigh weighed weighing weighment weight taul tol tola tulai wazan vajan vazan wajan तौल तोल वजन तुलाई वेट",
    "MOIST": "moisture nami नमी मॉइस्चर",
    "FM": "kachra kachara mitti foreign impurity कचरा मिट्टी अशुद्धि",
    "FARMER": "farmer farmers kisan kisaan kisano kisanon kisaanon member members sadasya किसान किसानों सदस्य सदस्यों फार्मर फार्मर्स",
    "REGISTER": "register registered registration enrolled panjikaran panjikrit joined रजिस्टर रजिस्टर्ड रजिस्ट्रेशन पंजीकरण पंजीकृत",
    "NEW": "new naya naye nayi नया नए नई",
    "SUBMIT": "submit submitted submission submissions upaj produce harvest harvested diya diye सबमिट उपज दिया दिए कटाई",
    "INFO": "information info detail details jankari jaankari profile bank account जानकारी विवरण डिटेल डिटेल्स प्रोफाइल खाता बैंक",
    "MISSING": "missing incomplete adhura adhoora adhuri gayab अधूरी अधूरा अधूरे गायब मिसिंग",
    "REPORT": "report reports summary summaries saransh रिपोर्ट रिपोर्ट्स सारांश समरी",
    "DAILY": "daily dainik rozana दैनिक डेली रोजाना",
    "APPROVE": "approve manzoor manjoor sanction मंजूर अप्रूव एप्रूव",
    "APPROVAL": "approval approvals approved manzoori manjoori मंजूरी अप्रूवल अप्रूव्ड",
    "RELEASE": "release transfer bhejo bhejdo bhej रिलीज ट्रांसफर भेजो भेज भेजें",
    "REJECT": "reject radd cancel asweekar aswikar रद्द रिजेक्ट अस्वीकार कैंसल कैंसिल",
    "ACCEPT": "accept sweekar swikar स्वीकार एक्सेप्ट",
    "CONFIRM": "confirm pakka पक्का कन्फर्म कंफर्म पुष्टि",
    "TRANSIT": "transit rawana ravana nikal nikli रवाना ट्रांजिट निकल निकली",
    "DELIVERED": "delivered pahunch pahuncha pahunchi डिलीवर डिलीवर्ड पहुंच पहुंचा पहुंची",
    "COMPLETE": "complete completed ready khatam पूरी पूर्ण कंप्लीट रेडी",
    "VEHICLE": "vehicle vehicles gaadi gadi gaadiyan gadiyan truck trucks vahan गाड़ी गाड़ियां ट्रक वाहन व्हीकल",
    "REQUEST": "request requests anurodh message messages sandesh complaint complaints shikayat problem problems samasya pickup booking bookings machinery अनुरोध संदेश शिकायत समस्या पिकअप बुकिंग रिक्वेस्ट मैसेज",
    "INPUT": "input inputs urea dap khad beej seed fertilizer इनपुट यूरिया खाद बीज",
    "TODO": "todo task tasks kaam attention urgent priority काम कार्य टास्क",
    "OPEN": "open kholo kholiye kholein khol navigate screen page tab section खोलो खोलिए खोलें खोल पेज स्क्रीन सेक्शन",
    "HOME": "overview home dashboard होम डैशबोर्ड ओवरव्यू",
    "ASSIST": "assistant desk voice वॉइस",
    "SHOW": "dikhao dikha dikhaiye dikhaye batao bataiye bata btao tell show list kaunsa kaunsi kaunse kaun konsa konsi which what दिखाओ दिखाइए दिखा बताओ बताइए बता कौन कौनसे कौनसा कौनसी सूची लिस्ट",
    "HOWMANY": "kitna kitne kitni how many much total kul कितना कितने कितनी कुल टोटल",
    "CHECK": "check verify dekho dekhiye देखो देखिए चेक जांच",
    "KARO": "karo kardo kar kijiye karein karen kariye dijiye dedo करो कर कीजिए करें करिए दीजिए",
    "HELP": "help madad sahayata मदद सहायता हेल्प",
    "GREET": "hello hi namaste namaskar नमस्ते नमस्कार हेलो हैलो",
    "NEG": "mat nahi nahin not dont never मत नहीं",
    "ALL": "all sab sabhi saare sare saari sari every har सब सभी सारे सारी हर ऑल",
    "PRONOUN": "uska uski uske unka unki unke iska iski iske usko unko use his her their him them उसका उसकी उसके उनका उनकी उनके इसका इसकी इसके उसे उन्हें उसको ise isey इसे इसको उसको",
}
CONCEPTS = {name: _words(words) for name, words in CONCEPT_WORDS.items()}

STOPWORDS = _words(
    "a an the is are was were be been of for to in on at by with from and or but my our your me us we i you it this that "
    "these those there here please can could would will shall should do does did done get give has have had any some "
    "ka ki ke ko se ne mein me par pe liye lie aur ya hai hain tha the thi ho hua hue hui hoga honge raha rahe rahi "
    "gaya gaye gayi wala wale wali kya kyu kyun kab kaise bhi hi to toh na ji bhai sir madam abhi ab tak phir fir "
    "mujhe humein hamein hume mera meri mere hamara hamari apna apni apne zara jara thoda ek do teen sabka naam number no "
    "aaj aj kal parso parson today yesterday tomorrow week month day days din hafte hafta saptah mahine mahina "
    "is iss us last next pichhle pichle past since kg kgs kilo kilos kilogram quintal quintals qtl ton tonne tons "
    "percent matter content grade a b c reason because kyunki kyonki now right ago sakte sakta chahiye chahie "
    "का की के को से ने में पर लिए और या है हैं था थे थी हो हुआ हुए हुई होगा रहा रहे रही गया गए गई वाला वाले वाली "
    "क्या क्यों कब कैसे भी ही तो ना जी भाई अभी अब तक फिर मुझे हमें मेरा मेरी मेरे हमारा अपना अपनी अपने जरा थोड़ा "
    "एक दो तीन नाम नंबर आज कल परसों दिन हफ्ते हफ्ता सप्ताह महीने महीना इस उस पिछले पिछली किलो क्विंटल टन प्रतिशत "
    "क्योंकि कारण लेकिन पहले सकते सकता चाहिए वाली बारे "
    # ordinary words that can sit next to "ka/ki/of" and must not be mistaken for a farmer's name
    "anything something everything nothing cheez chiz chij item items thing things kuch koi kis kisi kiska kiski kisko "
    "kiske kon kaun fpo gaon village fasal crop crops anaj bhav rate price phone mobile latest recent aakhri pichla "
    "records record entry system data tarikh date dinank तारीख दिनांक अनाज फसल गांव चीज कुछ कोई किस किसी किसका किसकी किसको किसके कौन एफपीओ वस्तु "
    "भाव दर रेट फोन मोबाइल आखिरी ताजा रिकॉर्ड एंट्री डेटा"
)

ALL_CONCEPT_WORDS = frozenset().union(*CONCEPTS.values())
_FUZZY_POOL = {w: name for name, words in CONCEPTS.items() if name not in ("NEG", "APPROVE", "CONFIRM", "RELEASE", "REJECT")
               for w in words if len(w) >= 5 and w.isascii()}


def concepts_of(tokens: list[str], protected: frozenset = frozenset()) -> tuple[set, dict]:
    """Returns (concept names present, token -> concept). Near-miss spellings from speech recognition are
    tolerated for read-only concepts only; words that authorise a change must be heard exactly."""
    found, by_token = set(), {}
    for tok in tokens:
        forms = [tok]
        for suffix in ("ों", "ें", "ियां", "ियों"):  # light Hindi plural/oblique stemming
            if tok.endswith(suffix) and len(tok) > len(suffix) + 1:
                forms.append(tok[: -len(suffix)] + ("ी" if suffix.startswith("ि") else ""))
        hit = [name for name, words in CONCEPTS.items() if any(f in words for f in forms)]
        if not hit and len(tok) >= 5 and tok.isascii() and tok not in STOPWORDS and tok not in protected:
            close = difflib.get_close_matches(tok, _FUZZY_POOL, n=1, cutoff=0.84)
            if close:
                hit = [_FUZZY_POOL[close[0]]]
        found.update(hit)
        if hit:
            by_token[tok] = hit[0]
    return found, by_token


# ------------------------------------------------------------------ Devanagari -> rough Latin (for name matching)
_CONS = dict(zip("कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसहळ",
                 "k kh g gh n ch chh j jh n t th d dh n t th d dh n p ph b bh m y r l v sh sh s h l".split()))
_VOW = dict(zip("अआइईउऊऋएऐओऔ", "a a i i u u ri e ai o au".split()))
_MATRA = dict(zip("ािीुूृेैोौ", "a i i u u ri e ai o au".split()))


def romanize(word: str) -> str:
    word = unicodedata.normalize("NFD", word).replace("़", "")
    out, i = [], 0
    while i < len(word):
        ch = word[i]
        if ch in _CONS:
            out.append(_CONS[ch])
            nxt = word[i + 1] if i + 1 < len(word) else ""
            if nxt in _MATRA:
                out.append(_MATRA[nxt])
                i += 1
            elif nxt == "्":
                i += 1
            elif i + 1 < len(word):
                out.append("a")
        elif ch in _VOW:
            out.append(_VOW[ch])
        elif ch in ("ं", "ँ"):
            out.append("n")
        elif ch.isascii():
            out.append(ch)
        i += 1
    return "".join(out)


def sound_key(word: str) -> str:
    """Folds common spelling differences so 'Ramlaal', 'Ramlal' and 'रामलाल' compare equal."""
    w = romanize(word) if not word.isascii() else word.lower()
    for a, b in (("ee", "i"), ("oo", "u"), ("aa", "a"), ("w", "v"), ("sh", "s"), ("ph", "f"), ("ck", "k")):
        w = w.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", w)
