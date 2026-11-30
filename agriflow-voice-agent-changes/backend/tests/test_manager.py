"""Manager-side: farmer request handling + manager assistant (the required end-to-end demo story)."""
import pytest

from conftest import login


def cmd(client, h, text, **kw):
    r = client.post("/api/ai/command", headers=h, json={"text": text, "source": "voice", **kw})
    assert r.status_code == 200, r.text
    return r.json()


def test_required_demo_story_end_to_end(client):
    """Farmer voice -> manager sees -> weighs/accepts -> inventory -> AI match -> AI dispatch draft -> manager approves -> report."""
    farmer, mgr = login(client, "farmer"), login(client, "manager")
    soy_before = sum(s["available_kg"] for s in cmd(client, mgr, "soybean stock")["data"]["stock"])

    r = cmd(client, farmer, "Maine aaj 120 kg soybean FPO ko diya hai.")
    col = client.post(f"/api/ai/actions/{r['pending_action']['id']}/confirm", headers=farmer, json={}).json()["collection"]
    assert client.get("/api/collections?status=submitted", headers=mgr).json()[0]["code"] == col["code"]

    client.post(f"/api/collections/{col['id']}/inspection", headers=mgr,
                json={"weighed_qty_kg": 120, "moisture_pct": 9, "foreign_matter_pct": 0.5, "accept": True})
    soy_after = sum(s["available_kg"] for s in cmd(client, mgr, "soybean stock")["data"]["stock"])
    assert round(soy_after - soy_before, 2) == 120

    m = cmd(client, mgr, "Match our available soybean stock with pending buyer orders.")
    assert m["intent"] == "match_orders" and m["cards"] and all(c.get("reasons") for c in m["cards"])
    d = cmd(client, mgr, "Prepare dispatch proposals for soybean")
    assert d["intent"] == "propose_dispatch" and d["data"]["proposals"]
    assert all(p["status"] == "proposed" and p["proposed_via"] == "ai_mock" for p in d["data"]["proposals"])
    # no stock moved by the assistant
    assert sum(s["quantity_kg"] for s in client.get("/api/inventory", headers=mgr).json() if s["crop"] == "Soybean") == pytest.approx(soy_after)
    # a voice approval is only PREPARED: nothing changes until an explicit confirmation
    a = cmd(client, mgr, "approve all dispatches")
    assert a["intent"] == "approve_dispatch" and a["pending_action"]["action_type"] == "dispatch_approve"
    assert all(p["status"] == "proposed" for p in client.get("/api/dispatches", headers=mgr).json())
    client.post(f"/api/ai/actions/{a['pending_action']['id']}/cancel", headers=mgr, json={})
    pid = next(p["id"] for p in d["data"]["proposals"] if p["vehicle"])
    assert client.post(f"/api/dispatches/{pid}/approve", headers=mgr, json={}).json()["status"] == "approved"
    rep = cmd(client, mgr, "daily report")
    assert rep["intent"] == "daily_report" and rep["data"]["collections"]["total_declared_kg"] >= 120


def test_voice_procurement_entry_by_manager(client):
    mgr = login(client, "manager")
    r = cmd(client, mgr, "Ramlal se 120 kg soybean aaya")
    assert r["intent"] == "procurement_entry"
    p = r["pending_action"]["payload"]
    assert p["farmer_name"] == "Ramlal Patidar" and p["quantity_kg"] == 120 and p["source"] == "manager"
    out = client.post(f"/api/ai/actions/{r['pending_action']['id']}/confirm", headers=mgr, json={}).json()
    assert out["collection"]["source"] == "manager" and out["collection"]["farmer_name"] == "Ramlal Patidar"


@pytest.mark.parametrize("text,intent", [("What's pending?", "pending_work"), ("vehicles available?", "vehicles"),
                                         ("payments status", "payments"), ("सोयाबीन स्टॉक", "inventory"), ("hello", "help")])
def test_manager_read_intents(client, text, intent):
    assert cmd(client, login(client, "manager"), text)["intent"] == intent


def test_pickup_schedule_and_receive(client):
    farmer, mgr = login(client, "farmer", 1), login(client, "manager")  # Sunita, Ichhawar, has a requested harvest in seed
    req = client.get("/api/harvests?status=collection_requested", headers=mgr).json()
    assert req
    h = req[0]
    s = client.post("/api/schedules", headers=mgr, json={"village": h["village"], "scheduled_date": "2026-11-30",
                                                         "location": "Test point", "crops": ["soybean"]}).json()
    assert client.get("/api/harvests?status=scheduled", headers=mgr).json()
    c = client.post(f"/api/harvests/{h['id']}/receive", headers=mgr).json()
    assert c["status"] == "submitted" and c["source"] == "pickup"
    assert any("collected" in n["title"] for n in client.get("/api/farmer/notifications", headers=farmer).json())
    assert s["village"] == h["village"]


def test_inputs_bookings_issues_messages_announcements(client):
    farmer, mgr = login(client, "farmer"), login(client, "manager")
    inv = client.get("/api/farmer/inputs", headers=farmer).json()
    urea = next(p for p in inv["products"] if p["name"].startswith("Urea"))
    o = client.post("/api/farmer/input-orders", headers=farmer, json={"product_id": urea["id"], "quantity": 3}).json()
    assert client.post(f"/api/input-orders/{o['id']}/status", headers=mgr, json={"status": "delivered"}).status_code == 400
    assert client.post(f"/api/input-orders/{o['id']}/status", headers=mgr, json={"status": "approved"}).json()["status"] == "approved"
    stock = next(p for p in client.get("/api/input-orders", headers=mgr).json()["products"] if p["id"] == urea["id"])["stock"]
    assert stock == urea["stock"] - 3

    tractor = next(e for e in client.get("/api/farmer/machinery", headers=farmer).json()["equipment"] if e["name"].startswith("Tractor"))
    b = client.post("/api/farmer/machinery-bookings", headers=farmer, json={"equipment_id": tractor["id"], "booking_date": "2026-12-02"}).json()
    assert client.post(f"/api/machinery-bookings/{b['id']}/status", headers=mgr, json={"status": "confirmed"}).json()["status"] == "confirmed"

    i = client.post("/api/farmer/issues", headers=farmer, json={"description": "Patte peele"}).json()
    assert client.post(f"/api/issues/{i['id']}/respond", headers=mgr, json={"text": "Send a closer photo"}).json()["status"] == "answered"
    m = client.post("/api/farmer/messages", headers=farmer, json={"body": "Hello FPO"}).json()
    assert client.post(f"/api/messages/{m['id']}/reply", headers=mgr, json={"text": "Namaste"}).json()["status"] == "replied"

    a = client.post("/api/announcements", headers=mgr, json={"kind": "meeting", "title": "Test meeting", "village": "Ichhawar",
                                                             "event_date": "2026-12-05"}).json()
    assert any(x["title"] == "Test meeting" for x in client.get("/api/farmer/announcements", headers=farmer).json())
    assert a["kind"] == "meeting"
    assert client.get("/api/requests/summary", headers=mgr).json()["pickups_requested"] >= 0
    # farmers cannot use manager endpoints
    assert client.post(f"/api/issues/{i['id']}/respond", headers=farmer, json={"text": "hack"}).status_code == 403
