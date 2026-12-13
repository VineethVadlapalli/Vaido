# Vaido · వైదో · वैदो · ವೈದೋ

*Formerly Dawa Saathi.*

**The pharmacist speaks. The patient hears. Her family and her doctor stay in the loop.**

Vaido is a care platform for India's neighbourhood pharmacies. At the counter the pharmacist dictates the prescription
(with Wispr Flow), confirms it, records the patient's consent and enrols her in about 20 seconds. Within seconds her
phone rings: a call in Telugu, Kannada, Hindi or English, on any basic phone, from her own pharmacy. After that Vaido
calls her with dose checks and refill reminders, the pharmacist sees every problem she reports, her family follows
along in the family app, and her doctor sees how she is doing between visits and writes back to the pharmacist.

**Live:** https://dawa-saathi-1.onrender.com (free server: the first load can take about a minute)

| Who | How to get in |
|---|---|
| Pharmacy | **Sign up** (pharmacy name, mobile, password). Each pharmacy gets its own private database. |
| Doctor | **Doctor** tab → *Join as a doctor* (registration number and council), or sign in |
| Family member (or a doctor without an account) | *Family member or doctor? Sign in with your code*: the mobile number and the 6-digit code from the pharmacist |
| Anyone curious | **Try the demo (made-up data)**: a shared sandbox with ~120 simulated patients and the guided demo script |

> **Vaido does not give medical advice. It repeats what your doctor and pharmacist decided.**
> Real calls (Twilio) only ever dial numbers on an allowlist of people who agreed to be called; everyone else gets an
> on-screen phone. See [`docs/real_calls.md`](docs/real_calls.md).

## Why I built this

My mother lives in Bengaluru; I live in Gurgaon. After a hospital stay, she had tablets every morning, afternoon
and night. At first my brother or I helped her pick the right tablet at the right time. When none of us was there,
no one could tell her which one to take, and from Gurgaon I still can't tell whether she is taking the right ones.
A colleague said the same: the doctor writes it, we take it, without really understanding it. I can't read a
prescription either, and I lose track after four tablets.

Today's workaround is a family member on the phone. The one person who already knows her medicines and sees her
every month is her pharmacist, so Vaido gives the pharmacist a voice that reaches her every day, in her language,
on any phone.

**Built with Wispr Flow.** We used Wispr Flow while building Vaido, and inside the product it is how the pharmacist
talks to Vaido: dictating a prescription into the counter's voice bar, the pharmacy's details in one sentence, a
question to Vaido support, or a reply in the Alerts screen that the patient hears in her own language.

## What Vaido does

One platform, one patient record, four views. Each person sees only what the patient agreed to share.

| | What they do in Vaido |
|---|---|
| **Pharmacist** (Counter, Alerts, Pickups, Vaido Care) | Dictates the prescription; Vaido reads every line back and nothing goes out until it is confirmed. Records consent per purpose. A returning patient is recognised by her number (*Already enrolled · Consent given*, or *Calls stopped*), never duplicated. Sees problems patients report, refill orders, how each patient feels week by week, and the doctor's notes. Gives family and doctor access, and can remove a patient and everything about her. |
| **Patient** | Needs no app. Short calls in her language that name the pharmacy: a welcome call about 15 seconds after enrolment, dose checks (press 1 took it, 2 a problem), refill reminders, a weekly "how do you feel?", and food advice from her pharmacist. Any problem gets "Your pharmacist will call you". Pressing 9 stops every call. |
| **Family** (family app) | *Today*: did she take her tablets, how she feels, the next call, her doctor's requests, a button to call the pharmacy. *Medicines*: morning / afternoon / night and run-out dates, food advice. *Updates*: a timeline of calls, check-ins, alerts and doctor reviews. The family never sees the doctor's clinical note. |
| **Doctor** (Vaido for doctors) | *My patients* from every pharmacy that shared one with them. Per patient: is she taking her medicines (last 4 weeks of calls), how she feels week by week, alerts, medicines by time of day, food advice. Writes a note to the pharmacist and can tick *Ask her to come and see me*: the pharmacist gets a red badge and the family sees the request. |
| **Vaido team** (Admin) | Every pharmacy and store, enrolments, consents, call outcomes (numbers masked), pharmacy sign-ins and password resets, doctor verification against the medical council register, and the support desk. |

### How a doctor joins

Through the patient's pharmacy. The prescription names the doctor; the pharmacist, with the patient's consent, gives
that doctor access and sends a one-tap WhatsApp invite with a link and a code. The doctor opens that one patient
with no sign-up; if it is useful, they join with their registration number, the Vaido team verifies it, and from then
on every patient shared with their mobile number appears in *My patients* automatically, across pharmacies.

### The loop, end to end

1. **Counter:** the pharmacist dictates *"Metformin 500, one zero one, after food, regular"*; Vaido fills the form and reads it back; the pharmacist confirms, adds food advice, records consent and taps **Enrol**.
2. **Welcome call** (about 15 s later): names the pharmacy, asks for consent on the call (press 1), explains the schedule. Press 5 hears the food advice.
3. **Daily:** dose-check calls 30 minutes after her last dose; weekly *better / same / worse*.
4. **Problem:** she presses 2 or says she feels unwell → an alert on the pharmacist's screen with her words; she hears only "Your pharmacist will call you".
5. **Refill:** before her medicine runs out Vaido calls; she presses 1 and the order appears in Pickups; "your medicine is ready" call; she collects it, and the owner sees the refill counted in rupees.
6. **Family** see all of it in the family app and get a call if she misses two calls in a row.
7. **Doctor** reviews her record between visits and writes back; *Ask her to come and see me* reaches the pharmacist and the family.

## Business model (planned, not yet proven)

- **Pharmacy store plan: the main business.** Starter ₹499 a month (up to 100 patients), Standard ₹899 (up to 250). The value is refills that would otherwise be lost; the pilot measures it.
- **Family plan (optional):** a small monthly fee paid by a son or daughter for the family app and alerts.
- **Doctors (next):** a software fee for the doctor view, or a booking fee when a visit is set up through Vaido. No commission on consultation fees.
- **The patient never pays.**

## Data and privacy

- **Each pharmacy has its own SQLite database.** Accounts, sessions, doctors and family/doctor access live in a separate `accounts.db`. No pharmacy can see another's patients.
- **Phone numbers are never stored readable:** masked for display, encrypted for the dialler, and a keyed hash to recognise a returning patient (`backend/privacy.py`).
- **Consent first, per purpose** (reminders, refill calls, family alerts), recorded with who took it and how; on the welcome call she can agree by pressing 1; pressing 9 on any call withdraws it.
- **Family and doctor access only after the patient agrees**, one patient at a time, revocable, with the last time it was opened. Doctors are verified by the Vaido team before being marked verified.
- **Right to be forgotten:** *Remove patient* erases her medicines, consent, calls, alerts, notes and every family or doctor access.
- **Backups:** the free host wipes its disk on every restart, so every database that changed is snapshotted every 30 s to a private Supabase Storage bucket and restored on start (`backend/vaido_backup.py`).

## Run it

```bash
cp .env.example .env              # optional keys (never commit them): SARVAM_API_KEY, GEMINI_API_KEY, Twilio
docker compose up --build -d      # http://localhost:8080
docker compose exec vaido python -m backend.seed_demo          # demo sandbox: 3 stores, ~120 patients
docker compose exec vaido python -m backend.cache_demo_audio   # pre-record every demo sentence (needs the key)
```

Without Docker: `python -m venv .venv && .venv/bin/pip install -r backend/requirements.txt`,
then `.venv/bin/uvicorn backend.main:app --port 8080`. Tests (471): `.venv/bin/python -m pytest -q backend/tests`.

- **No keys needed to start.** Without `SARVAM_API_KEY` the app says *"Sarvam key not set: using browser voice"* and keeps working.
- **Models only sort, never speak.** Sarvam's model sorts a patient's reply or a support question into a fixed list of categories; Google Gemini (`GEMINI_API_KEY`) takes over if Sarvam fails (`backend/llm.py`). Rules run first, the more cautious answer wins, and a symptom can never be downgraded. Patients only hear reviewed templates.
- **Real calls (optional):** `CALL_PROVIDER=twilio` with Twilio credentials and `REAL_CALL_NUMBERS` (allowlist). Same scripts and keys as the on-screen phone, signed webhooks, at most 10 calls per number per day. Setup: [`docs/real_calls.md`](docs/real_calls.md).
- **All demo data is made up** and labelled *Demo data* on screen.

## Demo mode (made-up data)

On the sign-in page, **Try the demo** → **Demo mode** → **Start / reset demo**, then the big button once per step.
Left: the staff screen. Right: the patient's basic phone. Every step uses the real screens and API; the phone's
autopilot only answers and presses the keys a patient would.

| # | Step | What the judges see |
|---|---|---|
| 1 | The pharmacist speaks, Vaido fills the form | English + Telugu typed into the voice bar the way Wispr Flow types; read back; "confirm"; no typing |
| 2 | "Tell the patient": consent and schedule in Telugu | Lakshmamma (68, Telugu, basic phone) says అవును, hears exactly the confirmed schedule; "enrol" |
| 3 | She forgets: a missed call, and she asks in Telugu | Vaido calls back and reads only her confirmed schedule |
| 4 | Her son sends a voice note; the pharmacist approves it | A greeting only; it waits on the Alerts screen until approved |
| 5 | +1 day: dose-check call with her son's note, she presses 1 | The pharmacy is named first, then "A message from your son Suresh:" and his words; under 45 s |
| 6 | +6 days: she presses 2 and says she feels dizzy | Vaido only says "Your pharmacist will call you"; the alert with her words appears in Alerts |
| 7 | The pharmacist replies in English; she hears Telugu | Back-translation and number check before Send |
| 8 | Refill date: refill call, she presses 1 | The order appears in Pickups |
| 9 | Pharmacist marks it ready | "Your medicine is ready" call, she presses 1 |
| 10 | She collects it | A refill kept, counted in rupees |
| 11 | Ramesh (34, Kannada, smartphone): antibiotic last-day call | "Take exactly as your doctor prescribed for 5 days" |
| 12 | Lakshmamma misses two calls | Pharmacist alerted; her son's phone rings with a family alert, he presses 2 |
| 13 | Owner: closing briefing in Telugu, and the payback | Counts and rupees spoken in Telugu, no patient names; margin on refills brought back vs the planned store plan (assumptions, labelled) |

The ~120 other patients are **simulated**: their calls, refills (kept and lost) and alerts are written when the
demo clock moves, so the dashboard keeps changing as days pass. They never ring the demo phone.
Extras worth showing: **Under the hood** (type any sentence and watch which rule decides, whether a model was asked, and what the patient hears; switch Sarvam off and keep using Vaido), **Help** (Vaido support: an AI agent answers from the written guide, by chat or a call; anything it can't answer becomes a ticket on the Vaido team's **Support desk**; on the helpline, patients can ask "who is calling?" or "is this free?"), **Your pharmacy** (type a real shop's name, place and pharmacist; every call then says them), Shop owner → **Import the sample** (billing CSV), Counter → **QR** → *Try a sample strip*,
Shop owner → **Coming next**, **Intended use**, footer **A / A+ / A++**.

### With no internet

1. Before the venue: with the key set and internet on, run `python -m backend.cache_demo_audio`
   (`--dry-run` lists the sentences). It replays the story on a throwaway database and caches every sentence
   (Telugu, Kannada) in `TTS_CACHE_DIR` (`/data/tts_cache` in Docker, kept in the volume).
2. At the venue: cached audio plays with no network. Anything not cached falls back to the browser voice.
3. The Latin fonts are bundled; Telugu, Kannada and Hindi text uses the laptop's own fonts. The only internet-only feature is the jsQR fallback for a live camera scan in browsers
   without `BarcodeDetector`; *Try a sample strip* and paste still work offline.

## Rules Vaido follows

- **No medical advice.** Vaido repeats what the doctor and pharmacist decided: no dose calculation, no
  interaction checks, no symptom triage, no "stop / continue / take more". Any problem gets "Your pharmacist will
  call you." The line *"Vaido does not give medical advice. It repeats what your doctor and pharmacist decided."*
  is on every screen. See **Intended use** in the app.
- **Models only sort.** What a patient hears is always a reviewed template in her language, never model text.
- **Doctor notes go to the pharmacist**, never played to the patient automatically; the family sees only that the doctor reviewed her record or asked to see her.
- **No substitution.** No automatic brand or generic swaps.
- **Consent first**, recorded per purpose. Pressing 9 on any call stops calls.
- **Calls must not sound like fraud.** Each call names the pharmacy, says it is automated, never names a disease in
  the first sentence. Reminder calls end within 45 s; the welcome call can run to 180 s.
- **Antibiotics:** "Take exactly as your doctor prescribed for N days." Never "stop when you feel better".
- **The strip QR reader reads the label.** It never claims a medicine is genuine.
- **Keys** live only in `.env` (git-ignored) or the host's environment settings, never in code or in the browser.

## Repo map (Vaido)

| Path | What |
|---|---|
| `backend/vaido_auth.py` | Sign-ins: pharmacies, the Vaido team, family/doctor codes, doctor accounts; which screens each may use |
| `backend/vaido_api.py` | Counter: patients (returning-patient check, remove), prescriptions, consent, enrolment, call plan, "Your pharmacy" by voice |
| `backend/vaido_care.py` | Vaido Care: the patient's full record, family and doctor access, the family app and doctor views, doctor notes |
| `backend/vaido_doctors.py` | Doctor sign-up and sign-in, *My patients* across pharmacies, verification by the Vaido team |
| `backend/vaido_calls.py`, `backend/vaido_reply.py` | Call engine: ringing, keypresses, routing a spoken reply (never answering it), pharmacist inbox |
| `backend/vaido_twilio.py` | Real calls: allowlisted numbers only, signed Twilio webhooks, Sarvam audio, the call scheduler |
| `backend/vaido_refills.py`, `vaido_courses.py`, `vaido_family.py` | Refills and pickups, antibiotic courses, family alerts |
| `backend/vaido_owner.py`, `vaido_briefing.py` | Owner dashboard, stock forecast, billing import, strip QR; spoken closing briefing and payback |
| `backend/vaido_admin.py` | The Vaido team's view across all pharmacies (numbers masked) |
| `backend/vaido_support.py` | Vaido support: the written guide, the AI agent (a model may only pick an article), tickets |
| `backend/vaido_voice.py`, `vaido_meds.py` | Hands-free counter: dictated lines → draft, commands, read-back, the prescription-notation parser |
| `backend/vaido_helpline.py`, `vaido_voicenote.py` | Missed-call helpline; family voice note (pharmacist-approved) |
| `backend/vaido_depth.py`, `backend/outage.py`, `backend/llm.py` | Under the hood: each layer with its fallback, a trace of any sentence, Sarvam → Gemini → rules |
| `backend/privacy.py`, `vaido_backup.py` | Phone numbers masked / encrypted / hashed; 30-second backups to private storage |
| `backend/i18n.py` | Every patient-facing sentence in te / kn / hi / en |
| `frontend/screens/` | `login`, `counter`, `inbox` (Alerts), `pickups`, `care` (Vaido Care), `carelink` (family app and doctor's patient page), `doctors`, `owner`, `setup` (Your pharmacy), `help`, `support`, `admin`, `demo`, `depth`, `vphone` |
| `docs/` | `real_calls.md`, `call_script.md`, `finale_runbook.md`, `field_research.md`, `icp_and_revenue.md`, `design_system.md` |

## Round 2: Dawa Saathi patient app (earlier version)

*Everything below describes the Round 2 app, kept for history. Its limitations (no login, no real calls, one patient) are what the Vaido finale build above addresses.*

> Built for **Scaler × Wispr Flow "Build for Bharat"**, Round 2. Theme: **Healthcare access**.
> **Round 2 live demo: https://dawa-saathi.onrender.com** · Prototype with sample data. **Not medical advice.**

<p>
<img src="docs/screenshots/1-start.jpg" width="160" alt="Start">
<img src="docs/screenshots/2-medicines.jpg" width="160" alt="My medicines">
<img src="docs/screenshots/3-checkin.jpg" width="160" alt="Dose check-in">
<img src="docs/screenshots/4-ask.jpg" width="160" alt="Ask a question">
<img src="docs/screenshots/5-week.jpg" width="160" alt="My week">
<img src="docs/screenshots/6-family.jpg" width="160" alt="Family panel">
<img src="docs/screenshots/7-basic-phone.jpg" width="160" alt="Basic-phone call">
</p>

---

## The problem

Elderly and low-literacy patients in India often **can't read their prescriptions**: they are in English or in a doctor's handwriting, strips look alike, and the consultation lasted 2–3 minutes. So they guess, skip doses, or stop a course early. Poor adherence is one of the biggest reasons treatment fails, and the people most affected are the least able to use a text-based app.

## Who it's for

**Lakshmamma, 68, Tirupati.** Speaks Telugu, reads very little, has never typed on a phone. Her son lives in another city and worries.

Primary language: Telugu. Also Hindi, English and Kannada, including code-switching like *"BP tablet"*, *"sugar maatre"*, *"after food"*.

## How to run (one command)

```bash
git clone https://github.com/VineethVadlapalli/Vaido.git
cd Vaido
cp .env.example .env        # optional: add SARVAM_API_KEY=... for natural Indian voices
docker compose up --build
```

Open **http://localhost:8080**, preferably in Chrome, and allow the microphone.

- The app **starts with no keys at all**. Without a key it shows *"Sarvam key not set: using browser voice (limited languages)"* and keeps working.
- Data, the SQLite dose log, survives restarts in a Docker volume. There is no external database and no paid service is needed to start.
- Tests: `docker compose run --rm vaido python -m pytest -q backend/tests`.

**Live demo: https://dawa-saathi.onrender.com** (Render free tier, Singapore. If it has been idle, the first load takes about a minute to wake up.)

### With vs without a Sarvam key

| | No key (default) | With `SARVAM_API_KEY` |
|---|---|---|
| App, screens, tap flow, check-ins, family alerts, basic-phone mode | ✅ | ✅ |
| Speaking | Browser voice. Telugu/Kannada voices are often missing on desktop, so the text is shown on screen. | **Sarvam Bulbul v4**, native Telugu/Hindi/Kannada/English voices |
| Listening | Browser speech recognition (Chrome) | **Sarvam Saaras v4** speech-to-text, plus auto-detect of the spoken language |
| Understanding questions | Keyword matching in native script and romanised words | **Sarvam chat** (intent only), with keywords as fallback and safety override |
| If Sarvam fails, runs out of credits or hits a limit | n/a | Falls back to browser voice for that turn, with a toast |

## The voice flow in 6 steps

1. **Tap once** (browsers need one tap before audio). Saathi asks *"Say or tap your language"* in Telugu, Hindi, English and Kannada. Say *"తెలుగు"* or tap it.
2. **My medicines**: one card per medicine, colour and shape first (*"small white round tablet"*), then the name, with a ☀️🌤️🌙 pill-box row and a food icon. *Listen* reads them one by one; say *"next"* / *"మళ్ళీ"* (repeat) or tap.
3. **Dose time**: pick 8 PM. Saathi says *"It's 8 PM. Time for the small white round BP tablet, the white oval sugar tablet and the red-and-yellow infection capsule, after food. Have you taken them?"* Answer *"avunu"*, *"haan ho gaya"*, *"not yet"*… It **confirms before logging** (*"You said you took them. Is that right?"*), and *"no"* flips the answer. If not taken: *"Please take them now, after food. I'll ask again in 15 minutes."*
4. **Ask**: tap the mic and speak: *"Raat ko kaunsi goli?"*, *"Capsule before food?"*, *"తెల్ల మాత్ర దేనికి?"* It shows *"You said…"* and answers in her language. If two medicines could match, it asks *"the small white round one or the large white oval one?"* and **never guesses**.
5. **My week**: 7 dots (green = all taken, orange = some missed) and a spoken summary.
6. **Family**: after the same dose is missed twice in a row, or 3 doses in 2 days, the caregiver panel shows *"Amma missed the small white round BP tablet twice in a row (8 PM)"*. The panel also has a **basic-phone call** demo: the same check-in as an incoming voice call with *"Press 1 for yes, 2 for no"*.

### Where the prescription comes from: pharmacist voice entry

Family panel → **🧑‍⚕️ Pharmacist** (or `/#pharmacist`). The pharmacist says one line, e.g. *"Thyronorm 50 mcg, one in the morning before food, for thyroid"* (English or mixed with Telugu/Hindi):

1. Sarvam STT transcribes it. **Sarvam chat only fills a form**: name, strength, times, food, duration, purpose.
2. **Nothing is guessed.** Fields that weren't said stay empty and are highlighted, and *Confirm* stays disabled until the pharmacist chooses them. Fields filled from voice are tagged *"from voice"* so they get checked.
3. The pharmacist taps the pill's **colour, shape and size**. The patient-language descriptions (*"చిన్న గులాబీ రంగు గుండ్రని థైరాయిడ్ మాత్ర"*) are built from reviewed word lists (`backend/pharmacy.py`), not written by the model.
4. A **preview** shows and speaks exactly what the patient will hear. **Confirm** updates the patient's cards, reminders, voice answers and family panel immediately.

Without a key, the screen shows *"Sarvam key not set"* and the same form is filled by hand.

## Architecture

```mermaid
flowchart LR
    subgraph Browser["Browser (plain HTML/CSS/JS, mobile-first)"]
        UI["Screens + Saathi avatar"]
        V["voice.js: Sarvam audio or Web Speech fallback"]
    end
    subgraph Server["FastAPI (Python 3.11, Docker)"]
        API["/api/*"]
        INT["intents.py: keywords + Sarvam chat (intent only)"]
        SCH["schedule.py + i18n.py: answers from prescription.json templates"]
        LIM["limits.py: 200/min/IP, daily cap"]
        DB[("SQLite: dose log, alerts")]
        C["TTS cache: memory + disk"]
    end
    subgraph Sarvam["Sarvam AI"]
        STT["Saaras v4 speech-to-text"]
        TTS["Bulbul v4 text-to-speech"]
        LLM["sarvam-105b chat"]
    end
    UI --> V --> API
    API --> LIM
    API --> INT --> LLM
    API --> SCH
    API --> DB
    API --> C --> TTS
    API --> STT
```

The Sarvam key lives **only on the server**. The browser never sees it.

## Safety rules (built in, not bolted on)

- **The AI never writes medical answers.** Sarvam chat only classifies the question into one of a fixed list of intents. Every sentence the patient hears is assembled from `prescription.json` and reviewed templates in `i18n.py`.
- **Out of scope → pharmacist.** Side effects, stopping, skipping, doubling or changing doses, and other medicines all get *"I can only help with this prescription. Please ask your pharmacist or doctor."* Safety keywords override the AI's classification.
- **No guessing.** If a question fits two medicines (*"the white tablet"*), Saathi asks which one.
- **Confirm before logging** a voice answer. A misheard "yes" would hide a missed dose.
- **Never suggests changing a dose.** A missed-dose question is sent to the pharmacist.
- **Low confidence (< 0.6) → "unclear"** and a gentle retry. After 2 misses on a step, only the big tap buttons remain.
- Footer on every screen: *Prototype with sample data. Not medical advice.*

## Design choices (from research, see [`docs/ux_research.md`](docs/ux_research.md))

- **One face, one voice:** Saathi's mouth moves while she talks. A gold ring means Saathi is speaking; a teal ring, a chime and a vibration mean it's your turn.
- **Pictures before words:** drawn pills in the real colour and shape, a ☀️🌤️🌙 pill-box row, plate icons for food timing.
- **Yes is green, No is calm brown, not red.** An honest "I didn't take it" shouldn't feel like failure.
- 20px+ text, 76–104px tap targets, at most 3 actions per screen, respectful forms of address, slower speech pace (0.9), warm "kitchen not clinic" palette, reduced-motion support.

## Robustness

- 6 s of silence, or an empty transcript → *"Sorry, I didn't catch that. Please say it again, or tap the button."*
- Yes/no in four languages with fuzzy variants (*avunu/avnu/haa/sare · ledu/kaadu · haan/ji/ho gaya · nahi/na · haudu/illa · yes/done/not yet*). **The last answer wins**, so *"haan… nahi nahi, abhi nahi li"* is a no.
- Code-switching: English medical words (BP, sugar, tablet, capsule, night, food) are in every language's word list. Indic scripts are matched as substrings, so *రాత్రికి* matches *రాత్రి*.
- Every Sarvam call has a 10 s timeout and one retry, then falls back to the browser voice for that turn. No credits or a bad key are detected, and the app re-checks after 5 minutes.
- Rate limits on `/api/tts`, `/api/stt`, `/api/understand`: **200 requests/min per IP** (generous, since a venue shares one IP) and a **daily cap of 1,000 Sarvam calls**. Over the limit, the app falls back to the browser voice with a friendly message.
- **173 fixed phrases are pre-recorded** in all 4 languages (`backend/tts_prebuilt/`, made with `backend/prebuild_tts.py`, compressed to 40 kbps MP3), so repeated demos and free-tier restarts don't spend credits. New sentences are cached in memory and on disk.

## Repo map

```
backend/   main.py (API) · sarvam_client.py · intents.py · schedule.py · store.py · i18n.py · pharmacy.py · limits.py · tests/
frontend/  index.html · styles.css · app.js · voice.js · screens/ (start, language, meds, checkin, ask, week, family, phone, pharmacist)
backend/data/prescription.json   sample pharmacist-confirmed prescription
docs/      ux_research.md · screenshots/
```

## Known limitations

- The **pharmacist screen** has no login. In a real deployment it would be a separate pharmacist app with authentication and per-patient records. The demo has one patient, and *Reset demo data* restores the sample prescription.
- Telugu, Hindi and Kannada phrases were written by the team. **A native speaker should review them** (marked in code).
- Reminders are simulated with *"Pretend the time is 8 AM / 2 PM / 8 PM"*. There are no real push notifications or phone calls yet. The basic-phone mode is a browser simulation of an IVR call.
- Family alerts appear in the panel. SMS/WhatsApp delivery is not wired up.
- Browser-voice fallback quality depends on the device. Desktop Chrome often has no Telugu/Kannada voice, so text is shown instead.
- Single patient, no login. Not for clinical use.

## Built during the hackathon

Everything here was written during the Build for Bharat hackathon (Nov 2026): FastAPI backend, plain-JS frontend, voice pipeline, research-driven UX. No starter template. Commit history shows the build phase by phase.
