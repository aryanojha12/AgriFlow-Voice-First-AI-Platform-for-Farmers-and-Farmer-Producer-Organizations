"""Farmer voice/text command layer (mock-rules provider)."""
import pytest

from conftest import login


def cmd(client, h, text, **kw):
    r = client.post("/api/ai/command", headers=h, json={"text": text, "source": "voice", **kw})
    assert r.status_code == 200, r.text
    return r.json()


def test_demo_sentence_extracts_and_requires_confirmation(client):
    farmer, mgr = login(client, "farmer"), login(client, "manager")
    before = len(client.get("/api/collections", headers=mgr).json())
    r = cmd(client, farmer, "Maine aaj 120 kg soybean FPO ko diya hai.")
    assert r["provider"]["id"] == "mock-rules"
    assert r["intent"] == "submit_collection" and r["language"] == "hinglish"
    p = r["data"]["preview"]
    assert (p["crop"], p["quantity_kg"], p["collection_date"], p["farmer"]) == \
        ("Soybean", 120, "2026-11-29", "Ramlal Patidar")
    # nothing saved yet
    assert len(client.get("/api/collections", headers=mgr).json()) == before
    c = client.post(f"/api/ai/actions/{r['pending_action']['id']}/confirm", headers=farmer, json={}).json()
    assert c["collection"]["status"] == "submitted" and c["collection"]["source"] == "voice"
    # manager sees it immediately
    newest = client.get("/api/collections", headers=mgr).json()[0]
    assert newest["code"] == c["collection"]["code"] and newest["declared_qty_kg"] == 120
    # cannot confirm twice
    assert client.post(f"/api/ai/actions/{r['pending_action']['id']}/confirm", headers=farmer, json={}).status_code == 400


@pytest.mark.parametrize("text,crop,kg,lang", [
    ("मैंने आज 120 किलो सोयाबीन FPO को दिया है", "Soybean", 120, "hi"),
    ("I gave 2 quintal wheat today", "Wheat", 200, "en"),
    ("aaj dedh quintal chana diya", "Chana (Gram)", 150, "hinglish"),
    ("मैंने आज १२० किलो सोयाबीन दिया", "Soybean", 120, "hi"),
    ("do sau kilo makka jama kiya", "Maize", 200, "hinglish"),
    ("120kg soyabean diya", "Soybean", 120, "hinglish"),
])
def test_language_variants(client, text, crop, kg, lang):
    r = cmd(client, login(client, "farmer"), text)
    assert r["language"] == lang
    assert r["data"]["preview"]["crop"] == crop and r["data"]["preview"]["quantity_kg"] == kg


def test_asks_for_missing_quantity_then_completes(client):
    farmer = login(client, "farmer")
    r = cmd(client, farmer, "maine soybean diya")
    assert r["needs"] == ["quantity_kg"] and r["pending_action"] is None
    r2 = cmd(client, farmer, "120 kilo", context=r["context"])
    assert r2["data"]["preview"]["crop"] == "Soybean" and r2["data"]["preview"]["quantity_kg"] == 120


def test_asks_for_missing_crop(client):
    r = cmd(client, login(client, "farmer"), "aaj 50 kg diya")
    assert r["needs"] == ["crop"] and r["pending_action"] is None


def test_bags_are_not_guessed(client):
    r = cmd(client, login(client, "farmer"), "5 bori soybean diya")
    assert r["needs"] == ["quantity_kg"] and r["pending_action"] is None


def test_yesterday(client):
    r = cmd(client, login(client, "farmer"), "kal 80 kg soybean diya")
    assert r["data"]["preview"]["collection_date"] == "2026-11-28"


def test_payment_and_history_queries(client):
    farmer = login(client, "farmer")
    r = cmd(client, farmer, "Mera paisa kab milega?")
    assert r["intent"] == "payment_status" and r["pending_action"] is None
    r = cmd(client, farmer, "mere collection dikhao")
    assert r["intent"] == "collection_history"
    r = cmd(client, farmer, "मेरा भुगतान बताओ")
    assert r["intent"] == "payment_status" and r["language"] == "hi"


def test_diary_needs_confirmation(client):
    farmer = login(client, "farmer")
    r = cmd(client, farmer, "aaj gehun mein sinchai ki")
    assert r["intent"] == "diary_entry" and r["pending_action"]["payload"]["activity"] == "irrigation"
    c = client.post(f"/api/ai/actions/{r['pending_action']['id']}/confirm", headers=farmer, json={}).json()
    assert c["diary_entry"]["activity"] == "irrigation"


def test_other_user_cannot_confirm(client):
    f1, f2 = login(client, "farmer", 0), login(client, "farmer", 1)
    r = cmd(client, f1, "120 kg soybean diya")
    assert client.post(f"/api/ai/actions/{r['pending_action']['id']}/confirm", headers=f2, json={}).status_code == 404


def test_cancel(client):
    farmer = login(client, "farmer")
    r = cmd(client, farmer, "120 kg soybean diya")
    out = client.post(f"/api/ai/actions/{r['pending_action']['id']}/cancel", headers=farmer, json={}).json()
    assert out["action"]["status"] == "cancelled"
