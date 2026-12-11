# Vaido: product gaps, AI agents and API integrations (11 Dec 2026)

Research notes for the finale on Sun 13 Dec. Prices come mostly from vendor or third-party pages and are marked
as such; check them before quoting a number on stage.

## 1. Scorecard against the five questions

| Question | Status | What exists | Gap |
|---|---|---|---|
| 1. Workable product | **Demo-ready, not production-ready** | 10-step story runs end to end; counter, calls, alerts, pickups, family, owner, billing import, QR; 207 tests; Docker; offline audio | Calls are simulated (no telephony). No login or roles: anyone sees every store. SQLite, one process. The call scheduler (`tick`) runs only when a screen polls; production needs a background worker. Vaido is not deployed anywhere public. |
| 2. Useful to people | **Designed for 4 users, not yet validated by any** | Pharmacist: 20-s enrolment. Patient: basic-phone calls in Telugu, Kannada, Hindi, English. Family: alerts. Owner: ₹ of refills kept. | No pharmacist or patient has used it. Judges will ask. Competitors already send WhatsApp refill reminders (see section 4). |
| 3. Scalable | **Shaped for it, not built for it** | `CallProvider` abstraction (simulated + Exotel stub), multi-store data model, all sentences in `i18n.py`, cached audio | Postgres, a job queue for calls, tenant isolation, auth, audit log, monitoring. Regulatory: DLT registration and a number series for automated calls. |
| 4. Revenue streams | **Missing from the product** | Roadmap card mentions pharma programmes and loyalty. "Family plan" is only a label for patients with a family contact; nothing is paid. | No pricing, no plan, no ROI shown against a price. |
| 5. Customer support, AI calling agents | **Partial** | Outbound keypress calls (1, 2, 3, 9); a short voice reply is classified (keywords, plus Sarvam chat when the key is set) and routed to the pharmacist | No inbound line for patients ("is my medicine ready?"), no conversational agent, no help for store staff. |

## 2. Where an AI agent helps, and where it must not

Rule that stays: the model never writes what a patient hears about medicine. It picks an intent and fills slots;
every sentence comes from templates and the confirmed prescription. Anything clinical goes to the pharmacist.

| Agent | Verdict | Why |
|---|---|---|
| **Vaido Helpline: inbound support call** (patient or family calls the pharmacy number) | **Build now** | Closes gap 5. Handles logistics only, with tool calls into the Vaido API: is my refill ready, deliver it, repeat my schedule (template), call me later, stop calls (press 9), talk to the pharmacist. Clinical question → "Your pharmacist will call you" + alert. US pharmacy chains report heavy inbound volume handled this way (Kore.ai case study: ~150 calls per store per day, vendor-reported). |
| **Outbound reminders as an LLM agent** | **Do not** | Keypress calls with pre-recorded audio are cheaper (~10x, see section 3), predictable and easier to keep inside the no-advice rule. Use the LLM only for the optional voice reply and inbound calls. |
| **Prescription photo → draft lines** (Sarvam Vision: Indic OCR incl. handwriting, 22 languages) | **Next, after the finale** | Speeds the counter further, but handwriting accuracy on prescriptions is unproven (no published benchmark found), so on stage it is a risk. Pharmacist still confirms every line. |
| **Owner analyst** ("which patients have not collected this month?") | **Later** | Nice, not core. The dashboard already answers the main questions. |
| **Stock reorder agent** (forecast → draft order to the distributor on WhatsApp) | **Later** | Builds on the stock forecast; needs distributor integration. |
| **Pharmacist call-back brief** (history before calling a patient back) | **Small, no LLM needed** | Last calls, missed days, refill status on the alert card. |

## 3. API integrations to make it real

| Need | Best fit | What the research says |
|---|---|---|
| Real calls + inbound agent | **Sarvam Voice Agents** (formerly Samvaad); alternatives Bolna, Exotel AgentStream | Sarvam: ₹3.50/min pay-as-you-go down to ₹3.00/min on Business, telephony separate, numbers ₹59 per 30 days or bring your own (Exotel supported), excl. GST. HTTPS tools call your API mid-call; inbound deployments; call transfer to a human; call-completion webhooks with transcript. Bolna: about 6 US cents/min plus telephony (third-party). Exotel AgentStream: quote only. |
| Keypress reminder calls (cheap path) | Exotel or similar OBD/IVR + our cached bulbul audio | Telephony is the main cost. One unverified figure: ₹0.20 per 30-second pulse via Vobiz. |
| Smartphone patients and family | **WhatsApp Cloud API** (Meta, direct or via a BSP) | Utility messages about ₹0.115 each in India (secondary sources; billed even inside the service window from 1 Oct 2026). Refill reminders count as utility templates. |
| Billing data | Marg ERP connector, else CSV (already built) | Marg lists API integration but no public docs; third-party connectors exist (ERPPlugs). Marg claims ABHA integration. |
| Prepaid refills and delivery | Razorpay payment links / UPI | 2% + GST standard; UPI up to ₹2,000 currently zero MDR for small merchants (vendor-reported). |
| Digital prescriptions | ABDM: ABHA (M1, Scan & Share) and HIP (M2) | Mostly vendor guides found; pharmacy-specific ABDM flows need the official sandbox docs. |

### Cost per patient per month (estimate, chronic patient, 6 calls: 4 weekly checks, 1 refill, 1 "ready")

| Channel | Per call | Per patient-month | 100 patients |
|---|---|---|---|
| Keypress call, cached audio | ~₹0.40 telephony (2 pulses at ₹0.20, unverified) | ~₹2.4 | ~₹240 |
| LLM voice agent for every call | ~₹3.50 + ₹0.40 | ~₹23 | ~₹2,300 |
| WhatsApp utility message | ~₹0.115 | ~₹0.7 | ~₹70 |

Takeaway for the pitch: basic phones get keypress calls, smartphones get WhatsApp, the LLM agent answers only
inbound calls and voice replies. That keeps the cost per store far below a ₹999/month price.

## 4. Market and competition

- ~12.4 lakh chemists and distributors (AIOCD membership figure; not pharmacies alone). Retail pharma ~₹2.4 lakh
  crore, 85% unorganised (CRISIL figure in an older Deccan Chronicle article).
- Non-adherence in Indian studies ranges 18.7%–74% (mostly self-reported); 66% in a Chennai urban health centre
  study of hypertension/diabetes patients.
- Already offering refill reminders (WhatsApp): Medstocksy, Pharma24*7 (₹9,999 setup + ₹3,500 AMC), Phairo (free
  for chemists), eVitalRx. Marg pharmacy software: roughly ₹10k–14k a year from resellers.
- Vaido's difference to say out loud: **voice calls to basic phones in the patient's language, two-way (problems
  reach the pharmacist), family alerts, antibiotic courses, and refills counted in rupees**, and it sits next to the
  billing software the chemist already uses (CSV/Marg import) instead of replacing it.

## 5. Revenue streams (proposal)

1. **Store plan (SaaS):** e.g. ₹999 per store per month, includes keypress calls for up to ~150 patients; chain
   pricing per store. Anchor: Marg costs ₹10k–14k a year; Vaido pays for itself if it keeps ~10 refills a month.
2. **Success fee option:** a small % of refills Vaido brought back (the dashboard already attributes them).
3. **Family plan (B2C):** family member pays ₹49–99 a month for alerts and a weekly summary on WhatsApp.
4. **Pharma-sponsored adherence programmes:** consented, anonymised, within pharma marketing rules (the patient
   support programme market is consolidating, e.g. HCAH + QMS → Saarathi Healthcare).
5. **Payments and delivery:** UPI prepay link on "deliver it" (press 2) and the store's delivery fee.

## 6. Compliance notes

- **TRAI:** automated promotional calls use 140-series numbers. Service/transactional calls: 1600 is for
  government and BFSI; 1601 is for other sectors, phased in (utilities, courier, logistics first). Healthcare is not
  named yet: confirm with the telecom provider. DLT registration is needed before any real automated call.
- **DPDP Rules 2025** (notified 13 Nov 2025): most duties apply from 13 May 2027; consent manager registration
  opened 13 Nov 2026. Vaido's per-purpose consent, press 9 to withdraw, and "the data stays with the pharmacy,
  Vaido processes it" already match the shape of the law.

## 7. Recommended before Sunday

1. Pricing and ROI card on the owner dashboard (fixes gap 4). ~1 hour.
2. Vaido Helpline: inbound AI support call on the simulated phone, guarded as above (fixes gap 5). ~half a day.
3. Update "Coming next" with the specific integrations above. ~30 minutes.
4. **Not code, yours:** show the demo to 2–3 chemists and bring one quote or letter of intent (fixes gap 2).

Not before Sunday: real telephony, live WhatsApp, prescription-photo AI, owner analyst agent, ABDM.
