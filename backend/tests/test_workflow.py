"""End-to-end: farmer submits -> manager sees -> weighment/quality -> inventory -> match -> dispatch approval -> report."""
from conftest import login


def _crop_id(client, code):
    return next(c["id"] for c in client.get("/api/crops").json() if c["code"] == code)


def _soy_stock(client, mgr):
    return sum(i["quantity_kg"] for i in client.get("/api/inventory", headers=mgr).json() if i["crop"] == "Soybean")


def test_health(client):
    h = client.get("/api/health").json()
    assert h["status"] == "ok" and h["ai_provider"] == "mock-rules" and h["today"] == "2026-11-29"


def test_role_enforcement(client):
    farmer = login(client, "farmer")
    assert client.get("/api/inventory", headers=farmer).status_code == 403
    mgr = login(client, "manager")
    assert client.get("/api/farmer/me", headers=mgr).status_code == 403
    assert client.get("/api/inventory").status_code == 401


def test_farmer_cannot_see_other_farmers(client):
    f1, f2 = login(client, "farmer", 0), login(client, "farmer", 1)
    soy = _crop_id(client, "soybean")
    client.post("/api/farmer/collections", headers=f1, json={"crop_id": soy, "quantity_kg": 120})
    mine = {c["code"] for c in client.get("/api/farmer/collections", headers=f1).json()}
    theirs = {c["code"] for c in client.get("/api/farmer/collections", headers=f2).json()}
    assert mine.isdisjoint(theirs)


def test_full_collection_to_dispatch_workflow(client):
    farmer, mgr = login(client, "farmer"), login(client, "manager")
    soy = _crop_id(client, "soybean")

    # Step 1: farmer submits 120 kg soybean today
    r = client.post("/api/farmer/collections", headers=farmer, json={"crop_id": soy, "quantity_kg": 120})
    assert r.status_code == 201, r.text
    col = r.json()
    assert col["status"] == "submitted" and col["collection_date"] == "2026-11-29"

    # Step 2: manager sees it immediately
    listed = client.get("/api/collections", headers=mgr, params={"status": "submitted"}).json()
    assert any(c["id"] == col["id"] and c["farmer_name"] == "Ramlal Patidar" for c in listed)

    # Inventory must NOT change before authorised acceptance
    before = _soy_stock(client, mgr)
    r = client.post(f"/api/collections/{col['id']}/inspection", headers=mgr,
                    json={"weighed_qty_kg": 118.5, "moisture_pct": 9.5, "foreign_matter_pct": 0.8})
    assert r.json()["status"] == "inspected" and r.json()["inspection"]["grade"] == "A"
    assert _soy_stock(client, mgr) == before

    # Step 3: acceptance updates inventory and creates a pending payment
    r = client.post(f"/api/collections/{col['id']}/accept", headers=mgr)
    assert r.json()["status"] == "accepted"
    assert round(_soy_stock(client, mgr) - before, 2) == 118.5
    pays = client.get("/api/farmer/payments", headers=farmer).json()
    assert pays[0]["collection_code"] == col["code"] and pays[0]["status"] == "pending"
    assert pays[0]["amount"] == round(118.5 * 52.0, 2)

    # Step 4: matching
    m = client.get("/api/matching", headers=mgr, params={"crop_id": soy}).json()
    assert m["summary"]["orders_considered"] >= 1
    assert all(r["reasons"] for r in m["matches"])
    for row in m["matches"]:  # grade rule respected
        for a in row["allocations"]:
            assert "ABC".index(a["grade"]) <= "ABC".index(row["min_grade"])

    # Step 5: proposals are created but do NOT move stock until approval
    stock_before = _soy_stock(client, mgr)
    props = client.post("/api/dispatches/propose-from-matches", headers=mgr, json={"crop_id": soy}).json()
    assert props and all(p["status"] == "proposed" for p in props)
    assert _soy_stock(client, mgr) == stock_before
    # proposing again must not double-allocate the same stock
    again = client.post("/api/dispatches/propose-from-matches", headers=mgr, json={"crop_id": soy}).json()
    total_proposed = sum(p["quantity_kg"] for p in props + again)
    assert total_proposed <= stock_before + 1e-6

    p = next(p for p in props if p["vehicle"])
    staff = login(client, "staff")
    assert client.post(f"/api/dispatches/{p['id']}/approve", headers=staff, json={}).status_code == 403
    r = client.post(f"/api/dispatches/{p['id']}/approve", headers=mgr, json={})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "approved"
    assert round(stock_before - _soy_stock(client, mgr), 2) == p["quantity_kg"]

    # Step 6: daily report
    rep = client.get("/api/reports/daily", headers=mgr).json()
    assert rep["collections"]["total_declared_kg"] >= 120
    assert any(f["farmer"] == "Ramlal Patidar" for f in rep["collections"]["by_farmer"])
    for key in ("inventory", "pending_orders", "dispatches", "pending_payments", "missing_records"):
        assert key in rep


def test_matching_protects_premium_stock(client):
    mgr = login(client, "manager")
    m = client.get("/api/matching", headers=mgr).json()
    by_code = {r["order_code"]: r for r in m["matches"]}
    # grade-A order is served with grade-A stock; grade-C order never receives grade A
    assert all(a["grade"] == "A" for a in by_code["ORD-0002"]["allocations"])
    assert all(a["grade"] in ("B", "C") for a in by_code["ORD-0005"]["allocations"])
    assert by_code["ORD-0004"]["fulfilment"] == "none"  # no chana stock in demo data


def test_payment_requires_manager_approval_before_paid(client):
    mgr, staff = login(client, "manager"), login(client, "staff")
    pending = client.get("/api/payments", headers=mgr, params={"status": "pending"}).json()
    pid = pending[0]["id"]
    assert client.post(f"/api/payments/{pid}/pay", headers=mgr).status_code == 400
    assert client.post(f"/api/payments/{pid}/approve", headers=staff).status_code == 403
    assert client.post(f"/api/payments/{pid}/approve", headers=mgr).json()["status"] == "approved"
    paid = client.post(f"/api/payments/{pid}/pay", headers=mgr).json()
    assert paid["status"] == "paid" and paid["reference"].startswith("DEMO-UTR-")


def test_validation(client):
    farmer = login(client, "farmer")
    soy = _crop_id(client, "soybean")
    assert client.post("/api/farmer/collections", headers=farmer,
                       json={"crop_id": soy, "quantity_kg": -5}).status_code == 422
    assert client.post("/api/farmer/collections", headers=farmer,
                       json={"crop_id": soy, "quantity_kg": 10, "collection_date": "2026-12-25"}).status_code == 400
