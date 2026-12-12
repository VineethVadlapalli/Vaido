# Real phone calls (optional)

By default every Vaido call rings the on-screen basic phone. With the settings below, a call to a number on the
allowlist **also rings that real phone**: the same Telugu / Kannada / Hindi / English script, the same keys
(1 took it, 2 problem, 3 hear my medicines, 9 stop calls), and the patient's short voice message goes to the
pharmacist's Alerts. Nothing else changes.

## Safety rails (in code, tested in `backend/tests/test_vaido_twilio.py`)

- **Allowlist only.** Only numbers on `REAL_CALL_NUMBERS` are dialled. The made-up demo patients never are.
- **Consent first.** A call rings only with an active consent for that purpose; pressing 9 withdraws it.
- **A daily limit per number** (`REAL_CALLS_PER_NUMBER_PER_DAY`, default 10), whatever the demo clock does.
- **Signed webhooks.** Every request from Twilio must carry a valid `X-Twilio-Signature`, or it is refused.
- **Same scripts.** What the caller hears comes from the same functions as the on-screen phone, so a problem
  only ever gets "Your pharmacist will call you". A message Vaido could not transcribe still goes to the
  pharmacist ("could not be transcribed, please call back").
- **45-second cap.** Reminder calls are cut by Twilio at the same limit as the on-screen phone.
- Keys live only in the host's secret settings. `GET /api/twilio/status` says whether the line is ready and never
  shows numbers or secrets.

## Setup (about 20 minutes)

1. **Twilio account.** Sign up at twilio.com, verify your mobile, then **upgrade** (the trial blocks recording and
   adds a trial message to every call). Add a card that allows international payments and a small balance.
2. **Buy a US number** with Voice (Phone Numbers → Buy a number). Indian numbers are not available to a foreign
   account, so testers see a **+1 caller ID**: tell them beforehand and ask them to save it.
3. **Allow India:** Voice → Settings → Geo permissions → tick **India** → Save.
4. **On the host** (Render → the service → Environment), add:
   `CALL_PROVIDER=twilio`, `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER` (+1...),
   `REAL_CALL_NUMBERS` (comma separated, people who agreed). Save; Render redeploys.
5. **Check:** open `https://<your-app>/api/twilio/status`: `ready` should be `true`.
6. **Try it:** at the counter, enrol yourself with your own (allowlisted) number and record consent. The welcome
   call rings your phone about 2 minutes later. Then open *Patient phone*, pick yourself, and press **Next call** in the clock bar:
   your phone rings with a dose check.

## Cost (Twilio's published prices, checked 12 Dec 2026)

Calls to Indian mobiles $0.0496/min (billed per started minute), a US number $1.15/month, recording
$0.0025/min. About 30 test calls of under a minute: roughly $3.

## Limits of this build

- A +1 caller ID: some phones may label it "International call" or as spam. A real launch would use an Indian
  provider (Exotel) with DLT registration and the pharmacy's own number.
- On a free host that sleeps when idle, scheduled calls ring only while the app is awake, and the free disk is
  wiped on restart. For tests spread over a day, use an always-on instance.
- The voice message is classified by keywords on the phone line (no model), so the caller is never kept
  waiting; when in doubt, it goes to the pharmacist.
