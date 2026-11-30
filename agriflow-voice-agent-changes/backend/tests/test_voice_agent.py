"""Manager voice agent: Hindi / English / Hinglish understanding, real data, confirmation safety,
and Farmer App <-> Manager App data sharing. Expected values are read from the REST API, not typed in."""
from types import SimpleNamespace

import pytest

from conftest import login

LANGS = ("en", "hi", "hinglish")


class Agent:
    """Behaves like the voice UI: remembers the context returned by the previous turn."""

    def __init__(self, client, headers, language="hinglish"):
        self.client, self.h, self.language, self.context = client, headers, language, None

    def say(self, text, language=None, **extra):
        r = self.client.post("/api/ai/command", headers=self.h,
                             json={"text": text, "language": language or self.language, "source": "voice",
                                   "context": self.context, **extra})
        assert r.status_code == 200, r.text
        out = r.json()
        self.context = out["context"]
        return out


def manager(client, language="hinglish"):
    return Agent(client, login(client, "manager"), language)


def get(client, headers, path):
    r = client.get(path, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def payment(client, h, code):
    return next(p for p in get(client, h, "/api/payments") if p["code"] == code)


def first_payment(client, h, status):
    return sorted((p for p in get(client, h, "/api/payments") if p["status"] == status), key=lambda p: p["id"])[0]


# ------------------------------------------------------------------ understanding in three languages
READ_COMMANDS = [
    # Hinglish
    ("hinglish", "Aaj kitna soybean collect hua?", "collection_summary"),
    ("hinglish", "Kitne farmers ka payment pending hai?", "payments"),
    ("hinglish", "Available stock kitna hai?", "inventory"),
    ("hinglish", "Pending buyer orders dikhao.", "orders"),
    ("hinglish", "Aaj ki collection report generate karo.", "report_collection"),
    ("hinglish", "Ramlal ka payment status batao", "farmer_payment"),
    ("hinglish", "ramlaal ka pement status", "farmer_payment"),
    ("hinglish", "godown mein gehun kitna pada hai", "inventory"),
    ("hinglish", "kya kisi order mein shortage hai", "stock_vs_orders"),
    ("hinglish", "kisko kisko paise dene baaki hain", "payments"),
    ("hinglish", "kin farmers ki information pending hai", "farmers_pending_info"),
    ("hinglish", "pichhle 7 din mein wheat kitna aaya", "collection_summary"),
    ("hinglish", "maize ka collection 17 november ko", "collection_summary"),
    ("hinglish", "grading records dikhao", "grading_records"),
    ("hinglish", "Dispatch status batao", "dispatch_status"),
    ("hinglish", "paid transactions dikhao", "payment_records"),
    ("hinglish", "pending payment report banao", "report_payments"),
    ("hinglish", "inventory ki summary report banao", "report_inventory"),
    ("hinglish", "Sunita Bai ne kya kya submit kiya", "farmer_submissions"),
    ("hinglish", "Ashta ke kisan dikhao", "farmers_list"),
    # English
    ("en", "How much soybean was collected today?", "collection_summary"),
    ("en", "How many farmers have pending payments?", "payments"),
    ("en", "farmers waiting for money", "payments"),
    ("en", "I want to know how much soya we have in the godown", "inventory"),
    ("en", "Show pending buyer orders", "orders"),
    ("en", "Compare available stock with buyer orders", "stock_vs_orders"),
    ("en", "Are we short of anything?", "stock_vs_orders"),
    ("en", "Check dispatch status", "dispatch_status"),
    ("en", "Find details of farmer Kamla Devi", "farmer_details"),
    ("en", "What has Prakash submitted?", "farmer_submissions"),
    ("en", "When was Devendra last paid?", "farmer_payment"),
    ("en", "Generate today's collection report", "report_collection"),
    ("en", "Generate an inventory summary", "report_inventory"),
    ("en", "Generate the pending payment report", "report_payments"),
    ("en", "What needs my attention today?", "pending_work"),
    ("en", "Show grading records for soybean", "grading_records"),
    ("en", "Open the inventory page", "navigate"),
    # Hindi, as the hi-IN recogniser writes it
    ("hi", "आज कितना सोयाबीन कलेक्ट हुआ", "collection_summary"),
    ("hi", "कितने किसानों का पेमेंट पेंडिंग है", "payments"),
    ("hi", "किसानों को कितना पैसा देना बाकी है", "payments"),
    ("hi", "उपलब्ध स्टॉक कितना है", "inventory"),
    ("hi", "पेंडिंग बायर ऑर्डर दिखाओ", "orders"),
    ("hi", "क्या किसी ऑर्डर में स्टॉक की कमी है", "stock_vs_orders"),
    ("hi", "डिस्पैच की स्थिति बताओ", "dispatch_status"),
    ("hi", "आज की कलेक्शन रिपोर्ट बनाओ", "report_collection"),
    ("hi", "बाकी भुगतान की रिपोर्ट बनाओ", "report_payments"),
    ("hi", "स्टॉक की रिपोर्ट बनाओ", "report_inventory"),
    ("hi", "आज की रिपोर्ट बनाओ", "daily_report"),
    ("hi", "रामलाल पाटीदार का भुगतान बताओ", "farmer_payment"),
    ("hi", "सुनीता बाई की जानकारी दिखाओ", "farmer_details"),
    ("hi", "किन किसानों की जानकारी अधूरी है", "farmers_pending_info"),
    ("hi", "आज क्या काम बाकी है", "pending_work"),
    ("hi", "भुगतान पेज खोलो", "navigate"),
]


@pytest.mark.parametrize("language,text,intent", READ_COMMANDS)
def test_read_commands_in_three_languages(client, language, text, intent):
    out = manager(client, language).say(text)
    assert out["intent"] == intent, out["reply"]
    assert out["language"] == language and out["reply"] and out["speak"]
    assert out["pending_action"] is None, "a question must never prepare a change"
    has_devanagari = any("ऀ" <= ch <= "ॿ" for ch in out["reply"])
    assert has_devanagari == (language == "hi"), out["reply"]


@pytest.mark.parametrize("language", LANGS)
def test_every_suggestion_is_a_command_the_agent_understands(client, language):
    agent = manager(client, language)
    texts = {"collections_today": "aaj ka collection", "stock": "stock", "orders": "buyer orders",
             "payments": "pending payments", "work": "pending work", "dispatch": "dispatch status",
             "report": "daily report", "grading": "grading records", "farmers": "pending farmer information"}
    suggestions = set()
    for t in texts.values():
        agent.context = None
        suggestions.update(agent.say(t)["suggestions"])
    assert len(suggestions) >= 8
    for s in sorted(suggestions):
        agent.context = None
        out = agent.say(s)
        assert out["understood"] and out["intent"] != "help", f"{language}: suggestion not understood: {s}"


# ------------------------------------------------------------------ answers come from the database
def test_pending_payment_numbers_match_database(client):
    agent = manager(client, "en")
    unpaid = [p for p in get(client, agent.h, "/api/payments") if p["status"] != "paid"]
    out = agent.say("How many farmers have pending payments?")
    assert len(out["data"]["payments"]) == len(unpaid)
    assert out["data"]["farmers"] == len({p["farmer_id"] for p in unpaid})
    assert out["data"]["amount"] == pytest.approx(sum(p["amount"] for p in unpaid), abs=0.02)
    assert len(out["table"]["rows"]) == len(unpaid)
    assert out["reply"].startswith(f"{out['data']['farmers']} farmer")


def test_stock_numbers_match_database_and_follow_up_keeps_context(client):
    agent = manager(client)
    inv = get(client, agent.h, "/api/inventory")
    wheat = round(sum(i["available_kg"] for i in inv if i["crop"] == "Wheat"), 2)
    out = agent.say("wheat ka stock kitna hai")
    assert round(sum(s["available_kg"] for s in out["data"]["stock"]), 2) == wheat
    out = agent.say("aur soybean?")
    assert out["intent"] == "inventory" and {s["crop"] for s in out["data"]["stock"]} == {"Soybean"}


def test_follow_up_keeps_the_period(client):
    agent = manager(client)
    first = agent.say("pichhle 7 din mein wheat kitna aaya")
    second = agent.say("aur soybean?")
    assert second["intent"] == "collection_summary"
    assert {r["crop"] for r in second["data"]["records"]} == {"Soybean"}
    dates = [r["collection_date"] for r in first["data"]["records"] + second["data"]["records"]]
    assert min(dates) >= "2026-11-23"


def test_unknown_farmer_is_never_guessed(client):
    agent = manager(client)
    out = agent.say("Ramesh ka payment status batao.")
    assert out["intent"] == "farmer_payment" and out["data"] is None and out["needs"] == ["farmer"]
    assert "Ramesh" in out["reply"] and "Ramlal Patidar" in out["reply"]
    out = agent.say("Ramlal")  # the manager picks the suggestion
    assert out["data"]["farmer"]["name"] == "Ramlal Patidar"


def test_ambiguous_name_asks_which_farmer(client):
    agent = manager(client)
    out = agent.say("bai ka payment batao")
    assert out["data"] is None and "Sunita Bai Meena" in out["reply"] and "Laxmi Bai Sen" in out["reply"]
    assert agent.say("Laxmi")["data"]["farmer"]["name"] == "Laxmi Bai Sen"


def test_other_recognition_guess_is_used_when_the_first_is_unclear(client):
    out = manager(client).say("a veil able stalk", alternatives=["available stock"])
    assert out["intent"] == "inventory" and out["input"] == "available stock"


def test_unclear_speech_is_admitted(client):
    out = manager(client, "en").say("purple elephants dancing quickly")
    assert out["understood"] is False and out["intent"] == "help" and out["pending_action"] is None


# ------------------------------------------------------------------ questions and negations never act
@pytest.mark.parametrize("language,text", [
    ("hinglish", "kya Ramlal ka payment approve hua hai"), ("hinglish", "Ramlal ka payment approve ho gaya"),
    ("hinglish", "dispatch confirm hua kya"), ("hi", "क्या रामलाल का भुगतान मंज़ूर हुआ"),
    ("en", "is Ramlal's payment approved"), ("en", "Has the dispatch been approved?"),
    ("hinglish", "Ramlal ka payment approve mat karo"), ("en", "don't approve the payment"),
    ("hinglish", "kya Ramlal se 120 kg soybean aaya"),
])
def test_questions_and_negations_do_not_prepare_changes(client, language, text):
    out = manager(client, language).say(text)
    assert out["pending_action"] is None, out["reply"]


# ------------------------------------------------------------------ confirmation
@pytest.mark.parametrize("language,order,yes", [
    ("hinglish", "{name} payment approve karo", "haan confirm karo"),
    ("en", "Approve {name} payment", "confirm"),
    ("hi", "{name} भुगतान मंज़ूर करो", "कन्फर्म"),
])
def test_payment_changes_only_after_explicit_confirmation(client, language, order, yes):
    agent = manager(client, language)
    target = first_payment(client, agent.h, "pending")
    text = order.format(name=target["code"])
    out = agent.say(text)
    assert out["pending_action"]["action_type"] == "payment_approve" and out["needs"] == ["confirmation"]
    assert payment(client, agent.h, target["code"])["status"] == "pending"
    for weak in ("ok", "haan" if language != "en" else "yes", "kuch aur hi bol diya zzz"):
        out = agent.say(weak)
        assert out["intent"] == "await_confirmation" and out["pending_action"], weak
    assert payment(client, agent.h, target["code"])["status"] == "pending"
    out = agent.say(yes)
    assert out["intent"] == "confirm_action" and out["execution"]["ok"] and out["changed"]
    assert payment(client, agent.h, target["code"])["status"] == "approved"
    assert agent.say(yes)["intent"] == "nothing_to_confirm"


@pytest.mark.parametrize("language,no", [("hinglish", "nahi cancel karo"), ("en", "cancel"), ("hi", "रद्द करो")])
def test_cancel_changes_nothing(client, language, no):
    agent = manager(client, language)
    target = first_payment(client, agent.h, "approved")
    agent.say(f"{target['code']} payment release karo")
    assert agent.say(no)["intent"] == "cancel_action"
    assert payment(client, agent.h, target["code"])["status"] == "approved"
    assert agent.say("confirm")["intent"] == "nothing_to_confirm"


def test_confirming_the_wrong_kind_of_action_is_refused(client):
    agent = manager(client, "en")
    target = first_payment(client, agent.h, "pending")
    agent.say(f"approve {target['code']}")
    assert agent.say("confirm the dispatch")["intent"] == "await_confirmation"
    assert payment(client, agent.h, target["code"])["status"] == "pending"


def test_new_command_cancels_the_waiting_one(client):
    agent = manager(client, "en")
    target = first_payment(client, agent.h, "pending")
    old = agent.say(f"approve {target['code']}")["pending_action"]["id"]
    out = agent.say("how much stock is available")
    assert out["intent"] == "inventory" and out["pending_action"] is None and "cancelled" in out["reply"]
    assert client.post(f"/api/ai/actions/{old}/confirm", headers=agent.h, json={}).status_code == 400
    assert payment(client, agent.h, target["code"])["status"] == "pending"


def test_only_the_latest_request_can_be_confirmed(client):
    h = login(client, "manager")
    a, b = Agent(client, h, "en"), Agent(client, h, "en")
    pend = first_payment(client, h, "pending")
    appr = first_payment(client, h, "approved")
    old = a.say(f"approve {pend['code']}")["pending_action"]["id"]
    b.say(f"release {appr['code']}")
    assert client.post(f"/api/ai/actions/{old}/confirm", headers=h, json={}).status_code == 400
    assert payment(client, h, pend["code"])["status"] == "pending"


def test_staff_cannot_approve_and_nobody_else_can_confirm(client):
    h = login(client, "manager")
    mgr = Agent(client, h, "en")
    pid = mgr.say(f"approve {first_payment(client, h, 'pending')['code']}")["pending_action"]["id"]
    staff_h = login(client, "staff")
    assert client.post(f"/api/ai/actions/{pid}/confirm", headers=staff_h, json={}).status_code == 404
    assert client.post(f"/api/ai/actions/{pid}/confirm", headers=login(client, "farmer"), json={}).status_code == 404
    staff = Agent(client, staff_h, "en")
    out = staff.say("approve all payments")
    assert out["pending_action"] is None and out["error"] and "manager" in out["reply"]


@pytest.mark.parametrize("lang,text,expected", [
    ("hinglish", "payment approve karo", "sirf FPO manager"),
    ("hi", "भुगतान मंज़ूर करो", "सिर्फ़ FPO मैनेजर"),
    ("en", "approve the dispatch proposals", "Only an FPO manager"),
])
def test_staff_refused_before_any_follow_up_question(client, lang, text, expected):
    out = Agent(client, login(client, "staff"), lang).say(text)
    assert expected in out["reply"] and not out["needs"] and out["pending_action"] is None and out["error"]


def test_failure_is_reported_as_failure(client):
    agent = manager(client, "en")
    target = first_payment(client, agent.h, "pending")
    agent.say(f"approve {target['code']}")
    # someone else approves it in the dashboard before the voice confirmation arrives
    assert client.post(f"/api/payments/{target['id']}/approve", headers=agent.h).status_code == 200
    out = agent.say("confirm")
    assert out["execution"]["ok"] is False and not out["execution"]["succeeded"] and out["changed"] is False
    assert "failed" in out["reply"].lower() and "nothing was changed" in out["reply"].lower()
    assert out["data"]["action"]["status"] == "failed"


def test_partial_failure_is_reported_item_by_item(client):
    agent = manager(client, "en")
    pend = [p for p in get(client, agent.h, "/api/payments") if p["status"] == "pending"]
    assert len(pend) >= 2
    agent.say("approve all payments")
    client.post(f"/api/payments/{pend[0]['id']}/approve", headers=agent.h)
    out = agent.say("confirm")
    assert len(out["execution"]["failed"]) == 1 and len(out["execution"]["succeeded"]) == len(pend) - 1
    assert "partly" in out["reply"].lower() and pend[0]["code"] in out["reply"]


def test_confirm_button_endpoint_reports_the_result(client):
    agent = manager(client, "hi")
    target = first_payment(client, agent.h, "pending")
    pa = agent.say(f"{target['code']} भुगतान मंज़ूर करो")["pending_action"]
    r = client.post(f"/api/ai/actions/{pa['id']}/confirm", headers=agent.h, json={"language": "hi"}).json()
    assert r["execution"]["ok"] and target["code"] in r["reply"] and "मंज़ूर" in r["reply"]


# ------------------------------------------------------------------ full workflows
def test_dispatch_by_voice(client):
    agent = manager(client)
    soy = lambda: round(sum(i["quantity_kg"] for i in get(client, agent.h, "/api/inventory") if i["crop"] == "Soybean"), 2)  # noqa: E731
    before = soy()
    out = agent.say("Soybean ke liye dispatch proposal prepare karo.")
    assert out["intent"] == "propose_dispatch" and out["data"]["proposals"] and soy() == before
    out = agent.say("dispatch proposals approve karo")
    pa = out["pending_action"]
    assert pa["action_type"] == "dispatch_approve" and soy() == before
    out = agent.say("confirm")
    assert out["execution"]["ok"]
    assert soy() == pytest.approx(before - pa["payload"]["total_kg"])
    first = pa["payload"]["items"][0]["ref"]
    for command, status in ((f"{first} transit mark karo", "in_transit"), (f"{first} delivered mark karo", "delivered")):
        agent.say(command)
        assert agent.say("confirm")["execution"]["ok"]
        assert next(d for d in get(client, agent.h, "/api/dispatches") if d["code"] == first)["status"] == status


def test_clarifications_for_quantity_reason_and_weighment(client):
    agent = manager(client, "en")
    assert agent.say("Ramlal brought 3 bags of wheat")["needs"] == ["quantity_kg"]
    assert agent.say("150")["pending_action"]["payload"]["quantity_kg"] == 150
    agent.say("cancel")
    submitted = get(client, agent.h, "/api/collections?status=submitted")
    code = submitted[0]["code"]
    assert agent.say(f"reject {code}")["needs"] == ["reason"]
    out = agent.say("the produce is damp")
    assert out["pending_action"]["payload"]["reason"] == "the produce is damp"
    agent.say("cancel")
    assert agent.say(f"record weighment for {code}")["needs"] == ["weighment"]
    item = agent.say("weight 100 moisture 11 foreign matter 1.5")["pending_action"]["payload"]["items"][0]
    assert (item["quantity_kg"], item["grade"]) == (100, "B")
    assert next(c for c in get(client, agent.h, "/api/collections") if c["code"] == code)["status"] == "submitted"


# ------------------------------------------------------------------ Farmer App <-> Manager App
def test_farmer_and_manager_share_data_by_voice(client):
    farmer = login(client, "farmer")  # Ramlal
    mgr = manager(client)
    r = client.post("/api/ai/command", headers=farmer, json={"text": "Maine aaj 140 kg soybean FPO ko diya hai"}).json()
    col = client.post(f"/api/ai/actions/{r['pending_action']['id']}/confirm", headers=farmer, json={}).json()["collection"]

    today = mgr.say("Aaj kitna soybean collect hua?")
    assert today["data"]["declared_kg"] == 140 and today["data"]["records"][0]["code"] == col["code"]

    mgr.say(f"{col['code']} weight 138 moisture 9 foreign matter 0.5 aur accept karo")
    out = mgr.say("confirm")
    assert out["execution"]["ok"] and len(out["execution"]["succeeded"]) == 2
    pay = next(p for p in get(client, farmer, "/api/farmer/payments") if p["collection_code"] == col["code"])
    assert pay["status"] == "pending" and pay["quantity_kg"] == 138

    for command, status in ((f"{pay['code']} approve karo", "approved"), (f"{pay['code']} payment release karo", "paid")):
        mgr.say(command)
        assert mgr.say("confirm")["execution"]["ok"]
        mine = next(p for p in get(client, farmer, "/api/farmer/payments") if p["code"] == pay["code"])
        assert mine["status"] == status
    assert mine["reference"].startswith("DEMO-UTR-")
    assert any(mine["reference"] in n["title"] for n in get(client, farmer, "/api/farmer/notifications"))


def test_manager_voice_entry_appears_in_farmer_app(client):
    farmer = login(client, "farmer")
    mgr = manager(client, "hi")
    mgr.say("रामलाल से 75 किलो गेहूं आया")
    code = mgr.say("हां कन्फर्म")["execution"]["succeeded"][0]["ref"]
    mine = get(client, farmer, "/api/farmer/collections")
    assert any(c["code"] == code and c["declared_qty_kg"] == 75 for c in mine)


def test_farmer_assistant_is_unchanged(client):
    h = login(client, "farmer")
    out = client.post("/api/ai/command", headers=h, json={"text": "Mera payment batao"}).json()
    assert out["provider"]["id"] == "mock-rules" and "metrics" not in out


# ------------------------------------------------------------------ optional Claude interpreter
def claude_on(monkeypatch, post):
    from app.ai import manager_llm
    monkeypatch.setattr(manager_llm, "get_settings",
                        lambda: SimpleNamespace(anthropic_api_key="test-key", anthropic_model="claude-haiku-5-5"))
    monkeypatch.setattr(manager_llm, "_post", post)


def tool_reply(**data):
    return {"content": [{"type": "tool_use", "name": "route_command", "input": data}]}


def test_claude_only_routes_and_answers_still_come_from_database(client, monkeypatch):
    sent = []

    def post(body, key):
        sent.append(body)
        return tool_reply(intent="payments")

    claude_on(monkeypatch, post)
    agent = manager(client, "en")
    out = agent.say("who is still owed")
    assert out["interpreter"] == "claude" and out["intent"] == "payments"
    assert out["data"]["farmers"] == len({p["farmer_id"] for p in get(client, agent.h, "/api/payments") if p["status"] != "paid"})
    assert "Patidar" not in str(sent[0]), "no farmer records are sent to the model"


def test_claude_cannot_confirm_or_override_a_negation(client, monkeypatch):
    claude_on(monkeypatch, lambda body, key: tool_reply(intent="approve_payment", all_items=True))
    agent = manager(client, "en")
    assert agent.say("please never approve these")["pending_action"] is None
    assert agent.say("approve all payments")["pending_action"]
    statuses = lambda: [p["status"] for p in get(client, agent.h, "/api/payments")]  # noqa: E731
    before = statuses()
    out = agent.say("hmm maybe later")
    assert out["execution"] is None and statuses() == before


def test_claude_failure_falls_back_to_offline_rules(client, monkeypatch):
    def broken(body, key):
        raise TimeoutError

    claude_on(monkeypatch, broken)
    out = manager(client, "en").say("how much stock is available")
    assert out["interpreter"] == "rules" and out["intent"] == "inventory"
