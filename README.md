# Vaido · వైదో · वैदो · ವೈದೋ

*Formerly Dawa Saathi.*

**Refill retention and medicine understanding for neighbourhood pharmacies in India.**
At the counter the pharmacist confirms the prescription and enrols the patient in about 20 seconds, with consent.
The patient hears their dose schedule in Telugu, Kannada or Hindi, gets short two-way voice calls on any basic phone,
and presses 1 when a refill is due so the pharmacy keeps the medicine ready. The owner sees how many refills Vaido brought back.

**Try it:** https://dawa-saathi-1.onrender.com (open **Demo mode** → *Start / reset demo* → step 1). It is a shared
demo with made-up data on a free server: the first load can take about a minute.

> **Vaido does not give medical advice. It repeats what your doctor and pharmacist decided.**
> Calls ring an on-screen phone by default. Real calls (Twilio) are optional and only ever dial numbers on an
> allowlist of people who agreed to be called: see [`docs/real_calls.md`](docs/real_calls.md).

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
talks to Vaido: dictating a prescription into the counter's voice bar, or a reply in the Alerts screen that the
patient hears in her own language.

## Run it

```bash
cp .env.example .env              # optional: SARVAM_API_KEY=... for natural Indian voices (never commit it)
docker compose up --build -d      # http://localhost:8080
docker compose exec vaido python -m backend.seed_demo          # demo pharmacy: 3 stores, ~120 patients
docker compose exec vaido python -m backend.cache_demo_audio   # pre-record every demo sentence (needs the key)
```

Without Docker: `python -m venv .venv && .venv/bin/pip install -r backend/requirements.txt`,
then `.venv/bin/uvicorn backend.main:app --port 8080`. Tests: `.venv/bin/python -m pytest -q backend/tests`
(or `docker compose run --rm vaido python -m pytest -q backend/tests`).

- **No keys needed to start.** Without `SARVAM_API_KEY` the app says *"Sarvam key not set: using browser voice"*
  and keeps working with the browser's own voice.
- **Optional second model.** With `GEMINI_API_KEY` (a Google AI Studio key), Google Gemini sorts a patient's reply or a
  support question when Sarvam's model fails or is switched off (`backend/llm.py`). Like Sarvam, it may only pick from a
  fixed list; rules run first and a symptom can never be downgraded.
- **Calls ring an on-screen basic phone by default.** With `CALL_PROVIDER=twilio` and Twilio credentials, a call to
  a number on `REAL_CALL_NUMBERS` also rings that real phone (same scripts, same keys, signed webhooks, a daily
  limit per number). The made-up demo patients are never dialled. Setup: [`docs/real_calls.md`](docs/real_calls.md).
- **All demo data is made up** and labelled *Demo data* on screen. `seed_demo` replaces every Vaido patient
  (Round 2 data is not touched); so does *Start / reset demo* in Demo mode.

## The finale demo (Demo mode → Demo script)

Open **Demo mode** in the sidebar and press **Start / reset demo**, then the big button once per step.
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
| 13 | Owner: closing briefing in Telugu, and the payback | Counts and rupees spoken in Telugu, no patient names; margin on refills brought back vs the ₹699 plan (assumptions, labelled) |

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
- **No substitution.** No automatic brand or generic swaps.
- **Consent first**, recorded per purpose (reminders, refill calls, family alerts). Pressing 9 on any call stops calls.
- **Calls must not sound like fraud.** Each call names the pharmacy and pharmacist, says it is automated, never
  names a disease in the first sentence, and reminder calls end within 45 s (a call-back the patient asked
  for can run to 90 s).
- **Antibiotics:** "Take exactly as your doctor prescribed for N days." Never "stop when you feel better".
- **The strip QR reader reads the label.** It never claims a medicine is genuine.
- **Keys** live only in `.env` (git-ignored), never in code or in the browser.

## Repo map (Vaido)

| Path | What |
|---|---|
| `backend/vaido_api.py` | Counter: patients, prescriptions, consent, enrolment, call plan, demo clock |
| `backend/vaido_calls.py` | Call engine: ringing, keypresses, voice replies, pharmacist inbox |
| `backend/vaido_refills.py`, `vaido_courses.py`, `vaido_family.py` | Refills and pickups, antibiotic courses, family alerts |
| `backend/vaido_owner.py` | Owner dashboard, stock forecast, billing import, strip QR parsing |
| `backend/vaido_depth.py`, `backend/outage.py` | Under the hood: each layer with its fallback, a step-by-step trace of any sentence, live counts, and a simulated Sarvam outage that switches itself off |
| `backend/vaido_support.py` | Vaido support: the written guide, the AI agent (a model may only pick an article), tickets for the Vaido team |
| `backend/vaido_voice.py` | Hands-free counter: spoken lines → draft, commands, read-back, voice consent |
| `backend/vaido_helpline.py` | Missed-call helpline (Ask Vaido), the store's delivery switch, translated replies |
| `backend/vaido_voicenote.py`, `vaido_briefing.py` | Family voice note (pharmacist-approved); owner's spoken closing briefing and payback |
| `backend/vaido_twilio.py` | Real calls (optional): allowlisted numbers only, signed Twilio webhooks, Sarvam audio |
| `backend/seed_demo.py` | Demo pharmacy + the simulated patients |
| `backend/cache_demo_audio.py` | Offline audio for the demo story (also its end-to-end test) |
| `backend/i18n.py` | Every patient-facing sentence in te / kn / hi / en |
| `frontend/screens/` | Counter, Alerts, Pickups, Shop owner, Your pharmacy, Help, Patient phone, Family, Support desk, Under the hood, Demo, Intended use |
| `frontend/card.html` | The table card for mentors (QR, three things to try, "now try to break it"); prints on one A4 page |
| `scripts/finale_local.sh`, `docs/finale_runbook.md` | Run the demo on a laptop (port 8090), and the finale-day checklist |

## Round 2: Dawa Saathi patient app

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
git clone https://github.com/VineethVadlapalli/dawa-saathi.git
cd dawa-saathi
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
