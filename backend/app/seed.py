"""Demo data. Every seeded business record is flagged is_demo=True and names are marked '(Demo)'
where they could be mistaken for real organisations. Run: python -m app.seed  (resets the demo DB)."""
import random
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .config import today
from .db import Base, SessionLocal, engine
from .models import (AuditLog, Buyer, BuyerOrder, Collection, Crop, DiaryEntry, Farmer, Fpo, Notification,
                     Payment, User, Vehicle)
from .security import Actor
from .seed_farmer import seed_farmer_side
from .services import collections as col_svc
from .services import payments as pay_svc
from .services.common import audit

CROPS = [
    # code, en, hi, aliases (spoken variants), grade-A rate Rs/kg
    ("soybean", "Soybean", "सोयाबीन", ["soybean", "soyabean", "soya", "soyabin", "soybin", "सोयाबीन", "सोया"], 52.0),
    ("wheat", "Wheat", "गेहूं", ["wheat", "gehun", "gehu", "gehoon", "gahu", "गेहूं", "गेहूँ", "गेहू"], 25.5),
    ("chana", "Chana (Gram)", "चना", ["chana", "gram", "chickpea", "channa", "चना"], 56.0),
    ("maize", "Maize", "मक्का", ["maize", "makka", "corn", "makki", "मक्का", "मक्की"], 22.5),
    ("mustard", "Mustard", "सरसों", ["mustard", "sarson", "sarso", "सरसों", "सरसो"], 58.0),
    ("onion", "Onion", "प्याज", ["onion", "pyaz", "pyaj", "kanda", "प्याज", "प्याज़"], 18.0),
]

FARMERS = [
    ("Ramlal Patidar", "रामलाल पाटीदार", "9826011001", "Ichhawar", 4.5, ["soybean", "wheat"]),
    ("Sunita Bai Meena", "सुनीता बाई मीणा", "9826011002", "Ichhawar", 2.0, ["soybean", "chana"]),
    ("Mohan Singh Thakur", "मोहन सिंह ठाकुर", "9826011003", "Ashta", 7.0, ["soybean", "wheat", "chana"]),
    ("Kamla Devi Verma", "कमला देवी वर्मा", "9826011004", "Ashta", 3.0, ["wheat", "mustard"]),
    ("Bharat Lal Kushwaha", "भरत लाल कुशवाहा", "9826011005", "Budhni", 5.5, ["soybean", "maize"]),
    ("Geeta Rajput", "गीता राजपूत", "9826011006", "Budhni", 1.5, ["onion", "chana"]),
    ("Prakash Dangi", "प्रकाश डांगी", "9826011007", "Nasrullaganj", 6.0, ["soybean", "wheat"]),
    ("Rekha Malviya", "रेखा मालवीय", "9826011008", "Nasrullaganj", 2.5, ["soybean", "mustard"]),
    ("Shivnarayan Gour", "शिवनारायण गौर", "9826011009", "Ichhawar", 8.0, ["wheat", "chana"]),
    ("Asha Parmar", "आशा परमार", "9826011010", "Ashta", 3.5, ["soybean", "onion"]),
    ("Devendra Jat", "देवेंद्र जाट", "9826011011", "Budhni", 4.0, ["maize", "soybean"]),
    ("Laxmi Bai Sen", "लक्ष्मी बाई सेन", "9826011012", "Nasrullaganj", 2.0, ["chana", "wheat"]),
]

BUYERS = [
    ("Malwa Agro Processors (Demo)", "processor", "Indore", "Anil Jain", "9425000101", 4.6),
    ("Narmada Oil Mills (Demo)", "processor", "Dewas", "Rajesh Agrawal", "9425000102", 4.3),
    ("Bhopal Grain Traders (Demo)", "trader", "Bhopal", "Salim Khan", "9425000103", 4.0),
    ("Green Basket Retail (Demo)", "retailer", "Bhopal", "Neha Saxena", "9425000104", 4.4),
]

VEHICLES = [
    ("MP37-G-1021", "Mini truck", 750, "Raju Yadav", "9300000201", "available"),
    ("MP37-G-2045", "Pickup", 1500, "Sanjay Kewat", "9300000202", "available"),
    ("MP37-H-3310", "Medium truck", 4000, "Iqbal Ahmed", "9300000203", "available"),
    ("MP37-T-0788", "Tractor trolley", 2500, "Hariom Patel", "9300000204", "maintenance"),
]


def reset_and_seed() -> None:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        _seed(db)


def seed_if_empty() -> None:
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.scalar(select(Fpo.id)) is None:
            _seed(db)


def _seed(db: Session) -> None:
    rng = random.Random(42)
    d0 = today()
    fpo = Fpo(name="Sehore Kisan Producer Company (Demo)", district="Sehore", state="Madhya Pradesh")
    db.add(fpo)
    db.flush()
    crops = {}
    for code, en, hi, aliases, rate in CROPS:
        crops[code] = Crop(code=code, name_en=en, name_hi=hi, aliases=aliases, base_rate_per_kg=rate)
        db.add(crops[code])
    manager = User(role="manager", name="Priya Sharma (Demo Manager)", phone="9000000001", fpo_id=fpo.id)
    staff = User(role="staff", name="Vikas Rathore (Demo Staff)", phone="9000000002", fpo_id=fpo.id)
    db.add_all([manager, staff])
    farmers = []
    for i, (name, name_hi, phone, village, acres, pcrops) in enumerate(FARMERS, start=1):
        f = Farmer(code=f"F-{i:03d}", fpo_id=fpo.id, name=name, name_hi=name_hi, phone=phone, village=village,
                   land_acres=acres, primary_crops=pcrops, language="hi" if i % 3 else "hinglish",
                   bank_account_masked=f"XXXX XXXX {4100 + i * 37}", joined_on=d0 - timedelta(days=400 - i * 9))
        db.add(f)
        db.flush()
        db.add(User(role="farmer", name=name, phone=phone, farmer_id=f.id, fpo_id=fpo.id))
        farmers.append(f)
    for name, btype, loc, person, phone, rating in BUYERS:
        db.add(Buyer(name=name, buyer_type=btype, location=loc, contact_person=person, phone=phone, rating=rating))
    for reg, vtype, cap, driver, phone, status in VEHICLES:
        db.add(Vehicle(registration=reg, vehicle_type=vtype, capacity_kg=cap, driver_name=driver,
                       driver_phone=phone, status=status))
    db.commit()

    actor = Actor(manager)
    # --- 14 days of collection history -------------------------------------------------
    # quality profiles: (moisture %, foreign matter %) -> grade A / B / C
    quality = {"A": [(9.0, 0.5), (9.5, 0.8), (10.0, 1.0)], "B": [(11.0, 1.2), (11.5, 1.5), (12.0, 2.0)],
               "C": [(12.8, 2.5), (13.5, 3.0)]}

    def add(day_offset, f, crop, qty, stage="accepted", grade=None, weighed=None, source=None):
        c = col_svc.create_collection(db, actor, f.id, crop.id, qty, d0 - timedelta(days=day_offset),
                                      source=source or rng.choice(["form", "voice", "manager"]))
        c.is_demo = True
        db.commit()
        if stage == "submitted":
            return
        g = grade or rng.choices("ABC", weights=[45, 42, 13])[0]
        moisture, fm = rng.choice(quality[g])
        col_svc.record_inspection(db, actor, c.id, weighed or round(qty * rng.uniform(0.97, 1.0), 1), moisture, fm)
        if stage == "accepted":
            col_svc.accept_collection(db, actor, c.id)

    for day_offset in range(14, 0, -1):
        for _ in range(rng.randint(2, 3)):
            f = rng.choice(farmers)
            code = "soybean" if "soybean" in f.primary_crops and rng.random() < 0.75 else rng.choice(f.primary_crops)
            add(day_offset, f, crops[code], rng.choice([100, 120, 150, 180, 200, 250, 300, 350, 400]))
    # deliberate open items so "missing records" and pending tasks are visible in the demo
    add(1, farmers[2], crops["soybean"], 260, stage="submitted", source="voice")
    add(1, farmers[6], crops["wheat"], 180, stage="submitted", source="form")
    add(1, farmers[4], crops["soybean"], 300, stage="inspected", grade="B", weighed=276.0)  # >5% short
    # payments: older ones paid, recent ones approved / pending
    for p in db.scalars(select(Payment).order_by(Payment.id)):
        age = (d0 - p.collection.collection_date).days
        if age >= 6:
            pay_svc.approve_payment(db, actor, p.id)
            pay_svc.mark_paid(db, actor, p.id)
        elif age >= 4:
            pay_svc.approve_payment(db, actor, p.id)

    # --- buyer orders -------------------------------------------------------------------
    b = {x.name: x for x in db.scalars(select(Buyer))}
    orders = [
        ("Malwa Agro Processors (Demo)", "soybean", "B", 1200, 54.0, 3, "Indore plant gate"),
        ("Narmada Oil Mills (Demo)", "soybean", "A", 700, 57.5, 5, "Dewas industrial area"),
        ("Bhopal Grain Traders (Demo)", "wheat", "B", 400, 26.0, 4, "Bhopal mandi yard"),
        ("Green Basket Retail (Demo)", "chana", "A", 250, 60.0, 6, "Bhopal warehouse"),
        ("Bhopal Grain Traders (Demo)", "soybean", "C", 3500, 47.0, 9, "Bhopal mandi yard"),
    ]
    for i, (bname, ccode, g, qty, price, days, loc) in enumerate(orders, start=1):
        db.add(BuyerOrder(code=f"ORD-{i:04d}", buyer_id=b[bname].id, crop_id=crops[ccode].id, min_grade=g,
                          quantity_kg=qty, price_per_kg=price, required_by=d0 + timedelta(days=days),
                          delivery_location=loc, is_demo=True))

    # --- diary for the main demo farmer ---------------------------------------------------
    f1 = farmers[0]
    for days, act, ccode, note in [(20, "sowing", "wheat", "Wheat sown in 2 acres (demo)"),
                                   (12, "irrigation", "wheat", "First irrigation (demo)"),
                                   (6, "fertilizer", "wheat", "Urea 1 bag per acre (demo)"),
                                   (3, "harvest", "soybean", "Soybean harvest completed (demo)")]:
        db.add(DiaryEntry(farmer_id=f1.id, entry_date=d0 - timedelta(days=days), activity=act,
                          crop_id=crops[ccode].id, note=note, source="form"))

    db.flush()
    seed_farmer_side(db, crops, farmers, d0)

    # quiet the seed noise: mark seeded notifications read, replace audit trail with one entry
    for n in db.scalars(select(Notification)):
        n.read = True
    db.execute(delete(AuditLog))
    audit(db, None, "demo.seeded", "system", None, {"note": "Demo data loaded"}, via="system")
    db.commit()


if __name__ == "__main__":
    reset_and_seed()
    print("Demo database reset and seeded.")
