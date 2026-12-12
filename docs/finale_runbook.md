# Finale day runbook (Sun 13 Dec)

Two copies of Vaido run tomorrow. They are separate servers: what you enter on one never appears on the other.

| Where | What it's for | Why |
|---|---|---|
| **Laptop** (`sh scripts/finale_local.sh` → http://localhost:8090) | Your own demo at the table, and mentors who try it on your laptop | Never sleeps, nobody else's clicks, mic works, no venue Wi-Fi needed except for Sarvam |
| **Live link** (https://dawa-saathi-1.onrender.com, QR on the table card) | Mentors who try it on their own phone | Shared by everyone who opens it |

## From the hosts' FAQ (12 Dec)
- Doors 7:30 AM to 8 PM, Scaler campus, Electronic City (Wipro, Gate 6). The earlier mail said check-in 8:15 to 8:30: arrive by 7:30.
- Round 3 continues Round 2: keep building Vaido. The final deliverables are announced in the opening keynote.
- Hosted or local are both fine. Own API keys are fine; no voice API credits are given, so Sarvam usage is on your account.
- Wispr Flow Pro (12 months) is ready by the start. Only registered team members can present.
- Wi-Fi, food and parking are provided. The cloakroom is limited: keep the laptop with you.

## Logins, private data, backup (12 Dec night)
- **Sign-in first.** A pharmacy: **New pharmacy** tab (pharmacy name, owner, mobile, password), then add its store.
  Each pharmacy has its **own private database**: no other pharmacy sees its stores, patients or calls.
- **Judges and mentors:** **Try the demo (made-up data)**. The first visit loads the 3-store sample pharmacy.
- **Vaido team:** sign in with `admin` as the mobile and `VAIDO_ADMIN_PASSWORD`. The Admin page shows every pharmacy.
- **Phone numbers** are stored masked (`+91 ••••• •2338`) plus encrypted with `VAIDO_DATA_KEY`. Only the call
  dialler decrypts. On Alerts, **Show number** reveals a number to call back, and every reveal is logged.
- **Backup:** with `SUPABASE_URL` + `SUPABASE_SECRET_KEY` set on Render, every changed database is uploaded to a
  private Supabase bucket every 30 s and restored on start. Admin → "Data backup" shows the last backup or the problem.
- Set all four Render variables **before** enrolling real patients; never change `VAIDO_DATA_KEY` afterwards.
- Field-visit patients get no real phone calls (only allowlisted numbers ring); their calls show on screen only.

## Before you leave home
- Laptop and charger, phone charged, **headphones with a mic** (speech recognition in a noisy hall needs it).
- Print `vaido_mentor_card.pdf` (in `Documents/testing/vaido_finale/`), or keep it open on a second screen: http://localhost:8090/card.html
- Check your Sarvam credit balance on the Sarvam dashboard.
- Turn on your phone's hotspot once to be sure it works (plan B for the venue Wi-Fi).

## At the venue, before Round 1
1. Start the laptop copy: open Terminal, `cd ~/Documents/testing/dawa-saathi`, then `sh scripts/finale_local.sh`. Open http://localhost:8090.
   (Port 8090 on purpose: an older Vaido in Docker may still be running on 8080. Quit Docker Desktop to be sure you never open the old one.)
2. **Keep the live link awake:** the free server sleeps after 15 minutes without visitors and then takes up to about a minute
   to wake. Open https://dawa-saathi-1.onrender.com/#vphone in one browser tab and leave it open all day: the patient phone
   checks the server every few seconds, which keeps it awake. Check https://dawa-saathi-1.onrender.com/api/health once.
3. Run the three card steps once on each copy (Counter, Patient phone, Under the hood).
4. In Demo mode press **Start / reset demo** on the laptop copy, so mentors start from a clean pharmacy.

## During the build sprint
- **Code freeze before Round 1.** Every push redeploys the live link: it restarts, its demo data resets, and it is down for
  a few minutes. Stop pushing about 30 minutes before evaluation starts.
- Mentor feedback goes in first; anything a mentor broke becomes a test.

## If something goes wrong
| Problem | What to do |
|---|---|
| Venue Wi-Fi is down or slow | Connect the laptop to the phone hotspot. The laptop copy keeps working; only Sarvam needs the internet. |
| Sarvam is down or out of credits | Nothing to fix: Vaido switches to the browser voice and its own rules, and the banner says so. Say "this is the fallback" and open **Under the hood**. |
| Live link is slow to open | It was asleep. Wait about a minute, then keep the patient phone tab open. |
| The demo data is messy | Demo mode → Start / reset demo (on that copy only). |
| Mic doesn't work | Type instead, or dictate with Wispr Flow. In Chrome, allow the microphone for the site. |

## Limits on the live link
- Sarvam: up to 1,000 calls a day (`SARVAM_DAILY_CAP`) and 200 requests a minute from one network (`RATE_PER_IP_PER_MIN`;
  the whole venue shares one). Recorded demo sentences don't count. Over the limit, it falls back to the browser voice.
- The **Simulate a Sarvam outage** switch on Under the hood affects everyone on that server and turns itself off after 10 minutes.
