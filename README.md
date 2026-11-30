# AgriFlow

Demo links - 
Farmer App: https://agriflow-voice-farmer.onrender.com
Manager App: https://agriflow-voice-manager.onrender.com

AI-assisted, multilingual, voice-first operations system for Farmer Producer Organizations (FPOs).

Two apps, **one** backend and **one** database:

| Part | Folder | Status |
|---|---|---|
| Shared backend (FastAPI) | `backend/` | ✅ Stage 1 — tested |
| Farmer App (React PWA, mobile) | `farmer-app/` | ✅ Stage 2 — tested in browser |
| Farmer voice/text assistant | `backend/app/ai/` | ✅ farmer commands (mock, rule-based) |
| FPO Manager App (React dashboard) | `manager-app/` | ✅ Stage 3 — tested in browser |
| Manager voice agent (Hindi / English / Hinglish) | `backend/app/ai/manager_*.py`, `manager-app/src/lib/voice.js` | ✅ offline rules, optional Claude interpreter |
| Shared browser helpers (API client, speech) | `shared/` | ✅ |
| Supabase schema | `supabase/schema.sql` | ✅ generated from models |

> **Demo data:** all seeded farmers, buyers, vehicles and orders are fictional and flagged `is_demo`.
> Organisation names carry a "(Demo)" suffix.

---

## Quick start with Docker (one click)

Install Docker Desktop, then double-click `start-docker.bat` (or run `docker compose up -d --build`).
Farmer App: http://localhost:8081 · Manager App: http://localhost:8082 · API: http://localhost:8080/api/health

For public demo links on Render, follow [DEPLOY.md](DEPLOY.md). The setup below runs the project without Docker.

## Prerequisites (Windows)

- Python 3.11+ (tested on 3.14) — `python --version`
- Node.js 20+ (tested on 22) — `node --version`
- Git

## Backend setup (PowerShell)

```powershell
cd C:\Users\ABC\agriflow\backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1          # if blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
pip install -r requirements.txt
copy .env.example .env                 # then edit .env (optional for demo mode)
uvicorn app.main:app --reload --port 8000
```

Open **http://localhost:8000/docs** for the interactive API (Swagger).

On first start the backend creates the tables and loads demo data automatically.

### Useful commands

```powershell
python -m pytest -q             # run the end-to-end workflow tests (uses a separate temp DB)
python -m app.seed              # RESET the demo database to fresh demo data
python -m app.export_schema     # regenerate supabase/schema.sql from the models
```

## Farmer App (PowerShell, second terminal — keep the backend running)

```powershell
cd C:\Users\ABC\agriflow\farmer-app
npm install          # first time only
npm run dev          # http://localhost:5173
```

Vite proxies `/api` to the backend on port 8000, so the app needs no backend URL or secrets.

**Login:** enter a mobile number → OTP. Demo numbers are shown on the login screen (e.g. **9826011001**,
Ramlal Patidar). Demo OTP is **123456** (no SMS is sent). A new number opens farmer **registration**.

| # | Feature area | Where in the app |
|---|---|---|
| 1 | Voice-first assistant (Hindi / Hinglish / English, audio replies) | Mic button (centre of bottom bar) |
| 2 | Registration, profile, land plots, crop-wise records, activity history | Login → Register; **Mera khet** tab |
| 3 | Diary (sowing, irrigation, fertilizer, spraying…) and reminders | **Diary aur yaad** |
| 4 | Register harvest, available quantity, request collection, history | **Meri upaj** |
| 5 | Village pickup schedules & locations, weight/quality, digital receipts | **Jama aur taul** → *Taul receipt* |
| 6 | Payment status, pending/completed, sales history | **Payment** (2 tabs) |
| 7 | Indicative mandi prices, FPO grade rates, selling opportunities, buyer updates | **Mandi** |
| 8 | Crop questions, guidance library, report problems with photo, advisories | **Fasal sahayata** |
| 9 | Announcements, meetings, alerts, contact FPO | **FPO** tab |
| 10 | Seeds/fertilizer catalogue & orders, machinery availability & booking | **Khad-beej**, **Machine booking** |

- The recognised voice text stays editable; nothing is saved until you press **Haan, save karein**.
- Use Chrome DevTools device mode (Ctrl+Shift+M) for a phone-sized view.

**Testing on a phone:** `npm run dev` prints a `Network:` URL (e.g. `http://192.168.1.5:5173`). Everything
works there except the microphone: browsers only allow mic access on `https://` or `localhost`, so use typing on
the phone, or demo voice on the laptop. Allow Node through Windows Firewall if the phone can't connect.

### Assistant commands understood (farmer)
| Say | Result |
|---|---|
| `Maine aaj 120 kg soybean harvest kiya hai` | Registers available harvest → confirm card |
| `120 kg soybean nikla hai, kal utha lo` | Harvest + pickup request for tomorrow (auto-matched to the village schedule) |
| `Pickup request` / `उठा लो` | Pickup request for your latest available harvest |
| `Maine aaj 120 kg soybean FPO ko diya hai` | Records produce already delivered to the FPO |
| `120 kg soybean` | Asks: harvested (at home) or given to FPO? (tap a suggestion) |
| `maine soybean diya` / `5 bori soybean diya` | Asks for the quantity / total kg (bags are never guessed) |
| `Gaadi kab aayegi?` | Next village pickup: date, time, place |
| `Soybean ka bhav kya hai` | Mandi prices + FPO grade-A rate (demo prices) |
| `Mera paisa kab milega?` / `mera hisab` / `rasid dikhao` | Payments / sales history / latest receipt |
| `Soybean ke patte peele ho rahe hain` | Guidance + disclaimer, offers to report to the FPO agronomist |
| `Kal sinchai ki yaad dilana` | Reminder for tomorrow → confirm |
| `2 bag urea chahiye` / `kal tractor chahiye 3 ghante` | Input order / machinery booking (checks stock & availability) |
| `FPO ko message bhejo ki ...` / `Meeting kab hai` | Message to FPO / announcements |
| `Aaj gehun mein khad dala` | Diary entry → confirm |

Understands digits, Devanagari digits (१२०), and number words (`do sau`, `dedh quintal`), units kg / quintal / ton,
and `aaj / kal / parso` (today / yesterday / day before). The assistant is **rule-based (not Claude)** and labelled
as such in the UI and in every API response (`provider.id = "mock-rules"`).

## FPO Manager App (PowerShell, third terminal — backend must be running)

```powershell
cd C:\Users\ABC\agriflow\manager-app
npm install          # first time only
npm run dev          # http://localhost:5174
```

Sign in as **Priya Sharma (Demo Manager)** (can approve) or **Vikas Rathore (Demo Staff)** (cannot approve).

| Page | What it does |
|---|---|
| **Voice desk** (home) | Central microphone, waveform, live transcript, spoken replies, confirmation panel, results, CSV/print reports |
| Overview | KPIs, 14-day collection trend, stock by crop & grade, "needs attention", live feed, activity log (dashboard vs voice agent) |
| Collections & quality | Submissions table → weighment & quality drawer (grade suggested, payment preview) → accept into stock; pickup requests; village schedules; quality records |
| Farmers | Members, deliveries, dues, detail drawer, add farmer |
| Inventory | Stock lots (on hand / held by drafts / free), chart, stock movement ledger |
| Buyers & orders | Orders with remaining quantity, buyers, create both |
| Matching & dispatch | Per-order matches with written reasons → draft proposals → **Approve** (vehicle) / Reject → in transit → delivered; vehicles |
| Payments | Approve → release (simulated UTR); farmer notified |
| Farmer requests | Input orders, machinery bookings, crop problems (with photos), messages, announcements |
| Daily report | Collections, farmer-wise totals, inventory, pending orders, dispatch status, pending payments, missing records; print |
| Voice dock (every other page) | The same agent, same conversation, in a collapsible panel |

A yellow toast appears within ~5 s when a farmer submits produce in the Farmer App.

## Manager voice agent

Open **http://localhost:5174** in **Chrome or Edge**, choose **Hinglish / हिंदी / English**, press the microphone
(or **Space**) and speak. **Esc** stops listening or speaking. Typing is a fallback.

| Area | Example |
|---|---|
| Farmers | `Ramlal ki details batao` · `Which farmers have pending information?` |
| Collections | `Aaj kitna soybean collect hua?` · `इस हफ्ते कितना गेहूं जमा हुआ?` · `COL-0036 ki grading batao` |
| Inventory | `Available stock kitna hai?` · `Kya kisi order mein shortage hai?` |
| Payments | `Kitne farmers ka payment pending hai?` · `Ramlal ka payment status batao` · `When was Devendra last paid?` |
| Orders & dispatch | `Pending buyer orders dikhao` · `Soybean ke liye dispatch proposal prepare karo` · `Dispatch status` |
| Reports | `Aaj ki collection report generate karo` · `Inventory summary report` · `Pending payment report banao` |
| Actions (confirm needed) | `Ramlal se 120 kg soybean aaya` · `COL-0034 weight 138 moisture 9 foreign matter 0.5 aur accept karo` · `Devendra ka payment approve karo` · `Dispatch proposals approve karo` |
| Control | `Payments page kholo` · `Dobara bolo` · `Hindi mein bolo` · `Chup raho` · `Report download karo` |

**Confirmation.** Anything that changes records is first *prepared*: the agent says exactly what will happen and
waits. Say `confirm` / `haan confirm karo` / `कन्फर्म` (or `cancel`), or press the buttons. A vague or
half-heard answer does nothing, and a question (`kya payment approve hua?`) never prepares an action. The result
shows what the backend actually did; failures are shown as failures. Only managers can approve or release money
and approve dispatches.

**How it works.** `POST /api/ai/command` → `manager_nlu.py` (intent and entities) → `manager_tools.py` (database
queries) → `manager_replies.py` (reply in the chosen language). Actions are stored as pending actions and run by
`manager_actions.py` through the same service functions as the dashboard buttons. Replies are built from the
database; no answers are canned per question.

**Browser and privacy notes**
- Speech recognition uses the browser's Web Speech API. In Chrome it needs internet and the audio is processed by
  the browser vendor's speech service. Firefox has no recognition; use typing there.
- The microphone works only on `localhost` or `https://`.
- A Hindi reply is only spoken properly if the device has a Hindi (hi-IN) voice.
- Optional: set `ANTHROPIC_API_KEY` in `backend/.env` to let Claude interpret unusual phrasing. The command text,
  language, crop codes and previous intent are sent to Anthropic; records are not. Without a key everything runs
  on the offline rules.

**Not available by voice** (use the pages): adding or editing farmers, new buyers or orders, pickup schedules,
replying to messages or crop problems, announcements, demo reset.

### Demo script (both apps side by side)
1. Farmer App (phone view): log in 9826011001 / 123456 → mic → *"Maine aaj 120 kg soybean FPO ko diya hai"* → **Haan, save karein**.
2. Manager App: toast appears. Say *"Aaj kitna soybean collect hua?"*.
3. Use the code from the toast: *"COL-0037 weight 120 moisture 9 foreign matter 0.5 aur accept karo"* → *"haan confirm karo"*.
4. *"Ramlal ka payment status batao"* → *"<payment code> approve karo"* → *"confirm"*.
5. *"Soybean ke liye dispatch proposal prepare karo"* → *"dispatch proposals approve karo"* → *"confirm"*.
6. *"Aaj ki collection report generate karo"* → *"report download karo"*. Farmer App → *Jama aur taul* and *Payment* show the update.
7. Sidebar **Reset demo** restores the original data.

## Modes

### Demo mode (default, no credentials needed)
`DATABASE_URL` empty → a local SQLite file `backend/agriflow_demo.db`.
Both frontends talk to this **same backend**, so a farmer's submission appears in the manager
dashboard immediately. Log in with one-click demo accounts (`ALLOW_DEMO_LOGIN=true`).

### Supabase mode
1. Create a Supabase project.
2. SQL Editor → run `supabase/schema.sql` (or let the backend create tables on first start).
3. In `backend/.env` set
   `DATABASE_URL=postgresql+psycopg://postgres.<ref>:<password>@<host>:5432/postgres`
4. `pip install -r requirements-postgres.txt`
5. Restart the backend. With an empty database it seeds demo data once.

Security: the frontends never talk to Supabase tables directly. RLS is enabled with no policies,
so only the backend (holding the DB connection string in `.env`) can access data.
**The service-role key and DB password belong only in `backend/.env`.**
Supabase Auth is prepared: set `SUPABASE_JWT_SECRET` and the backend will accept Supabase access
tokens, mapping them to `users.supabase_user_id`.

## Architecture

```
Farmer App (PWA) ─┐                       ┌─ services/ (business rules, validation, audit)
                  ├─ REST + bearer token ─┤      ▲
Manager App ──────┘     FastAPI           └─ ai/ (command layer → calls the SAME services)
                                               │
                                    SQLite (demo) / Supabase Postgres
```

Key rules enforced on the server:
- Farmer endpoints (`/api/farmer/*`) are always scoped to the logged-in farmer.
- Inventory changes **only** when a manager/staff accepts a weighed & graded collection.
- Dispatch proposals do not move stock; **only a manager** can approve them (button or confirmed voice command).
- Payments: pending → approved (manager) → paid (manager, simulated UTR — no real money).
- Every change is written to `audit_log` with who did it and whether it came via UI or AI.

## Core workflow (backend, tested in `tests/test_workflow.py`)

1. Farmer submits produce → collection `submitted`
2. Manager lists it immediately
3. Weighment + quality (grade auto-suggested from moisture/foreign matter) → `inspected`;
   accept → stock added + pending payment created
4. `GET /api/matching` → stock-to-order matches with written reasons
5. `POST /api/dispatches/propose-from-matches` → proposals (`proposed`), manager approves
6. `GET /api/reports/daily` → collections, farmer-wise totals, inventory, orders, dispatch,
   pending payments, missing records

### Matching rules
Orders served by earliest deadline. Exact-grade stock first; then at most **one grade higher**
(A for a B order, B for a C order — never A for C, to protect premium value). Stock earmarked by
unapproved proposals is not offered twice.
