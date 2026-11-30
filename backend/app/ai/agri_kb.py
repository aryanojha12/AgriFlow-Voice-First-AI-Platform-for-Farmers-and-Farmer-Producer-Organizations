"""Small, curated crop-care guidance base for the rule-based assistant.

Deliberately conservative: general good practice only, no chemical doses or brand names. Every
answer tells the farmer to confirm with the FPO agronomist / Krishi Vigyan Kendra (KVK) and to
follow product labels. A future Claude provider should keep these guardrails.
"""
from . import nlp

DISCLAIMER = {
    "en": "General guidance only. For your field, confirm with the FPO agronomist or nearest KVK, and always follow the product label.",
    "hi": "यह सामान्य सलाह है। अपने खेत के लिए FPO कृषि विशेषज्ञ या नज़दीकी KVK से पुष्टि करें और दवा के लेबल का पालन करें।",
    "hinglish": "Yeh samanya salah hai. Apne khet ke liye FPO krishi visheshagya ya nazdeeki KVK se confirm karein, aur dawa ke label ka palan karein.",
}

TOPICS = [
    {
        "id": "yellow_leaves", "crops": ["soybean"],
        "title": {"en": "Yellow leaves in soybean", "hi": "सोयाबीन में पीली पत्तियां", "hinglish": "Soybean mein peele patte"},
        "keywords": {"yellow", "peele", "peela", "peeli", "pila", "pili", "पीले", "पीली", "पीला", "mosaic", "मोज़ेक"},
        "answer": {
            "en": "Yellowing can come from waterlogging, nutrient shortage, or yellow mosaic virus spread by whitefly. Drain standing water, remove and destroy plants with yellow mosaic patches early, and check the underside of leaves for whitefly. Send a photo to the FPO so the agronomist can identify the cause before any spray.",
            "hi": "पत्तियां पीली होने का कारण पानी भराव, पोषक तत्वों की कमी, या सफेद मक्खी से फैलने वाला पीला मोज़ेक रोग हो सकता है। खेत से पानी निकालें, मोज़ेक वाले पौधे जल्दी उखाड़कर नष्ट करें, और पत्तियों के नीचे सफेद मक्खी देखें। दवा छिड़कने से पहले FPO को फोटो भेजें ताकि विशेषज्ञ कारण पहचान सकें।",
            "hinglish": "Patte peele hone ka kaaran paani bharav, poshak tatvon ki kami, ya safed makkhi se failne wala yellow mosaic rog ho sakta hai. Khet se paani nikalein, mosaic wale paudhe jaldi ukhaadkar nasht karein, aur patton ke neeche safed makkhi dekhein. Spray se pehle FPO ko photo bhejein.",
        },
    },
    {
        "id": "caterpillar", "crops": ["soybean", "chana"],
        "title": {"en": "Caterpillars / pod borer", "hi": "इल्ली / फली छेदक", "hinglish": "Illi / fali chhedak"},
        "keywords": {"illi", "ilii", "keeda", "keede", "kida", "caterpillar", "borer", "worm", "इल्ली", "कीड़ा", "कीड़े", "सुंडी", "sundi", "chhedak", "छेदक"},
        "answer": {
            "en": "Walk the field twice a week and count larvae on a few plants. Install bird perches (T-shaped sticks) and pheromone traps for early warning. Spray only if damage crosses the threshold the agronomist gives you, and use a recommended product exactly as per label.",
            "hi": "हफ्ते में दो बार खेत घूमकर कुछ पौधों पर इल्लियां गिनें। पक्षियों के बैठने के लिए T-आकार की खूंटियां और फेरोमोन ट्रैप लगाएं। नुकसान विशेषज्ञ की बताई सीमा से ज़्यादा हो तभी लेबल के अनुसार सिफारिश की गई दवा छिड़कें।",
            "hinglish": "Hafte mein do baar khet ghoomkar kuch paudhon par illi ginein. T-aakar ki khoontiyan aur pheromone trap lagayein. Nuksaan visheshagya ki batayi seema se zyada ho tabhi label ke anusaar dawa chhidkein.",
        },
    },
    {
        "id": "wheat_irrigation", "crops": ["wheat"],
        "title": {"en": "When to irrigate wheat", "hi": "गेहूं में सिंचाई कब करें", "hinglish": "Gehun mein sinchai kab karein"},
        "keywords": {"sinchai", "irrigation", "paani", "pani", "सिंचाई", "पानी", "water"},
        "answer": {
            "en": "The most important wheat irrigation is at crown-root initiation, about 20-25 days after sowing. Later irrigations are usually given at tillering, jointing, flowering and grain filling, depending on soil and water availability. Avoid waterlogging and irrigate in calm weather.",
            "hi": "गेहूं में सबसे ज़रूरी सिंचाई बुवाई के लगभग 20-25 दिन बाद (शिखर जड़ अवस्था) होती है। बाद की सिंचाई कल्ले निकलने, गांठ बनने, फूल आने और दाना भरने के समय, मिट्टी और पानी के अनुसार दें। खेत में पानी न भरने दें।",
            "hinglish": "Gehun mein sabse zaroori sinchai buvai ke lagbhag 20-25 din baad (crown root stage) hoti hai. Baad ki sinchai kalle nikalne, gaanth banne, phool aane aur daana bharne ke samay, mitti aur paani ke hisaab se dein. Khet mein paani na bharne dein.",
        },
    },
    {
        "id": "rust", "crops": ["wheat"],
        "title": {"en": "Rust (yellow/brown stripes) in wheat", "hi": "गेहूं में रतुआ (गेरुआ) रोग", "hinglish": "Gehun mein ratua rog"},
        "keywords": {"rust", "ratua", "gerua", "रतुआ", "गेरुआ", "stripes", "dhari", "धारी", "powder"},
        "answer": {
            "en": "Yellow or brown powdery stripes on wheat leaves may be rust. Rub a leaf: rust powder comes off on your fingers. Report it to the FPO quickly with a photo; rust spreads fast in cool, humid weather and needs a timely, recommended spray.",
            "hi": "गेहूं की पत्तियों पर पीली या भूरी पाउडर जैसी धारियां रतुआ हो सकती हैं। पत्ती रगड़ें: पाउडर उंगलियों पर लगे तो रतुआ है। फोटो के साथ तुरंत FPO को बताएं; ठंडे-नम मौसम में यह तेज़ी से फैलता है।",
            "hinglish": "Gehun ke patton par peeli ya bhoori powder jaisi dhaariyan ratua ho sakti hain. Patta ragdein: powder ungliyon par lage to ratua hai. Photo ke saath turant FPO ko batayein.",
        },
    },
    {
        "id": "fertilizer", "crops": [],
        "title": {"en": "How much fertilizer to use", "hi": "कितनी खाद डालें", "hinglish": "Kitni khad daalein"},
        "keywords": {"khad", "khaad", "fertilizer", "urea", "dap", "खाद", "यूरिया", "npk"},
        "answer": {
            "en": "Fertilizer needs depend on your soil. Get a Soil Health Card test through the FPO or KVK and follow its crop-wise recommendation. Split nitrogen into 2-3 doses, apply when soil has moisture, and do not overuse urea; it raises cost and pest attack.",
            "hi": "खाद की ज़रूरत मिट्टी पर निर्भर करती है। FPO या KVK से मृदा स्वास्थ्य कार्ड जांच करवाएं और उसकी सिफारिश मानें। नाइट्रोजन 2-3 हिस्सों में दें, नमी होने पर डालें, और यूरिया ज़्यादा न डालें; इससे खर्च और कीट बढ़ते हैं।",
            "hinglish": "Khad ki zaroorat mitti par nirbhar karti hai. FPO ya KVK se Soil Health Card test karwayein aur uski sifarish maanein. Nitrogen 2-3 hisson mein dein, nami hone par daalein, aur urea zyada na daalein.",
        },
    },
    {
        "id": "drying", "crops": ["soybean", "wheat", "chana", "maize", "mustard"],
        "title": {"en": "Drying produce for a better grade", "hi": "अच्छे ग्रेड के लिए उपज सुखाना", "hinglish": "Achhe grade ke liye upaj sukhana"},
        "keywords": {"nami", "moisture", "sukhana", "sukha", "dry", "drying", "नमी", "सुखाना", "grade", "ग्रेड", "rate", "bhav"},
        "answer": {
            "en": "Grade A at the FPO needs moisture at or below 10% and less than 1% dirt/stones. Dry produce on a tarpaulin in the sun for 2-3 days, turn it often, and clean it with a sieve before bringing it. Wet or dirty produce gets grade B or C and a lower rate.",
            "hi": "FPO पर ग्रेड A के लिए नमी 10% या कम और कचरा 1% से कम होना चाहिए। उपज को तिरपाल पर 2-3 दिन धूप में सुखाएं, बार-बार पलटें, और लाने से पहले छलनी से साफ करें। गीली या गंदी उपज को ग्रेड B या C और कम भाव मिलता है।",
            "hinglish": "FPO par grade A ke liye nami 10% ya kam aur kachra 1% se kam hona chahiye. Upaj ko tirpal par 2-3 din dhoop mein sukhayein, baar-baar paltein, aur lane se pehle chhalni se saaf karein.",
        },
    },
    {
        "id": "aphid", "crops": ["mustard"],
        "title": {"en": "Aphids (mahu) in mustard", "hi": "सरसों में माहू", "hinglish": "Sarson mein mahu"},
        "keywords": {"mahu", "maahu", "aphid", "aphids", "माहू", "chepa", "चेपा"},
        "answer": {
            "en": "Aphids cluster on mustard tips in cool, cloudy weather. Remove heavily infested twigs early, use yellow sticky traps, and spray only when the agronomist confirms the threshold is crossed. Spray in the evening to protect bees.",
            "hi": "ठंडे, बादल वाले मौसम में माहू सरसों की टहनियों पर जमा होता है। ज़्यादा प्रभावित टहनियां तोड़ें, पीले चिपचिपे ट्रैप लगाएं, और विशेषज्ञ की पुष्टि पर ही दवा छिड़कें। मधुमक्खियों के लिए शाम को छिड़काव करें।",
            "hinglish": "Thande, baadal wale mausam mein mahu sarson ki tehniyon par jama hota hai. Zyada prabhavit tehniyan todein, peele sticky trap lagayein, aur visheshagya ki pushti par hi spray karein, shaam ko.",
        },
    },
    {
        "id": "onion_storage", "crops": ["onion"],
        "title": {"en": "Storing onions", "hi": "प्याज़ का भंडारण", "hinglish": "Pyaz ka bhandaran"},
        "keywords": {"store", "storage", "rakhna", "bhandaran", "sadna", "sad", "rot", "भंडारण", "सड़", "रखना"},
        "answer": {
            "en": "Cure onions in shade for 7-10 days with tops on, then cut leaving 2-3 cm neck. Store in a ventilated structure in thin layers, never on a damp floor, and remove sprouting or rotting bulbs every week.",
            "hi": "प्याज़ को पत्तियों सहित 7-10 दिन छाया में सुखाएं, फिर 2-3 सेमी गर्दन छोड़कर काटें। हवादार जगह में पतली परत में रखें, नम ज़मीन पर नहीं, और हर हफ्ते अंकुरित या सड़े प्याज़ निकालें।",
            "hinglish": "Pyaz ko patton sahit 7-10 din chhaya mein sukhayein, phir 2-3 cm gardan chhodkar kaatein. Hawadar jagah mein patli parat mein rakhein, aur har hafte sade pyaz nikalein.",
        },
    },
]


def topic_list() -> list[dict]:
    return [{"id": t["id"], "title": t["title"], "crops": t["crops"]} for t in TOPICS]


def find(text: str, crop_code: str | None = None) -> dict | None:
    toks = set(nlp.tokens(text))
    low = text.lower()
    best, score = None, 0
    for t in TOPICS:
        s = sum(1 for k in t["keywords"] if k in toks or (len(k) > 4 and k in low))
        if not s:
            continue
        if crop_code and t["crops"]:
            s += 2 if crop_code in t["crops"] else -1
        if s > score:
            best, score = t, s
    return best


def answer(question: str, language: str = "hinglish", crop_code: str | None = None) -> dict:
    lang = language if language in ("en", "hi", "hinglish") else "hinglish"
    t = find(question, crop_code)
    if not t:
        return {"found": False, "topic": None, "answer": {
            "en": "I don't have guidance on this yet. Please report it to the FPO with a photo, and the agronomist will reply.",
            "hi": "इस पर अभी मेरे पास जानकारी नहीं है। कृपया फोटो के साथ FPO को बताएं, विशेषज्ञ जवाब देंगे।",
            "hinglish": "Is par abhi mere paas jaankari nahi hai. Kripya photo ke saath FPO ko batayein, visheshagya jawab denge.",
        }[lang], "disclaimer": DISCLAIMER[lang], "source": "AgriFlow guidance library (rule-based)"}
    return {"found": True, "topic": t["id"], "title": t["title"][lang], "answer": t["answer"][lang],
            "disclaimer": DISCLAIMER[lang], "source": "AgriFlow guidance library (rule-based)"}
