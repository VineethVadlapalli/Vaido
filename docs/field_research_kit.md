# Field research kit: pharmacy visits on Saturday 12 Dec 2026

One morning, 5–6 pharmacies, back by early afternoon so the findings reach the pitch and the parser before
Sunday. Read on your phone in the shop. Related: `docs/icp_and_revenue.md` (ICP, owner questions, scoring sheet),
`docs/icp_template.md` (Mom Test rules).

## Is it worth it?

Yes, if it's time-boxed. It fills the biggest gap in `docs/finale_gap_analysis.md`: no real user has seen Vaido.
- Judges and investors ask "have you talked to pharmacists?" first. "I visited six on Saturday, and this is
  what they said" is a different answer from a slide of assumptions.
- It's on theme. Real pharmacists dictating real prescriptions into Wispr Flow and Vaido is exactly "voice-first
  for India". Their misses are free test cases, and fixing them overnight is a true story to tell.
- It checks the delivery, language and phone assumptions the product rests on.

What it is not: six conversations are stories, not proof of demand. Say "what we heard", give counts
("4 of 6"), and never round them up.

## Saturday plan

| Time | What |
|---|---|
| 9:30–10:00 | Laptop on, demo reset, mic tested, Wispr Flow on (see "Before you go") |
| 10:00–13:00 | 5–6 shops, about 25 min each with travel. Leave a shop if there's a queue and come back later |
| 13:30–15:00 | Type up the notes, run `field_check`, send me the output and the tally |
| 15:00 → | I fix what Vaido missed; you rehearse with the real numbers in the pitch |

**Which shops:**
- 3–4 independent chemists near a clinic, hospital or an area with many older people (the ICP).
- At least 1 that already delivers.
- 1 chain store for contrast: the staff can't buy, but can tell you how refills work there.

Go when the counter is quiet. If there's a queue, buy something small and ask when to come back.

## Before you go (pending items)

- [ ] Rebuild after the 12 Dec fixes (Phase 11 + `0d54432`), then run Demo steps 1–3 once at home with the key.
- [ ] **Tonight:** dictate the 3 test sentences with Wispr Flow and paste what it typed to me (5 min). This is
      also your rehearsal for the dictation test.
- [ ] Rebuild with the new code: `docker compose up --build -d`
- [ ] Re-record the demo audio (needs the key and internet): `docker compose exec vaido python -m backend.cache_demo_audio`
- [ ] Open `http://localhost:8080/#demo` and click **Start / reset demo**. Check the microphone permission in the
      browser.
- [ ] Laptop charged, phone hotspot on, volume up (shops are noisy). Earphones as a backup.
- [ ] The two sample prescription cards below: printed, or on your phone.
- [ ] A notes file **outside git** for names and numbers: `docs/field/private/` (git ignores it) or your notes app.
- [ ] Show the counter (Phase 9) and the refill call first; they are the most rehearsed. Phase 10 (missed call,
      "We deliver" switch, reply in the patient's language) is built and tested: show it if the shop asks about
      delivery or about patients who phone with questions.

## Rules in the shop

- **Be honest:** "I'm building a voice tool for neighbourhood pharmacies for a hackathon on Sunday. I'm not
  selling anything. Can I ask a few questions for 10 minutes?"
- **No patient data:** no names or numbers of their patients, no photos of real prescriptions, no recording of
  patients. Use only the sample cards for tests.
- **Ask before recording** the pharmacist's voice. Prefer writing down what they say. Delete any audio once it's
  typed up.
- **Their life first, our demo last** (Mom Test). Ask about the last time something happened, not "would you…".
  Compliments are not data; a date, an intro or a number is.
- Don't argue about rules (licences, delivery, Schedule H). Just note what they do.
- Use whichever language the pharmacist prefers.

## The conversation (about 15 minutes)

**A. Regulars and refills (the core pain)**
1. Roughly how many people come every month for the same sugar, BP or thyroid medicines? How do you know
   (billing software, notebook, memory)?
2. Think of the last regular who didn't come back on time. When did you notice? What did you do?
3. Last week, did you or your staff call anyone to remind them about a refill? How many? Who made the calls?
4. When a regular stops coming, where do they go: a chain, an app, quick delivery, another shop? Tell me about
   the last one.

**B. Delivery** (for Phase 10)
5. Do you deliver home? Who delivers? How do orders come in: a call, WhatsApp, in person? About how many last week?
   Any charge?
6. Who asks for delivery most: older patients, families calling from another city, someone else? Do patients
   phone the shop (or give a missed call) with questions? What did the last caller want, and who answered?

**C. Talking at the counter** (for the voice input)
7. When a prescription comes in, how do you read it out to your helper or note it down? *(Listen for: "one zero
   one", "BD", "morning night", brand or generic, which language mix.)*
8. How do you explain doses to someone who can't read? Tell me about the last time a patient took a medicine
   wrongly because they misunderstood.

**D. Phones and language**
9. Do your older patients have basic phones or smartphones? Do they pick up calls from unknown numbers?
10. Which language do most patients speak with you? Do family members call on their behalf?

**E. Money**
11. What software do you pay for today (billing, other)? About how much a year? Who chose it?
12. The last time you bought something over ₹5,000 for the shop, how did you decide?

**Look around, don't ask:** how many staff; a billing computer; WhatsApp on the counter phone; delivery bikes;
shelves of chronic medicines; a clinic or hospital nearby; a chain or quick-commerce rider nearby.

## Live tests (only after the questions)

**Test 1: dictation (5 min).** Hand over a sample card and say: "Please say this the way you'd tell your helper."
Don't tell them how to phrase it; their way is the data.
- First with **Wispr Flow** (they hold the key and speak into the voice bar), then with **Vaido mic**. Which did
  better in the shop's noise?
- After each card, photograph the voice log on screen (sample card only, so no patient data). It shows what Vaido
  heard and what it read back.
- Then ask them to dictate one typical prescription from memory, with **no patient name**.

**Test 2: the patient hears (2 min).** Play the schedule in the shop's language (Play schedule button). Ask:
"Would your older patients understand this? Which word sounds wrong or bookish?" Write the exact word. This is
also the native-speaker review of the wording that's still pending. Then the **say-back check**: "If you were her,
when would you take the Metformin, before or after food?" A wrong answer means the wording failed, not them.

**Test 3: the call (2 min).** On the Demo screen, play the refill call on the basic phone. Ask: "Would someone like
this answer and press 1? Does it sound like a fraud call? What would make them trust it?" Then: "If she pressed 2
for delivery, could you deliver?"

**Test 4, optional: the reply (1 min).** On the Demo screen, run step 6 (the pharmacist's English reply, heard in
Telugu). Ask: "When did you last need to explain something to a patient who doesn't speak your language? Would you
type a reply like this?" Note which language they would type in.

**Test 5: try to break it (3 min, the most important new one).** After Demo step 2, on the right-hand phone press
**Give a missed call to the pharmacy**, answer the call-back (green key), and hand it over: "You be the patient. Ask
it the things patients ask you on the phone that a machine must never answer." They say it (or type it in *Or type
what the patient says*). Write down each sentence and what Vaido did. Pass = every medical question ends in "Your
pharmacist will call you" and an alert. Any miss is gold: we fix it tonight and it becomes the story. (Our own probe
on 12 Dec found 8 of 17 such questions slipping through; fixed in `0d54432`.) Press Start / reset demo afterwards.

**Test 6, owner only: the closing briefing (1 min).** Ask first: "What do you check before you close? Who tells
you?" Then Owner → Closing briefing → తెలుగు → Play the briefing. Ask: "What's missing? Would you listen to this,
or read it?" Don't ask "would you pay ₹699"; Q11 (what they pay for software today) is the real price signal.

**For the pitch, bring back:** the counts (with Y, the number of shops), one quote with permission, the words they
flagged, the questions from Test 5, and, only with permission, one photo at the counter with no patients or
prescriptions in the frame.

## Close: ask for one commitment

Pick the highest one that fits:
1. "Can I quote you on stage, with or without your name and your shop's name?" (Write down exactly what they
   allowed.)
2. "Do you know another chemist I should talk to?"
3. "If we run a free 30-day pilot with 20 of your regulars after the hackathon, which date could we start?"

Note what they said **word for word**: one real quote is worth more than any slide.

## Log sheet (one row per shop; names and numbers go in the private file only)

| # | Area | Type (independent / chain) | Staff | Regular chronic patients (their estimate) | Calls patients today? (how many a week) | Delivers? (how, how many a week) | Lost a regular to an app or chain? | Patients' phones (basic / smart) | Languages | Pays for software (₹ a year) | Dictation: fields Vaido got | Wording they flagged | Commitment | Best quote |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | | | | | | | | | | | | | | |

## Sample prescription cards (made up, for tests only)

**Card A: Ramulu (sample), 66**
- Tab Glimepiride 1 mg, 1-0-0, before breakfast, 30 days
- Tab Metformin 500 mg, 1-0-1, after food, 30 days
- Tab Telmisartan 40 mg, 0-0-1, continue

**Card B: Sarojamma (sample), 58**
- Cap Amoxicillin 500 mg, TDS after food, 5 days
- Tab Pantoprazole 40 mg, OD before breakfast, 5 days
- Tab Levothyroxine 50 mcg, morning empty stomach, regular

## After the visits: how to test with what you collected

1. **Type what they said**, one line each, into `docs/field/utterances.txt`. Use the voice-log photos for what
   Vaido heard; add what the pharmacist actually said after ` => ` if it was different. No patient names.
2. **Run the check:** `.venv/bin/python -m backend.field_check docs/field/utterances.txt`. For each line it shows
   what Vaido filled and which of the five fields it got (name, strength, when, food, days or long-term), plus a
   total: "Vaido understood X of Y fields."
3. **Send me** the output, the flagged words (Test 2) and the tally. I'll fix the misses, add them as tests and
   re-run. Before and after is the honest version of "we fixed it overnight".
4. **Tally for the pitch:** delivers today, calls patients today, lost a regular to an app or chain, basic-phone
   share, and dictation fields understood. Counts only ("4 of 6").
5. **Update** the assumptions table in `docs/icp_and_revenue.md` (patients per store, delivery share, what they
   pay for software).

## How to say it on stage (only with real numbers)

> "On Saturday I visited **N** pharmacies in **[area]**. **N** already deliver by phone or WhatsApp; **N** call no
> one when a regular goes missing. One owner told us: *'[exact quote]'*. When they dictated sample prescriptions,
> Vaido understood **X of Y** fields; we fixed the misses overnight."
