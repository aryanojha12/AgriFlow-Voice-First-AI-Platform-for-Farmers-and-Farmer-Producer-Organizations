"""Demo data for the farmer-side features. All rows are fictional and flagged is_demo where the model has it."""
import random
from datetime import date, timedelta

from sqlalchemy.orm import Session

from .models import (Announcement, CollectionSchedule, CropIssue, CropRecord, Equipment, FarmPlot, FpoMessage,
                     Harvest, InputOrder, InputProduct, MachineryBooking, MarketPrice, Reminder)

VILLAGE_POINTS = {
    "Ichhawar": "Panchayat Bhawan, Ichhawar",
    "Ashta": "FPO Collection Centre, Ashta Mandi Road",
    "Budhni": "Govt. School Ground, Budhni",
    "Nasrullaganj": "Krishi Upaj Shed, Nasrullaganj",
}

# Rs per quintal: (base modal, daily wobble)
PRICE_BASE = {"soybean": (4650, 60), "wheat": (2620, 25), "chana": (5800, 70), "maize": (2150, 30),
              "mustard": (6250, 80), "onion": (1750, 90)}
MARKETS = ["Sehore Mandi", "Ashta Mandi", "Bhopal (Karond) Mandi"]


def seed_farmer_side(db: Session, crops: dict, farmers: list, d0: date) -> None:
    rng = random.Random(7)
    c = crops

    # ---- plots & crop records for every farmer (season-consistent: kharif soybean harvested, rabi sown)
    for f in farmers:
        p1 = FarmPlot(farmer_id=f.id, name="Ghar wala khet", area_acres=round(f.land_acres * 0.6, 1),
                      irrigation=rng.choice(["borewell", "well", "canal"]), soil_type="Black (kali)")
        p2 = FarmPlot(farmer_id=f.id, name="Nadi wala khet", area_acres=round(f.land_acres * 0.4, 1),
                      irrigation="rainfed", soil_type="Black (kali)")
        db.add_all([p1, p2])
        db.flush()
        if "soybean" in f.primary_crops:
            db.add(CropRecord(farmer_id=f.id, plot_id=p1.id, crop_id=c["soybean"].id, season="kharif", year=d0.year,
                              area_acres=p1.area_acres, sowing_date=date(d0.year, 6, 28),
                              expected_harvest_date=date(d0.year, 10, 20), status="harvested"))
        rabi = next((x for x in f.primary_crops if x in ("wheat", "chana", "mustard")), None)
        if rabi:
            db.add(CropRecord(farmer_id=f.id, plot_id=p1.id, crop_id=c[rabi].id, season="rabi", year=d0.year,
                              area_acres=p1.area_acres, sowing_date=d0 - timedelta(days=rng.randint(14, 24)),
                              expected_harvest_date=d0 + timedelta(days=rng.randint(100, 120)), status="growing"))

    # ---- reminders for the main demo farmer
    f1 = farmers[0]
    for days, kind, title, crop in [(1, "irrigation", "First irrigation in wheat (CRI stage)", "wheat"),
                                    (3, "meeting", "FPO member meeting at Panchayat Bhawan", None),
                                    (6, "fertilizer", "Second urea dose in wheat", "wheat")]:
        db.add(Reminder(farmer_id=f1.id, kind=kind, title=title, due_date=d0 + timedelta(days=days),
                        crop_id=c[crop].id if crop else None))

    # ---- collection schedules: two upcoming pickups per village
    for i, (village, point) in enumerate(VILLAGE_POINTS.items()):
        for k, offset in enumerate((1 + i % 2, 4 + i % 3)):
            db.add(CollectionSchedule(village=village, scheduled_date=d0 + timedelta(days=offset),
                                      time_window=["8:00-11:00 AM", "2:00-5:00 PM"][k % 2], location=point,
                                      crops=["soybean", "wheat"] if k == 0 else ["soybean", "chana", "maize"],
                                      vehicle=["MP37-G-2045", "MP37-H-3310"][k % 2]))
    db.flush()

    # ---- harvests: a few available / requested ones
    for i, (f, crop, qty, days, status) in enumerate([(farmers[0], "soybean", 300, 2, "available"),
                                                      (farmers[1], "soybean", 180, 1, "collection_requested"),
                                                      (farmers[3], "wheat", 250, 3, "available"),
                                                      (farmers[9], "soybean", 220, 1, "available")], start=1):
        db.add(Harvest(code=f"HRV-{i:04d}", farmer_id=f.id, crop_id=c[crop].id,
                       quantity_kg=qty, harvest_date=d0 - timedelta(days=days), status=status, source="form",
                       needs_transport=status != "available",
                       preferred_date=d0 + timedelta(days=1) if status != "available" else None))
    db.flush()

    # ---- indicative market prices, last 7 days
    for code, (base, wob) in PRICE_BASE.items():
        drift = rng.choice([-1, 1]) * rng.randint(0, 3) * wob / 2
        for back in range(6, -1, -1):
            day = d0 - timedelta(days=back)
            for m_i, market in enumerate(MARKETS):
                modal = round(base + drift * (6 - back) / 6 + rng.uniform(-wob, wob) + m_i * wob / 3, -1)
                db.add(MarketPrice(crop_id=c[code].id, market=market, price_date=day,
                                   min_price=round(modal - rng.uniform(1.5, 3) * wob, -1),
                                   max_price=round(modal + rng.uniform(1, 2.5) * wob, -1), modal_price=modal))

    # ---- FPO announcements / opportunities / advisories
    A = Announcement
    db.add_all([
        A(kind="meeting", title="FPO member meeting: kharif payments and rabi inputs",
          title_hi="FPO सदस्य बैठक: खरीफ भुगतान और रबी इनपुट", body="All members please attend. Bring your member ID.",
          body_hi="सभी सदस्य आएं। अपना सदस्य ID साथ लाएं।", event_date=d0 + timedelta(days=3),
          location="Panchayat Bhawan, Ichhawar", created_at=_dt(d0, -2)),
        A(kind="opportunity", title="Selling opportunity: grade A soybean wanted at Rs 5,750/qtl",
          title_hi="बेचने का मौका: ग्रेड A सोयाबीन ₹5,750/क्विंटल पर चाहिए",
          body="A processor has asked the FPO for 700 kg grade A soybean this week. Dry and clean produce gets grade A.",
          body_hi="एक प्रोसेसर ने इस हफ्ते 700 किलो ग्रेड A सोयाबीन मांगा है। सूखी, साफ उपज को ग्रेड A मिलता है।",
          crop_id=c["soybean"].id, created_at=_dt(d0, -1)),
        A(kind="buyer_update", title="Buyer update: wheat procurement opens next week",
          title_hi="खरीदार अपडेट: गेहूं की खरीद अगले हफ्ते से", body="Bhopal traders will buy grade B and above wheat through the FPO.",
          body_hi="भोपाल के व्यापारी FPO के माध्यम से ग्रेड B और ऊपर का गेहूं खरीदेंगे।", crop_id=c["wheat"].id,
          created_at=_dt(d0, -3)),
        A(kind="advisory", title="Advisory: watch for yellow rust in early-sown wheat",
          title_hi="सलाह: जल्दी बोए गेहूं में पीला रतुआ देखें",
          body="Cool, humid nights favour rust. Check leaves weekly and report stripes with a photo.",
          body_hi="ठंडी, नम रातों में रतुआ बढ़ता है। हर हफ्ते पत्तियां देखें और धारियां दिखें तो फोटो भेजें।",
          crop_id=c["wheat"].id, created_at=_dt(d0, -1)),
        A(kind="advisory", title="Advisory: dry soybean below 10% moisture before selling",
          title_hi="सलाह: बेचने से पहले सोयाबीन 10% नमी से कम सुखाएं",
          body="Grade A needs moisture at or below 10%. Dry 2-3 days on tarpaulin.",
          body_hi="ग्रेड A के लिए नमी 10% या कम चाहिए। तिरपाल पर 2-3 दिन सुखाएं।", crop_id=c["soybean"].id,
          created_at=_dt(d0, -4)),
        A(kind="announcement", title="Urea and DAP stock available at FPO store",
          title_hi="FPO स्टोर पर यूरिया और DAP उपलब्ध", body="Order through the app; pick up from the Ashta centre.",
          body_hi="ऐप से ऑर्डर करें; आष्टा केंद्र से लें।", created_at=_dt(d0, -2)),
    ])

    # ---- input catalogue
    products = [
        InputProduct(name="Wheat seed HI-8759 (Pusa Tejas)", name_hi="गेहूं बीज HI-8759 (पूसा तेजस)", category="seed",
                     aliases=["gehun beej", "wheat seed", "गेहूं बीज", "beej", "seed", "बीज"], unit="bag (40 kg)", price=1800, stock=60),
        InputProduct(name="Chana seed JG-14", name_hi="चना बीज JG-14", category="seed",
                     aliases=["chana beej", "gram seed", "चना बीज"], unit="bag (30 kg)", price=2700, stock=25),
        InputProduct(name="Urea (45 kg)", name_hi="यूरिया (45 किलो)", category="fertilizer",
                     aliases=["urea", "यूरिया", "uriya"], unit="bag", price=267, stock=200),
        InputProduct(name="DAP (50 kg)", name_hi="डीएपी (50 किलो)", category="fertilizer",
                     aliases=["dap", "डीएपी", "डी ए पी"], unit="bag", price=1350, stock=120),
        InputProduct(name="Zinc sulphate (10 kg)", name_hi="ज़िंक सल्फेट (10 किलो)", category="fertilizer",
                     aliases=["zinc", "जिंक", "ज़िंक"], unit="bag", price=550, stock=40),
        InputProduct(name="Neem oil 1500 ppm (1 L)", name_hi="नीम तेल (1 लीटर)", category="pesticide",
                     aliases=["neem", "नीम"], unit="litre", price=420, stock=35),
        InputProduct(name="Pheromone trap kit", name_hi="फेरोमोन ट्रैप किट", category="other",
                     aliases=["trap", "ट्रैप", "pheromone"], unit="kit", price=180, stock=0),
    ]
    db.add_all(products)
    equipment = [
        Equipment(name="Tractor with rotavator", name_hi="ट्रैक्टर रोटावेटर के साथ", aliases=["tractor", "rotavator", "ट्रैक्टर", "रोटावेटर"],
                  rate=900, rate_unit="hour", units=2),
        Equipment(name="Seed drill", name_hi="सीड ड्रिल", aliases=["seed drill", "drill", "सीड ड्रिल", "बुवाई मशीन"], rate=700, rate_unit="acre", units=1),
        Equipment(name="Power sprayer", name_hi="पावर स्प्रेयर", aliases=["sprayer", "spray machine", "स्प्रेयर"], rate=300, rate_unit="day", units=3),
        Equipment(name="Combine harvester", name_hi="कंबाइन हार्वेस्टर", aliases=["harvester", "combine", "हार्वेस्टर", "कंबाइन"],
                  rate=2200, rate_unit="acre", units=1),
    ]
    db.add_all(equipment)
    db.flush()

    # ---- a little history for the demo farmer
    db.add(InputOrder(code="INP-0001", farmer_id=f1.id, product_id=products[2].id, quantity=4, amount=4 * 267,
                      status="ready", note="Pick up from Ashta centre"))
    db.add(InputOrder(code="INP-0002", farmer_id=f1.id, product_id=products[0].id, quantity=2, amount=3600,
                      status="delivered"))
    db.add(MachineryBooking(code="MCH-0001", farmer_id=f1.id, equipment_id=equipment[1].id,
                            booking_date=d0 - timedelta(days=18), duration=3, estimated_cost=2100, status="completed"))
    db.add(MachineryBooking(code="MCH-0002", farmer_id=f1.id, equipment_id=equipment[2].id,
                            booking_date=d0 + timedelta(days=2), duration=1, estimated_cost=300, status="confirmed"))
    # one booking that fills the harvester on day+1, to show "not available"
    db.add(MachineryBooking(code="MCH-0003", farmer_id=farmers[2].id, equipment_id=equipment[3].id,
                            booking_date=d0 + timedelta(days=1), duration=4, estimated_cost=8800, status="confirmed"))
    db.add(CropIssue(code="ISS-0001", farmer_id=f1.id, crop_id=c["soybean"].id,
                     description="Some soybean plants had yellow patches before harvest (demo)", status="answered",
                     response="Looks like yellow mosaic. Remove affected plants early next season and control whitefly. (demo reply)",
                     responded_by="FPO agronomist (demo)", created_at=_dt(d0, -30)))
    db.add(FpoMessage(farmer_id=f1.id, subject="Tarpaulin for drying", body="Does the FPO have tarpaulin on rent? (demo)",
                      status="replied", reply="Yes, Rs 20/day at Ashta centre. (demo reply)", replied_by="Priya Sharma (Demo Manager)",
                      created_at=_dt(d0, -5)))


def _dt(d0: date, days: int):
    from datetime import datetime, time, timezone
    return datetime.combine(d0 + timedelta(days=days), time(9, 0), tzinfo=timezone.utc)
