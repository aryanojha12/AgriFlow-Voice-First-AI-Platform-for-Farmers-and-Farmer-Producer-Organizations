"""Voice-first manager agent: understand -> look up / prepare -> explain -> confirm -> execute.

Understanding is offline rules (manager_nlu), optionally helped by Claude (manager_llm) when an API
key is configured. Everything else is deterministic: data comes from manager_tools, wording from
manager_replies, and changes happen only through manager_actions after an explicit confirmation.
"""
import dataclasses
import re
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import today
from ..models import Collection, Crop, DispatchProposal, Farmer, Harvest, InputOrder, MachineryBooking, Payment, PendingAction, Vehicle
from ..security import Actor
from ..services.common import ServiceError
from . import actions, manager_llm, manager_nlu, nlp
from . import manager_replies as R
from .manager_lexicon import STOPWORDS, concepts_of, tokenize
from .manager_nlu import Command
from .tools import run_tool

L = R.L
RULES_PROVIDER = {"id": "mock-rules", "label": "Offline rules (no LLM)", "is_llm": False}
CLAUDE_PROVIDER = {"id": "claude", "label": "Claude understanding + database replies", "is_llm": True}
ACTION_INTENTS = {"approve_payment", "release_payment", "reject_payment", "approve_dispatch", "reject_dispatch", "advance_dispatch",
                  "record_weighment", "accept_collection", "reject_collection", "input_status", "booking_status",
                  "receive_harvest", "procurement_entry", "ask_action_domain"}


class Ask(Exception):
    """The agent needs one more detail before it can continue."""

    def __init__(self, reply: str, ask: dict | None = None, needs: str = "detail", suggestions: list | None = None):
        super().__init__(reply)
        self.reply, self.ask, self.needs, self.suggestions = reply, ask, needs, suggestions or []


class Turn:
    def __init__(self, db: Session, actor: Actor, text: str, lang: str, ctx: dict, source: str, alternatives: list):
        self.db, self.actor, self.text, self.lang, self.ctx, self.source = db, actor, text, lang, ctx, source
        self.alternatives = alternatives
        crops = list(db.scalars(select(Crop)))
        self.crop_names = {c.name_en: c.name_hi for c in crops}
        self.crops = {c.id: c for c in crops}
        self.interpreter = "rules"
        self.resp = {"provider": RULES_PROVIDER, "language": lang, "input": text, "intent": None, "understood": True,
                     "interpreter": "rules", "reply": "", "speak": "", "needs": [], "context": None, "pending_action": None,
                     "data": None, "metrics": [], "table": None, "cards": [], "report": None, "view": None, "navigate": None,
                     "suggestions": [], "tool_calls": [], "execution": None, "changed": False, "error": None}
        self.last = dict(ctx.get("last") or {})

    # -------------------------------------------------------------- tools
    def call(self, name: str, args: dict) -> dict:
        out = run_tool(self.db, self.actor, name, args)
        records = sum(len(v) for v in out.values() if isinstance(v, list))
        shown = {k: v for k, v in args.items() if v not in (None, "", False) and k != "raw_command"}
        self.resp["tool_calls"].append({"tool": name, "args": shown, "records": records or None})
        return out

    def crop_name(self, crop_id: int | None) -> str:
        c = self.crops.get(crop_id)
        if not c:
            return ""
        return c.name_hi if self.lang == "hi" else c.name_en.lower()

    # -------------------------------------------------------------- understanding
    def understand(self, text: str) -> Command:
        cmd = manager_nlu.understand(self.db, text, self.ctx)
        if manager_llm.enabled():
            data = manager_llm.interpret(text, self.lang, [c.code for c in self.crops.values()], self.last.get("intent"))
            if data:
                cmd = self._merge_llm(cmd, data)
        return cmd

    def _merge_llm(self, cmd: Command, data: dict) -> Command:
        self.interpreter = "claude"
        intent = data["intent"]
        # explicit record codes and negations are read by rules; the model cannot override a "do not"
        if cmd.negated and intent in ACTION_INTENTS:
            return cmd
        if intent != "help" or cmd.intent == "help":
            cmd.intent = intent
        for code in data.get("record_codes") or []:
            m = re.fullmatch(r"([A-Z]+)-?0*(\d+)", str(code).upper())
            if m and m.group(1) in ("PAY", "DSP", "ORD", "COL", "INP", "MCH", "HRV"):
                cmd.codes.setdefault(m.group(1), f"{m.group(1)}-{int(m.group(2)):04d}")
        name = (data.get("farmer_name") or "").strip()
        if name and not (cmd.farmer_id or cmd.farmer_choices):
            found = manager_nlu.match_farmers(self.db, tokenize(name), frozenset())
            if found:
                top = [f for s, f in found if s >= found[0][0] - 0.3]
                if len(top) == 1 and found[0][0] >= 1.5:
                    cmd.farmer_id, cmd.unknown_farmer = top[0].id, None
                else:
                    cmd.farmer_choices = [f.id for f in top[:6]]
            else:
                cmd.unknown_farmer = name
                cmd.suggestions_ids = manager_nlu.closest_farmers(self.db, name)
        if data.get("crop_code") and not cmd.crop_id:
            cmd.crop_id = next((c.id for c in self.crops.values() if c.code == data["crop_code"]), None)
        if data.get("period") and not cmd.period:
            cmd.date_from, cmd.date_to, cmd.period = manager_nlu.parse_period(
                [{"week": "week", "month": "month", "today": "today", "yesterday": "yesterday", "all": "overall"}[data["period"]]], "")
        if data.get("quantity_kg") and not cmd.qty:
            cmd.qty = {"kg": float(data["quantity_kg"]), "unit": "kg", "ambiguous_unit": False}
        cmd.all_items = cmd.all_items or bool(data.get("all_items"))
        cmd.status = cmd.status or data.get("status")
        return cmd

    def best_command(self) -> Command:
        """Uses the recogniser's other guesses only when the first one cannot be understood."""
        cmd = self.understand(self.text)
        if cmd.understood and not cmd.unknown_farmer:
            return cmd
        for alt in self.alternatives:
            other = manager_nlu.understand(self.db, alt, self.ctx)
            if other.understood and not other.unknown_farmer and other.intent not in ACTION_INTENTS:
                self.resp["input"] = alt
                self.text = alt
                return other
        return cmd

    # -------------------------------------------------------------- farmer resolution
    def farmer_label(self, f: Farmer) -> str:
        return (f.name_hi if self.lang == "hi" and f.name_hi else f.name)

    def require_farmer(self, cmd: Command) -> Farmer:
        if cmd.farmer_id:
            return self.db.get(Farmer, cmd.farmer_id)
        lang = self.lang
        keep = self.stash(cmd, "farmer")
        key = "farmer_pay" if cmd.intent in ("farmer_payment", "approve_payment", "release_payment") else "farmer_detail"
        if cmd.unknown_farmer:
            name = cmd.unknown_farmer.title() if cmd.unknown_farmer.isascii() else cmd.unknown_farmer
            near = [self.db.get(Farmer, i) for i in cmd.suggestions_ids]
            text = L(lang, f"No farmer named {name} is registered with this FPO.", f"{name} नाम का कोई किसान इस FPO में रजिस्टर्ड नहीं है।",
                     f"{name} naam ka koi kisan is FPO mein registered nahi hai.")
            if near:
                opts = ", ".join(f"{self.farmer_label(f)} ({f.code}, {f.village})" for f in near)
                text += " " + L(lang, f"Did you mean {opts}? Please say the full name.", f"क्या आपका मतलब {opts} है? पूरा नाम बोलें।",
                                f"Kya aapka matlab {opts} hai? Poora naam bolein.")
            raise Ask(text, keep, "farmer", [R.say(lang, key, name=self.farmer_label(f)) for f in near])
        if len(cmd.farmer_choices) == 1:
            f = self.db.get(Farmer, cmd.farmer_choices[0])
            keep["choices"] = [f.id]
            opt = f"{self.farmer_label(f)} ({f.code}, {f.village})"
            raise Ask(L(lang, f"Did you mean {opt}? Please say the full name.", f"क्या आपका मतलब {opt} है? पूरा नाम बोलें।",
                        f"Kya aapka matlab {opt} hai? Poora naam bolein."), keep, "farmer", [R.say(lang, key, name=self.farmer_label(f))])
        if cmd.farmer_choices:
            near = [self.db.get(Farmer, i) for i in cmd.farmer_choices]
            keep["choices"] = [f.id for f in near]
            opts = ", ".join(f"{self.farmer_label(f)} ({f.code}, {f.village})" for f in near)
            raise Ask(L(lang, f"More than one farmer matches: {opts}. Which one?", f"एक से ज़्यादा किसान मिलते हैं: {opts}। कौन से?",
                        f"Ek se zyada kisan match karte hain: {opts}. Kaunse?"), keep, "farmer",
                      [R.say(lang, key, name=self.farmer_label(f)) for f in near])
        raise Ask(L(lang, "Which farmer? Please say the name.", "कौन से किसान? नाम बोलें।", "Kaunse kisan? Naam bolein."), keep, "farmer")

    # -------------------------------------------------------------- clarification memory
    def stash(self, cmd: Command, field: str) -> dict:
        keys = ("intent", "farmer_id", "crop_id", "buyer_id", "village", "grade", "codes", "period", "qty", "weighed",
                "moisture", "foreign", "reason", "status", "all_items", "vehicle_hint")
        data = {k: getattr(cmd, k) for k in keys}
        data["date_from"] = cmd.date_from.isoformat() if cmd.date_from else None
        data["date_to"] = cmd.date_to.isoformat() if cmd.date_to else None
        data["accept"] = "ACCEPT" in cmd.concepts
        return {"field": field, "cmd": data}

    def restore(self, saved: dict) -> Command:
        data = dict(saved["cmd"])
        accept = data.pop("accept", False)
        for k in ("date_from", "date_to"):
            data[k] = date.fromisoformat(data[k]) if data.get(k) else None
        names = {f.name for f in dataclasses.fields(Command)}
        cmd = Command(**{k: v for k, v in data.items() if k in names and v is not None})
        if accept:
            cmd.concepts = {"ACCEPT"}
        return cmd

    def answer_to(self, ask: dict) -> Command | None:
        """If the utterance answers the open question, returns the completed command."""
        new = manager_nlu.understand(self.db, self.text, self.ctx)
        old = self.restore(ask)
        field = ask["field"]
        fresh = bool(new.concepts & {"SHOW", "HOWMANY", "REPORT", "STATUS", "OPEN", "HELP"})
        if field == "farmer":
            chosen = new.farmer_id
            if not chosen and ask.get("choices") and new.farmer_choices:
                both = [i for i in new.farmer_choices if i in ask["choices"]]
                chosen = both[0] if len(both) == 1 else None
            if not chosen and ask.get("choices") and new.village:
                both = [i for i in ask["choices"] if self.db.get(Farmer, i).village == new.village]
                chosen = both[0] if len(both) == 1 else None
            if chosen and (new.intent in ("help", "farmer_details", old.intent) and not new.concepts & {"REPORT", "STOCK", "ORDER"}):
                old.farmer_id = chosen
                return old
            return None
        if field == "quantity":
            qty = nlp.extract_quantity(self.text)
            if qty and not fresh:
                old.qty = {**qty, "ambiguous_unit": False}
                return old
            return None
        if field == "reason":
            if fresh or new.codes or len(new.tokens) < 1:
                return None
            old.reason = self.text.strip(" .।")
            return old
        if field == "weighment":
            numbers = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", " ".join(new.tokens))]
            got = {k: getattr(new, k) for k in ("weighed", "moisture", "foreign") if getattr(new, k) is not None}
            if not got and numbers and not fresh:
                missing = [k for k in ("weighed", "moisture", "foreign") if getattr(old, k) is None]
                got = dict(zip(missing, numbers))
            if got:
                for k, v in got.items():
                    setattr(old, k, v)
                return old
            return None
        if field == "which":
            if fresh or (new.concepts & {"APPROVE", "RELEASE", "REJECT", "ACCEPT"} and new.intent != old.intent):
                return None
            if new.codes or new.farmer_id or new.buyer_id or new.all_items or new.crop_id:
                old.codes = new.codes or old.codes
                old.farmer_id = new.farmer_id or old.farmer_id
                old.buyer_id = new.buyer_id or old.buyer_id
                old.crop_id = new.crop_id or old.crop_id
                old.all_items = new.all_items or old.all_items
                return old
            return None
        return None

    # -------------------------------------------------------------- confirmation
    def pending_row(self) -> PendingAction | None:
        pid = self.ctx.get("pending_action_id")
        if not isinstance(pid, int):
            return None
        row = self.db.get(PendingAction, pid)
        return row if row and row.user_id == self.actor.user.id and row.status == "pending" else None

    def offer(self, pa: dict, intent: str) -> None:
        """Shows a prepared action and asks for explicit confirmation."""
        desc = R.describe(pa, self.lang)
        pa["display"] = desc
        self.resp.update(intent=intent, pending_action=pa, needs=["confirmation"],
                         reply=f"{desc['effect']} {R.confirm_hint(self.lang)}")

    def run_confirm(self, row: PendingAction) -> None:
        lang = self.lang
        action, payload = row.action_type, dict(row.payload)
        out = actions.confirm(self.db, self.actor, row.id, via=self.via())
        ex = out["execution"]
        self.resp.update(intent="confirm_action", execution=ex, changed=bool(ex["succeeded"]), data=out,
                         reply=R.execution_reply(action, payload, ex, lang),
                         view={"payment": "payments", "dispatch": "dispatch", "collection": "collections", "create": "collections"}
                         .get(action.split("_")[0], "requests"))
        self.resp["tool_calls"].append({"tool": f"execute:{action}", "args": {"action_id": row.id}, "records": len(ex["succeeded"])})
        code = ex["succeeded"][-1]["ref"] if ex["succeeded"] else None
        if code:
            self.last = {"intent": "confirm_action", "code": code, "view": self.resp["view"], "farmer_id": self.last.get("farmer_id")}
        if action == "payment_approve" and ex["succeeded"]:
            R.suggest(self.resp, lang, *([("release_pay", {"code": code})] if len(ex["succeeded"]) == 1 else []), "pending_pay")
        elif action == "dispatch_approve" and ex["succeeded"]:
            R.suggest(self.resp, lang, ("transit", {"code": code}), "dispatch_status", "stock")
        elif action == "create_collection" and ex["succeeded"]:
            qty = payload["quantity_kg"]
            R.suggest(self.resp, lang, ("weigh", {"code": code, "qty": f"{qty:g}"}), "collections_today")
        elif action == "collection_weigh" and ex["succeeded"] and not payload.get("accept"):
            R.suggest(self.resp, lang, ("accept", {"code": payload["items"][0]["ref"]}), "stock")
        else:
            R.suggest(self.resp, lang, "pending_work", "daily_report")

    def via(self) -> str:
        return "ai_claude" if self.interpreter == "claude" else "ai_mock"

    def keep_pending(self, row: PendingAction, reply: str) -> None:
        from .. import serializers as S
        pa = S.pending_action(row)
        pa["display"] = R.describe(pa, self.lang)
        self.resp.update(intent="await_confirmation", pending_action=pa, needs=["confirmation"], reply=reply)

    # -------------------------------------------------------------- main
    def run(self) -> dict:
        lang = self.lang
        row = self.pending_row()
        decision = manager_nlu.read_confirmation(self.text)
        said, _ = concepts_of(tokenize(self.text))
        nothing_changed = L(lang, "Cancelled. Nothing was changed.", "रद्द कर दिया। कुछ भी नहीं बदला।", "Cancel kar diya. Kuch nahi badla.")
        try:
            if row:
                kind = row.action_type.split("_")[0]
                other_kind = (("PAY" in said and kind != "payment") or (said & {"DISPATCH", "PROPOSAL"} and kind != "dispatch"))
                if decision == "confirm" and not other_kind:
                    self.run_confirm(row)
                elif decision == "cancel":
                    actions.cancel(self.db, self.actor, row.id)
                    self.resp.update(intent="cancel_action", reply=nothing_changed)
                elif decision in ("weak", "confirm"):
                    self.keep_pending(row, L(lang, "I need a clear confirmation. ", "साफ़ पुष्टि चाहिए। ", "Saaf confirmation chahiye. ")
                                      + R.describe({"action_type": row.action_type, "payload": row.payload}, lang)["title"] + ": "
                                      + R.confirm_hint(lang) + " " + L(lang, "Nothing has been changed yet.", "अभी कुछ नहीं बदला है।", "Abhi kuch nahi badla hai."))
                else:
                    cmd = self.best_command()
                    if cmd.understood and cmd.intent not in ("help", "noop"):
                        actions.cancel(self.db, self.actor, row.id)
                        self.execute(cmd)
                        self.resp["reply"] = L(lang, "The earlier request was cancelled without changes. ", "पिछला अनुरोध बिना बदलाव के रद्द किया। ",
                                               "Pichhli request bina badlav ke cancel ki. ") + self.resp["reply"]
                    elif cmd.intent == "noop":
                        actions.cancel(self.db, self.actor, row.id)
                        self.resp.update(intent="cancel_action", reply=nothing_changed)
                    else:
                        self.keep_pending(row, L(lang, "I did not catch a confirmation. ", "पुष्टि समझ नहीं आई। ", "Confirmation samajh nahi aaya. ")
                                          + R.confirm_hint(lang))
            else:
                ask = self.ctx.get("ask")
                domain = said & {"PAY", "DISPATCH", "PROPOSAL", "COLLECT"}
                if ask and decision == "cancel":
                    self.resp.update(intent="cancel_action", reply=nothing_changed)
                elif ask and (completed := self.answer_to(ask)):
                    self.execute(completed)
                elif decision != "other" and not domain:
                    reply = (nothing_changed if decision == "cancel" else
                             L(lang, "There is nothing waiting for confirmation.", "पुष्टि के लिए कुछ बाकी नहीं है।", "Confirm karne ke liye kuch pending nahi hai."))
                    self.resp.update(intent="nothing_to_confirm", reply=reply)
                    R.suggest(self.resp, lang, "pending_work", "pending_pay")
                else:
                    self.execute(self.best_command())
        except Ask as a:
            self.resp.update(reply=a.reply, needs=[a.needs], suggestions=a.suggestions)
            self.pending_ask = a.ask
        except ServiceError as e:
            self.db.rollback()
            why = e.message.rstrip(" .")
            self.resp.update(reply=L(lang, f"I could not do that: {why}.", f"यह नहीं हो सका: {why}।", f"Yeh nahi ho saka: {why}."), error=e.message)
        return self.finish()

    def finish(self) -> dict:
        r = self.resp
        pa = r["pending_action"]
        r["context"] = {"last": self.last, "pending_action_id": pa["id"] if pa else None, "ask": getattr(self, "pending_ask", None)}
        r["interpreter"] = self.interpreter
        r["provider"] = CLAUDE_PROVIDER if self.interpreter == "claude" else RULES_PROVIDER
        r["speak"] = R.speakable(r["reply"], self.lang)
        return r

    def execute(self, cmd: Command) -> None:
        self.resp.update(intent=cmd.intent, understood=cmd.understood)
        HANDLERS.get(cmd.intent, Turn.do_help)(self, cmd)
        remembered = {"intent": cmd.intent, "farmer_id": cmd.farmer_id or self.last.get("farmer_id"), "crop_id": cmd.crop_id,
                      "view": self.resp["view"] or self.last.get("view"), "period": cmd.period,
                      "date_from": cmd.date_from.isoformat() if cmd.date_from else None,
                      "date_to": cmd.date_to.isoformat() if cmd.date_to else None}
        if cmd.intent not in ("help", "noop", "navigate"):
            table = self.resp["table"]
            single = table and len(table["rows"]) == 1 and re.fullmatch(r"[A-Z]{3}-\d{4}", str(table["rows"][0][0]))
            remembered["code"] = table["rows"][0][0] if single else None
            self.last = remembered

    # -------------------------------------------------------------- conversation
    def do_help(self, cmd: Command) -> None:
        lang = self.lang
        if "GREET" in cmd.concepts:
            name = self.actor.name.split()[0]
            reply = L(lang, f"Hello {name}. ", f"नमस्ते {name}। ", f"Namaste {name}. ") + R.help_text(lang)
        elif "HELP" in cmd.concepts:
            reply = R.help_text(lang)
        else:
            self.resp["understood"] = False
            reply = L(lang, f"I did not understand \"{self.text}\". Please say it another way. ", f"\"{self.text}\" समझ नहीं आया। कृपया दूसरी तरह बोलें। ",
                      f"\"{self.text}\" samajh nahi aaya. Doosre tareeke se bolein. ") + R.help_text(lang)
        self.resp.update(intent="help", reply=reply)
        R.suggest(self.resp, lang, *R.HELP_SUGGEST)

    def do_noop(self, cmd: Command) -> None:
        self.resp["reply"] = L(self.lang, "Okay. I have not changed anything.", "ठीक है। मैंने कुछ नहीं बदला।", "Theek hai. Maine kuch nahi badla.")

    def do_navigate(self, cmd: Command) -> None:
        name = R.PAGE_NAMES[cmd.page][R.LANGS.index(self.lang)]
        self.resp.update(navigate=cmd.page, view=cmd.page,
                         reply=L(self.lang, f"Opening {name}.", f"{name} खोल रहा हूं।", f"{name.capitalize()} khol raha hoon."))

    # -------------------------------------------------------------- farmers
    def _profile(self, cmd: Command, presenter) -> None:
        f = self.require_farmer(cmd)
        data = self.call("get_farmer", {"farmer_id": f.id})
        self.resp["data"] = data
        presenter(self.resp, cmd, data, self.lang)

    def do_farmer_details(self, cmd):
        names = {c.code: c.name_hi for c in self.crops.values()}
        self._profile(cmd, lambda resp, c, data, lang: R.present_farmer_details(resp, c, data, lang, names))

    def do_farmer_payment(self, cmd):
        self._profile(cmd, R.present_farmer_payment)

    def do_farmer_submissions(self, cmd):
        self._profile(cmd, R.present_farmer_submissions)

    def do_farmers_list(self, cmd):
        crop = self.crops.get(cmd.crop_id)
        data = self.call("list_farmers", {"village": cmd.village, "crop_code": crop.code if crop else None})
        self.resp["data"] = data
        R.present_farmers_list(self.resp, cmd, data, self.lang)

    def do_farmers_pending_info(self, cmd):
        data = self.call("farmers_pending_info", {})
        self.resp["data"] = data
        R.present_farmers_pending(self.resp, cmd, data, self.lang)

    # -------------------------------------------------------------- collections
    def _collections(self, cmd) -> dict:
        data = self.call("collection_summary", {
            "date_from": cmd.date_from.isoformat() if cmd.date_from else None,
            "date_to": cmd.date_to.isoformat() if cmd.date_to else None,
            "crop_id": cmd.crop_id, "farmer_id": cmd.farmer_id, "village": cmd.village})
        self.resp["data"] = data
        return data

    def do_collection_summary(self, cmd):
        if cmd.unknown_farmer or cmd.farmer_choices:
            self.require_farmer(cmd)
        R.present_collections(self.resp, cmd, self._collections(cmd), self.lang, self.crop_name(cmd.crop_id))

    def do_report_collection(self, cmd):
        if not cmd.period:
            cmd.date_from = cmd.date_to = today()
            cmd.period = "today"
        R.present_report_collection(self.resp, cmd, self._collections(cmd), self.lang, self.crop_name(cmd.crop_id))

    def do_grading_records(self, cmd):
        if cmd.unknown_farmer or cmd.farmer_choices:
            self.require_farmer(cmd)
        data = self.call("quality_records", {
            "crop_id": cmd.crop_id, "farmer_id": cmd.farmer_id, "grade": cmd.grade,
            "date_from": cmd.date_from.isoformat() if cmd.date_from else None,
            "date_to": cmd.date_to.isoformat() if cmd.date_to else None,
            "only": "awaiting_weighment" if "WEIGH" in cmd.concepts and "PEND" in cmd.concepts else None})
        self.resp["data"] = data
        R.present_grading(self.resp, cmd, data, self.lang)

    def do_collection_record(self, cmd):
        data = self.call("get_collection", {"code": cmd.codes["COL"]})
        self.resp["data"] = data
        R.present_collection_record(self.resp, cmd, data, self.lang)

    # -------------------------------------------------------------- stock, orders, dispatch
    def do_inventory(self, cmd):
        data = self.call("get_inventory", {"crop_id": cmd.crop_id})
        self.resp["data"] = data
        R.present_inventory(self.resp, cmd, data, self.lang, self.crop_names, self.crop_name(cmd.crop_id))

    def do_report_inventory(self, cmd):
        data = self.call("get_inventory", {"crop_id": cmd.crop_id})
        self.resp["data"] = data
        R.present_report_inventory(self.resp, cmd, data, self.lang, self.crop_names, self.crop_name(cmd.crop_id))

    def do_stock_vs_orders(self, cmd):
        data = self.call("stock_vs_orders", {"crop_id": cmd.crop_id})
        self.resp["data"] = data
        R.present_stock_vs_orders(self.resp, cmd, data, self.lang, self.crop_names)

    def do_match_orders(self, cmd):
        data = self.call("match_orders", {"crop_id": cmd.crop_id})
        self.resp["data"] = data
        R.present_match(self.resp, cmd, data, self.lang)

    def do_orders(self, cmd):
        data = self.call("get_orders", {"code": cmd.codes.get("ORD"), "crop_id": cmd.crop_id, "buyer_id": cmd.buyer_id,
                                        "include_closed": "ALL" in cmd.concepts and "PEND" not in cmd.concepts})
        self.resp["data"] = data
        R.present_orders(self.resp, cmd, data, self.lang, self.crop_names)

    def do_dispatch_status(self, cmd):
        data = self.call("get_dispatches", {"code": cmd.codes.get("DSP"), "crop_id": cmd.crop_id, "buyer_id": cmd.buyer_id})
        self.resp["data"] = data
        R.present_dispatches(self.resp, cmd, data, self.lang)

    def do_propose_dispatch(self, cmd):
        if cmd.codes.get("ORD") or cmd.buyer_id:
            orders = self.call("get_orders", {"code": cmd.codes.get("ORD"), "buyer_id": cmd.buyer_id, "crop_id": cmd.crop_id})["orders"]
            if not orders:
                raise ServiceError("There is no open order for this buyer")
            data = self.call("propose_for_orders", {"order_ids": [o["id"] for o in orders], "crop_id": cmd.crop_id})
        else:
            data = self.call("propose_dispatch", {"crop_id": cmd.crop_id})
        existing = []
        if not data["proposals"]:
            existing = [p for p in self.call("get_dispatches", {"crop_id": cmd.crop_id, "buyer_id": cmd.buyer_id})["dispatches"]
                        if p["status"] == "proposed"]
        self.resp.update(data=data, changed=bool(data["proposals"]))
        R.present_proposals(self.resp, cmd, data, self.lang, existing)

    def do_vehicles(self, cmd):
        data = self.call("get_vehicles", {})
        self.resp["data"] = data
        R.present_vehicles(self.resp, cmd, data, self.lang)

    # -------------------------------------------------------------- payments, reports, queue
    def do_payments(self, cmd):
        data = self.call("get_payments", {"statuses": [cmd.status] if cmd.status == "approved" else ["pending", "approved"]})
        self.resp["data"] = data
        R.present_payments(self.resp, cmd, data, self.lang)

    def do_report_payments(self, cmd):
        data = self.call("get_payments", {"farmer_id": cmd.farmer_id, "statuses": ["pending", "approved"]})
        self.resp["data"] = data
        R.present_report_payments(self.resp, cmd, data, self.lang)

    def do_payment_records(self, cmd):
        args = {"code": cmd.codes.get("PAY")}
        if not args["code"]:
            args["statuses"] = ["paid"]
            if cmd.date_from:
                args.update(date_from=cmd.date_from.isoformat(), date_to=cmd.date_to.isoformat())
        data = self.call("get_payments", args)
        self.resp["data"] = data
        R.present_payment_records(self.resp, cmd, data, self.lang)

    def do_daily_report(self, cmd):
        day = cmd.date_from if cmd.period in ("yesterday", "day") else None
        data = self.call("daily_report", {"date": day.isoformat() if day else None})
        self.resp["data"] = data
        R.present_daily_report(self.resp, cmd, data, self.lang)

    def do_pending_work(self, cmd):
        data = self.call("get_pending_work", {})
        self.resp["data"] = data
        R.present_pending_work(self.resp, cmd, data, self.lang)

    def do_farmer_requests(self, cmd):
        data = self.call("get_farmer_requests", {})
        self.resp["data"] = data
        R.present_requests(self.resp, cmd, data, self.lang)

    # -------------------------------------------------------------- actions (prepare only)
    def _rows(self, model, *conds) -> list:
        return list(self.db.scalars(select(model).where(*conds).order_by(model.id)))

    def _by_code(self, model, code: str):
        row = self.db.scalar(select(model).where(model.code == code))
        if not row:
            raise ServiceError(f"{code} was not found", 404)
        return row

    def _which(self, cmd, options: list) -> None:
        lang = self.lang
        listing = ", ".join(options[:5])
        raise Ask(L(lang, f"Which one? {listing}. Say the code, a name, or \"all\".", f"कौन सा? {listing}। कोड, नाम, या \"सभी\" बोलें।",
                    f"Kaunsa? {listing}. Code, naam, ya \"sabhi\" bolein."), self.stash(cmd, "which"), "which")

    def _say_state(self, ref: str, status: str, view: str) -> None:
        lang = self.lang
        self.resp.update(view=view, reply=L(lang, f"{ref} is {R.st(status, lang)}, so there is nothing to prepare. Nothing was changed.",
                                            f"{ref} की स्थिति \"{R.st(status, lang)}\" है, इसलिए कुछ करने को नहीं है। कुछ नहीं बदला।",
                                            f"{ref} ka status {R.st(status, lang)} hai, isliye kuch karna nahi hai. Kuch nahi badla."))

    def _require_manager(self, view: str) -> bool:
        """Staff are refused before any follow-up question; the tools and services check the role again."""
        if self.actor.role == "manager":
            return True
        self.resp.update(view=view, error="Only an FPO manager can approve or release this", reply=L(
            self.lang, "Only an FPO manager can approve or release this. You are signed in as staff, so nothing was changed.",
            "यह मंज़ूरी या भुगतान सिर्फ़ FPO मैनेजर कर सकते हैं। आप स्टाफ़ के रूप में साइन इन हैं, इसलिए कुछ नहीं बदला।",
            "Approve ya release sirf FPO manager kar sakte hain. Aap staff login mein hain, isliye kuch nahi badla."))
        return False

    def _payment_action(self, cmd, operation: str) -> None:
        if not self._require_manager("payments"):
            return
        lang = self.lang
        need = "pending" if operation == "approve" else "approved"
        code = cmd.codes.get("PAY") or (self.last.get("code") if "PRONOUN" in cmd.concepts and str(self.last.get("code", "")).startswith("PAY") else None)
        if code:
            p = self._by_code(Payment, code)
            if p.status != need:
                self._say_state(p.code, p.status, "payments")
                if operation == "release" and p.status == "pending":
                    R.suggest(self.resp, lang, ("approve_pay", {"code": p.code}))
                if operation == "approve" and p.status == "approved":
                    R.suggest(self.resp, lang, ("release_pay", {"code": p.code}))
                return
            rows = [p]
        else:
            if cmd.unknown_farmer or cmd.farmer_choices:
                self.require_farmer(cmd)
            rows = self._rows(Payment, Payment.status == need)
            if cmd.farmer_id:
                mine = [p for p in rows if p.farmer_id == cmd.farmer_id]
                if not mine:
                    f = self.db.get(Farmer, cmd.farmer_id)
                    other = self._rows(Payment, Payment.farmer_id == f.id, Payment.status == ("approved" if operation == "approve" else "pending"))
                    name = self.farmer_label(f)
                    text = L(lang, f"{name} has no {need} payment. Nothing was changed.", f"{name} का कोई \"{R.st(need, lang)}\" भुगतान नहीं है। कुछ नहीं बदला।",
                             f"{name} ka koi {need} payment nahi hai. Kuch nahi badla.")
                    if other:
                        refs = ", ".join(p.code for p in other)
                        text += " " + (L(lang, f"{refs} is already approved; you can release it.", f"{refs} पहले से मंज़ूर है; इसे रिलीज़ कर सकते हैं।",
                                         f"{refs} pehle se approved hai; ise release kar sakte hain.") if operation == "approve" else
                                       L(lang, f"{refs} still needs approval first.", f"{refs} को पहले मंज़ूरी चाहिए।", f"{refs} ko pehle approval chahiye."))
                        R.suggest(self.resp, lang, ("release_pay" if operation == "approve" else "approve_pay", {"code": other[0].code}))
                    self.resp.update(view="payments", reply=text)
                    return
                rows = mine
            elif not cmd.all_items:
                if len(rows) > 1:
                    self._which(cmd, [f"{p.code} {self.farmer_label(p.farmer)} {R.rs(p.amount)}" for p in rows])
        if not rows:
            self.resp.update(view="payments", reply=L(lang, f"There is no {need} payment. Nothing was changed.", f"कोई \"{R.st(need, lang)}\" भुगतान नहीं है। कुछ नहीं बदला।",
                                                      f"Koi {need} payment nahi hai. Kuch nahi badla."))
            return
        pa = self.call("prepare_payments", {"operation": operation, "payment_ids": [p.id for p in rows]})["pending_action"]
        self.resp["view"] = "payments"
        self.offer(pa, cmd.intent)

    def do_approve_payment(self, cmd):
        self._payment_action(cmd, "approve")

    def do_release_payment(self, cmd):
        self._payment_action(cmd, "release")

    def do_reject_payment(self, cmd):
        self.resp.update(view="payments", reply=L(self.lang, "Payments cannot be rejected or cancelled in this system. Nothing was changed.",
                                                  "इस सिस्टम में भुगतान रद्द नहीं किया जा सकता। कुछ नहीं बदला।",
                                                  "Is system mein payment reject ya cancel nahi hota. Kuch nahi badla."))

    def _dispatch_action(self, cmd, operation: str) -> None:
        if operation == "approve" and not self._require_manager("dispatch"):
            return None
        lang = self.lang
        need = {"approve": "proposed", "reject": "proposed", "in_transit": "approved", "delivered": "in_transit"}[operation]
        code = cmd.codes.get("DSP") or (self.last.get("code") if "PRONOUN" in cmd.concepts and str(self.last.get("code", "")).startswith("DSP") else None)
        if code:
            p = self._by_code(DispatchProposal, code)
            if p.status != need:
                return self._say_state(p.code, p.status, "dispatch")
            rows = [p]
        else:
            rows = self._rows(DispatchProposal, DispatchProposal.status == need)
            if cmd.crop_id:
                rows = [p for p in rows if p.inventory.crop_id == cmd.crop_id]
            if cmd.buyer_id:
                rows = [p for p in rows if p.order.buyer_id == cmd.buyer_id]
            if "ORD" in cmd.codes:
                rows = [p for p in rows if p.order.code == cmd.codes["ORD"]]
            if len(rows) > 1 and operation != "approve" and not cmd.all_items:
                self._which(cmd, [f"{p.code} {R.buyer(p.order.buyer.name)}" for p in rows])
        if not rows:
            self.resp.update(view="dispatch", reply=L(lang, f"There is no dispatch in \"{R.st(need, lang)}\" state for this. Nothing was changed.",
                                                      f"\"{R.st(need, lang)}\" वाला कोई डिस्पैच नहीं है। कुछ नहीं बदला।",
                                                      f"{R.st(need, lang)} wala koi dispatch nahi hai. Kuch nahi badla."))
            R.suggest(self.resp, lang, "propose" if operation in ("approve", "reject") else "dispatch_status")
            return None
        vehicle_id = None
        if cmd.vehicle_hint and operation == "approve":
            vehicle = next((v for v in self._rows(Vehicle) if v.registration.replace(" ", "").endswith(cmd.vehicle_hint)), None)
            if not vehicle:
                raise ServiceError(f"No vehicle number ends with {cmd.vehicle_hint}")
            if len(rows) > 1:
                self._which(cmd, [f"{p.code} {R.buyer(p.order.buyer.name)}" for p in rows])
            if vehicle.status != "available":
                raise ServiceError(f"Vehicle {vehicle.registration} is {vehicle.status}")
            vehicle_id = vehicle.id
        pa = self.call("prepare_dispatch", {"operation": operation, "proposal_ids": [p.id for p in rows], "vehicle_id": vehicle_id})["pending_action"]
        self.resp["view"] = "dispatch"
        self.offer(pa, cmd.intent)

    def do_approve_dispatch(self, cmd):
        self._dispatch_action(cmd, "approve")

    def do_reject_dispatch(self, cmd):
        self._dispatch_action(cmd, "reject")

    def do_advance_dispatch(self, cmd):
        self._dispatch_action(cmd, cmd.status or "in_transit")

    def _collection_targets(self, cmd, statuses: tuple, allow_all: bool) -> list:
        code = cmd.codes.get("COL") or (self.last.get("code") if str(self.last.get("code", "")).startswith("COL") and not cmd.farmer_id else None)
        if code:
            c = self._by_code(Collection, code)
            if c.status not in statuses:
                self._say_state(c.code, c.status, "collections")
                if c.status == "submitted":
                    R.suggest(self.resp, self.lang, ("weigh", {"code": c.code, "qty": f"{c.declared_qty_kg:g}"}))
                return []
            return [c]
        if cmd.unknown_farmer or cmd.farmer_choices:
            self.require_farmer(cmd)
        rows = self._rows(Collection, Collection.status.in_(statuses))
        if cmd.farmer_id:
            rows = [c for c in rows if c.farmer_id == cmd.farmer_id]
        if cmd.crop_id:
            rows = [c for c in rows if c.crop_id == cmd.crop_id]
        if len(rows) > 1 and not (allow_all and cmd.all_items):
            self._which(cmd, [f"{c.code} {self.farmer_label(c.farmer)} {R.kg(c.declared_qty_kg, self.lang)}" for c in rows])
        if not rows:
            self.resp.update(view="collections", reply=L(self.lang, "No collection is waiting for this step. Nothing was changed.",
                                                         "इस काम के लिए कोई कलेक्शन बाकी नहीं है। कुछ नहीं बदला।",
                                                         "Is step ke liye koi collection pending nahi hai. Kuch nahi badla."))
            R.suggest(self.resp, self.lang, "grading")
        return rows

    def do_record_weighment(self, cmd):
        lang = self.lang
        rows = self._collection_targets(cmd, ("submitted", "inspected"), allow_all=False)
        if not rows:
            return
        c = rows[0]
        cmd.codes = {**cmd.codes, "COL": c.code}
        if cmd.weighed is None and cmd.qty:
            cmd.weighed = cmd.qty["kg"]
        missing = [k for k in ("weighed", "moisture", "foreign") if getattr(cmd, k) is None]
        if missing:
            names = {"weighed": L(lang, "weighed quantity", "तौल", "weight"), "moisture": L(lang, "moisture percent", "नमी प्रतिशत", "moisture percent"),
                     "foreign": L(lang, "foreign matter percent", "कचरा प्रतिशत", "kachra percent")}
            asked = ", ".join(names[k] for k in missing)
            raise Ask(L(lang, f"For {c.code} ({self.farmer_label(c.farmer)}), tell me the {asked}.", f"{c.code} ({self.farmer_label(c.farmer)}) के लिए {asked} बताएं।",
                        f"{c.code} ({self.farmer_label(c.farmer)}) ke liye {asked} batayein."), self.stash(cmd, "weighment"), "weighment")
        pa = self.call("prepare_weighment", {"collection_id": c.id, "weighed_qty_kg": cmd.weighed, "moisture_pct": cmd.moisture,
                                             "foreign_matter_pct": cmd.foreign, "accept": "ACCEPT" in cmd.concepts})["pending_action"]
        self.resp["view"] = "collections"
        self.offer(pa, cmd.intent)

    def do_accept_collection(self, cmd):
        rows = self._collection_targets(cmd, ("inspected",), allow_all=True)
        if rows:
            pa = self.call("prepare_collection_decision", {"operation": "accept", "collection_ids": [c.id for c in rows]})["pending_action"]
            self.resp["view"] = "collections"
            self.offer(pa, cmd.intent)

    def do_reject_collection(self, cmd):
        rows = self._collection_targets(cmd, ("submitted", "inspected"), allow_all=False)
        if not rows:
            return
        cmd.codes = {**cmd.codes, "COL": rows[0].code}
        if not cmd.reason or len(cmd.reason) < 3:
            raise Ask(L(self.lang, f"What is the reason for rejecting {rows[0].code}?", f"{rows[0].code} को अस्वीकार करने का कारण क्या है?",
                        f"{rows[0].code} reject karne ka reason kya hai?"), self.stash(cmd, "reason"), "reason")
        pa = self.call("prepare_collection_decision", {"operation": "reject", "collection_ids": [rows[0].id], "reason": cmd.reason})["pending_action"]
        self.resp["view"] = "collections"
        self.offer(pa, cmd.intent)

    def _request_action(self, cmd, kind: str, model, prefix: str) -> None:
        code = cmd.codes[prefix]
        self._by_code(model, code)
        pa = self.call("prepare_request", {"kind": kind, "code": code, "status": cmd.status if kind != "harvest_receive" else ""})["pending_action"]
        self.resp["view"] = "requests"
        self.offer(pa, cmd.intent)

    def do_input_status(self, cmd):
        self._request_action(cmd, "input_status", InputOrder, "INP")

    def do_booking_status(self, cmd):
        self._request_action(cmd, "booking_status", MachineryBooking, "MCH")

    def do_receive_harvest(self, cmd):
        self._request_action(cmd, "harvest_receive", Harvest, "HRV")

    def do_ask_action_domain(self, cmd):
        self.resp.update(needs=["which"], reply=L(self.lang, "Is that for a payment, a dispatch or a collection? Please say the full command.",
                                                  "यह भुगतान, डिस्पैच या कलेक्शन में से किसके लिए है? पूरा आदेश बोलें।",
                                                  "Yeh payment, dispatch ya collection mein se kiske liye hai? Poora command bolein."))
        R.suggest(self.resp, self.lang, "pending_pay", "dispatch_status", "grading")

    def do_procurement_entry(self, cmd):
        lang = self.lang
        f = self.require_farmer(cmd)
        if not cmd.crop_id:
            raise Ask(L(lang, f"Which crop did {f.name} bring? Please say the full entry again.", f"{self.farmer_label(f)} कौन सी फसल लाए? पूरी जानकारी दोबारा बोलें।",
                        f"{f.name} kaunsi fasal laye? Poori entry dobara bolein."), None, "crop")
        if not cmd.qty or cmd.qty.get("ambiguous_unit"):
            raise Ask(L(lang, "How many kilograms in total?", "कुल कितने किलो?", "Kul kitne kg?"), self.stash(cmd, "quantity"), "quantity_kg")
        when = cmd.date_from if cmd.period in ("today", "yesterday", "day") else today()
        pa = self.call("prepare_manager_collection", {"farmer_id": f.id, "crop_id": cmd.crop_id, "quantity_kg": cmd.qty["kg"],
                                                      "collection_date": when.isoformat(), "raw_command": self.text})["pending_action"]
        self.resp["view"] = "collections"
        self.offer(pa, cmd.intent)


HANDLERS = {name[3:]: fn for name, fn in vars(Turn).items() if name.startswith("do_")}


def process(db: Session, actor: Actor, text: str, lang_pref: str | None, context: dict | None, source: str,
            alternatives: list | None = None) -> dict:
    lang = lang_pref if lang_pref in R.LANGS else nlp.detect_language(text, fallback="hinglish")
    ctx = context if isinstance(context, dict) else {}
    alts = [a.strip()[:500] for a in (alternatives or []) if isinstance(a, str) and a.strip() and a.strip() != text][:3]
    return Turn(db, actor, text, lang, ctx, source, alts).run()
