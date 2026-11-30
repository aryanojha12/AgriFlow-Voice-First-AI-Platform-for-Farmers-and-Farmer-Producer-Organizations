"""Rule-based assistant ("mock-rules"). Deterministic, offline, and explicitly NOT an LLM.

Understands farmer intents in Hindi, Hinglish and English across produce, collection, payments,
market, crop support, communication, inputs and machinery. It calls tools in tools.py, asks
follow-up questions when information is missing, and never saves anything itself: every write is
returned as a pending action that the farmer confirms on screen.

Responses carry `cards` (visual results) and `suggestions` (tap-to-say chips) so low-literacy users
can follow along without reading long text.
"""
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import today
from ..models import Crop, Equipment, Farmer, InputProduct
from ..security import Actor
from ..services.common import ServiceError
from . import nlp
from .agri_kb import find as kb_find
from .tools import run_tool

PROVIDER = {"id": "mock-rules", "label": "Rule-based assistant (demo mode, not Claude)"}

# ------------------------------------------------------------------ vocabulary
SUBMIT_WORDS = {"diya", "diye", "dia", "diyaa", "de", "jama", "submit", "submitted", "deliver", "delivered", "gave",
                "given", "becha", "bech", "laaya", "laya", "दिया", "दिए", "जमा", "बेचा", "दे", "लाया", "sold",
                "brought", "deposit", "deposited"}
HARVEST_WORDS = {"harvest", "harvested", "katai", "kataai", "kaata", "kata", "kaati", "kati", "nikala", "nikla",
                 "nikli", "paida", "utpadan", "taiyar", "tayyar", "ready", "हार्वेस्ट", "कटाई", "काटा", "काटी", "निकला",
                 "निकली", "पैदा", "उत्पादन", "तैयार"}
PICKUP_WORDS = {"pickup", "pick up", "utha lo", "uthalo", "uthao", "uthwa", "uthwao", "le jao", "le jaao", "le jaiye",
                "gaadi bhejo", "gadi bhejo", "transport", "collection request", "uthane", "उठा लो", "उठाओ", "उठवा",
                "ले जाओ", "ले जाइए", "गाड़ी भेजो", "गाडी भेजो", "ट्रांसपोर्ट", "collect kar", "collect karo"}
HISTORY_WORDS = {"history", "status", "record", "records", "dikhao", "batao", "kitna", "kitne", "list", "show", "my",
                 "mera", "meri", "mere", "दिखाओ", "बताओ", "कितना", "कितने", "मेरा", "मेरी", "मेरे", "स्थिति",
                 "रिकॉर्ड", "kya", "क्या", "what", "how", "collection", "collections", "jama"}
PAYMENT_WORDS = {"payment", "payments", "paisa", "paise", "bhugtan", "bhugtaan", "rupay", "rupaye", "money", "paid",
                 "भुगतान", "पैसा", "पैसे", "रुपये", "रुपया", "रकम"}
TXN_WORDS = {"hisab", "hisaab", "हिसाब", "bikri", "बिक्री", "transaction", "transactions", "sale", "sales", "kamai",
             "कमाई", "lena dena", "लेन देन"}
RECEIPT_WORDS = {"receipt", "rasid", "raseed", "रसीद", "parchi", "पर्ची", "slip"}
PRICE_WORDS = {"bhav", "bhaav", "rate", "rates", "price", "prices", "mandi", "daam", "dam", "भाव", "रेट", "मंडी", "दाम",
               "कीमत", "keemat", "kimat", "market"}
OPPORTUNITY_WORDS = {"buyer", "buyers", "kharidar", "खरीदार", "opportunity", "mauka", "मौका", "vyapari", "व्यापारी",
                     "procurement", "kharid", "खरीद"}
SCHEDULE_WORDS = {"schedule", "shedule", "aayegi", "ayegi", "aaegi", "आएगी", "आयेगी", "kahan", "कहाँ", "कहां",
                  "location", "jagah", "जगह", "uthegi", "uthega", "उठेगी", "उठेगा"}
WHEN_WORDS = {"kab", "कब", "when", "time", "samay", "समय"}
COLLECT_NOUNS = {"collection", "gaadi", "gadi", "pickup", "गाड़ी", "गाडी", "कलेक्शन", "vehicle"}
MACHINE_WORDS = {"tractor", "rotavator", "harvester", "combine", "sprayer", "drill", "machine", "machinery", "mashin",
                 "मशीन", "ट्रैक्टर", "हार्वेस्टर", "स्प्रेयर", "रोटावेटर", "कंबाइन", "kiraye", "kiraya", "किराये", "किराया"}
NEED_WORDS = {"chahiye", "chahie", "chaiye", "chahiye.", "चाहिए", "order", "kharidna", "buy", "need", "want",
              "mangwana", "मंगवाना", "खरीदना", "lena", "लेना", "book", "booking", "बुक", "बुकिंग"}
STORE_WORDS = {"store", "dukaan", "dukan", "दुकान", "inputs", "input", "stock", "beej", "seed", "seeds", "बीज"}
REMINDER_WORDS = {"yaad", "remind", "reminder", "याद", "alarm", "reminders"}
CONTACT_WORDS = {"contact", "sampark", "संपर्क", "baat", "बात", "message", "sandesh", "संदेश", "shikayat", "शिकायत",
                 "complaint", "call", "phone"}
SEND_WORDS = {"bhejo", "भेजो", "send", "karni", "करनी", "karna", "करना", "pahuncha", "पहुंचा", "do", "दो", "batana", "बताना"}
PROBLEM_WORDS = {"problem", "samasya", "समस्या", "rog", "रोग", "bimari", "बीमारी", "disease", "keeda", "keede", "kida",
                 "कीड़ा", "कीड़े", "illi", "इल्ली", "peele", "peela", "peeli", "पीले", "पीली", "पीला", "sukh", "sookh",
                 "सूख", "murjha", "मुरझा", "daag", "दाग", "spot", "spots", "rust", "ratua", "mahu", "माहू", "pest",
                 "pests", "yellow", "sundi", "सुंडी", "sad", "sadna", "सड़", "kharab", "खराब"}
QUESTION_WORDS = {"kab", "kaise", "kitni", "kitna", "kya", "kyun", "kyon", "when", "how", "what", "why", "कब", "कैसे",
                  "कितनी", "कितना", "क्या", "क्यों", "salah", "सलाह", "advice", "karu", "karun", "करूं", "करें", "karein"}
MEETING_WORDS = {"meeting", "baithak", "बैठक", "sabha", "सभा", "announcement", "announcements", "ghoshna", "घोषणा"}
ADVISORY_WORDS = {"advisory", "एडवाइजरी", "sujhav", "सुझाव", "advisories"}
NOTIF_WORDS = {"notification", "notifications", "suchna", "alert", "alerts", "सूचना", "khabar", "खबर", "update", "updates"}
FARM_WORDS = {"zameen", "jameen", "ज़मीन", "जमीन", "land", "plot", "plots", "khet", "खेत", "acre", "acres", "एकड़",
              "farm", "fasal", "फसल", "crops"}
DIARY_WORDS = {"diary", "डायरी", "note", "likho", "लिखो"}
ACTIVITY_WORDS = {
    "irrigation": {"irrigation", "sinchai", "sichai", "paani", "pani", "सिंचाई", "पानी", "watered"},
    "fertilizer": {"fertilizer", "fertiliser", "khad", "khaad", "urea", "dap", "खाद", "यूरिया"},
    "spraying": {"spray", "spraying", "dawa", "dawai", "pesticide", "दवा", "छिड़काव", "स्प्रे"},
    "sowing": {"sowing", "buvai", "buwai", "boya", "bowai", "बुवाई", "बोया", "बोनी"},
    "weeding": {"weeding", "nirai", "nindai", "निराई", "निंदाई"},
    "harvest": {"harvest", "katai", "kataai", "कटाई", "harvested"},
}
CANCEL_WORDS = {"cancel", "nahi", "nahin", "mat", "रद्द", "नहीं", "no", "stop"}
GREET_WORDS = {"hello", "hi", "namaste", "namaskar", "नमस्ते", "नमस्कार", "help", "madad", "मदद"}

# ------------------------------------------------------------------ replies
L3 = lambda en, hi, hg: {"en": en, "hi": hi, "hinglish": hg}  # noqa: E731
T = {
    "ask_crop": L3("Which crop? For example: soybean, wheat, chana.", "कौन सी फसल? जैसे: सोयाबीन, गेहूं, चना।",
                   "Kaunsi fasal? Jaise: soybean, gehun, chana."),
    "ask_qty": L3("How much {crop}? Please say the quantity in kg or quintal.", "कितना {crop}? कृपया किलो या क्विंटल में बताएं।",
                  "Kitna {crop}? Kripya kilo ya quintal mein batayein."),
    "ask_bag": L3("You said {value:g} {unit}. How many kg is that in total?", "आपने {value:g} {unit} कहा। कुल कितने किलो हैं?",
                  "Aapne {value:g} {unit} kaha. Kul kitne kilo hain?"),
    "ask_action": L3("{qty:g} kg {crop}: did you harvest it (available at home), or already give it to the FPO?",
                     "{qty:g} किलो {crop}: क्या यह कटाई हुई है (घर पर रखी है), या FPO को दे दी?",
                     "{qty:g} kg {crop}: kya yeh harvest hua hai (ghar par rakha hai), ya FPO ko de diya?"),
    "confirm_col": L3("Please confirm: {qty:g} kg {crop}, given to the FPO on {date}. Shall I save it?",
                      "कृपया पुष्टि करें: {qty:g} किलो {crop}, {date} को FPO को दिया। क्या सेव करूं?",
                      "Confirm karein: {qty:g} kg {crop}, {date} ko FPO ko diya. Save karun?"),
    "confirm_harvest": L3("Please confirm: you harvested {qty:g} kg {crop} on {date}. I will record it as available for the FPO.{pickup}",
                          "कृपया पुष्टि करें: {date} को {qty:g} किलो {crop} की कटाई हुई। मैं इसे FPO के लिए उपलब्ध दर्ज करूंगा।{pickup}",
                          "Confirm karein: {date} ko {qty:g} kg {crop} harvest hua. Main ise FPO ke liye available darj karunga.{pickup}"),
    "pickup_also": L3(" I will also request pickup for {date}.", " साथ में {date} को उठाने का अनुरोध भेजूंगा।",
                      " Saath mein {date} ko pickup request bhejunga."),
    "harvest_next": L3(" Should the FPO collect it? Say \"pickup request\".", " क्या FPO इसे उठाए? \"उठा लो\" बोलें।",
                       " Kya FPO ise uthaye? \"Pickup request\" bolein."),
    "confirm_pickup": L3("Request FPO pickup of {qty:g} kg {crop} ({code}) around {date}?",
                         "{qty:g} किलो {crop} ({code}) {date} के आसपास उठाने के लिए FPO को अनुरोध भेजूं?",
                         "{qty:g} kg {crop} ({code}) {date} ke aaspaas uthane ke liye FPO ko request bhejun?"),
    "no_harvest": L3("You have no harvest waiting for pickup. Tell me what you harvested, e.g. \"120 kg soybean harvest kiya\".",
                     "उठाने के लिए कोई उपज दर्ज नहीं है। बताएं क्या काटा, जैसे \"120 किलो सोयाबीन की कटाई हुई\"।",
                     "Pickup ke liye koi harvest darj nahi hai. Batayein kya kaata, jaise \"120 kg soybean harvest kiya\"."),
    "unit_assumed": L3(" (No unit heard, so I assumed kg.)", " (इकाई नहीं सुनी, इसलिए किलो माना।)", " (Unit nahi suna, isliye kg maana.)"),
    "cancelled": L3("Okay, cancelled. Nothing was saved.", "ठीक है, रद्द कर दिया। कुछ सेव नहीं हुआ।",
                    "Theek hai, cancel kar diya. Kuch save nahi hua."),
    "pay_summary": L3("Paid: Rs {paid:,.0f}. Approved, to be sent: Rs {approved:,.0f}. Awaiting approval: Rs {pending:,.0f}.",
                      "मिल चुका: ₹{paid:,.0f}। मंज़ूर, भेजा जाना बाकी: ₹{approved:,.0f}। मंज़ूरी बाकी: ₹{pending:,.0f}।",
                      "Mil chuka: ₹{paid:,.0f}. Approved, bhejna baaki: ₹{approved:,.0f}. Approval baaki: ₹{pending:,.0f}."),
    "no_pay": L3("You have no payments yet.", "अभी कोई भुगतान नहीं है।", "Abhi koi payment nahi hai."),
    "txn": L3("You have sold {kg:,.0f} kg through the FPO for Rs {amt:,.0f} in total.",
              "आपने FPO से कुल {kg:,.0f} किलो बेचा, कुल ₹{amt:,.0f}।", "Aapne FPO se kul {kg:,.0f} kg becha, kul ₹{amt:,.0f}."),
    "receipt": L3("Latest receipt {code}: {kg:g} kg {crop}, grade {grade}, Rs {rate}/kg = Rs {amt:,.0f}. Open it in Collections.",
                  "ताज़ा रसीद {code}: {kg:g} किलो {crop}, ग्रेड {grade}, ₹{rate}/किलो = ₹{amt:,.0f}। जमा में खोलें।",
                  "Latest receipt {code}: {kg:g} kg {crop}, grade {grade}, ₹{rate}/kg = ₹{amt:,.0f}. Collections mein kholein."),
    "no_receipt": L3("No weighed collection yet, so there is no receipt.", "अभी कोई तौल नहीं हुई, इसलिए रसीद नहीं है।",
                     "Abhi koi taul nahi hua, isliye receipt nahi hai."),
    "col_summary": L3("Your latest collection {code}: {qty:g} kg {crop}, {status}.{extra}",
                      "आपका ताज़ा जमा {code}: {qty:g} किलो {crop}, {status}।{extra}",
                      "Aapka latest collection {code}: {qty:g} kg {crop}, {status}.{extra}"),
    "col_extra": L3(" Grade {grade}, moisture {m}%.", " ग्रेड {grade}, नमी {m}%।", " Grade {grade}, nami {m}%."),
    "no_col": L3("You have no collections yet.", "अभी कोई जमा नहीं है।", "Abhi koi collection nahi hai."),
    "schedule": L3("Next pickup in {village}: {date}, {time} at {place}.", "{village} में अगली गाड़ी: {date}, {time}, {place}।",
                   "{village} mein agli gaadi: {date}, {time}, {place}."),
    "no_schedule": L3("No pickup is scheduled for your village in the next 2 weeks. You can request one.",
                      "अगले 2 हफ्ते आपके गांव में गाड़ी तय नहीं है। आप अनुरोध भेज सकते हैं।",
                      "Agle 2 hafte aapke gaon mein gaadi tay nahi hai. Aap request bhej sakte hain."),
    "price": L3("{crop} today: {market} Rs {modal:,.0f}/quintal (range {lo:,.0f}-{hi:,.0f}). FPO grade A rate: Rs {fpo:,.0f}/quintal. Demo prices.",
                "{crop} आज: {market} ₹{modal:,.0f}/क्विंटल (₹{lo:,.0f}-{hi:,.0f})। FPO ग्रेड A भाव: ₹{fpo:,.0f}/क्विंटल। डेमो भाव।",
                "{crop} aaj: {market} ₹{modal:,.0f}/quintal (₹{lo:,.0f}-{hi:,.0f}). FPO grade A bhav: ₹{fpo:,.0f}/quintal. Demo bhav."),
    "price_all": L3("Today's indicative prices are on screen (demo data). Say a crop name for details.",
                    "आज के अनुमानित भाव स्क्रीन पर हैं (डेमो)। विस्तार के लिए फसल का नाम बोलें।",
                    "Aaj ke anumanit bhav screen par hain (demo). Detail ke liye fasal ka naam bolein."),
    "opps": L3("{n} update(s) from the FPO about buyers. Latest: {title}", "खरीदारों पर FPO के {n} अपडेट। ताज़ा: {title}",
               "Buyers par FPO ke {n} update. Latest: {title}"),
    "none_now": L3("Nothing new right now.", "अभी कुछ नया नहीं है।", "Abhi kuch naya nahi hai."),
    "announce": L3("{title}{when}", "{title}{when}", "{title}{when}"),
    "on_date": L3(" on {date}", " — {date}", " — {date}"),
    "notif_summary": L3("You have {n} recent message(s). Latest: {title}", "आपके {n} संदेश। ताज़ा: {title}",
                        "Aapke {n} message. Latest: {title}"),
    "no_notif": L3("No messages.", "कोई संदेश नहीं।", "Koi message nahi."),
    "confirm_diary": L3("Add to diary: {activity}{crop} on {date}. Save?", "डायरी में जोड़ें: {activity}{crop}, {date}। सेव करूं?",
                        "Diary mein jodein: {activity}{crop}, {date}. Save karun?"),
    "confirm_reminder": L3("Set a reminder: {activity}{crop} on {date}?", "याद दिलाऊं: {activity}{crop}, {date}?",
                           "Yaad dilaun: {activity}{crop}, {date}?"),
    "advice": L3("{answer}", "{answer}", "{answer}"),
    "offer_report": L3(" Shall I send this problem to the FPO agronomist? You can add a photo in the Help section.",
                       " क्या यह समस्या FPO विशेषज्ञ को भेजूं? फोटो सहायता भाग में जोड़ सकते हैं।",
                       " Kya yeh samasya FPO visheshagya ko bhejun? Photo Help section mein jod sakte hain."),
    "confirm_message": L3("Send this message to the FPO office: \"{body}\"?", "FPO दफ़्तर को यह संदेश भेजूं: \"{body}\"?",
                          "FPO office ko yeh message bhejun: \"{body}\"?"),
    "inputs_list": L3("FPO store: {items}. Say e.g. \"2 bag urea chahiye\" to order.",
                      "FPO स्टोर: {items}। ऑर्डर के लिए बोलें, जैसे \"2 बोरी यूरिया चाहिए\"।",
                      "FPO store: {items}. Order ke liye bolein, jaise \"2 bag urea chahiye\"."),
    "ask_input_qty": L3("How many {unit} of {name} do you need?", "{name} कितने {unit} चाहिए?", "{name} kitne {unit} chahiye?"),
    "confirm_input": L3("Order {qty:g} {unit} {name} from the FPO store for Rs {amt:,.0f}?",
                        "FPO स्टोर से {qty:g} {unit} {name} ₹{amt:,.0f} में मंगवाऊं?",
                        "FPO store se {qty:g} {unit} {name} ₹{amt:,.0f} mein mangwaun?"),
    "out_of_stock": L3("{name} is out of stock at the FPO store right now.", "{name} अभी FPO स्टोर में खत्म है।",
                       "{name} abhi FPO store mein khatam hai."),
    "machines": L3("Machinery on {date}: {items}.", "{date} को मशीनें: {items}।", "{date} ko machine: {items}."),
    "confirm_booking": L3("Request {name} on {date} (about Rs {cost:,.0f})? The FPO will confirm.",
                          "{date} को {name} का अनुरोध भेजूं (लगभग ₹{cost:,.0f})? FPO पुष्टि करेगा।",
                          "{date} ko {name} ki request bhejun (lagbhag ₹{cost:,.0f})? FPO confirm karega."),
    "machine_busy": L3("{name} is fully booked on {date}. Free on other days: try another date.",
                       "{date} को {name} पूरा बुक है। दूसरी तारीख बताएं।", "{date} ko {name} poora book hai. Doosri tareekh batayein."),
    "farm": L3("You have {plots} plot(s), {acres:g} acres. Growing now: {growing}.",
               "आपके {plots} खेत, {acres:g} एकड़। अभी खड़ी फसल: {growing}।",
               "Aapke {plots} khet, {acres:g} acre. Abhi khadi fasal: {growing}."),
    "help": L3("You can say: \"I harvested 120 kg soybean today\", \"Request pickup\", \"When is the collection?\", "
               "\"Soybean price\", \"My payments\", \"Leaves are turning yellow\", \"2 bags urea needed\", \"Book tractor tomorrow\".",
               "आप बोल सकते हैं: \"आज 120 किलो सोयाबीन की कटाई हुई\", \"उठा लो\", \"गाड़ी कब आएगी\", \"सोयाबीन का भाव\", "
               "\"मेरा भुगतान\", \"पत्ते पीले हो रहे हैं\", \"2 बोरी यूरिया चाहिए\", \"कल ट्रैक्टर चाहिए\"।",
               "Aap bol sakte hain: \"Maine aaj 120 kg soybean harvest kiya\", \"Pickup request\", \"Gaadi kab aayegi\", "
               "\"Soybean ka bhav\", \"Mera payment\", \"Patte peele ho rahe hain\", \"2 bag urea chahiye\", \"Kal tractor chahiye\"."),
    "error": L3("Sorry, I could not do that: {msg}", "माफ़ कीजिए, यह नहीं हो सका: {msg}", "Maaf kijiye, yeh nahi ho saka: {msg}"),
    "manager_soon": L3("Manager commands are not available in this build yet.", "मैनेजर कमांड अभी उपलब्ध नहीं हैं।",
                       "Manager commands abhi available nahi hain."),
    # confirmations (after the farmer taps Yes)
    "saved_col": L3("Saved. Your collection number is {code}. The FPO will weigh and grade it.",
                    "सेव हो गया। आपका जमा नंबर {code} है। FPO तौल और ग्रेडिंग करेगा।",
                    "Save ho gaya. Aapka collection number {code} hai. FPO taul aur grading karega."),
    "saved_harvest": L3("Saved as {code}. The FPO can now see your produce.", "{code} के नाम से दर्ज हुआ। FPO अब आपकी उपज देख सकता है।",
                        "{code} naam se darj hua. FPO ab aapki upaj dekh sakta hai."),
    "saved_sched": L3(" Pickup: {date}, {time} at {place}.", " गाड़ी: {date}, {time}, {place}।", " Gaadi: {date}, {time}, {place}."),
    "saved_req": L3(" Pickup request sent; the FPO will tell you the time.", " उठाने का अनुरोध भेजा; FPO समय बताएगा।",
                    " Pickup request bheji; FPO samay batayega."),
    "saved_diary": L3("Diary entry saved.", "डायरी में लिख दिया।", "Diary mein likh diya."),
    "saved_reminder": L3("Reminder set for {date}.", "{date} के लिए याद दिलाना सेट हुआ।", "{date} ke liye reminder set hua."),
    "saved_issue": L3("Sent to the FPO agronomist ({code}). You will get a reply in Help.",
                      "FPO विशेषज्ञ को भेजा ({code})। जवाब सहायता भाग में मिलेगा।", "FPO visheshagya ko bheja ({code}). Jawab Help mein milega."),
    "saved_message": L3("Message sent to the FPO office.", "संदेश FPO दफ़्तर को भेज दिया।", "Message FPO office ko bhej diya."),
    "saved_input": L3("Order {code} placed (Rs {amt:,.0f}). The FPO will tell you when it is ready.",
                      "ऑर्डर {code} हो गया (₹{amt:,.0f})। तैयार होने पर FPO बताएगा।", "Order {code} ho gaya (₹{amt:,.0f}). Taiyar hone par FPO batayega."),
    "saved_booking": L3("Booking request {code} sent. The FPO will confirm.", "बुकिंग अनुरोध {code} भेजा। FPO पुष्टि करेगा।",
                        "Booking request {code} bheji. FPO confirm karega."),
}
STATUS_WORDS = {
    "submitted": L3("awaiting weighment", "तौल बाकी", "taul baaki"),
    "inspected": L3("weighed, awaiting acceptance", "तौल हुआ, स्वीकृति बाकी", "taul hua, acceptance baaki"),
    "accepted": L3("accepted", "स्वीकार", "accepted"), "rejected": L3("rejected", "अस्वीकार", "reject hua"),
    "pending": L3("awaiting approval", "मंज़ूरी बाकी", "approval baaki"), "approved": L3("approved", "मंज़ूर", "approved"),
    "paid": L3("paid", "भुगतान हो गया", "paid"),
}
ACTIVITY_LABEL = {
    "irrigation": L3("Irrigation", "सिंचाई", "Sinchai"), "fertilizer": L3("Fertilizer", "खाद", "Khad"),
    "spraying": L3("Spraying", "छिड़काव", "Spray"), "sowing": L3("Sowing", "बुवाई", "Buvai"),
    "weeding": L3("Weeding", "निराई", "Nirai"), "harvest": L3("Harvest", "कटाई", "Katai"),
    "meeting": L3("FPO meeting", "FPO बैठक", "FPO meeting"), "collection": L3("Collection", "गाड़ी/जमा", "Collection"),
    "other": L3("Task", "काम", "Kaam"),
}
ACTIVITY_ICON = {"irrigation": "activity:irrigation", "fertilizer": "activity:fertilizer", "spraying": "activity:spraying", "sowing": "activity:sowing", "weeding": "activity:weeding",
                  "harvest": "activity:harvest", "meeting": "users", "collection": "truck", "other": "note"}
CROP_ICON = {"soybean": "crop:soybean", "wheat": "crop:wheat", "chana": "crop:chana", "maize": "crop:maize", "mustard": "crop:mustard", "onion": "crop:onion"}
SUGGEST = {
    "produce_action": L3(["Harvested, at home", "Given to FPO"], ["कटाई हुई, घर पर है", "FPO को दे दिया"],
                         ["Harvest hua, ghar par hai", "FPO ko de diya"]),
    "after_harvest": L3(["Request pickup", "When is the collection?"], ["उठा लो", "गाड़ी कब आएगी?"],
                        ["Pickup request", "Gaadi kab aayegi?"]),
    "help": L3(["I harvested 120 kg soybean today", "Soybean price", "My payments", "Leaves are turning yellow"],
               ["आज 120 किलो सोयाबीन की कटाई हुई", "सोयाबीन का भाव", "मेरा भुगतान बताओ", "पत्ते पीले हो रहे हैं"],
               ["Maine aaj 120 kg soybean harvest kiya", "Soybean ka bhav", "Mera payment batao", "Patte peele ho rahe hain"]),
}


def t(key: str, lang: str, **kw) -> str:
    return T[key][lang].format(**kw)


def crop_name(crop, lang: str) -> str:
    if crop is None:
        return ""
    if isinstance(crop, dict):
        return crop.get("crop_hi") if lang == "hi" else crop.get("crop")
    return crop.name_hi if lang == "hi" else crop.name_en


def fmt_date(d: date, lang: str) -> str:
    rel = {0: L3("today", "आज", "aaj"), 1: L3("tomorrow", "कल", "kal"), -1: L3("yesterday", "कल", "kal")}
    k = (d - today()).days
    return (rel[k][lang] + f" ({d.strftime('%d %b')})") if k in rel else d.strftime("%d %b %Y")


def card(icon: str, title: str, subtitle: str = "", tone: str = "default") -> dict:
    return {"icon": icon, "title": title, "subtitle": subtitle, "tone": tone}


# ------------------------------------------------------------------ entry points
def process(db: Session, actor: Actor, text: str, lang_pref: str | None, context: dict | None, source: str,
            alternatives: list | None = None) -> dict:
    if actor.role != "farmer":
        from . import manager_provider  # FPO staff use the voice agent
        return manager_provider.process(db, actor, text, lang_pref, context, source, alternatives)
    pref = lang_pref if lang_pref in ("en", "hi", "hinglish") else "hinglish"
    lang = nlp.detect_language(text, fallback=pref)
    if lang == "en" and pref != "en" and len(nlp.tokens(text)) <= 3:
        lang = pref  # short phrases like "Pickup request" don't say which language the user wants back
    resp = {"provider": PROVIDER, "language": lang, "input": text, "intent": None, "reply": "", "needs": [],
            "context": None, "pending_action": None, "data": None, "cards": [], "suggestions": [], "tool_calls": []}
    try:
        _farmer(db, actor, text, lang, context or {}, source, resp)
    except ServiceError as e:
        resp["reply"] = t("error", lang, msg=e.message)
        resp["error"] = e.message
    if resp["pending_action"]:
        resp["pending_action"]["display"] = _display(resp["pending_action"], lang)
    resp["speak"] = resp["reply"]
    return resp


def confirmation_reply(out: dict, lang: str) -> str:
    """Spoken/visible reply after the farmer confirms a pending action."""
    if "collection" in out:
        return t("saved_col", lang, code=out["collection"]["code"])
    if "harvest" in out:
        h = out["harvest"]
        msg = t("saved_harvest", lang, code=h["code"])
        if h.get("schedule"):
            s = h["schedule"]
            msg += t("saved_sched", lang, date=fmt_date(date.fromisoformat(s["date"]), lang), time=s["time_window"], place=s["location"])
        elif h["status"] == "collection_requested":
            msg += t("saved_req", lang)
        return msg
    if "diary_entry" in out:
        return t("saved_diary", lang)
    if "reminder" in out:
        return t("saved_reminder", lang, date=fmt_date(date.fromisoformat(out["reminder"]["due_date"]), lang))
    if "issue" in out:
        return t("saved_issue", lang, code=out["issue"]["code"])
    if "message" in out:
        return t("saved_message", lang)
    if "input_order" in out:
        return t("saved_input", lang, code=out["input_order"]["code"], amt=out["input_order"]["amount"])
    if "booking" in out:
        return t("saved_booking", lang, code=out["booking"]["code"])
    return "OK"


def _display(pa: dict, lang: str) -> dict:
    """Large visual summary of the pending action for the confirm card."""
    p, a = pa["payload"], pa["action_type"]
    dd = lambda k: fmt_date(date.fromisoformat(p[k]), lang) if p.get(k) else ""  # noqa: E731
    if a == "create_collection":
        who = f"{p['farmer_name']} ({p['farmer_code']}) · " if p.get("farmer_name") else ""
        return {"icon": CROP_ICON.get(p["crop_code"], "crop:other"), "title": f"{p['quantity_kg']:g} kg",
                "subtitle": f"{who}{crop_name(p, lang)} · {dd('collection_date')}", "tag": L3("Given to FPO", "FPO को दिया", "FPO ko diya")[lang]}
    if a == "create_harvest":
        sub = f"{crop_name(p, lang)} · {dd('harvest_date')}"
        tag = L3("Harvest available", "कटाई - उपलब्ध", "Harvest - available")[lang]
        if p.get("request_pickup"):
            tag += " + " + L3("pickup", "उठाना", "pickup")[lang] + (f" {dd('preferred_date')}" if p.get("preferred_date") else "")
        return {"icon": CROP_ICON.get(p["crop_code"], "crop:other"), "title": f"{p['quantity_kg']:g} kg", "subtitle": sub, "tag": tag}
    if a == "request_collection":
        return {"icon": "truck", "title": f"{p['quantity_kg']:g} kg {crop_name(p, lang)}", "subtitle": f"{p['harvest_code']} · {dd('preferred_date')}",
                "tag": L3("Pickup request", "उठाने का अनुरोध", "Pickup request")[lang]}
    if a in ("create_diary_entry", "create_reminder"):
        k = p.get("activity") or p.get("kind")
        return {"icon": ACTIVITY_ICON.get(k, "note"), "title": ACTIVITY_LABEL.get(k, ACTIVITY_LABEL["other"])[lang],
                "subtitle": " · ".join(filter(None, [crop_name(p, lang) if p.get("crop") else "", dd("entry_date" if a == "create_diary_entry" else "due_date")])),
                "tag": L3("Diary", "डायरी", "Diary")[lang] if a == "create_diary_entry" else L3("Reminder", "याद दिलाना", "Reminder")[lang]}
    if a == "report_issue":
        return {"icon": "stethoscope", "title": L3("Crop problem", "फसल समस्या", "Fasal samasya")[lang], "subtitle": p["description"][:90],
                "tag": L3("To FPO agronomist", "FPO विशेषज्ञ को", "FPO visheshagya ko")[lang]}
    if a == "send_message":
        return {"icon": "message", "title": L3("Message to FPO", "FPO को संदेश", "FPO ko message")[lang], "subtitle": p["body"][:90], "tag": ""}
    if a == "order_input":
        return {"icon": "cart", "title": f"{p['quantity']:g} {p['unit']}", "subtitle": p["product_hi"] if lang == "hi" else p["product"],
                "tag": f"₹{p['amount']:,.0f}"}
    if a == "book_machinery":
        return {"icon": "tractor", "title": p["equipment_hi"] if lang == "hi" else p["equipment"], "subtitle": dd("booking_date"),
                "tag": f"≈ ₹{p['estimated_cost']:,.0f}"}
    return {"icon": "check", "title": pa["summary"], "subtitle": "", "tag": ""}


def _call(db, actor, resp, name, args):
    out = run_tool(db, actor, name, args)
    resp["tool_calls"].append({"tool": name, "args": {k: v for k, v in args.items() if k not in ("raw_command", "question", "body", "description")}})
    return out


# ------------------------------------------------------------------ farmer router
def _farmer(db: Session, actor: Actor, text: str, lang: str, ctx: dict, source: str, resp: dict) -> None:
    crops = list(db.scalars(select(Crop)))
    qty = nlp.extract_quantity(text)
    crop = nlp.extract_crop(text, crops)
    has = lambda words: nlp.has_any(text, words)  # noqa: E731
    cintent = ctx.get("intent")

    if cintent and has(CANCEL_WORDS) and not qty and not crop:
        resp.update(intent="cancel", reply=t("cancelled", lang))
        return
    # --- continuing a multi-turn flow
    if cintent == "choose_produce_action":
        if has(HARVEST_WORDS) or has({"ghar", "घर", "home", "rakha", "रखी", "रखा"}):
            return _harvest(db, actor, text, lang, ctx.get("slots", {}), None, crop, source, resp)
        if has(SUBMIT_WORDS) or has({"fpo"}):
            return _submit(db, actor, text, lang, {"slots": ctx.get("slots", {})}, None, crop, None, source, resp)
    if cintent == "order_input" and (nlp.extract_count(text) or qty):
        return _inputs(db, actor, text, lang, resp, ctx.get("slots", {}))
    if cintent in ("submit_collection", "register_harvest") and (qty or crop):
        if cintent == "register_harvest":
            return _harvest(db, actor, text, lang, ctx.get("slots", {}), qty, crop, source, resp)
        return _submit(db, actor, text, lang, ctx, qty, crop, nlp.extract_date(text, today())[0], source, resp)

    # --- single-turn intents (order matters)
    if has(CONTACT_WORDS) and (has(SEND_WORDS) or has({"fpo"})):  # explicit "message the FPO" wins
        return _message(db, actor, text, lang, resp)
    if has(RECEIPT_WORDS):
        return _receipt(db, actor, lang, resp)
    if has(TXN_WORDS) and not qty:
        return _transactions(db, actor, lang, resp)
    if has(PAYMENT_WORDS) and not qty:
        return _payments(db, actor, lang, resp)
    if has(PRICE_WORDS) and not has(NEED_WORDS):
        return _prices(db, actor, lang, crop, resp)
    if has(OPPORTUNITY_WORDS) and not qty:
        return _announcements(db, actor, lang, resp, ("opportunity", "buyer_update"), "market_opportunities")
    if has(SCHEDULE_WORDS) or (has(WHEN_WORDS) and has(COLLECT_NOUNS)):
        return _schedule(db, actor, lang, resp)
    if has(MACHINE_WORDS):
        return _machinery(db, actor, text, lang, resp)
    if has(REMINDER_WORDS):
        return _reminder(db, actor, text, lang, crop, resp)
    products = list(db.scalars(select(InputProduct)))
    if (has(NEED_WORDS) and nlp.extract_named(text, products)) or (has(STORE_WORDS) and not qty and not has(HARVEST_WORDS)):
        return _inputs(db, actor, text, lang, resp, {})
    is_question = has(QUESTION_WORDS)
    if has(PROBLEM_WORDS) or (is_question and kb_find(text, crop.code if crop else None) and not qty):
        return _advice(db, actor, text, lang, crop, resp)
    if has(ADVISORY_WORDS):
        return _announcements(db, actor, lang, resp, ("advisory",), "advisories")
    if has(MEETING_WORDS):
        return _announcements(db, actor, lang, resp, ("meeting", "announcement"), "announcements")
    if has(NOTIF_WORDS) and not qty:
        return _notifications(db, actor, lang, resp)
    # --- produce
    if has(PICKUP_WORDS):
        if qty and crop:
            return _harvest(db, actor, text, lang, {}, qty, crop, source, resp, pickup=True)
        return _pickup(db, actor, text, lang, crop, resp)
    if has(HARVEST_WORDS) and (qty or (crop and not has(ACTIVITY_WORDS["harvest"] - {"harvest", "harvested"}))):
        return _harvest(db, actor, text, lang, {}, qty, crop, source, resp)
    if qty and has(SUBMIT_WORDS):
        return _submit(db, actor, text, lang, {}, qty, crop, nlp.extract_date(text, today())[0], source, resp)
    if qty and crop and not qty["ambiguous_unit"]:
        d, _ = nlp.extract_date(text, today())
        slots = {"crop_id": crop.id, "quantity_kg": qty["kg"], "date": d.isoformat() if d else None, "raw_command": text}
        resp.update(intent="choose_produce_action", needs=["action"], context={"intent": "choose_produce_action", "slots": slots},
                    reply=t("ask_action", lang, qty=qty["kg"], crop=crop_name(crop, lang)),
                    suggestions=SUGGEST["produce_action"][lang])
        return
    if qty or (crop and has(SUBMIT_WORDS) and not has(HISTORY_WORDS - {"jama"})):
        return _submit(db, actor, text, lang, {}, qty, crop, nlp.extract_date(text, today())[0], source, resp)
    # --- diary / farm / history
    activity = next((a for a, words in ACTIVITY_WORDS.items() if has(words)), None)
    if has(DIARY_WORDS) or activity:
        return _diary(db, actor, text, lang, activity or "other", crop, nlp.extract_date(text, today())[0], resp)
    if has(FARM_WORDS) and not has({"collection", "jama", "जमा"}):
        return _farm(db, actor, lang, resp)
    if has(HISTORY_WORDS | SUBMIT_WORDS) or crop:
        return _history(db, actor, lang, resp)
    resp.update(intent="help", reply=t("help", lang), suggestions=SUGGEST["help"][lang])


# ------------------------------------------------------------------ produce
def _submit(db, actor, text, lang, ctx, qty, crop, when, source, resp):
    resp["intent"] = "submit_collection"
    slots = dict(ctx.get("slots") or {})
    if crop:
        slots["crop_id"] = crop.id
    if qty:
        if qty["ambiguous_unit"]:
            resp.update(needs=["quantity_kg"], reply=t("ask_bag", lang, value=qty["value"], unit=qty["unit"]),
                        context={"intent": "submit_collection", "slots": slots})
            return
        slots["quantity_kg"] = qty["kg"]
        slots["unit_assumed"] = qty["unit"] is None
    if when:
        slots["date"] = when.isoformat()
    slots["raw_command"] = " | ".join(filter(None, [slots.get("raw_command"), text]))
    if not slots.get("crop_id"):
        resp.update(needs=["crop"], reply=t("ask_crop", lang), context={"intent": "submit_collection", "slots": slots})
        return
    crop_obj = db.get(Crop, slots["crop_id"])
    if not slots.get("quantity_kg"):
        resp.update(needs=["quantity_kg"], reply=t("ask_qty", lang, crop=crop_name(crop_obj, lang)),
                    context={"intent": "submit_collection", "slots": slots})
        return
    out = _call(db, actor, resp, "prepare_collection", {
        "crop_id": slots["crop_id"], "quantity_kg": slots["quantity_kg"], "collection_date": slots.get("date"),
        "raw_command": slots["raw_command"], "source": source})
    pa = out["pending_action"]
    reply = t("confirm_col", lang, qty=pa["payload"]["quantity_kg"], crop=crop_name(crop_obj, lang),
              date=fmt_date(date.fromisoformat(pa["payload"]["collection_date"]), lang))
    if slots.get("unit_assumed"):
        reply += t("unit_assumed", lang)
    resp.update(pending_action=pa, reply=reply,
                data={"preview": {"farmer": actor.name, "crop": crop_obj.name_en, "crop_hi": crop_obj.name_hi,
                                  "quantity_kg": pa["payload"]["quantity_kg"],
                                  "collection_date": pa["payload"]["collection_date"],
                                  "date_assumed": not slots.get("date")}})


def _harvest(db, actor, text, lang, slots, qty, crop, source, resp, pickup=False):
    resp["intent"] = "register_harvest"
    slots = dict(slots)
    if crop:
        slots["crop_id"] = crop.id
    if qty:
        if qty["ambiguous_unit"]:
            resp.update(needs=["quantity_kg"], reply=t("ask_bag", lang, value=qty["value"], unit=qty["unit"]),
                        context={"intent": "register_harvest", "slots": slots})
            return
        slots["quantity_kg"] = qty["kg"]
    pickup = pickup or nlp.has_any(text, PICKUP_WORDS)
    past, word = nlp.extract_date(text, today())
    # in "nikla hai, kal utha lo" the 'kal' belongs to the pickup, not the harvest day
    if past and past <= today() and not slots.get("date") and not (pickup and word in ("kal", "parso")):
        slots["date"] = past.isoformat()
    slots["raw_command"] = " | ".join(filter(None, [slots.get("raw_command"), text]))
    if not slots.get("crop_id"):
        resp.update(needs=["crop"], reply=t("ask_crop", lang), context={"intent": "register_harvest", "slots": slots})
        return
    crop_obj = db.get(Crop, slots["crop_id"])
    if not slots.get("quantity_kg"):
        resp.update(needs=["quantity_kg"], reply=t("ask_qty", lang, crop=crop_name(crop_obj, lang)),
                    context={"intent": "register_harvest", "slots": slots})
        return
    pref = None
    if pickup:
        fut, word = nlp.extract_date(text, today(), future=True)
        pref = fut if fut and fut >= today() and word != "today" else today() + timedelta(days=1)
    hd = slots.get("date")
    if hd and date.fromisoformat(hd) > today():
        hd = None
    out = _call(db, actor, resp, "prepare_harvest", {
        "crop_id": slots["crop_id"], "quantity_kg": slots["quantity_kg"], "harvest_date": hd,
        "request_pickup": pickup, "preferred_date": pref.isoformat() if pref else None,
        "raw_command": slots["raw_command"], "source": source})
    pa = out["pending_action"]
    p = pa["payload"]
    reply = t("confirm_harvest", lang, qty=p["quantity_kg"], crop=crop_name(crop_obj, lang),
              date=fmt_date(date.fromisoformat(p["harvest_date"]), lang),
              pickup=t("pickup_also", lang, date=fmt_date(pref, lang)) if pickup else "")
    resp.update(pending_action=pa, reply=reply,
                data={"preview": {"farmer": actor.name, "crop": crop_obj.name_en, "crop_hi": crop_obj.name_hi,
                                  "quantity_kg": p["quantity_kg"], "harvest_date": p["harvest_date"],
                                  "request_pickup": pickup}},
                suggestions=[] if pickup else SUGGEST["after_harvest"][lang])


def _pickup(db, actor, text, lang, crop, resp):
    resp["intent"] = "request_collection"
    hs = [h for h in _call(db, actor, resp, "get_available_harvests", {})["harvests"] if h["status"] == "available"]
    if crop:
        hs = [h for h in hs if h["crop_id"] == crop.id] or hs
    if not hs:
        resp["reply"] = t("no_harvest", lang)
        resp["suggestions"] = SUGGEST["help"][lang][:1]
        return
    h = hs[0]
    fut, word = nlp.extract_date(text, today(), future=True)
    pref = fut if fut and fut >= today() and word != "today" else today() + timedelta(days=1)
    out = _call(db, actor, resp, "prepare_pickup", {"harvest_id": h["id"], "preferred_date": pref.isoformat()})
    resp.update(pending_action=out["pending_action"],
                reply=t("confirm_pickup", lang, qty=h["quantity_kg"], crop=crop_name(h, lang), code=h["code"], date=fmt_date(pref, lang)))


def _schedule(db, actor, lang, resp):
    out = _call(db, actor, resp, "get_schedules", {})
    resp.update(intent="collection_schedule", data=out)
    ss = out["schedules"]
    if not ss:
        resp["reply"] = t("no_schedule", lang)
        resp["suggestions"] = SUGGEST["after_harvest"][lang][:1]
        return
    s = ss[0]
    resp["reply"] = t("schedule", lang, village=out["village"], date=fmt_date(date.fromisoformat(s["date"]), lang),
                      time=s["time_window"], place=s["location"])
    resp["cards"] = [card("truck", fmt_date(date.fromisoformat(x["date"]), lang), f"{x['time_window']} · {x['location']}") for x in ss[:3]]


# ------------------------------------------------------------------ money
def _payments(db, actor, lang, resp):
    out = _call(db, actor, resp, "get_my_payments", {})
    resp.update(intent="payment_status", data=out)
    if not out["payments"]:
        resp["reply"] = t("no_pay", lang)
        return
    resp["reply"] = t("pay_summary", lang, paid=out["paid_amount"], approved=out["approved_amount"], pending=out["pending_amount"])
    resp["cards"] = [card("wallet", f"₹{p['amount']:,.0f}", f"{p['collection_code']} · {STATUS_WORDS[p['status']][lang]}",
                          {"paid": "good", "approved": "info", "pending": "warn"}[p["status"]]) for p in out["payments"][:3]]


def _transactions(db, actor, lang, resp):
    from ..services import farmer_ops
    out = farmer_ops.transactions(db, actor)
    resp["tool_calls"].append({"tool": "get_transactions", "args": {}})
    resp.update(intent="transactions", data=out,
                reply=t("txn", lang, kg=out["total_kg"], amt=out["total_amount"]))
    resp["cards"] = [card(CROP_ICON.get(b["crop_code"], "crop:other"), f"₹{b['amount']:,.0f}", f"{b['kg']:,.0f} kg") for b in out["by_crop"]]


def _receipt(db, actor, lang, resp):
    out = _call(db, actor, resp, "get_my_collections", {"limit": 20})
    weighed = [c for c in out["collections"] if c["inspection"]]
    resp["intent"] = "receipt"
    if not weighed:
        resp["reply"] = t("no_receipt", lang)
        return
    c = weighed[0]
    i = c["inspection"]
    resp["data"] = {"collection_id": c["id"]}
    resp["reply"] = t("receipt", lang, code=c["code"], kg=i["weighed_qty_kg"], crop=crop_name(c, lang), grade=i["grade"],
                      rate=i["rate_per_kg"], amt=i["amount"])
    resp["cards"] = [card("receipt", f"RCPT-{c['code']}", f"{i['weighed_qty_kg']:g} kg · Grade {i['grade']} · ₹{i['amount']:,.0f}")]


# ------------------------------------------------------------------ market & updates
def _prices(db, actor, lang, crop, resp):
    if not crop:
        f = db.get(Farmer, actor.farmer_id)
        out = _call(db, actor, resp, "get_market_prices", {})
        mine = [p for p in out["prices"] if p["crop_code"] in f.primary_crops] or out["prices"]
        resp.update(intent="market_prices", data=out, reply=t("price_all", lang))
        resp["cards"] = [_price_card(p, lang) for p in mine]
        resp["suggestions"] = [crop_name(p, lang) + L3(" price", " का भाव", " ka bhav")[lang] for p in mine[:2]]
        return
    out = _call(db, actor, resp, "get_market_prices", {"crop_id": crop.id})
    resp.update(intent="market_prices", data=out)
    if not out["prices"]:
        resp["reply"] = t("none_now", lang)
        return
    p = out["prices"][0]
    best = max(p["markets"], key=lambda m: m["modal"])
    resp["reply"] = t("price", lang, crop=crop_name(p, lang), market=best["market"], modal=best["modal"], lo=best["min"],
                      hi=best["max"], fpo=p["fpo_rates"]["A"])
    resp["cards"] = [card("pin", m["market"], f"₹{m['modal']:,.0f}/qtl (₹{m['min']:,.0f}-{m['max']:,.0f})") for m in p["markets"]]


def _price_card(p, lang):
    arrow = "▲" if p["change_7d"] > 0 else ("▼" if p["change_7d"] < 0 else "•")
    modal = round(sum(m["modal"] for m in p["markets"]) / len(p["markets"]))
    return card(CROP_ICON.get(p["crop_code"], "crop:other"), f"{crop_name(p, lang)}: ₹{modal:,.0f}/qtl",
                f"{arrow} {abs(p['change_7d']):,.0f} (7d) · FPO A ₹{p['fpo_rates']['A']:,.0f}",
                "good" if p["change_7d"] >= 0 else "warn")


def _announcements(db, actor, lang, resp, kinds, intent):
    out = _call(db, actor, resp, "get_announcements", {"kinds": list(kinds)})
    resp.update(intent=intent, data=out)
    items = out["announcements"]
    if not items:
        resp["reply"] = t("none_now", lang)
        return
    title = lambda a: a["title_hi"] if lang == "hi" and a["title_hi"] else a["title"]  # noqa: E731
    first = items[0]
    if intent == "market_opportunities":
        resp["reply"] = t("opps", lang, n=len(items), title=title(first))
    else:
        when = t("on_date", lang, date=fmt_date(date.fromisoformat(first["event_date"]), lang)) if first["event_date"] else ""
        resp["reply"] = t("announce", lang, title=title(first), when=when)
    emoji = {"meeting": "users", "opportunity": "trending-up", "buyer_update": "store", "advisory": "megaphone", "announcement": "megaphone"}
    resp["cards"] = [card(emoji.get(a["kind"], "megaphone"), title(a),
                          fmt_date(date.fromisoformat(a["event_date"]), lang) + (f" · {a['location']}" if a["location"] else "") if a["event_date"] else "")
                     for a in items[:3]]


def _notifications(db, actor, lang, resp):
    out = _call(db, actor, resp, "get_my_notifications", {})
    resp.update(intent="notifications", data=out)
    ns = out["notifications"]
    resp["reply"] = (t("notif_summary", lang, n=len(ns), title=ns[0]["title_hi" if lang == "hi" else "title"]) if ns else t("no_notif", lang))


# ------------------------------------------------------------------ support & communication
def _advice(db, actor, text, lang, crop, resp):
    out = _call(db, actor, resp, "crop_advice", {"question": text, "language": lang, "crop_code": crop.code if crop else None})
    resp.update(intent="crop_advice", data=out)
    reply = out["answer"] + " " + out["disclaimer"]
    if nlp.has_any(text, PROBLEM_WORDS):
        pa = _call(db, actor, resp, "prepare_issue", {"description": text, "crop_id": crop.id if crop else None})["pending_action"]
        resp["pending_action"] = pa
        reply += t("offer_report", lang)
    resp["reply"] = reply
    if out.get("title"):
        resp["cards"] = [card("stethoscope", out["title"], out["source"], "info")]


def _message(db, actor, text, lang, resp):
    out = _call(db, actor, resp, "prepare_message", {"body": text, "subject": "Voice message"})
    resp.update(intent="contact_fpo", pending_action=out["pending_action"], reply=t("confirm_message", lang, body=text[:120]))


def _reminder(db, actor, text, lang, crop, resp):
    kind = next((a for a, words in ACTIVITY_WORDS.items() if nlp.has_any(text, words)), None)
    if not kind:
        kind = "meeting" if nlp.has_any(text, MEETING_WORDS) else "collection" if nlp.has_any(text, COLLECT_NOUNS) else "other"
    d, word = nlp.extract_date(text, today(), future=True)
    due = d if d and d >= today() else today() + timedelta(days=1)
    title = ACTIVITY_LABEL[kind]["en"] + (f" - {crop.name_en}" if crop else "")
    out = _call(db, actor, resp, "prepare_reminder", {"kind": kind, "due_date": due.isoformat(), "crop_id": crop.id if crop else None, "title": title})
    resp.update(intent="reminder", pending_action=out["pending_action"],
                reply=t("confirm_reminder", lang, activity=ACTIVITY_LABEL[kind][lang],
                        crop=f" ({crop_name(crop, lang)})" if crop else "", date=fmt_date(due, lang)))


def _diary(db, actor, text, lang, activity, crop, when, resp):
    out = _call(db, actor, resp, "prepare_diary", {
        "activity": activity, "crop_id": crop.id if crop else None, "note": text,
        "entry_date": when.isoformat() if when and when <= today() else None})
    pa = out["pending_action"]
    crop_txt = f" ({crop_name(crop, lang)})" if crop else ""
    resp.update(intent="diary_entry", pending_action=pa,
                reply=t("confirm_diary", lang, activity=ACTIVITY_LABEL[activity][lang], crop=crop_txt,
                        date=fmt_date(date.fromisoformat(pa["payload"]["entry_date"]), lang)))


# ------------------------------------------------------------------ inputs & machinery
def _inputs(db, actor, text, lang, resp, slots):
    resp["intent"] = "order_input"
    products = list(db.scalars(select(InputProduct)))
    p = nlp.extract_named(text, products) or (db.get(InputProduct, slots["product_id"]) if slots.get("product_id") else None)
    name = lambda x: x.name_hi if lang == "hi" else x.name  # noqa: E731
    if not p or not (nlp.has_any(text, NEED_WORDS) or slots):
        out = _call(db, actor, resp, "get_inputs", {})
        resp.update(intent="input_catalogue", data=out)
        avail = [x for x in products if x.stock > 0]
        resp["reply"] = t("inputs_list", lang, items=", ".join(f"{name(x)} ₹{x.price:,.0f}/{x.unit}" for x in avail[:4]))
        resp["cards"] = [card({"seed": "activity:sowing", "fertilizer": "activity:fertilizer", "pesticide": "spray"}.get(x.category, "package"), name(x),
                              f"₹{x.price:,.0f}/{x.unit} · " + (L3("in stock", "उपलब्ध", "uplabdh")[lang] if x.stock > 0 else L3("out of stock", "खत्म", "khatam")[lang]),
                              "default" if x.stock > 0 else "warn") for x in products]
        return
    if p.stock <= 0:
        resp["reply"] = t("out_of_stock", lang, name=name(p))
        return
    count = nlp.extract_count(text)
    if not count:
        resp.update(needs=["quantity"], reply=t("ask_input_qty", lang, unit=p.unit, name=name(p)),
                    context={"intent": "order_input", "slots": {"product_id": p.id}})
        return
    out = _call(db, actor, resp, "prepare_input_order", {"product_id": p.id, "quantity": count})
    pa = out["pending_action"]
    resp.update(pending_action=pa, reply=t("confirm_input", lang, qty=count, unit=p.unit, name=name(p), amt=pa["payload"]["amount"]))


def _machinery(db, actor, text, lang, resp):
    resp["intent"] = "machinery"
    equipment = list(db.scalars(select(Equipment)))
    e = nlp.extract_named(text, equipment)
    d, word = nlp.extract_date(text, today(), future=True)
    on = d if d and d >= today() else (today() + timedelta(days=1))
    out = _call(db, actor, resp, "get_machinery", {"date": on.isoformat()})
    name = lambda x: x["name_hi"] if lang == "hi" else x["name"]  # noqa: E731
    yes, no = L3("free", "खाली", "khali")[lang], L3("booked", "बुक", "book")[lang]
    resp["cards"] = [card("tractor", name(x), f"₹{x['rate']:,.0f}/{x['rate_unit']} · {yes if x['available'] else no}",
                          "good" if x["available"] else "warn") for x in out["equipment"]]
    if not e:
        resp["reply"] = t("machines", lang, date=fmt_date(on, lang),
                          items=", ".join(f"{name(x)} ({yes if x['available'] else no})" for x in out["equipment"]))
        return
    avail = next(x for x in out["equipment"] if x["id"] == e.id)
    if not avail["available"]:
        resp["reply"] = t("machine_busy", lang, name=name(avail), date=fmt_date(on, lang))
        return
    if not nlp.has_any(text, NEED_WORDS):
        resp["reply"] = t("machines", lang, date=fmt_date(on, lang), items=f"{name(avail)} ({yes})")
        resp["suggestions"] = [L3(f"Book {e.name} {('tomorrow' if (on - today()).days == 1 else on.isoformat())}",
                                  f"{e.name_hi} बुक करो", f"{e.name} book karo")[lang]]
        return
    dur = nlp.extract_count(text) or 1
    pa = _call(db, actor, resp, "prepare_booking", {"equipment_id": e.id, "booking_date": on.isoformat(), "duration": dur})["pending_action"]
    resp.update(pending_action=pa, reply=t("confirm_booking", lang, name=name(avail), date=fmt_date(on, lang), cost=pa["payload"]["estimated_cost"]))


# ------------------------------------------------------------------ farm & history
def _farm(db, actor, lang, resp):
    from ..models import CropRecord, FarmPlot
    plots = list(db.scalars(select(FarmPlot).where(FarmPlot.farmer_id == actor.farmer_id)))
    recs = [r for r in db.scalars(select(CropRecord).where(CropRecord.farmer_id == actor.farmer_id)) if r.status == "growing"]
    resp["tool_calls"].append({"tool": "get_farm", "args": {}})
    growing = ", ".join(crop_name(r.crop, lang) for r in recs) or L3("none", "कोई नहीं", "koi nahi")[lang]
    resp.update(intent="farm_summary", reply=t("farm", lang, plots=len(plots), acres=sum(p.area_acres for p in plots), growing=growing))
    resp["cards"] = [card(CROP_ICON.get(r.crop.code, "crop:other"), f"{crop_name(r.crop, lang)} · {r.area_acres:g} acre",
                          f"{r.season} · {(today() - r.sowing_date).days if r.sowing_date else '?'} " + L3("days since sowing", "दिन बुवाई से", "din buvai se")[lang]) for r in recs]


def _history(db, actor, lang, resp):
    out = _call(db, actor, resp, "get_my_collections", {"limit": 5})
    resp.update(intent="collection_history", data=out)
    cols = out["collections"]
    if not cols:
        resp["reply"] = t("no_col", lang)
        return
    c = cols[0]
    i = c["inspection"]
    qty = i["weighed_qty_kg"] if i else c["declared_qty_kg"]
    resp["reply"] = t("col_summary", lang, code=c["code"], qty=qty, crop=crop_name(c, lang), status=STATUS_WORDS[c["status"]][lang],
                      extra=t("col_extra", lang, grade=i["grade"], m=i["moisture_pct"]) if i else "")
    resp["cards"] = [card(CROP_ICON.get(x["crop_code"], "crop:other"), f"{x['code']} · {(x['inspection'] or {}).get('weighed_qty_kg', x['declared_qty_kg']):g} kg",
                          STATUS_WORDS[x["status"]][lang] + (f" · Grade {x['inspection']['grade']}" if x["inspection"] else ""),
                          {"accepted": "good", "rejected": "warn"}.get(x["status"], "info")) for x in cols[:3]]
