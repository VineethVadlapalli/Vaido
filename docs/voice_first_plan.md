# Vaido as a voice-first product: pain points and finale plan (11 Dec 2026)

Agreed on 11 Dec: the hero of the story is **"the pharmacist speaks, the patient hears"**; we build until Sunday.
The finale is the Scaler × Wispr Flow hackathon "India Runs on Voice", so Wispr Flow is central (section 5), even
though its developer API is closed to new partners.

**Status (12 Dec): Phases 9, 10 and 11 are built.** Phase 11 (`backend/vaido_voicenote.py`,
`backend/vaido_briefing.py`) adds the family voice note, the owner's closing briefing and the payback card; the Demo
script has 13 steps and 327 tests pass. Earlier status: **Phases 9 and 10 are built.** The counter runs hands-free (`backend/vaido_voice.py`,
`/api/counter/voice`, `/api/counter/readback`, the voice bar in `frontend/screens/counter.js`). Phase 10
(`backend/vaido_helpline.py`) adds the missed-call helpline, the store's "We deliver" switch and the pharmacist's reply
translated into the patient's language. The Demo script has 12 steps; 304 tests pass.

## 1. Pain points voice can solve

| Who | Pain | Evidence | Voice-first answer | In Vaido today |
|---|---|---|---|---|
| Patient | Doesn't understand the prescription | Eastern India, 380 outpatients (2025): only 40 % understood *how often* to take medicines; over 36 % had poor understanding overall; worse after age 50 and with less schooling | Hear the schedule in their own language: at the counter, on calls, and whenever they ask | Calls only |
| Patient | Basic phone, can't read text | More than half of people aged 60+ use a basic or feature phone; Kilkari and mMitra reach low-literacy users with audio and missed calls | Voice calls + keypad; "missed call to hear my medicines" | Outbound calls |
| Patient | Poor eyesight | Blindness 1.43 % at age 50+; cataract causes 66 % of it | Voice instead of labels | Partly |
| Patient | Forgets doses and refills | Indian non-adherence studies: 18.7–74 % | Reminder and refill calls | Yes |
| Patient | Gets almost no counselling | Karnataka survey of 258 pharmacists: 80 % see counselling as their duty, only ~17 % try to give basic drug-use information; barriers include no fee and patients not engaging | Vaido says the doctor's instructions aloud at the counter, in the patient's language (repeats, never advises) | No |
| Pharmacist | Busy counter, too few pharmacists | 1 pharmacist per 1,856 people (Pharmacy Council of India, via survey) | Hands-free entry: speak the prescription, Vaido fills it in | Typed box + a small English-only mic |
| Pharmacist | Hard-to-read prescriptions | 17.6 % illegible (rural Maharashtra); 30 % "legible with effort" (North India) | The pharmacist reads it aloud once; Vaido reads it back for confirmation. Vaido does not read handwriting. | No read-back |
| Pharmacist | Phone interruptions ("is my medicine ready?") | No India data; US chains use voice AI for this | Inbound voice line answers logistics; clinical questions → "your pharmacist will call you" | No |
| Pharmacist | Compliance paperwork | Schedule H1 drugs need a separate register (patient, prescriber, drug, quantity), kept 3 years (Rule 65) | Fill the register from the spoken enrolment | No (roadmap) |
| Owner | No time to read dashboards | Hypothesis | 30-second spoken briefing at closing time | Screen only |
| Family | Worry from another city | Eldercare plans cost ₹800–11,000 a month | Missed-dose alerts; weekly voice summary | Alerts |
| Doctor | Documentation burden | Vendor claims: about a third of each consultation; 40–100+ OPD patients a day | **Already served**: Eka Care (65,000 doctors, Nov 2025) is NHA's partner for an ambient voice scribe in public facilities | Out of scope |

## 2. Doctors: in or out?

**Recommendation: stay a pharmacy product. Use doctor scribes in the story, but don't build one.**

- Building a doctor scribe means entering a crowded market with a funded leader backed by the government, a
  different buyer, and clinical-documentation liability, all two days before the finale.
- The advantage comes from positioning: "Doctors now have voice scribes. Their work ends when the prescription is
  printed. Vaido is the last mile: it carries that prescription into the patient's ear, in their language, for
  months." That makes the scribes partners, not competitors.
- Roadmap line: accept e-prescriptions from scribes and ABDM so the pharmacist only confirms.

## 3. Voice-first design rules

1. Every job can be done by voice. The screen mirrors what was said and is where you confirm.
2. Patients never need an app or data: a basic phone and the keypad are enough.
3. Speak in the listener's language; accept mixed speech (English medicine names inside Telugu or Hindi).
4. **Read back before saving**, the safety habit recommended for spoken medicine orders (Joint Commission, NCC MERP).
5. Voice never invents medical content: every sentence is built from the confirmed prescription and fixed
   templates. AI may pick an intent or fill a slot; the pharmacist confirms.
6. Always a fallback: cached audio, browser speech when offline, keypad 1/2/9, typing.
7. Short: calls under 45 s, the read-back under 15 s.

## 4. What to build (in order)

### Phase 9: the voice counter (the hero, ~6 h)
- **Big hold-to-talk button** (and the space bar) on the counter screen. The pharmacist says the whole
  prescription, e.g. *"Metformin five hundred, one zero one, after food, regular. Amlodipine five, night."*
- **Mixed speech in, English rows out:** Sarvam Saaras (codemix or translate mode) → upgraded rule parser (spoken
  numbers, "morning and night", "twice a day", "subah-shaam") → draft rows. The AI fills fields only when the
  rules miss; every row stays a draft until confirmed.
- **Read-back:** Vaido says *"Metformin 500, morning and night, after food. Amlodipine 5, at night. Say confirm, or
  tap a line to fix it."* The pharmacist says "confirm".
- **Patient details by voice:** "Lakshmamma, 98480 22338, Telugu". The number is read back digit by digit.
- **Say it to the patient:** after confirming, Vaido speaks the schedule to the patient at the counter in Telugu,
  in the same voice the calls will use, then asks for consent. Her answer ("avunu" / press 1) is recorded with a
  timestamp and witnessed by the pharmacist's tap.
- **Stage safety:** a "recorded clip" mode plays your own recorded voice into the same pipeline, with the
  transcript cached, so the demo works with a noisy hall or no internet.

### Phase 10: the patient calls in (built)
- **Missed call → call-back** (`POST /api/phone/{id}/missed-call`): Vaido rings back in a few seconds, naming the
  pharmacy and her missed call. It works even after she stopped reminder calls, because she asked for it. It waits
  if a reminder call is ringing her already. (The same pattern Kilkari and mMitra use.)
- **Vaido Helpline** menu: 1 hear my medicines, 2 keep them ready, 3 send them home (only if the store delivers),
  4 talk to the pharmacist, 9 stop calls. Or she just says it, in Telugu, Kannada, Hindi or English
  (`POST /api/calls/{id}/ask`). Vaido only picks one of these actions; it never answers. Any symptom, or any
  question about stopping, changing or mixing medicines → *"Your pharmacist will call you"* + an alert with her words.
  Saying "stop the calls" asks her to press 9; it does not withdraw consent by voice.
- **Home delivery, scoped:** the store's own delivery, switched on or off on the Pickups screen ("We deliver").
  Vaido only passes on the request; the pharmacy calls her before it sends anything. No addresses or payments in Vaido.
- **Reply in their language** (Alerts screen): the pharmacist types or says a reply in any language; Vaido translates
  it with Sarvam (`sarvam-translate:v1`), shows the English back-translation and flags numbers that changed, and calls
  the patient only after **Send**. She presses 1 when she has understood; the alert shows it. Without the key only
  English replies and the Demo message (shipped in `backend/translate_prebuilt/`) work.
- Simulated phone only; the provider interface already allows Exotel later.

### Phase 11: family, owner, demo and pitch (built)
- **Family voice note** (`backend/vaido_voicenote.py`): the family member records up to 10 s (or types it) on the
  Family screen; Sarvam transcribes it; the pharmacist approves the words on the Alerts screen. Only then does it
  play, on dose-check calls only, after Vaido has named the pharmacy ("A message from your son Suresh:"). Notes
  that sound like a dose, stopping, changing or a symptom are flagged for the pharmacist; only with the patient's
  consent to share with family; the family member can delete it, and the recording is deleted with it.
- **Spoken closing briefing** (`backend/vaido_briefing.py`, Owner screen): call-backs waiting, refills to pack and to
  collect, patients whose medicines run out tomorrow, rupees kept and lost this week. Templates + numbers, no
  patient names, in Telugu, Kannada, Hindi or English.
- **Payback card**: margin on refills brought back this month (20 %, assumed) vs the ₹699 plan; break-even about
  67 enrolled patients (base case). Labelled as assumptions on screen.
- "Coming next" updated: pilot, doctor voice scribes, Wispr Flow inside Vaido when the API opens.
- Demo script is now 12 steps (Phase 10 added the missed call and the translated reply); rehearse on a
  phone-sized screen and offline.

### If time is left
- Family voice note: a short greeting recorded by the son that plays before the reminder; the pharmacist approves
  it from its transcript. Emotional, but needs care.
- Schedule H1 register filled from the spoken enrolment (needs the official H1 drug list first).

## 5. Wispr Flow (central: the finale is a Wispr Flow hackathon)

- **The counter's ears are switchable** ("Listening with: Vaido mic | Wispr Flow"). In Wispr Flow mode the
  pharmacist clicks into the voice bar, holds the Flow key and speaks; Flow types the sentence, Vaido sees a
  whole sentence land at once and acts on it after a short pause. No Enter, no mouse.
- Vaido mic mode is the hands-free loop: Sarvam saaras in **codemix** mode (English words in English, Telugu words
  in Telugu script), or the browser's speech when there is no key. Vaido never listens while it is speaking.
- Both ears feed the same understanding (`vaido_voice.understand`): medicines, patient details, family, doctor,
  commands (confirm, read back, remove line N, undo, tell the patient, enrol, next patient, stop listening) and
  the patient's yes/no in her language.
- The Voice Interface API is still open only to existing partners. If Wispr opens it at the finale, it becomes a
  third ear on the same pipeline; nothing else changes.
- Telugu: Flow output can be English letters ("రెండు వారాలు" or "rendu vaaralu") or script; Vaido reads both.

## Sources

- [Eastern India prescription understanding (PMC)](https://pmc.ncbi.nlm.nih.gov/articles/PMC12236393/) · [Medical Dialogues summary](https://medicaldialogues.in/medicine/news/handwritten-prescriptions-pose-barrier-to-patient-understanding-indian-study-finds-150068) · [Mumbai comprehension study](https://pmc.ncbi.nlm.nih.gov/articles/PMC4843289/)
- [Illegible prescriptions, Maharashtra](https://pmc.ncbi.nlm.nih.gov/articles/PMC3562966) · [Legibility, North India](https://pmc.ncbi.nlm.nih.gov/articles/PMC4017179) · [Hans India: illegible prescriptions](https://assets.thehansindia.com/business/illegible-prescription-still-remains-a-significant-problem-in-india-761281)
- [Karnataka pharmacists on counselling](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC2865787/) · [Indian pharmacists' job satisfaction](https://www.researchgate.net/publication/283720472_Job_Satisfaction_among_Indian_Pharmacists_An_Exploration_of_Affecting_Variables_and_Suggestions_for_Improvement_in_Pharmacist_Role) · [Rural Aurangabad pharmacies](https://www.academia.edu/57124558/Assessment_of_Current_Status_of_Retail_Pharmacies_in_a_Rural_Aurangabad_of_Maharashtra_India)
- [Ideas for India: older citizens' phones](https://www.ideasforindia.in/topics/governance/making-indias-digital-public-infrastructure-work-for-older-citizens) · [Business Today: cataract and blindness](https://www.businesstoday.in/industry/pharma/story/cataracts-cause-66-of-blindness-among-older-indians-why-are-patients-delaying-treatment-568899-2026-11-21) · [Newslaundry: blindness prevalence](https://www.newslaundry.com/2023/05/17/progress-but-not-enough-why-blindness-remains-a-public-health-challenge-in-india)
- [GSMA: Kilkari](https://www.gsma.com/mobilefordevelopment/programme/mhealth/an-overview-of-kilkari-a-maternal-and-child-health-service-in-india) · [ARMMAN mMitra](https://www.armman.org/mmitra/)
- [Schedule H1 register (Indian Kanoon)](https://future.indiankanoon.org/doc/153141077/) · [LawBhoomi: prescription medicine rules](https://lawbhoomi.com/regulation-of-prescription-medicines/)
- [NCC MERP: verbal orders](https://www.nccmerp.org/recommendations-reduce-medication-errors-associated-verbal-medication-orders-and-prescriptions) · [PA Patient Safety: read-back](https://patientsafety.pa.gov/ADVISORIES/Pages/200606_01b.aspx) · [AHRQ PSNet: read-back not widespread](https://psnet.ahrq.gov/issue/despite-technology-verbal-orders-persist-read-back-not-widespread-and-errors-continue)
- [YourStory: Eka Care 65,000 doctors](https://yourstory.com/2025/11/healthtech-startup-eka-care-ai-standardise-medical-records-doctor-patient) · [Digital Health News: Eka Care and NHA scribe](https://www.digitalhealthnews.com/ekacare-partners-with-nha-to-deploy-ambient-ai-voice-scribe-for-public-healthcare-doctors) · [Healthixio: AI scribes in India](https://healthixio.com/blog/view/ai-medical-scribe-india-hospitals-hinglish/) · [Vivalyn: AI scribe guide](https://www.vivalynlabs.com/blog/what-is-ai-medical-scribe-india)
- [Sarvam Saaras model](https://docs.sarvam.ai/api/models/saaras) · [Sarvam streaming STT](https://docs.sarvam.ai/api/speech-to-text/apis/streaming) · [Introducing Saaras V3](https://sarvam.ai/blogs/asr)
- [Wispr Voice Interface API docs](https://api-docs.wisprflow.ai/introduction) · [Wispr developers page](https://wisprflow.ai/developers) · [Wispr pricing](https://wisprflow.ai/pricing) · [Wispr HIPAA](https://docs.wisprflow.ai/articles/4218718535-hipaa-compliance-healthcare-use) · [Wispr MCP connector](https://docs.wisprflow.ai/articles/9551372685-connect-an-mcp-client-to-wispr-flow-remote-mcp-server) · [Wispr languages](https://wisprflow.ai/research/supporting-languages)
