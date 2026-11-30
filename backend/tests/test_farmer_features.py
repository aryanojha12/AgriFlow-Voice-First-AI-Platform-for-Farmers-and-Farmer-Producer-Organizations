"""Farmer App feature areas 1-10: REST endpoints + assistant intents."""
import pytest

from conftest import login


def crop_id(client, code):
    return next(c["id"] for c in client.get("/api/crops").json() if c["code"] == code)


# ---------------------------------------------------------------- 2. registration, profile, farm
def test_otp_login_and_registration(client):
    r = client.post("/api/auth/otp/request", json={"phone": "9826011001"}).json()
    assert r["registered"] is True and r["demo_otp"] == "123456"
    assert client.post("/api/auth/otp/verify", json={"phone": "9826011001", "otp": "000000"}).status_code == 400
    tok = client.post("/api/auth/otp/verify", json={"phone": "9826011001", "otp": "123456"}).json()["token"]
    assert client.get("/api/farmer/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 200

    new = {"phone": "9876500001", "otp": "123456", "name": "Test Kisan", "village": "Ashta", "land_acres": 3,
           "primary_crops": ["soybean", "wheat"], "language": "hi"}
    reg = client.post("/api/auth/register-farmer", json=new)
    assert reg.status_code == 201, reg.text
    h = {"Authorization": f"Bearer {reg.json()['token']}"}
    me = client.get("/api/farmer/me", headers=h).json()
    assert me["farmer"]["name"] == "Test Kisan" and me["farmer"]["code"].startswith("F-")
    assert client.post("/api/auth/register-farmer", json=new).status_code == 400  # duplicate phone
    # new farmer appears for the manager
    mgr = login(client, "manager")
    assert any(f["phone"] == "9876500001" for f in client.get("/api/farmers", headers=mgr).json())


def test_farm_records(client):
    h = login(client, "farmer")
    farm = client.get("/api/farmer/farm", headers=h).json()
    assert len(farm["plots"]) == 2 and farm["crop_records"]
    p = client.post("/api/farmer/plots", headers=h, json={"name": "Naya khet", "area_acres": 1.5, "irrigation": "borewell"}).json()
    r = client.post("/api/farmer/crop-records", headers=h, json={
        "crop_id": crop_id(client, "chana"), "season": "rabi", "area_acres": 1.5, "plot_id": p["id"],
        "sowing_date": "2026-11-20", "expected_harvest_date": "2027-03-01"})
    assert r.status_code == 201 and r.json()["days_since_sowing"] == 9
    hist = client.get("/api/farmer/history", headers=h).json()
    assert {e["type"] for e in hist} >= {"diary", "collection"}


def test_profile_update(client):
    h = login(client, "farmer")
    r = client.post("/api/farmer/profile", headers=h, json={"land_acres": 5.0, "primary_crops": ["soybean", "wheat", "chana"]})
    assert r.json()["land_acres"] == 5.0


# ---------------------------------------------------------------- 3. reminders
def test_reminders(client):
    h = login(client, "farmer")
    assert len(client.get("/api/farmer/reminders", headers=h).json()) >= 3
    r = client.post("/api/farmer/reminders", headers=h, json={"kind": "irrigation", "due_date": "2026-12-01"}).json()
    assert r["days_left"] == 2
    assert client.post(f"/api/farmer/reminders/{r['id']}/done", headers=h, json={"done": True}).json()["done"]
    assert client.post("/api/farmer/reminders", headers=h, json={"kind": "irrigation", "due_date": "2026-11-01"}).status_code == 400


# ---------------------------------------------------------------- 4/5. harvest, pickup, schedules, receipts
def test_harvest_and_pickup_scheduling(client):
    h = login(client, "farmer")  # Ramlal, Ichhawar: pickup scheduled tomorrow in seed
    hv = client.post("/api/farmer/harvests", headers=h, json={"crop_id": crop_id(client, "soybean"), "quantity_kg": 200}).json()
    assert hv["status"] == "available"
    r = client.post(f"/api/farmer/harvests/{hv['id']}/request-collection", headers=h,
                    json={"preferred_date": "2026-11-30"}).json()
    assert r["status"] == "scheduled" and r["schedule"]["location"].startswith("Panchayat")
    assert client.post(f"/api/farmer/harvests/{hv['id']}/request-collection", headers=h, json={}).status_code == 400
    assert client.post(f"/api/farmer/harvests/{hv['id']}/cancel-request", headers=h).json()["status"] == "available"
    assert client.get("/api/farmer/schedules", headers=h).json()[0]["village"] == "Ichhawar"
    assert client.post("/api/farmer/harvests", headers=h, json={"crop_id": 1, "quantity_kg": 10, "harvest_date": "2026-12-05"}).status_code == 400


def test_receipt_and_transactions(client):
    h = login(client, "farmer")
    cols = client.get("/api/farmer/collections", headers=h).json()
    accepted = next(c for c in cols if c["status"] == "accepted")
    rc = client.get(f"/api/farmer/collections/{accepted['id']}/receipt", headers=h).json()
    assert rc["receipt_no"] == f"RCPT-{accepted['code']}" and rc["weighment"]["grade"] in "ABC"
    other = login(client, "farmer", 1)
    assert client.get(f"/api/farmer/collections/{accepted['id']}/receipt", headers=other).status_code == 404
    tx = client.get("/api/farmer/transactions", headers=h).json()
    assert tx["total_kg"] > 0 and tx["transactions"]


# ---------------------------------------------------------------- 7. market
def test_market(client):
    m = client.get("/api/farmer/market", headers=login(client, "farmer")).json()
    soy = next(p for p in m["prices"] if p["crop_code"] == "soybean")
    assert len(soy["trend"]) == 7 and len(soy["markets"]) == 3 and soy["fpo_rates"]["A"] == 5200
    assert m["opportunities"] and "demo" in m["note"].lower()


# ---------------------------------------------------------------- 8/9. support & communication
def test_support_issue_and_messages(client):
    h = login(client, "farmer")
    s = client.get("/api/farmer/support", headers=h).json()
    assert s["advisories"] and s["topics"]
    a = client.post("/api/farmer/support/ask", headers=h, json={"question": "soybean ke patte peele", "language": "hi"}).json()
    assert a["found"] and a["topic"] == "yellow_leaves" and "KVK" in a["disclaimer"]
    tiny_jpeg = "data:image/jpeg;base64,/9j/4AAQSkZJRgABAQ=="
    i = client.post("/api/farmer/issues", headers=h, json={"description": "Patte peele", "photo": tiny_jpeg}).json()
    assert i["code"].startswith("ISS-") and i["status"] == "open"
    assert client.post("/api/farmer/issues", headers=h, json={"description": "x y z", "photo": "javascript:alert(1)"}).status_code == 400
    m = client.post("/api/farmer/messages", headers=h, json={"subject": "Help", "body": "Need tarpaulin"}).json()
    assert m["status"] == "open"
    assert client.get("/api/farmer/announcements", headers=h).json()


# ---------------------------------------------------------------- 10. inputs & machinery
def test_inputs_and_machinery(client):
    h = login(client, "farmer")
    inv = client.get("/api/farmer/inputs", headers=h).json()
    urea = next(p for p in inv["products"] if p["name"].startswith("Urea"))
    o = client.post("/api/farmer/input-orders", headers=h, json={"product_id": urea["id"], "quantity": 2}).json()
    assert o["amount"] == 534 and o["status"] == "requested"
    trap = next(p for p in inv["products"] if p["stock"] == 0)
    assert client.post("/api/farmer/input-orders", headers=h, json={"product_id": trap["id"], "quantity": 1}).status_code == 400
    mc = client.get("/api/farmer/machinery?on=2026-11-30", headers=h).json()
    harv = next(e for e in mc["equipment"] if e["name"].startswith("Combine"))
    assert harv["available"] is False  # seeded booking fills it
    assert client.post("/api/farmer/machinery-bookings", headers=h, json={"equipment_id": harv["id"], "booking_date": "2026-11-30"}).status_code == 400
    tractor = next(e for e in mc["equipment"] if e["name"].startswith("Tractor"))
    b = client.post("/api/farmer/machinery-bookings", headers=h, json={"equipment_id": tractor["id"], "booking_date": "2026-11-30", "duration": 3}).json()
    assert b["status"] == "requested" and b["estimated_cost"] == 2700


# ---------------------------------------------------------------- 1. assistant across features
def cmd(client, h, text, **kw):
    r = client.post("/api/ai/command", headers=h, json={"text": text, "source": "voice", **kw})
    assert r.status_code == 200, r.text
    return r.json()


def confirm(client, h, r):
    return client.post(f"/api/ai/actions/{r['pending_action']['id']}/confirm", headers=h, json={"language": r["language"]}).json()


def test_assistant_harvest_example_sentence(client):
    h = login(client, "farmer")
    r = cmd(client, h, "Maine aaj 120 kg soybean harvest kiya hai.")
    assert r["intent"] == "register_harvest"
    assert r["pending_action"]["payload"]["quantity_kg"] == 120 and r["pending_action"]["payload"]["harvest_date"] == "2026-11-29"
    assert r["pending_action"]["display"]["title"] == "120 kg"
    out = confirm(client, h, r)
    assert out["harvest"]["status"] == "available" and "HRV-" in out["reply"]
    # then request pickup by voice
    r2 = cmd(client, h, "Pickup request")
    assert r2["intent"] == "request_collection"
    out2 = confirm(client, h, r2)
    assert out2["harvest"]["status"] == "scheduled"


def test_assistant_harvest_with_pickup_tomorrow(client):
    r = cmd(client, login(client, "farmer"), "120 kg soybean nikla hai, kal utha lo")
    p = r["pending_action"]["payload"]
    assert r["intent"] == "register_harvest" and p["request_pickup"] and p["preferred_date"] == "2026-11-30"
    assert p["harvest_date"] == "2026-11-29"


def test_assistant_ambiguous_produce_asks(client):
    h = login(client, "farmer")
    r = cmd(client, h, "120 kg soybean")
    assert r["intent"] == "choose_produce_action" and r["suggestions"]
    r2 = cmd(client, h, r["suggestions"][0], context=r["context"])
    assert r2["intent"] == "register_harvest" and r2["pending_action"]["payload"]["quantity_kg"] == 120
    r3 = cmd(client, h, "FPO ko de diya", context=r["context"])
    assert r3["intent"] == "submit_collection"


@pytest.mark.parametrize("text,intent", [
    ("Gaadi kab aayegi?", "collection_schedule"),
    ("When is the collection?", "collection_schedule"),
    ("Soybean ka bhav kya hai", "market_prices"),
    ("सोयाबीन का भाव", "market_prices"),
    ("mandi rate batao", "market_prices"),
    ("koi buyer hai kya", "market_opportunities"),
    ("Meeting kab hai", "announcements"),
    ("advisory dikhao", "advisories"),
    ("mera hisab batao", "transactions"),
    ("rasid dikhao", "receipt"),
    ("meri zameen kitni hai", "farm_summary"),
    ("beej available hai kya", "input_catalogue"),
    ("tractor kal khali hai kya", "machinery"),
    ("gehun mein sinchai kab karein", "crop_advice"),
])
def test_assistant_read_intents(client, text, intent):
    r = cmd(client, login(client, "farmer"), text)
    assert r["intent"] == intent, (text, r["intent"], r["reply"])
    assert r["pending_action"] is None and r["reply"]


@pytest.mark.parametrize("text,intent,action", [
    ("Soybean ke patte peele ho rahe hain", "crop_advice", "report_issue"),
    ("kal sinchai ki yaad dilana", "reminder", "create_reminder"),
    ("2 bag urea chahiye", "order_input", "order_input"),
    ("kal tractor chahiye 3 ghante", "machinery", "book_machinery"),
    ("FPO ko message bhejo ki tarpaulin kiraye par chahiye", "contact_fpo", "send_message"),
    ("aaj gehun mein khad dala", "diary_entry", "create_diary_entry"),
])
def test_assistant_write_intents_need_confirmation(client, text, intent, action):
    h = login(client, "farmer")
    r = cmd(client, h, text)
    assert r["intent"] == intent, (text, r["intent"], r["reply"])
    assert r["pending_action"]["action_type"] == action and r["pending_action"]["display"]["title"]
    out = confirm(client, h, r)
    assert out["action"]["status"] == "confirmed" and out["reply"]


def test_assistant_reminder_tomorrow_date(client):
    r = cmd(client, login(client, "farmer"), "kal sinchai ki yaad dilana")
    assert r["pending_action"]["payload"]["due_date"] == "2026-11-30"


def test_assistant_busy_machine(client):
    r = cmd(client, login(client, "farmer"), "kal harvester chahiye")
    assert r["pending_action"] is None and "book" in r["reply"].lower()
