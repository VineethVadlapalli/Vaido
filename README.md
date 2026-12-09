# Vaido · వైదో · वैदो · ವೈದೋ

*Formerly Dawa Saathi.*

**Refill retention and medicine understanding for neighbourhood pharmacies in India.**
At the counter the pharmacist confirms the prescription and enrols the patient in about 20 seconds, with consent.
The patient hears their dose schedule in Telugu, Kannada or Hindi, gets short two-way voice calls on any basic phone,
and presses 1 when a refill is due so the pharmacy keeps the medicine ready. The owner sees how many refills Vaido brought back.

> **Vaido does not give medical advice. It repeats what your doctor and pharmacist decided.**
> Phone calls in this build are simulated on screen; no real telephony is used.

**Finale build in progress** on branch `vaido-finale`. Open http://localhost:8080 and pick a role:
Pharmacist counter · Owner dashboard · Patient phone (simulated) · Family.
Everything below describes the Round 2 patient app, which still works (home page → "Patient smartphone app (Round 2)").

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
        LIM["limits.py: 30/min/IP, daily cap"]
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
- Rate limits on `/api/tts`, `/api/stt`, `/api/understand`: **30 requests/min per IP** and a **daily cap of 200 Sarvam calls**. Over the limit, the app falls back to the browser voice with a friendly message.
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
