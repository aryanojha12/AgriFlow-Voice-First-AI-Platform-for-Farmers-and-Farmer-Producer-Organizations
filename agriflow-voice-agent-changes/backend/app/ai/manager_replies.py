"""Turns tool results into what the manager sees and hears, in English, Hindi or Hinglish.

Every number and name here comes from the database result passed in; nothing is canned.
Each present_* function fills `resp`: reply, metrics, table, cards, report, view, suggestions.
"""
import re
from datetime import date

from ..config import today

LANGS = ("en", "hi", "hinglish")


def L(lang: str, en: str, hi: str, hg: str) -> str:
    return {"en": en, "hi": hi, "hinglish": hg}[lang]


# ------------------------------------------------------------------ formatting
def num(x) -> str:
    """Indian digit grouping: 126511.29 -> '1,26,511.29'."""
    x = round(float(x), 2)
    whole, frac = f"{abs(x):.2f}".split(".")
    if len(whole) > 3:
        whole = re.sub(r"(\d)(?=(\d\d)+$)", r"\1,", whole[:-3]) + "," + whole[-3:]
    frac = frac.rstrip("0")
    return ("-" if x < 0 else "") + whole + ("." + frac if frac else "")


def rs(x) -> str:
    s = num(x)
    if "." in s and len(s.split(".")[1]) == 1:
        s += "0"
    return "₹" + s


def kg(x, lang: str) -> str:
    return f"{num(x)} " + ("किलो" if lang == "hi" else "kg")


HI_MONTHS = "जनवरी फरवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split()


def day(value, lang: str) -> str:
    if not value:
        return ""
    d = value if isinstance(value, date) else date.fromisoformat(str(value)[:10])
    text = f"{d.day} {HI_MONTHS[d.month - 1]}" if lang == "hi" else f"{d.day} {d.strftime('%b')}"
    return text if d.year == today().year else f"{text} {d.year}"


def period(cmd, lang: str) -> str:
    p = cmd.period
    if p == "today":
        return L(lang, "today", "आज", "aaj")
    if p == "yesterday":
        return L(lang, "yesterday", "कल", "kal")
    if p == "week":
        return L(lang, "in the last 7 days", "पिछले 7 दिन में", "pichhle 7 din mein")
    if p == "month":
        return L(lang, "this month", "इस महीने", "is mahine")
    if p == "day":
        return L(lang, f"on {day(cmd.date_from, lang)}", f"{day(cmd.date_from, lang)} को", f"{day(cmd.date_from, lang)} ko")
    if p == "range":
        a, b = day(cmd.date_from, lang), day(cmd.date_to, lang)
        return L(lang, f"from {a} to {b}", f"{a} से {b} तक", f"{a} se {b} tak")
    return L(lang, "in all records", "सभी रिकॉर्ड में", "sabhi records mein")


STATUS = {
    "pending": ("pending", "बाकी", "pending"), "approved": ("approved", "मंज़ूर", "approved"),
    "paid": ("paid", "भुगतान हो चुका", "paid"), "proposed": ("awaiting approval", "मंज़ूरी बाकी", "approval baaki"),
    "in_transit": ("in transit", "रास्ते में", "raaste mein"), "delivered": ("delivered", "पहुंच गया", "delivered"),
    "rejected": ("rejected", "अस्वीकार", "rejected"), "submitted": ("awaiting weighment", "तौल बाकी", "taul baaki"),
    "inspected": ("awaiting acceptance", "स्वीकृति बाकी", "acceptance baaki"), "accepted": ("accepted", "स्वीकार", "accepted"),
    "partially_allocated": ("partly allocated", "आंशिक आवंटित", "partly allocated"),
    "allocated": ("allocated", "आवंटित", "allocated"), "dispatched": ("dispatched", "भेजा गया", "dispatched"),
    "available": ("available", "उपलब्ध", "available"), "assigned": ("assigned", "लगाई गई", "assigned"),
    "on_trip": ("on trip", "यात्रा पर", "trip par"), "requested": ("requested", "अनुरोध", "request aayi"),
    "confirmed": ("confirmed", "पक्का", "confirmed"), "ready": ("ready", "तैयार", "ready"),
    "completed": ("completed", "पूरा", "poora"), "cancelled": ("cancelled", "रद्द", "cancelled"),
    "collection_requested": ("pickup requested", "उठाने का अनुरोध", "pickup request"),
    "scheduled": ("pickup scheduled", "उठाना तय", "pickup scheduled"), "collected": ("collected", "जमा हुआ", "collected"),
    "open": ("open", "खुला", "open"),
}


def st(status: str, lang: str) -> str:
    return STATUS.get(status, (status, status, status))[LANGS.index(lang)]


def who(d: dict, lang: str) -> str:
    if lang == "hi":
        hi = d.get("farmer_name_hi") or d.get("farmer_hi") or d.get("name_hi")
        if hi:
            return hi
    return d.get("farmer_name") or d.get("farmer") or d.get("name") or ""


def crop(d: dict, lang: str) -> str:
    name = (d.get("crop_hi") if lang == "hi" else None) or d.get("crop") or ""
    return name if lang == "hi" else name.lower()


def buyer(name: str) -> str:
    return name.replace(" (Demo)", "").strip()


def cap(text: str) -> str:
    """Upper-cases the first letter only (str.capitalize would lower-case month names)."""
    return text[:1].upper() + text[1:]


VILLAGES_HI = {"Ichhawar": "इछावर", "Ashta": "आष्टा", "Budhni": "बुधनी", "Nasrullaganj": "नसरुल्लागंज"}


def village(name: str, lang: str) -> str:
    return VILLAGES_HI.get(name, name) if lang == "hi" else name


def more(items: list, shown: int, lang: str) -> str:
    n = len(items) - shown
    if n <= 0:
        return ""
    return L(lang, f", and {n} more in the table", f", और {n} तालिका में", f", aur {n} table mein")


def metric(label: str, value, tone: str = "default") -> dict:
    return {"label": label, "value": str(value), "tone": tone}


def table(title: str, columns: list, rows: list) -> dict | None:
    return {"title": title, "columns": columns, "rows": rows} if rows else None


def col(lang: str, key: str) -> str:
    return {
        "farmer": ("Farmer", "किसान", "Kisan"), "code": ("Code", "कोड", "Code"), "village": ("Village", "गांव", "Gaon"),
        "crop": ("Crop", "फसल", "Fasal"), "qty": ("Quantity", "मात्रा", "Quantity"), "grade": ("Grade", "ग्रेड", "Grade"),
        "status": ("Status", "स्थिति", "Status"), "date": ("Date", "तारीख", "Date"), "amount": ("Amount", "राशि", "Amount"),
        "ref": ("Reference", "रेफ़रेंस", "Reference"), "buyer": ("Buyer", "खरीदार", "Buyer"), "due": ("Due", "आवश्यक तारीख", "Due date"),
        "vehicle": ("Vehicle", "वाहन", "Vehicle"), "available": ("Available", "उपलब्ध", "Available"), "demand": ("Ordered", "मांग", "Demand"),
        "short": ("Shortage", "कमी", "Shortage"), "held": ("Held", "रोका हुआ", "Held"), "orders": ("Orders", "ऑर्डर", "Orders"),
        "phone": ("Phone", "फोन", "Phone"), "land": ("Land (acres)", "ज़मीन (एकड़)", "Zameen (acre)"), "crops": ("Crops", "फसलें", "Fasalein"),
        "detail": ("Detail", "विवरण", "Detail"), "type": ("Type", "प्रकार", "Type"), "declared": ("Declared", "बताई मात्रा", "Declared"),
        "accepted": ("Accepted", "स्वीकृत", "Accepted"), "count": ("Records", "रिकॉर्ड", "Records"), "capacity": ("Capacity", "क्षमता", "Capacity"),
        "driver": ("Driver", "ड्राइवर", "Driver"), "rate": ("Rate/kg", "दर/किलो", "Rate/kg"), "allocate": ("Can allocate", "आवंटन संभव", "Allocate ho sakta"),
    }[key][LANGS.index(lang)]


def cols(lang: str, *keys) -> list:
    return [col(lang, k) for k in keys]


def collection_rows(records: list, lang: str, limit: int = 60) -> list:
    return [[r["code"], day(r["collection_date"], lang), who(r, lang), crop(r, lang),
             kg(r["inspection"]["weighed_qty_kg"] if r["inspection"] else r["declared_qty_kg"], lang),
             r["inspection"]["grade"] if r["inspection"] else "-", st(r["status"], lang)] for r in records[:limit]]


def collection_table(title: str, records: list, lang: str):
    return table(title, cols(lang, "code", "date", "farmer", "crop", "qty", "grade", "status"), collection_rows(records, lang))


def payment_table(title: str, payments: list, lang: str):
    return table(title, cols(lang, "code", "farmer", "crop", "qty", "amount", "status", "date", "ref"),
                 [[p["code"], who(p, lang), crop(p, lang), kg(p["quantity_kg"], lang), rs(p["amount"]), st(p["status"], lang),
                   day(p["paid_at"] or p["approved_at"] or p["created_at"], lang), p["reference"] or "-"] for p in payments[:80]])


# ------------------------------------------------------------------ suggestions (each is itself a valid command)
def say(lang: str, key: str, **kw) -> str:
    return {
        "approve_pay": ("Approve {code}", "{code} भुगतान मंज़ूर करो", "{code} payment approve karo"),
        "release_pay": ("Release payment {code}", "{code} भुगतान रिलीज़ करो", "{code} payment release karo"),
        "pending_pay": ("Show pending payments", "बाकी भुगतान दिखाओ", "Pending payments dikhao"),
        "pay_report": ("Pending payment report", "बाकी भुगतान की रिपोर्ट बनाओ", "Pending payment report banao"),
        "collections_today": ("Today's collection", "आज का कलेक्शन बताओ", "Aaj ka collection batao"),
        "collections_week": ("Collection in the last 7 days", "पिछले 7 दिन का कलेक्शन बताओ", "Pichhle 7 din ka collection batao"),
        "collection_report": ("Generate today's collection report", "आज की कलेक्शन रिपोर्ट बनाओ", "Aaj ki collection report generate karo"),
        "daily_report": ("Generate the daily report", "आज की रिपोर्ट बनाओ", "Aaj ki daily report banao"),
        "stock": ("Available stock", "उपलब्ध स्टॉक बताओ", "Available stock kitna hai"),
        "stock_report": ("Inventory summary report", "स्टॉक की रिपोर्ट बनाओ", "Stock report banao"),
        "orders": ("Show pending buyer orders", "बाकी खरीदार ऑर्डर दिखाओ", "Pending buyer orders dikhao"),
        "shortage": ("Compare stock with buyer orders", "स्टॉक और ऑर्डर की तुलना करो", "Stock aur orders compare karo"),
        "match": ("Match stock with pending orders", "स्टॉक का ऑर्डर से मिलान करो", "Stock ko orders se match karo"),
        "propose": ("Prepare dispatch proposals", "डिस्पैच प्रस्ताव तैयार करो", "Dispatch proposal prepare karo"),
        "approve_dispatch": ("Approve the dispatch proposals", "डिस्पैच प्रस्ताव मंज़ूर करो", "Dispatch proposals approve karo"),
        "approve_one_dispatch": ("Approve {code}", "{code} मंज़ूर करो", "{code} approve karo"),
        "dispatch_status": ("Dispatch status", "डिस्पैच की स्थिति बताओ", "Dispatch status batao"),
        "transit": ("Mark {code} in transit", "{code} रवाना मार्क करो", "{code} transit mark karo"),
        "delivered": ("Mark {code} delivered", "{code} पहुंच गया मार्क करो", "{code} delivered mark karo"),
        "pending_work": ("What is pending today?", "आज क्या काम बाकी है", "Aaj kya pending hai"),
        "farmers_pending": ("Farmers with pending information", "किन किसानों की जानकारी बाकी है", "Kin farmers ki information pending hai"),
        "farmer_pay": ("{name} payment status", "{name} का भुगतान बताओ", "{name} ka payment status batao"),
        "farmer_detail": ("{name} details", "{name} की जानकारी दिखाओ", "{name} ki details dikhao"),
        "grading": ("Grading records", "ग्रेडिंग रिकॉर्ड दिखाओ", "Grading records dikhao"),
        "weigh": ("{code} weight {qty} moisture 9 foreign matter 0.5", "{code} वजन {qty} नमी 9 कचरा 0.5",
                  "{code} weight {qty} moisture 9 kachra 0.5"),
        "accept": ("Accept {code}", "{code} स्वीकार करो", "{code} accept karo"),
        "vehicles": ("Which vehicles are available?", "कौन सी गाड़ी उपलब्ध है", "Kaunsi gaadi available hai"),
        "requests": ("Show farmer requests", "किसानों के अनुरोध दिखाओ", "Farmer requests dikhao"),
        "paid": ("Show paid transactions", "भुगतान का लेनदेन दिखाओ", "Paid transactions dikhao"),
    }[key][LANGS.index(lang)].format(**kw)


def suggest(resp: dict, lang: str, *keys) -> None:
    resp["suggestions"] = [say(lang, k) if isinstance(k, str) else say(lang, k[0], **k[1]) for k in keys][:4]


# ------------------------------------------------------------------ farmers
MISSING_LABEL = {"bank_account": ("bank account", "बैंक खाता", "bank account"), "hindi_name": ("Hindi name", "हिंदी नाम", "Hindi naam"),
                 "crops": ("main crops", "मुख्य फसल", "main fasal"), "land": ("land area", "ज़मीन का क्षेत्र", "zameen ka area")}


def present_farmer_payment(resp, cmd, data, lang):
    f, t, pays = data["farmer"], data["totals"], data["payments"]
    name = who(f, lang)
    count = lambda s: sum(p["status"] == s for p in pays)  # noqa: E731
    if not pays:
        text = L(lang, f"{name} ({f['code']}) has no payment records yet.", f"{name} ({f['code']}) का अभी कोई भुगतान रिकॉर्ड नहीं है।",
                 f"{name} ({f['code']}) ka abhi koi payment record nahi hai.")
    else:
        parts = []
        if count("pending"):
            parts.append(L(lang, f"{rs(t['pending'])} awaiting approval", f"{rs(t['pending'])} मंज़ूरी के लिए बाकी", f"{rs(t['pending'])} approval ke liye baaki"))
        if count("approved"):
            parts.append(L(lang, f"{rs(t['approved'])} approved but not yet sent", f"{rs(t['approved'])} मंज़ूर पर अभी भेजा नहीं", f"{rs(t['approved'])} approved hai par bheja nahi"))
        if not parts:
            parts.append(L(lang, "nothing pending", "कुछ बाकी नहीं", "kuch pending nahi"))
        text = f"{name} ({f['code']}): " + ", ".join(parts) + L(lang, ".", "।", ".")
        paid = [p for p in pays if p["status"] == "paid"]
        if paid:
            last = max(paid, key=lambda p: p["paid_at"] or "")
            text += " " + L(lang, f"{rs(t['paid'])} paid so far; last payment {rs(last['amount'])} on {day(last['paid_at'], lang)}, reference {last['reference']}.",
                            f"अब तक {rs(t['paid'])} भुगतान हुआ; आखिरी {rs(last['amount'])}, {day(last['paid_at'], lang)} को, रेफ़रेंस {last['reference']}।",
                            f"Ab tak {rs(t['paid'])} paid; last payment {rs(last['amount'])} {day(last['paid_at'], lang)} ko, reference {last['reference']}.")
    resp.update(reply=text, view="payments",
                metrics=[metric(L(lang, "Awaiting approval", "मंज़ूरी बाकी", "Approval baaki"), rs(t["pending"]), "warn" if t["pending"] else "default"),
                         metric(L(lang, "Approved, not sent", "मंज़ूर, भेजना बाकी", "Approved, bhejna baaki"), rs(t["approved"]), "info" if t["approved"] else "default"),
                         metric(L(lang, "Paid", "भुगतान हुआ", "Paid"), rs(t["paid"]), "good")],
                table=payment_table(f"{name} · {f['code']}", pays, lang))
    sugg = [("approve_pay", {"code": p["code"]}) for p in pays if p["status"] == "pending"][:1]
    sugg += [("release_pay", {"code": p["code"]}) for p in pays if p["status"] == "approved"][:1]
    suggest(resp, lang, *sugg, ("farmer_detail", {"name": name}), "pending_pay")


def present_farmer_details(resp, cmd, data, lang, crop_names=None):
    f, t = data["farmer"], data["totals"]
    name, missing = who(f, lang), data["missing_fields"]
    crops_txt = ", ".join((crop_names or {}).get(c, c) if lang == "hi" else c for c in f["primary_crops"]) or "-"
    text = L(lang,
             f"{name} ({f['code']}) from {f['village']} is registered since {day(f['joined_on'], lang)}. Phone {f['phone']}, {num(f['land_acres'])} acres, crops: {crops_txt}. "
             f"{t['collections']} collection record(s), {kg(t['accepted_kg'], lang)} accepted. Unpaid: {rs(t['pending'] + t['approved'])}.",
             f"{name} ({f['code']}), गांव {village(f['village'], lang)}, {day(f['joined_on'], lang)} से रजिस्टर्ड हैं। फोन {f['phone']}, {num(f['land_acres'])} एकड़, फसल: {crops_txt}। "
             f"{t['collections']} कलेक्शन रिकॉर्ड, {kg(t['accepted_kg'], lang)} स्वीकृत। बाकी भुगतान: {rs(t['pending'] + t['approved'])}।",
             f"{name} ({f['code']}), gaon {f['village']}, {day(f['joined_on'], lang)} se registered hain. Phone {f['phone']}, {num(f['land_acres'])} acre, fasal: {crops_txt}. "
             f"{t['collections']} collection record, {kg(t['accepted_kg'], lang)} accepted. Unpaid: {rs(t['pending'] + t['approved'])}.")
    if missing:
        m = ", ".join(MISSING_LABEL[x][LANGS.index(lang)] for x in missing)
        text += " " + L(lang, f"Missing information: {m}.", f"अधूरी जानकारी: {m}।", f"Missing information: {m}.")
    else:
        text += " " + L(lang, "Profile is complete.", "प्रोफ़ाइल पूरी है।", "Profile complete hai.")
    resp.update(reply=text, view="farmers",
                metrics=[metric(L(lang, "Collections", "कलेक्शन", "Collections"), t["collections"]),
                         metric(L(lang, "Accepted", "स्वीकृत", "Accepted"), kg(t["accepted_kg"], lang)),
                         metric(L(lang, "Unpaid", "बाकी भुगतान", "Unpaid"), rs(t["pending"] + t["approved"]), "warn" if t["pending"] + t["approved"] else "good")],
                table=collection_table(f"{name} · {f['code']}", data["collections"], lang))
    suggest(resp, lang, ("farmer_pay", {"name": name}), "farmers_pending")


def present_farmer_submissions(resp, cmd, data, lang):
    f, records, harvests = data["farmer"], data["collections"], data["harvests"]
    if cmd.crop_id and records:
        records = [r for r in records if r["crop_id"] == cmd.crop_id]
    if cmd.date_from:
        records = [r for r in records if cmd.date_from.isoformat() <= r["collection_date"] <= cmd.date_to.isoformat()]
    name = who(f, lang)
    when = (" " + period(cmd, lang)) if cmd.date_from else ""
    total = sum(r["declared_qty_kg"] for r in records)
    open_h = [h for h in harvests if h["status"] not in ("collected", "cancelled")]
    if records:
        r = records[0]
        text = L(lang, f"{name}{when}: {len(records)} produce submission(s), {kg(total, lang)} declared. Latest {r['code']} on {day(r['collection_date'], lang)}: {kg(r['declared_qty_kg'], lang)} {crop(r, lang)}, {st(r['status'], lang)}.",
                 f"{name}{when}: {len(records)} बार उपज जमा, कुल {kg(total, lang)}। आखिरी {r['code']}, {day(r['collection_date'], lang)}: {kg(r['declared_qty_kg'], lang)} {crop(r, lang)}, {st(r['status'], lang)}।",
                 f"{name}{when}: {len(records)} produce submission, kul {kg(total, lang)}. Latest {r['code']} {day(r['collection_date'], lang)} ko: {kg(r['declared_qty_kg'], lang)} {crop(r, lang)}, {st(r['status'], lang)}.")
    else:
        text = L(lang, f"{name} has no produce submission recorded{when}.", f"{name} की कोई उपज जमा दर्ज नहीं है{when}।", f"{name} ka koi produce submission record nahi hai{when}.")
    if open_h:
        listing = ", ".join(f"{h['code']} {kg(h['quantity_kg'], lang)} {crop(h, lang)} ({st(h['status'], lang)})" for h in open_h[:3])
        text += " " + L(lang, f"Open harvest registrations: {listing}.", f"खुली कटाई सूचना: {listing}।", f"Open harvest registration: {listing}.")
    resp.update(reply=text, view="collections", table=collection_table(f"{name} · {f['code']}", records, lang),
                metrics=[metric(L(lang, "Submissions", "जमा", "Submissions"), len(records)), metric(L(lang, "Declared", "बताई मात्रा", "Declared"), kg(total, lang))])
    suggest(resp, lang, ("farmer_pay", {"name": name}), ("farmer_detail", {"name": name}))


def present_farmers_list(resp, cmd, data, lang):
    farmers, villages = data["farmers"], data["villages"]
    scope = f" ({village(cmd.village, lang)})" if cmd.village else ""
    split = ", ".join(f"{village(v, lang)} {n}" for v, n in sorted(villages.items(), key=lambda x: -x[1]))
    names = ", ".join(who(f, lang) for f in farmers[:5])
    if not farmers:
        text = L(lang, f"No registered farmer matches this{scope}.", f"ऐसा कोई रजिस्टर्ड किसान नहीं मिला{scope}।", f"Aisa koi registered kisan nahi mila{scope}.")
    elif cmd.village or cmd.crop_id:
        text = L(lang, f"{len(farmers)} registered farmer(s){scope}: {names}{more(farmers, 5, lang)}.",
                 f"{len(farmers)} रजिस्टर्ड किसान{scope}: {names}{more(farmers, 5, lang)}।",
                 f"{len(farmers)} registered kisan{scope}: {names}{more(farmers, 5, lang)}.")
    else:
        text = L(lang, f"{len(farmers)} farmers are registered across {len(villages)} villages: {split}.",
                 f"{len(villages)} गांवों में {len(farmers)} किसान रजिस्टर्ड हैं: {split}।",
                 f"{len(villages)} gaon mein {len(farmers)} kisan registered hain: {split}.")
    resp.update(reply=text, view="farmers", metrics=[metric(L(lang, "Registered farmers", "रजिस्टर्ड किसान", "Registered kisan"), len(farmers))],
                table=table(L(lang, "Farmers", "किसान", "Kisan"), cols(lang, "code", "farmer", "village", "phone", "land", "crops"),
                            [[f["code"], who(f, lang), village(f["village"], lang), f["phone"], num(f["land_acres"]), ", ".join(f["primary_crops"])] for f in farmers]))
    suggest(resp, lang, "farmers_pending", "pending_pay")


def present_farmers_pending(resp, cmd, data, lang):
    bad, open_records, n = data["incomplete"], data["open_records"], data["total_farmers"]
    if bad:
        listing = "; ".join(f"{who(f, lang)}: " + ", ".join(MISSING_LABEL[m][LANGS.index(lang)] for m in f["missing"]) for f in bad[:4])
        text = L(lang, f"{len(bad)} of {n} farmers have incomplete profiles: {listing}{more(bad, 4, lang)}.",
                 f"{n} में से {len(bad)} किसानों की जानकारी अधूरी है: {listing}{more(bad, 4, lang)}।",
                 f"{n} mein se {len(bad)} kisano ki information incomplete hai: {listing}{more(bad, 4, lang)}.")
    else:
        text = L(lang, f"All {n} farmer profiles are complete (bank account, Hindi name, crops and land).",
                 f"सभी {n} किसानों की प्रोफ़ाइल पूरी है (बैंक खाता, हिंदी नाम, फसल और ज़मीन)।",
                 f"Sabhi {n} kisano ki profile complete hai (bank account, Hindi naam, fasal aur zameen).")
    if open_records:
        listing = ", ".join(f"{r['code']} {who(r, lang)} ({st(r['status'], lang)})" for r in open_records[:4])
        text += " " + L(lang, f"Records still waiting for action: {listing}{more(open_records, 4, lang)}.",
                        f"इन रिकॉर्ड पर काम बाकी है: {listing}{more(open_records, 4, lang)}।",
                        f"In records par kaam baaki hai: {listing}{more(open_records, 4, lang)}.")
    rows = [[f["code"], who(f, lang), ", ".join(MISSING_LABEL[m][LANGS.index(lang)] for m in f["missing"])] for f in bad]
    rows += [[r["code"], who(r, lang), st(r["status"], lang)] for r in open_records]
    resp.update(reply=text, view="farmers",
                metrics=[metric(L(lang, "Incomplete profiles", "अधूरी प्रोफ़ाइल", "Incomplete profile"), len(bad), "warn" if bad else "good"),
                         metric(L(lang, "Records awaiting action", "बाकी रिकॉर्ड", "Pending records"), len(open_records), "warn" if open_records else "good")],
                table=table(L(lang, "Pending information and records", "बाकी जानकारी और रिकॉर्ड", "Pending information aur records"),
                            cols(lang, "code", "farmer", "detail"), rows))
    sugg = []
    for r in open_records[:2]:
        sugg.append(("weigh", {"code": r["code"], "qty": f"{r['declared_qty_kg']:g}"}) if r["status"] == "submitted" else ("accept", {"code": r["code"]}))
    suggest(resp, lang, *sugg, "pending_work")


# ------------------------------------------------------------------ collections
def present_collections(resp, cmd, data, lang, crop_name=""):
    subject = f" {crop_name}" if crop_name else ""
    farmer_txt = ""
    if cmd.farmer_id and data["records"]:
        farmer_txt = who(data["records"][0], lang) + ": "
    place = f" ({village(cmd.village, lang)})" if cmd.village else ""
    when = period(cmd, lang)
    if not data["count"]:
        text = L(lang, f"{farmer_txt}No{subject} collection is recorded {when}{place}.",
                 f"{farmer_txt}{when}{place}{subject} का कोई कलेक्शन दर्ज नहीं है।",
                 f"{farmer_txt}{cap(when)}{place} 0 kg{subject} collect hua hai, koi record nahi.")
        last = data["last_collection"]
        if last:
            text += " " + L(lang, f"The latest one was on {day(last['date'], lang)}: {last['count']} record(s), {kg(last['declared_kg'], lang)}.",
                            f"आखिरी कलेक्शन {day(last['date'], lang)} को था: {last['count']} रिकॉर्ड, {kg(last['declared_kg'], lang)}।",
                            f"Last collection {day(last['date'], lang)} ko tha: {last['count']} record, {kg(last['declared_kg'], lang)}.")
    else:
        total = kg(data["declared_kg"], lang)
        text = L(lang, f"{farmer_txt}{cap(when)}{place}, {total}{subject} was collected in {data['count']} record(s); {kg(data['accepted_kg'], lang)} is accepted into stock.",
                 f"{farmer_txt}{when}{place} {total}{subject} जमा हुआ, {data['count']} रिकॉर्ड में; {kg(data['accepted_kg'], lang)} स्टॉक में स्वीकार हुआ।",
                 f"{farmer_txt}{cap(when)}{place} {total}{subject} collect hua, {data['count']} record mein; {kg(data['accepted_kg'], lang)} stock mein accept hua.")
        if not crop_name and len(data["by_crop"]) > 1:
            split = ", ".join(f"{crop(r, lang)} {kg(r['declared_kg'], lang)}" for r in data["by_crop"])
            text += " " + L(lang, f"By crop: {split}.", f"फसल के हिसाब से: {split}।", f"Crop-wise: {split}.")
        waiting = []
        if data["awaiting_weighment"]:
            n = data["awaiting_weighment"]
            waiting.append(L(lang, f"{n} awaiting weighment", f"{n} की तौल बाकी", f"{n} ki taul baaki"))
        if data["awaiting_acceptance"]:
            n = data["awaiting_acceptance"]
            waiting.append(L(lang, f"{n} awaiting acceptance", f"{n} की स्वीकृति बाकी", f"{n} ka acceptance baaki"))
        if waiting:
            text += " " + ", ".join(waiting) + L(lang, ".", "।", ".")
    resp.update(reply=text, view="collections",
                metrics=[metric(L(lang, "Records", "रिकॉर्ड", "Records"), data["count"]),
                         metric(L(lang, "Declared", "बताई मात्रा", "Declared"), kg(data["declared_kg"], lang)),
                         metric(L(lang, "Accepted", "स्वीकृत", "Accepted"), kg(data["accepted_kg"], lang), "good"),
                         metric(L(lang, "Awaiting weighment", "तौल बाकी", "Taul baaki"), data["awaiting_weighment"], "warn" if data["awaiting_weighment"] else "default")],
                table=collection_table(L(lang, "Collection records", "कलेक्शन रिकॉर्ड", "Collection records"), data["records"], lang))
    suggest(resp, lang, "collections_week" if cmd.period == "today" else "collections_today", "collection_report", "grading")


def present_collection_record(resp, cmd, data, lang):
    r = data["collection"]
    i = r["inspection"]
    quality = ""
    if i:
        quality = " " + L(lang, f"Weighed {kg(i['weighed_qty_kg'], lang)}, moisture {num(i['moisture_pct'])}%, foreign matter {num(i['foreign_matter_pct'])}%, grade {i['grade']}, value {rs(i['amount'])}.",
                          f"तौल {kg(i['weighed_qty_kg'], lang)}, नमी {num(i['moisture_pct'])}%, कचरा {num(i['foreign_matter_pct'])}%, ग्रेड {i['grade']}, मूल्य {rs(i['amount'])}।",
                          f"Taul {kg(i['weighed_qty_kg'], lang)}, moisture {num(i['moisture_pct'])}%, kachra {num(i['foreign_matter_pct'])}%, grade {i['grade']}, value {rs(i['amount'])}.")
    text = L(lang, f"{r['code']}: {who(r, lang)}, {kg(r['declared_qty_kg'], lang)} {crop(r, lang)} on {day(r['collection_date'], lang)}, {st(r['status'], lang)}.",
             f"{r['code']}: {who(r, lang)}, {day(r['collection_date'], lang)} को {kg(r['declared_qty_kg'], lang)} {crop(r, lang)}, {st(r['status'], lang)}।",
             f"{r['code']}: {who(r, lang)}, {day(r['collection_date'], lang)} ko {kg(r['declared_qty_kg'], lang)} {crop(r, lang)}, {st(r['status'], lang)}.") + quality
    resp.update(reply=text, view="collections", table=collection_table(r["code"], [r], lang))
    if r["status"] == "submitted":
        suggest(resp, lang, ("weigh", {"code": r["code"], "qty": f"{r['declared_qty_kg']:g}"}))
    elif r["status"] == "inspected":
        suggest(resp, lang, ("accept", {"code": r["code"]}))


def present_grading(resp, cmd, data, lang):
    g = data["grades"]
    if cmd.grade:
        g = {cmd.grade: g[cmd.grade]}
    only_waiting = "WEIGH" in cmd.concepts and "PEND" in cmd.concepts
    split = ", ".join(L(lang, f"grade {k}: {v['count']} lot(s), {kg(v['kg'], lang)}", f"ग्रेड {k}: {v['count']} लॉट, {kg(v['kg'], lang)}",
                        f"grade {k}: {v['count']} lot, {kg(v['kg'], lang)}") for k, v in g.items() if v["count"])
    text = (L(lang, f"Graded so far, {split}.", f"अब तक ग्रेडिंग, {split}।", f"Ab tak grading, {split}.") if split else
            L(lang, "No graded record matches this.", "ऐसा कोई ग्रेड किया रिकॉर्ड नहीं है।", "Aisa koi graded record nahi hai."))
    sections = [("awaiting_weighment", "Awaiting weighment", "तौल बाकी", "Taul baaki"),
                ("awaiting_acceptance", "Graded but not yet accepted", "ग्रेड हुए पर स्वीकृति बाकी", "Graded par acceptance baaki")]
    if only_waiting:
        sections = sections[:1]
        text = "" if data["awaiting_weighment"] else L(lang, "No record is waiting for weighment.", "किसी रिकॉर्ड की तौल बाकी नहीं है।",
                                                       "Kisi record ki taul baaki nahi hai.")
    elif cmd.grade:
        sections = []
    for key, en, hi, hg in sections:
        items = data[key]
        if items:
            listing = ", ".join(f"{r['code']} {who(r, lang)} {kg(r['declared_qty_kg'], lang)}" for r in items[:3])
            text += " " + L(lang, f"{en}: {listing}{more(items, 3, lang)}.", f"{hi}: {listing}{more(items, 3, lang)}।", f"{hg}: {listing}{more(items, 3, lang)}.")
    extra = [] if cmd.grade else [r for r in data["awaiting_weighment"] if r not in data["records"]]
    resp.update(reply=text.strip(), view="collections",
                metrics=[metric(f"Grade {k}", kg(v["kg"], lang)) for k, v in g.items()] +
                        [metric(L(lang, "Awaiting weighment", "तौल बाकी", "Taul baaki"), len(data["awaiting_weighment"]), "warn" if data["awaiting_weighment"] else "good")],
                table=collection_table(L(lang, "Grading records", "ग्रेडिंग रिकॉर्ड", "Grading records"), extra + data["records"], lang))
    sugg = [("weigh", {"code": r["code"], "qty": f"{r['declared_qty_kg']:g}"}) for r in data["awaiting_weighment"][:1]]
    sugg += [("accept", {"code": r["code"]}) for r in data["awaiting_acceptance"][:1]]
    suggest(resp, lang, *sugg, "collections_week")


# ------------------------------------------------------------------ inventory, orders, dispatch
def _stock_summary(stock: list, lang: str, names: dict) -> list:
    out: dict = {}
    for s in stock:
        g = out.setdefault(s["crop"], {"name": (names.get(s["crop"]) if lang == "hi" else None) or s["crop"].lower(), "kg": 0.0, "grades": {}})
        g["kg"] = round(g["kg"] + s["available_kg"], 2)
        g["grades"][s["grade"]] = round(g["grades"].get(s["grade"], 0) + s["available_kg"], 2)
    return sorted(out.values(), key=lambda g: -g["kg"])


def stock_table(stock: list, lang: str, names: dict):
    return table(L(lang, "Stock lots", "स्टॉक लॉट", "Stock lots"), cols(lang, "crop", "grade", "available", "held"),
                 [[(names.get(s["crop"]) if lang == "hi" else None) or s["crop"], s["grade"], kg(s["available_kg"], lang), kg(s["held_kg"], lang)] for s in stock])


def present_inventory(resp, cmd, data, lang, names, crop_name=""):
    stock = data["stock"]
    if cmd.grade:
        stock = [s for s in stock if s["grade"] == cmd.grade]
    groups = _stock_summary(stock, lang, names)
    total = round(sum(s["available_kg"] for s in stock), 2)
    grade_txt = f" grade {cmd.grade}" if cmd.grade else ""
    if not groups:
        text = L(lang, f"There is no {crop_name or ''} stock{grade_txt} right now.".replace("  ", " "),
                 f"अभी {crop_name}{grade_txt} का कोई स्टॉक नहीं है।", f"Abhi {crop_name}{grade_txt} ka koi stock nahi hai.")
    elif len(groups) == 1:
        g = groups[0]
        split = ", ".join(f"grade {k} {kg(v, lang)}" for k, v in sorted(g["grades"].items()))
        text = L(lang, f"Available {g['name']} stock: {kg(g['kg'], lang)} ({split}).", f"उपलब्ध {g['name']} स्टॉक: {kg(g['kg'], lang)} ({split})।",
                 f"Available {g['name']} stock: {kg(g['kg'], lang)} ({split}).")
    else:
        split = ", ".join(f"{g['name']} {kg(g['kg'], lang)}" for g in groups)
        text = L(lang, f"Total available stock{grade_txt} is {kg(total, lang)}: {split}.", f"कुल उपलब्ध स्टॉक{grade_txt} {kg(total, lang)} है: {split}।",
                 f"Total available stock{grade_txt} {kg(total, lang)} hai: {split}.")
    held = round(sum(s["held_kg"] for s in stock), 2)
    if held:
        text += " " + L(lang, f"{kg(held, lang)} more is held for draft dispatch proposals.", f"{kg(held, lang)} डिस्पैच प्रस्तावों के लिए रोका हुआ है।",
                        f"{kg(held, lang)} dispatch proposals ke liye held hai.")
    resp.update(reply=text, view="inventory", metrics=[metric(g["name"].capitalize(), kg(g["kg"], lang)) for g in groups[:6]],
                table=stock_table(stock, lang, names))
    resp["cards"] = [{"icon": "package", "title": f"{s['crop']} · Grade {s['grade']}",
                      "subtitle": f"{s['available_kg']:,.0f} kg available · {s['held_kg']:,.0f} kg held", "tone": "default"} for s in stock]
    suggest(resp, lang, "shortage", "orders", "stock_report")


def present_stock_vs_orders(resp, cmd, data, lang, names):
    crops, orders = data["crops"], data["orders"]
    cname = lambda c: (names.get(c) if lang == "hi" else None) or c.lower()  # noqa: E731
    if not crops:
        text = L(lang, "There is no open buyer order for this, so there is no shortage.", "इसके लिए कोई खुला ऑर्डर नहीं है, इसलिए कमी नहीं है।",
                 "Iske liye koi open order nahi hai, isliye shortage nahi.")
    else:
        short = [c for c in crops if c["shortage_kg"] > 0]
        lines = [L(lang, f"{cname(c['crop'])}: {kg(c['available_kg'], lang)} available against {kg(c['demand_kg'], lang)} ordered, " + ((f"short by {kg(c['shortage_kg'], lang)}" + (" at the required grade" if c["available_kg"] >= c["demand_kg"] else "")) if c["shortage_kg"] else "enough"),
                   f"{cname(c['crop'])}: {kg(c['demand_kg'], lang)} की मांग, {kg(c['available_kg'], lang)} उपलब्ध, " + (f"{kg(c['shortage_kg'], lang)} की कमी" if c["shortage_kg"] else "पर्याप्त"),
                   f"{cname(c['crop'])}: {kg(c['demand_kg'], lang)} demand, {kg(c['available_kg'], lang)} available, " + (f"{kg(c['shortage_kg'], lang)} ki shortage" if c["shortage_kg"] else "stock kaafi hai"))
                 for c in sorted(crops, key=lambda c: -c["shortage_kg"])]
        head = (L(lang, f"Shortage in {len(short)} crop(s). ", f"{len(short)} फसल में कमी है। ", f"{len(short)} crop mein shortage hai. ") if short else
                L(lang, "No shortage: every open order can be covered. ", "कोई कमी नहीं: सभी ऑर्डर पूरे हो सकते हैं। ", "Koi shortage nahi: sabhi orders poore ho sakte hain. "))
        text = head + "; ".join(lines) + L(lang, ".", "।", ".")
        if any(c["shortage_kg"] and c["available_kg"] >= c["demand_kg"] for c in crops):
            text += " " + L(lang, "Where total stock looks enough, the grade is below what the buyer requires.",
                            "जहां कुल स्टॉक काफी दिखता है, वहां ग्रेड खरीदार की मांग से कम है।",
                            "Jahan total stock kaafi dikhta hai, wahan grade buyer ki requirement se kam hai.")
    resp.update(reply=text, view="orders",
                metrics=[metric(L(lang, "Total shortage", "कुल कमी", "Total shortage"), kg(data["total_shortage_kg"], lang), "bad" if data["total_shortage_kg"] else "good"),
                         metric(L(lang, "Open orders", "खुले ऑर्डर", "Open orders"), len(orders))],
                table=table(L(lang, "Order-wise position", "ऑर्डर अनुसार स्थिति", "Order-wise position"),
                            cols(lang, "code", "buyer", "crop", "grade", "demand", "allocate", "short", "due"),
                            [[m["order_code"], buyer(m["buyer"]), cname(m["crop"]), f"{m['min_grade']}+", kg(m["remaining_kg"], lang),
                              kg(m["allocated_kg"], lang), kg(m["shortage_kg"], lang), day(m["required_by"], lang)] for m in orders]))
    suggest(resp, lang, "propose", "match", "stock")


def present_match(resp, cmd, data, lang):
    s = data["summary"]
    text = L(lang, f"{s['full']} order(s) fully covered, {s['partial']} partial, {s['unmatched']} without suitable stock. {kg(s['allocatable_kg'], lang)} can be allocated from {kg(s['available_kg'], lang)} available. Say \"prepare dispatch\" to draft proposals.",
             f"{s['full']} ऑर्डर पूरे, {s['partial']} आंशिक, {s['unmatched']} के लिए उपयुक्त स्टॉक नहीं। {kg(s['available_kg'], lang)} में से {kg(s['allocatable_kg'], lang)} आवंटित हो सकता है। प्रस्ताव के लिए \"डिस्पैच तैयार करो\" बोलें।",
             f"{s['full']} order poore, {s['partial']} partial, {s['unmatched']} ke liye suitable stock nahi. {kg(s['available_kg'], lang)} mein se {kg(s['allocatable_kg'], lang)} allocate ho sakta hai. Proposal ke liye \"dispatch taiyar karo\" bolein.")
    tone = {"full": "good", "partial": "warn", "none": "bad", "covered": "info"}
    resp.update(reply=text, view="orders",
                cards=[{"icon": "order", "title": f"{m['order_code']} · {m['buyer']} · {m['crop']} ≥{m['min_grade']}",
                        "subtitle": f"{num(m['allocated_kg'])}/{num(m['remaining_kg'])} kg · due {m['required_by']} · {rs(m['value'])}",
                        "tone": tone[m["fulfilment"]], "reasons": m["reasons"]} for m in data["matches"]],
                metrics=[metric(L(lang, "Full", "पूरे", "Full"), s["full"], "good"), metric(L(lang, "Partial", "आंशिक", "Partial"), s["partial"], "warn"),
                         metric(L(lang, "No stock", "स्टॉक नहीं", "Stock nahi"), s["unmatched"], "bad" if s["unmatched"] else "default"),
                         metric(L(lang, "Allocatable", "आवंटन संभव", "Allocatable"), kg(s["allocatable_kg"], lang))])
    suggest(resp, lang, "propose", "shortage", "daily_report")


def dispatch_table(title, rows, lang):
    return table(title, cols(lang, "code", "buyer", "crop", "grade", "qty", "vehicle", "date", "status"),
                 [[p["code"], buyer(p["buyer"]), p["crop"], p["grade"], kg(p["quantity_kg"], lang),
                   p["vehicle"]["registration"] if p["vehicle"] else "-", day(p["planned_date"], lang), st(p["status"], lang)] for p in rows])


def _dispatch_cards(rows):
    return [{"icon": "truck", "title": f"{p['code']} · {p['order_code']} · {p['buyer']}",
             "subtitle": f"{num(p['quantity_kg'])} kg {p['crop']} grade {p['grade']} · {p['vehicle']['registration'] if p['vehicle'] else 'no vehicle'} · {p['planned_date']}",
             "tone": "warn", "proposal_id": p["id"], "reasoning": p["reasoning"]} for p in rows]


def present_proposals(resp, cmd, data, lang, existing: list):
    new = data["proposals"]
    if new:
        total = sum(p["quantity_kg"] for p in new)
        listing = "; ".join(f"{p['code']}: {kg(p['quantity_kg'], lang)} {p['crop'].lower()} {buyer(p['buyer'])}" for p in new[:3])
        text = L(lang, f"I drafted {len(new)} dispatch proposal(s) for {kg(total, lang)}. {listing}{more(new, 3, lang)}. Stock has not moved. To approve by voice, say \"approve the dispatch proposals\".",
                 f"{len(new)} डिस्पैच प्रस्ताव तैयार किए, कुल {kg(total, lang)}। {listing}{more(new, 3, lang)}। अभी स्टॉक नहीं हटा है। मंज़ूरी के लिए \"डिस्पैच प्रस्ताव मंज़ूर करो\" बोलें।",
                 f"{len(new)} dispatch proposal taiyar kiye, kul {kg(total, lang)}. {listing}{more(new, 3, lang)}. Stock abhi nahi hata hai. Approve karne ke liye \"dispatch proposals approve karo\" bolein.")
    else:
        text = L(lang, "No new proposal was needed: nothing more can be matched right now.", "कोई नया प्रस्ताव नहीं बना: अभी और मिलान संभव नहीं।",
                 "Koi naya proposal nahi bana: abhi aur match possible nahi.")
        if existing:
            codes = ", ".join(p["code"] for p in existing[:5])
            text += " " + L(lang, f"{len(existing)} proposal(s) already await approval: {codes}.", f"{len(existing)} प्रस्ताव पहले से मंज़ूरी के लिए हैं: {codes}।",
                            f"{len(existing)} proposal pehle se approval ke liye hain: {codes}.")
    shown = new or existing
    resp.update(reply=text, view="dispatch", cards=_dispatch_cards(shown),
                table=dispatch_table(L(lang, "Draft dispatch proposals", "डिस्पैच प्रस्ताव", "Draft dispatch proposals"), shown, lang))
    suggest(resp, lang, *(["approve_dispatch", ("approve_one_dispatch", {"code": shown[0]["code"]})] if shown else ["shortage"]), "vehicles")


def present_dispatches(resp, cmd, data, lang):
    rows, counts = data["dispatches"], data["counts"]
    if not rows:
        text = L(lang, "No dispatch has been created yet. Say \"prepare dispatch proposals\" to draft them.",
                 "अभी कोई डिस्पैच नहीं बना है। प्रस्ताव के लिए \"डिस्पैच प्रस्ताव तैयार करो\" बोलें।",
                 "Abhi koi dispatch nahi bana hai. Proposal ke liye \"dispatch proposal prepare karo\" bolein.")
    elif len(rows) == 1:
        p = rows[0]
        v = p["vehicle"]["registration"] if p["vehicle"] else "-"
        text = L(lang, f"{p['code']} for {buyer(p['buyer'])}: {kg(p['quantity_kg'], lang)} {p['crop'].lower()}, {st(p['status'], lang)}, vehicle {v}, planned {day(p['planned_date'], lang)}.",
                 f"{p['code']}, {buyer(p['buyer'])}: {kg(p['quantity_kg'], lang)} {p['crop']}, {st(p['status'], lang)}, वाहन {v}, तारीख {day(p['planned_date'], lang)}।",
                 f"{p['code']} {buyer(p['buyer'])} ke liye: {kg(p['quantity_kg'], lang)} {p['crop'].lower()}, {st(p['status'], lang)}, vehicle {v}, date {day(p['planned_date'], lang)}.")
    else:
        split = ", ".join(f"{n} {st(s, lang)}" for s, n in counts.items())
        latest = "; ".join(f"{p['code']} {buyer(p['buyer'])} {st(p['status'], lang)}" for p in rows[:3])
        text = L(lang, f"{len(rows)} dispatch records: {split}. Latest: {latest}.", f"{len(rows)} डिस्पैच रिकॉर्ड: {split}। ताज़ा: {latest}।",
                 f"{len(rows)} dispatch record: {split}. Latest: {latest}.")
    resp.update(reply=text, view="dispatch", metrics=[metric(st(s, lang).capitalize(), n) for s, n in counts.items()],
                table=dispatch_table(L(lang, "Dispatch status", "डिस्पैच स्थिति", "Dispatch status"), rows, lang))
    sugg = []
    for status, key in (("proposed", "approve_one_dispatch"), ("approved", "transit"), ("in_transit", "delivered")):
        match = next((p for p in rows if p["status"] == status), None)
        if match:
            sugg.append((key, {"code": match["code"]}))
    suggest(resp, lang, *sugg, *([] if rows else ["propose"]), "orders")


def present_orders(resp, cmd, data, lang, names):
    rows = data["orders"]
    cname = lambda c: (names.get(c) if lang == "hi" else None) or c.lower()  # noqa: E731
    if not rows:
        text = L(lang, "No open buyer order matches this.", "ऐसा कोई खुला खरीदार ऑर्डर नहीं है।", "Aisa koi open buyer order nahi hai.")
    else:
        value = sum((o["remaining_kg"] or 0) * o["price_per_kg"] for o in rows)
        listing = "; ".join(f"{o['code']} {buyer(o['buyer'])}: {kg(o['quantity_kg'], lang)} {cname(o['crop'])} grade {o['min_grade']}, "
                            + L(lang, f"due {day(o['required_by'], lang)}", f"{day(o['required_by'], lang)} तक", f"{day(o['required_by'], lang)} tak") for o in rows[:3])
        if cmd.codes.get("ORD"):
            o = rows[0]
            text = listing + L(lang, f". Status {st(o['status'], lang)}, still to allocate {kg(o['remaining_kg'], lang)}.",
                               f"। स्थिति {st(o['status'], lang)}, आवंटन बाकी {kg(o['remaining_kg'], lang)}।",
                               f". Status {st(o['status'], lang)}, allocate karna baaki {kg(o['remaining_kg'], lang)}.")
        else:
            text = L(lang, f"{len(rows)} open buyer order(s), unallocated value {rs(value)}. {listing}{more(rows, 3, lang)}.",
                     f"{len(rows)} खुले खरीदार ऑर्डर, बाकी मूल्य {rs(value)}। {listing}{more(rows, 3, lang)}।",
                     f"{len(rows)} open buyer order, unallocated value {rs(value)}. {listing}{more(rows, 3, lang)}.")
    resp.update(reply=text, view="orders", metrics=[metric(L(lang, "Orders", "ऑर्डर", "Orders"), len(rows))],
                table=table(L(lang, "Buyer orders", "खरीदार ऑर्डर", "Buyer orders"), cols(lang, "code", "buyer", "crop", "grade", "qty", "rate", "due", "status"),
                            [[o["code"], buyer(o["buyer"]), cname(o["crop"]), f"{o['min_grade']}+", kg(o["quantity_kg"], lang), rs(o["price_per_kg"]),
                              day(o["required_by"], lang), st(o["status"], lang)] for o in rows]))
    suggest(resp, lang, "shortage", "propose", "dispatch_status")


def present_vehicles(resp, cmd, data, lang):
    vs = data["vehicles"]
    free = [v for v in vs if v["status"] == "available"]
    listing = ", ".join(f"{v['registration']} ({kg(v['capacity_kg'], lang)})" for v in free)
    text = L(lang, f"{len(free)} of {len(vs)} vehicles are available: {listing or 'none'}.", f"{len(vs)} में से {len(free)} गाड़ियां उपलब्ध: {listing or 'कोई नहीं'}।",
             f"{len(vs)} mein se {len(free)} gaadi available: {listing or 'koi nahi'}.")
    resp.update(reply=text, view="dispatch", metrics=[metric(L(lang, "Available", "उपलब्ध", "Available"), f"{len(free)}/{len(vs)}")],
                table=table(L(lang, "Vehicles", "वाहन", "Vehicles"), cols(lang, "vehicle", "type", "capacity", "driver", "status"),
                            [[v["registration"], v["vehicle_type"], kg(v["capacity_kg"], lang), v["driver_name"], st(v["status"], lang)] for v in vs]))
    suggest(resp, lang, "dispatch_status", "propose")


# ------------------------------------------------------------------ payments
def present_payments(resp, cmd, data, lang):
    t = data["totals"]
    p, a = t["pending"], t["approved"]
    n, amount = p["count"] + a["count"], round(p["amount"] + a["amount"], 2)
    farmers = data["farmers"]
    if not n:
        text = L(lang, "No farmer payment is pending.", "किसी किसान का भुगतान बाकी नहीं है।", "Kisi kisan ka payment pending nahi hai.")
    else:
        text = L(lang, f"{farmers} farmer(s) are still waiting for payment: {n} payment(s), {rs(amount)}. {p['count']} await approval ({rs(p['amount'])}) and {a['count']} are approved but not sent ({rs(a['amount'])}).",
                 f"{farmers} किसानों का भुगतान बाकी है: {n} भुगतान, {rs(amount)}। {p['count']} की मंज़ूरी बाकी ({rs(p['amount'])}) और {a['count']} मंज़ूर होकर भेजने बाकी ({rs(a['amount'])})।",
                 f"{farmers} kisano ka payment pending hai: {n} payment, {rs(amount)}. {p['count']} ka approval baaki ({rs(p['amount'])}) aur {a['count']} approved hokar bhejne baaki ({rs(a['amount'])}).")
    resp.update(reply=text, view="payments",
                metrics=[metric(L(lang, "Farmers waiting", "बाकी किसान", "Waiting kisan"), farmers, "warn" if farmers else "good"),
                         metric(L(lang, "Total unpaid", "कुल बाकी", "Total unpaid"), rs(amount)),
                         metric(L(lang, "Awaiting approval", "मंज़ूरी बाकी", "Approval baaki"), p["count"], "warn" if p["count"] else "default"),
                         metric(L(lang, "Ready to release", "भेजने के लिए तैयार", "Release ke liye ready"), a["count"], "info" if a["count"] else "default")],
                table=payment_table(L(lang, "Unpaid payments", "बाकी भुगतान", "Unpaid payments"), data["payments"], lang))
    first = next((x for x in data["payments"] if x["status"] == "pending"), None)
    ready = next((x for x in data["payments"] if x["status"] == "approved"), None)
    suggest(resp, lang, *([("approve_pay", {"code": first["code"]})] if first else []),
            *([("release_pay", {"code": ready["code"]})] if ready else []), "pay_report", "paid")


def present_payment_records(resp, cmd, data, lang):
    rows = data["payments"]
    if cmd.codes.get("PAY") and rows:
        p = rows[0]
        extra = ""
        if p["status"] == "paid":
            extra = L(lang, f", paid on {day(p['paid_at'], lang)}, reference {p['reference']}", f", {day(p['paid_at'], lang)} को भेजा, रेफ़रेंस {p['reference']}",
                      f", {day(p['paid_at'], lang)} ko paid, reference {p['reference']}")
        elif p["status"] == "approved":
            extra = L(lang, f", approved by {p['approved_by']}, not yet sent", f", {p['approved_by']} ने मंज़ूर किया, भेजना बाकी", f", {p['approved_by']} ne approve kiya, bhejna baaki")
        text = L(lang, f"{p['code']}: {who(p, lang)}, {rs(p['amount'])} for {kg(p['quantity_kg'], lang)} {crop(p, lang)}, {st(p['status'], lang)}{extra}.",
                 f"{p['code']}: {who(p, lang)}, {kg(p['quantity_kg'], lang)} {crop(p, lang)} के {rs(p['amount'])}, {st(p['status'], lang)}{extra}।",
                 f"{p['code']}: {who(p, lang)}, {kg(p['quantity_kg'], lang)} {crop(p, lang)} ke {rs(p['amount'])}, {st(p['status'], lang)}{extra}.")
    elif not rows:
        text = L(lang, f"No paid transaction is recorded {period(cmd, lang)}.", f"{period(cmd, lang)} कोई भुगतान लेनदेन दर्ज नहीं है।",
                 f"{cap(period(cmd, lang))} koi paid transaction record nahi hai.")
    else:
        listing = "; ".join(f"{p['code']} {who(p, lang)} {rs(p['amount'])}" for p in rows[:3])
        text = L(lang, f"{len(rows)} paid transaction(s) {period(cmd, lang)}, total {rs(data['amount'])}. Latest: {listing}. Payments are simulated in this prototype.",
                 f"{period(cmd, lang)} {len(rows)} भुगतान लेनदेन, कुल {rs(data['amount'])}। ताज़ा: {listing}। इस प्रोटोटाइप में भुगतान सांकेतिक हैं।",
                 f"{len(rows)} paid transaction {period(cmd, lang)}, total {rs(data['amount'])}. Latest: {listing}. Is prototype mein payment simulated hain.")
    resp.update(reply=text, view="payments", table=payment_table(L(lang, "Transactions", "लेनदेन", "Transactions"), rows, lang),
                metrics=[metric(L(lang, "Records", "रिकॉर्ड", "Records"), len(rows)), metric(L(lang, "Amount", "राशि", "Amount"), rs(data["amount"]))])
    sugg = []
    if len(rows) == 1 and rows[0]["status"] != "paid":
        sugg.append(("approve_pay" if rows[0]["status"] == "pending" else "release_pay", {"code": rows[0]["code"]}))
    suggest(resp, lang, *sugg, "pending_pay", "pay_report")


# ------------------------------------------------------------------ reports (downloadable)
def _report(title: str, stem: str, tbl: dict | None, columns: list) -> dict:
    return {"title": title, "filename": f"{stem}-{today().isoformat()}.csv",
            "columns": tbl["columns"] if tbl else columns, "rows": tbl["rows"] if tbl else []}


def present_report_collection(resp, cmd, data, lang, crop_name=""):
    present_collections(resp, cmd, data, lang, crop_name)
    title = L(lang, f"Collection report ({period(cmd, lang)})", f"कलेक्शन रिपोर्ट ({period(cmd, lang)})", f"Collection report ({period(cmd, lang)})")
    resp["report"] = _report(title, "collection-report", resp["table"], cols(lang, "code", "date", "farmer", "crop", "qty", "grade", "status"))
    resp["view"] = "reports"
    resp["reply"] = L(lang, "Collection report is ready. ", "कलेक्शन रिपोर्ट तैयार है। ", "Collection report taiyar hai. ") + resp["reply"]


def present_report_inventory(resp, cmd, data, lang, names, crop_name=""):
    present_inventory(resp, cmd, data, lang, names, crop_name)
    title = L(lang, "Inventory summary", "इन्वेंटरी सारांश", "Inventory summary")
    resp["report"] = _report(title, "inventory-summary", resp["table"], cols(lang, "crop", "grade", "available", "held"))
    resp["view"] = "reports"
    resp["reply"] = L(lang, "Inventory summary is ready. ", "स्टॉक रिपोर्ट तैयार है। ", "Stock report taiyar hai. ") + resp["reply"]


def present_report_payments(resp, cmd, data, lang):
    present_payments(resp, cmd, data, lang)
    title = L(lang, "Pending payment report", "बाकी भुगतान रिपोर्ट", "Pending payment report")
    resp["report"] = _report(title, "pending-payments", resp["table"], cols(lang, "code", "farmer", "crop", "qty", "amount", "status", "date", "ref"))
    resp["view"] = "reports"
    resp["reply"] = L(lang, "Pending payment report is ready. ", "बाकी भुगतान रिपोर्ट तैयार है। ", "Pending payment report taiyar hai. ") + resp["reply"]


def present_daily_report(resp, cmd, data, lang):
    c = data["collections"]
    d = day(data["date"], lang)
    n_orders, n_disp, pay, miss = len(data["pending_orders"]), len(data["dispatches"]), data["pending_payments"]["total_amount"], len(data["missing_records"])
    text = L(lang, f"Daily report for {d}: {c['count']} collection(s), {kg(c['total_declared_kg'], lang)}. {n_orders} open buyer order(s), {n_disp} active dispatch(es), {rs(pay)} payments pending, {miss} record(s) needing attention.",
             f"{d} की रिपोर्ट: {c['count']} कलेक्शन, {kg(c['total_declared_kg'], lang)}। {n_orders} खुले ऑर्डर, {n_disp} सक्रिय डिस्पैच, {rs(pay)} भुगतान बाकी, {miss} रिकॉर्ड पर ध्यान चाहिए।",
             f"{d} ki daily report: {c['count']} collection, {kg(c['total_declared_kg'], lang)}. {n_orders} open order, {n_disp} active dispatch, {rs(pay)} payment baaki, {miss} record par dhyan chahiye.")
    sec = lambda en, hi: hi if lang == "hi" else en  # noqa: E731
    rows = [[sec("Collection", "कलेक्शन"), r["farmer_code"], r["farmer"], kg(r["declared_kg"], lang)] for r in c["by_farmer"]]
    rows += [[sec("Stock", "स्टॉक"), f"{s['crop']} {s['grade']}", sec("available", "उपलब्ध"), kg(s["available_kg"], lang)] for s in data["inventory"]]
    rows += [[sec("Buyer order", "ऑर्डर"), o["code"], f"{buyer(o['buyer'])} · {o['crop']} {o['min_grade']}+", kg(o["remaining_kg"], lang)] for o in data["pending_orders"]]
    rows += [[sec("Dispatch", "डिस्पैच"), x["code"], f"{buyer(x['buyer'])} · {st(x['status'], lang)}", kg(x["quantity_kg"], lang)] for x in data["dispatches"]]
    rows += [[sec("Payment due", "बाकी भुगतान"), p["code"], f"{p['farmer']} · {st(p['status'], lang)}", rs(p["amount"])] for p in data["pending_payments"]["items"]]
    rows += [[sec("Attention", "ध्यान दें"), x["ref"], x["detail"], "-"] for x in data["missing_records"]]
    tbl = table(L(lang, "Daily report", "दैनिक रिपोर्ट", "Daily report"),
                [sec("Section", "भाग"), col(lang, "ref"), col(lang, "detail"), sec("Quantity / amount", "मात्रा / राशि")], rows)
    resp.update(reply=text, view="reports", table=tbl, report=_report(f"{tbl['title']} · {d}" if tbl else d, "daily-report", tbl, []),
                metrics=[metric(L(lang, "Collected today", "आज जमा", "Aaj collection"), kg(c["total_declared_kg"], lang)),
                         metric(L(lang, "Open orders", "खुले ऑर्डर", "Open orders"), n_orders), metric(L(lang, "Payments due", "बाकी भुगतान", "Payments due"), rs(pay), "warn" if pay else "good"),
                         metric(L(lang, "Needs attention", "ध्यान चाहिए", "Attention"), miss, "warn" if miss else "good")],
                cards=[{"icon": "alert", "title": x["ref"], "subtitle": x["detail"], "tone": "warn"} for x in data["missing_records"][:4]])
    suggest(resp, lang, "collection_report", "stock_report", "pay_report")


# ------------------------------------------------------------------ work queue
def present_pending_work(resp, cmd, data, lang):
    o = data
    r = o["pickup_requests"] + o["input_requests"] + o["machinery_requests"] + o["crop_issues"] + o["messages"]
    text = L(lang, f"Pending: {o['awaiting_weighment']} weighment(s), {o['awaiting_acceptance']} acceptance(s), {o['dispatch_approvals']} dispatch approval(s), {o['payments_pending']} payment(s) to approve, {o['payments_to_release']} to release, and {r} new farmer request(s).",
             f"बाकी काम: {o['awaiting_weighment']} तौल, {o['awaiting_acceptance']} स्वीकृति, {o['dispatch_approvals']} डिस्पैच मंज़ूरी, {o['payments_pending']} भुगतान मंज़ूरी, {o['payments_to_release']} भुगतान भेजने, और {r} किसान अनुरोध।",
             f"Pending kaam: {o['awaiting_weighment']} taul, {o['awaiting_acceptance']} acceptance, {o['dispatch_approvals']} dispatch approval, {o['payments_pending']} payment approval, {o['payments_to_release']} release, aur {r} kisan request.")
    items = [("Weighments", "तौल", o["awaiting_weighment"]), ("Acceptances", "स्वीकृति", o["awaiting_acceptance"]),
             ("Dispatch approvals", "डिस्पैच मंज़ूरी", o["dispatch_approvals"]), ("Payments to approve", "भुगतान मंज़ूरी", o["payments_pending"]),
             ("Payments to release", "भुगतान भेजना", o["payments_to_release"]), ("Farmer requests", "किसान अनुरोध", r)]
    resp.update(reply=text, view="overview", metrics=[metric(hi if lang == "hi" else en, n, "warn" if n else "good") for en, hi, n in items])
    suggest(resp, lang, "grading", "pending_pay", "requests")


def present_requests(resp, cmd, data, lang):
    rows = data["requests"]
    kinds = {"pickup": ("pickup", "उठाव", "pickup"), "input": ("input order", "इनपुट ऑर्डर", "input order"),
             "booking": ("machinery booking", "मशीन बुकिंग", "machine booking"), "issue": ("crop issue", "फसल समस्या", "fasal samasya"),
             "message": ("message", "संदेश", "message")}
    k = lambda r: kinds[r["kind"]][LANGS.index(lang)]  # noqa: E731
    if not rows:
        text = L(lang, "No farmer request is open.", "कोई किसान अनुरोध खुला नहीं है।", "Koi farmer request open nahi hai.")
    else:
        listing = "; ".join(f"{r['code']} {who(r, lang)}: {k(r)}, {r['detail'][:40]}" for r in rows[:3])
        text = L(lang, f"{len(rows)} open farmer request(s). {listing}{more(rows, 3, lang)}.", f"{len(rows)} किसान अनुरोध खुले हैं। {listing}{more(rows, 3, lang)}।",
                 f"{len(rows)} farmer request open hain. {listing}{more(rows, 3, lang)}.")
    resp.update(reply=text, view="requests", metrics=[metric(L(lang, "Open requests", "खुले अनुरोध", "Open requests"), len(rows))],
                table=table(L(lang, "Farmer requests", "किसान अनुरोध", "Farmer requests"), cols(lang, "code", "type", "farmer", "village", "detail", "status"),
                            [[r["code"], k(r), who(r, lang), village(r["village"], lang), r["detail"], st(r["status"], lang)] for r in rows]))
    suggest(resp, lang, "pending_work", "dispatch_status")


# ------------------------------------------------------------------ conversation
PAGE_NAMES = {"overview": ("overview", "ओवरव्यू", "overview"), "voice": ("voice desk", "वॉइस डेस्क", "voice desk"),
              "collections": ("collections", "कलेक्शन", "collections"), "farmers": ("farmers", "किसान", "farmers"),
              "inventory": ("inventory", "स्टॉक", "inventory"), "orders": ("buyer orders", "खरीदार ऑर्डर", "buyer orders"),
              "dispatch": ("dispatch", "डिस्पैच", "dispatch"), "payments": ("payments", "भुगतान", "payments"),
              "requests": ("farmer requests", "किसान अनुरोध", "farmer requests"), "reports": ("reports", "रिपोर्ट", "reports")}

HELP_SUGGEST = ("collections_today", "pending_pay", "stock", "orders")


def help_text(lang):
    return L(lang, "You can ask about farmers, collections, grading, stock, buyer orders, dispatch, payments and reports, or tell me to approve a payment or dispatch. For example: \"How many farmers are waiting for payment?\"",
             "आप किसान, कलेक्शन, ग्रेडिंग, स्टॉक, खरीदार ऑर्डर, डिस्पैच, भुगतान और रिपोर्ट के बारे में पूछ सकते हैं, या भुगतान और डिस्पैच मंज़ूर करवा सकते हैं। जैसे: \"कितने किसानों का भुगतान बाकी है?\"",
             "Aap farmers, collection, grading, stock, buyer orders, dispatch, payment aur report ke baare mein pooch sakte hain, ya payment aur dispatch approve karwa sakte hain. Jaise: \"Kitne farmers ka payment pending hai?\"")


# ------------------------------------------------------------------ confirmation prompts & results
def confirm_hint(lang):
    return L(lang, "Say \"confirm\" to proceed, or \"cancel\".", "आगे बढ़ने के लिए \"कन्फर्म\" बोलें, या \"रद्द करो\"।",
             "Aage badhne ke liye \"confirm\" bolein, ya \"cancel\".")


def _item_line(action: str, i: dict, lang: str) -> str:
    if action.startswith("payment"):
        return f"{i['ref']} · {who(i, lang)} · {rs(i['amount'])}"
    if action.startswith("dispatch"):
        return f"{i['ref']} · {buyer(i['buyer'])} · {kg(i['quantity_kg'], lang)} {crop(i, lang)} {i['grade']} · {i['vehicle'] or '-'}"
    if action.startswith("collection"):
        return f"{i['ref']} · {who(i, lang)} · {kg(i['quantity_kg'], lang)} {crop(i, lang)}" + (f" · grade {i['grade']}" if i.get("grade") else "")
    return f"{i['ref']} · {who(i, lang)} · {i['detail']}"


def describe(pa: dict, lang: str) -> dict:
    """What will change, in words. Returns {title, tag, effect, lines, prompt} for the confirm panel and speech."""
    a, p = pa["action_type"], pa["payload"]
    if a == "create_collection":
        name = p["farmer_name"]
        c = (p["crop_hi"] if lang == "hi" else p["crop"].lower())
        title = L(lang, "Record a collection", "कलेक्शन दर्ज करना", "Collection record karna")
        effect = L(lang, f"This saves a new collection of {kg(p['quantity_kg'], lang)} {c} from {name} ({p['farmer_code']}, {p['village']}) dated {day(p['collection_date'], lang)}. It will still need weighment.",
                   f"{name} ({p['farmer_code']}, {p['village']}) से {kg(p['quantity_kg'], lang)} {c}, तारीख {day(p['collection_date'], lang)}, नया कलेक्शन दर्ज होगा। तौल बाद में होगी।",
                   f"{name} ({p['farmer_code']}, {p['village']}) se {kg(p['quantity_kg'], lang)} {c}, date {day(p['collection_date'], lang)}, naya collection darj hoga. Taul baad mein hogi.")
        return {"title": title, "tag": kg(p["quantity_kg"], lang), "effect": effect, "lines": [f"{name} · {c} · {kg(p['quantity_kg'], lang)}"]}

    items = p["items"]
    n = len(items)
    lines = [_item_line(a, i, lang) for i in items]
    listing = "; ".join(lines[:3]).replace(" · ", ", ") + more(lines, 3, lang)
    if a in ("payment_approve", "payment_release"):
        total = rs(p["total"])
        if a == "payment_approve":
            title, effect = (L(lang, "Approve payment", "भुगतान मंज़ूरी", "Payment approval"),
                             L(lang, f"You are about to approve {n} payment(s) totalling {total}: {listing}. They will be marked approved and the farmers notified. No money is sent yet.",
                               f"{n} भुगतान, कुल {total}, मंज़ूर होंगे: {listing}। किसानों को सूचना जाएगी। अभी पैसा नहीं भेजा जाएगा।",
                               f"{n} payment, total {total}, approve honge: {listing}. Kisano ko notification jayega. Abhi paisa nahi bheja jayega."))
        else:
            title, effect = (L(lang, "Release payment", "भुगतान भेजना", "Payment release"),
                             L(lang, f"You are about to release {n} approved payment(s) totalling {total}: {listing}. They will be marked paid with a demo reference (simulated, no real bank transfer) and the farmers notified.",
                               f"{n} मंज़ूर भुगतान, कुल {total}, भेजे जाएंगे: {listing}। इन्हें डेमो रेफ़रेंस के साथ भुगतान-हुआ मार्क किया जाएगा (असली बैंक ट्रांसफर नहीं) और किसानों को सूचना जाएगी।",
                               f"{n} approved payment, total {total}, release honge: {listing}. Demo reference ke saath paid mark honge (asli bank transfer nahi) aur kisano ko notification jayega."))
        return {"title": title, "tag": total, "effect": effect, "lines": lines}
    if a.startswith("dispatch"):
        total = kg(p["total_kg"], lang)
        op = a.split("_", 1)[1]
        title = {"approve": L(lang, "Approve dispatch", "डिस्पैच मंज़ूरी", "Dispatch approval"), "reject": L(lang, "Reject dispatch proposal", "डिस्पैच प्रस्ताव रद्द करना", "Dispatch proposal reject karna"),
                 "in_transit": L(lang, "Mark in transit", "रवाना मार्क करना", "In transit mark karna"), "delivered": L(lang, "Mark delivered", "डिलीवर मार्क करना", "Delivered mark karna")}[op]
        effect = {
            "approve": L(lang, f"Approve {n} dispatch(es), {total}: {listing}. Stock will be deducted, vehicles assigned and the buyer orders updated.",
                         f"{n} डिस्पैच, {total}, मंज़ूर होंगे: {listing}। स्टॉक घटेगा, गाड़ी लगेगी और ऑर्डर अपडेट होंगे।",
                         f"{n} dispatch, {total}, approve honge: {listing}. Stock ghatega, gaadi assign hogi aur orders update honge."),
            "reject": L(lang, f"Reject {n} draft proposal(s): {listing}. Held stock is freed.", f"{n} प्रस्ताव रद्द होंगे: {listing}। रोका हुआ स्टॉक खुल जाएगा।",
                        f"{n} proposal reject honge: {listing}. Held stock free ho jayega."),
            "in_transit": L(lang, f"Mark in transit: {listing}.", f"रवाना मार्क होगा: {listing}।", f"In transit mark hoga: {listing}."),
            "delivered": L(lang, f"Mark delivered: {listing}.", f"डिलीवर मार्क होगा: {listing}।", f"Delivered mark hoga: {listing}."),
        }[op]
        skipped = p.get("skipped") or []
        if skipped:
            s = "; ".join(f"{x['ref']} ({x['reason']})" for x in skipped)
            effect += " " + L(lang, f"Not included: {s}.", f"शामिल नहीं: {s}।", f"Include nahi: {s}.")
        return {"title": title, "tag": total, "effect": effect, "lines": lines}
    if a == "collection_weigh":
        i = items[0]
        c = crop(i, lang)
        effect = L(lang, f"{i['ref']}, {who(i, lang)}, {c}: weighed {kg(i['quantity_kg'], lang)} against {kg(i['declared_kg'], lang)} declared, moisture {num(i['moisture_pct'])}%, foreign matter {num(i['foreign_matter_pct'])}%. That is grade {i['grade']} at {rs(i['rate_per_kg'])} per kg, value {rs(i['amount'])}.",
                   f"{i['ref']}, {who(i, lang)}, {c}: तौल {kg(i['quantity_kg'], lang)} (बताया {kg(i['declared_kg'], lang)}), नमी {num(i['moisture_pct'])}%, कचरा {num(i['foreign_matter_pct'])}%। ग्रेड {i['grade']}, दर {rs(i['rate_per_kg'])} प्रति किलो, मूल्य {rs(i['amount'])}।",
                   f"{i['ref']}, {who(i, lang)}, {c}: taul {kg(i['quantity_kg'], lang)} (declared {kg(i['declared_kg'], lang)}), moisture {num(i['moisture_pct'])}%, kachra {num(i['foreign_matter_pct'])}%. Grade {i['grade']}, rate {rs(i['rate_per_kg'])} per kg, value {rs(i['amount'])}.")
        effect += " " + (L(lang, "It will be saved, accepted into stock and a pending payment created.", "यह सेव होगा, स्टॉक में स्वीकार होगा और भुगतान बनेगा।",
                           "Yeh save hoga, stock mein accept hoga aur pending payment banega.") if p.get("accept") else
                         L(lang, "It will be saved. Stock changes only after you accept it.", "यह सेव होगा। स्टॉक स्वीकार करने के बाद ही बदलेगा।",
                           "Yeh save hoga. Stock accept karne ke baad hi badlega."))
        return {"title": L(lang, "Save weighment", "तौल सेव करना", "Weighment save karna"), "tag": f"Grade {i['grade']}", "effect": effect, "lines": lines}
    if a == "collection_accept":
        effect = L(lang, f"Accept {n} collection(s): {listing}. The weighed quantity is added to stock and a pending payment of {rs(sum(i['amount'] for i in items))} is created.",
                   f"{n} कलेक्शन स्वीकार होंगे: {listing}। तौली मात्रा स्टॉक में जुड़ेगी और {rs(sum(i['amount'] for i in items))} का भुगतान बनेगा।",
                   f"{n} collection accept honge: {listing}. Tauli hui quantity stock mein judegi aur {rs(sum(i['amount'] for i in items))} ka pending payment banega.")
        return {"title": L(lang, "Accept collection", "कलेक्शन स्वीकार करना", "Collection accept karna"), "tag": items[0]["ref"], "effect": effect, "lines": lines}
    if a == "collection_reject":
        effect = L(lang, f"Reject {listing}. Reason: {p['reason']}. The farmer will be notified.", f"{listing} अस्वीकार होगा। कारण: {p['reason']}। किसान को सूचना जाएगी।",
                   f"{listing} reject hoga. Reason: {p['reason']}. Kisan ko notification jayega.")
        return {"title": L(lang, "Reject collection", "कलेक्शन अस्वीकार करना", "Collection reject karna"), "tag": items[0]["ref"], "effect": effect, "lines": lines}
    i = items[0]
    target = st(p["status"] or "collected", lang)
    effect = L(lang, f"{i['ref']}, {who(i, lang)}, {i['detail']}: change from {st(i['from_status'], lang)} to {target}. The farmer sees this in their app.",
               f"{i['ref']}, {who(i, lang)}, {i['detail']}: स्थिति {st(i['from_status'], lang)} से {target} होगी। किसान को ऐप में दिखेगा।",
               f"{i['ref']}, {who(i, lang)}, {i['detail']}: status {st(i['from_status'], lang)} se {target} hoga. Kisan ko app mein dikhega.")
    return {"title": L(lang, "Update farmer request", "किसान अनुरोध अपडेट", "Farmer request update"), "tag": i["ref"], "effect": effect, "lines": lines}


def execution_reply(action: str, payload: dict, execution: dict, lang: str) -> str:
    """Reports exactly what the backend did. `execution` = {ok, succeeded:[{ref,note}], failed:[{ref,error}]}."""
    ok, bad = execution["succeeded"], execution["failed"]
    done = "; ".join(f"{x['ref']}" + (f" ({x['note']})" if x.get("note") else "") for x in ok[:5]) + more(ok, 5, lang)
    errors = "; ".join(f"{x['ref']}: {x['error']}" for x in bad[:4]) + more(bad, 4, lang)
    # the result box on screen lists every item; there is no table behind a confirmation reply
    done, errors = (t.replace(" more in the table", " more on screen").replace(" तालिका में", " और स्क्रीन पर").replace(" table mein", " screen par") for t in (done, errors))
    if not ok:
        return L(lang, f"The action failed, nothing was changed. {errors}.", f"काम नहीं हुआ, कुछ भी नहीं बदला। {errors}।", f"Action fail ho gaya, kuch nahi badla. {errors}.")
    verb = {
        "create_collection": ("Collection saved", "कलेक्शन दर्ज हो गया", "Collection save ho gaya"),
        "payment_approve": ("Payment approved", "भुगतान मंज़ूर हो गया", "Payment approve ho gaya"),
        "payment_release": ("Payment released and marked paid", "भुगतान भेजा गया", "Payment release ho gaya"),
        "dispatch_approve": ("Dispatch approved", "डिस्पैच मंज़ूर हो गया", "Dispatch approve ho gaya"),
        "dispatch_reject": ("Proposal rejected", "प्रस्ताव रद्द हो गया", "Proposal reject ho gaya"),
        "dispatch_in_transit": ("Marked in transit", "रवाना मार्क हो गया", "In transit mark ho gaya"),
        "dispatch_delivered": ("Marked delivered", "डिलीवर मार्क हो गया", "Delivered mark ho gaya"),
        "collection_weigh": ("Weighment saved", "तौल सेव हो गई", "Weighment save ho gaya"),
        "collection_accept": ("Collection accepted into stock", "कलेक्शन स्टॉक में स्वीकार हो गया", "Collection stock mein accept ho gaya"),
        "collection_reject": ("Collection rejected", "कलेक्शन अस्वीकार हो गया", "Collection reject ho gaya"),
    }.get(action, ("Request updated", "अनुरोध अपडेट हो गया", "Request update ho gaya"))[LANGS.index(lang)]
    total = ""
    if action.startswith("payment"):
        total = ", " + rs(sum(x["amount"] for x in ok))
    if bad:
        return L(lang, f"Only partly done. {verb}: {done}{total}. Failed: {errors}.", f"काम आंशिक हुआ। {verb}: {done}{total}। नहीं हुआ: {errors}।",
                 f"Kaam partly hua. {verb}: {done}{total}. Fail: {errors}.")
    return L(lang, f"{verb}: {done}{total}.", f"{verb}: {done}{total}।", f"{verb}: {done}{total}.")


def speakable(text: str, lang: str) -> str:
    """Cleans a reply for text-to-speech: codes as short numbers, no symbols."""
    t = text.replace("(Demo)", "").replace("DEMO-UTR-", "UTR ")
    t = re.sub(r"\b(PAY|DSP|ORD|COL|INP|MCH|HRV|F)-0*(\d+)", r"\1 \2", t)
    t = re.sub(r"₹\s?([\d,]*\d(?:\.\d+)?)", lambda m: f"{m.group(1)} " + ("रुपये" if lang == "hi" else "rupees" if lang == "en" else "rupaye"), t)
    if lang != "hi":
        t = re.sub(r"\bkg\b", "kilo" if lang == "hinglish" else "kilograms", t)
    t = t.replace(" · ", ", ").replace("≥", "").replace("+ ", " ").replace('"', "")
    return re.sub(r"\s+", " ", t).strip()
