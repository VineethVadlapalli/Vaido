# Vaido: ideal customer profile and revenue estimate (v0.1, 11 Dec 2026)

**Status: hypothesis.** No chemist has used or paid for Vaido yet. Every number below is a desk estimate; the
confidence column says how much to trust it. Format: `icp_template.md`. Numbers: `python3 docs/revenue_model.py`.

## Summary

- **Who pays first:** an independent chemist with **100+ regular chronic patients** (diabetes, BP, thyroid, heart)
  who already uses billing software, starting in **Telangana and Andhra Pradesh**, first city Hyderabad.
- **Who decides:** the owner. **Who uses it:** counter staff. **Who benefits:** the chronic patient (often 60+, on a
  basic phone) and their family. Pharma companies are a later, separate customer.
- **Why they pay:** refills that would have been missed come back. Base case: ~7–8 refills a month for a
  100-patient store, about ₹5,250 of sales and ₹1,050 of margin, for a ₹699 plan.
- **Hard filter:** below ~70 enrolled patients the plan does not pay for itself on margin alone, so small or
  mostly acute/OTC shops are not the ICP.
- **Revenue (base case):** 300 stores in year 1, 6,000 by year 3; **₹9.3 crore ARR** at the end of year 3 with 81 %
  gross margin. The store plan is 54 % of revenue; the other streams are upside and unproven.

---

## 1. Roles

| Role | Who | Pays? | What they need from Vaido |
|---|---|---|---|
| Account (ICP) | Independent neighbourhood chemist | Yes: store plan | Keep regular patients and their refills |
| Buyer | Owner (often the pharmacist) | Decides | Proof in rupees, no extra work for staff |
| User | Counter pharmacist or staff | No | Enrol a patient in seconds, at the counter |
| End user | Chronic patient, often 60+ | No | Remember doses and refills in their language, on any phone |
| Beneficiary / payer | Family member living away | Optional: family plan | Know if a parent missed doses or a refill |
| Later customer | Pharma brand team | Sponsorship, from year 2 | Better adherence on their brand, consented and anonymised |

## 2. Primary ICP: the chronic-heavy neighbourhood chemist

| Field | Hypothesis | Basis | Status |
|---|---|---|---|
| Segment | Independent chemist, 1–3 stores, residential area of a tier-1/2 city, near clinics | 95.85 % of listed pharmacies are single-owner (directory data); 86 % of consumers mainly buy from local chemists (LocalCircles) | Assumed |
| Size | 2–5 staff; monthly sales roughly ₹3–10 lakh | One trade blog uses ₹3 lakh/month as an example; no survey found | To ask |
| Customer base | 100+ regular patients on monthly chronic medicines | Chronic + sub-chronic therapy is 56 % of the Indian pharma market; no per-store data found | **To ask (most important)** |
| Tools | Billing software that stores patient phone numbers (Marg or similar); owner on WhatsApp | Marg claims 1.75 lakh chemists; one blog says 52 % use "some digital system" | Assumed |
| Pains | (1) Regulars drift to chains, apps and quick commerce; (2) margins under pressure; (3) no time to call patients; (4) stock planning for chronic medicines | Chain density in AP/TS (MedPlus, Hyderabad-based, 4,444 stores; Apollo 1,000 stores in AP); Zepto medicine delivery in Hyderabad since Aug 2025; margins reported falling from 20–25 % to 10–15 % (2018) | Partly documented, intensity to ask |
| Current workaround | Remember faces; a notebook of regulars; a few calls when there is time; home delivery on request | None found | To ask |
| Triggers | A chain or quick-commerce service starts in their area; a regular stops coming; billing software renewal; the next generation joins the business | Hypothesis | To ask |
| Value | Refills kept, in rupees on the owner screen; patients and families stay loyal | Vaido demo: ₹13,074 kept in January for the demo store | Demo only |
| Budget reference | Marg roughly ₹10–14k a year; Vyapar ₹3.4–4k a year; Pharma24*7 ₹9,999 + ₹3,500 AMC | Vendor and reseller pages | Medium |
| Buying process | Owner decides alone, in one or two visits; pays by UPI; trusts a peer's recommendation or the distributor | Hypothesis | To ask |
| Where to find them | District chemist and druggist associations; distributors who supply them; billing-software resellers; pharma medical reps | Hypothesis | To test |
| Beachhead | Hyderabad first (50 stores), then the rest of Telangana and AP, then Karnataka (Kannada) | Telugu demo; Vaido already speaks Telugu and Kannada; dense chain competition; AP + TS ≈ 7 % of India's population | Choice |

### Disqualifiers (do not sell)

- Fewer than ~70 regular chronic patients (the plan cannot pay for itself; see section 6.6).
- Mostly acute, OTC or cosmetics sales; transient footfall (bus stands, highways).
- No patient phone numbers and unwilling to collect them with consent.
- Hospital pharmacies and large chains (different workflow; they build their own tools).
- Owners who want Vaido to push brands, suggest substitutes or give medical advice (breaks Vaido's rules).

### Secondary ICP (year 2): small regional chain, 5–50 stores

Same patients, but one owner across several stores, a bigger budget and a need for a cross-store dashboard.
Vaido's data model already handles several stores. Slower sale; chain price per store.

## 3. Personas (fictional composites)

### Buyer: "Srinivas", 48, owner-pharmacist, Hyderabad

| | |
|---|---|
| Day | Opens at 9, at the counter most of the day; checks sales and orders at night; one son helps after college |
| Goals | Keep regulars; stay ahead of the MedPlus/Apollo nearby; less dead stock |
| Fears | Losing patients to apps with discounts; a complaint from a patient; software that staff will not use |
| Tools | Billing software, WhatsApp for distributor orders, UPI QR |
| Needs to see | His own patients in the demo; a rupee figure; that enrolment takes seconds; a peer who uses it |
| Objections | "My patients don't need reminders" · "Calls will annoy them" · "Another monthly fee" |
| Answers | Show missed refills in his own billing data · consent first, press 9 to stop, under 45 s · plan priced below the margin it brings back, first 30 days free |
| Channel | In person, Telugu; via association meetings and distributors |

### User: "Anil", 28, counter staff

| | |
|---|---|
| Goals | Bill fast; no extra typing; fewer "is my medicine ready?" calls |
| Fears | Extra work at a busy counter; being blamed for a wrong reminder |
| Needs | Enrolment from the bill in under 30 s; billing CSV import; large clear screens |

### End user: "Lakshmamma", 64, diabetes and BP

| | |
|---|---|
| Phone | Basic phone. More than half of Indians aged 60+ use a basic or feature phone, alone or with a smartphone; only 44.7 % of 60–69 year olds have smartphone access (NSS telecom survey 2025, via Ideas for India) |
| Habits | Buys from the same chemist for years; son lives in another city |
| Pains | Forgets evening doses; runs out before the refill; small print; fears fraud calls |
| What works | Telugu voice from *her* pharmacy, pharmacy named first, press 1 or 2, under 45 s |
| Scale | ~101 million Indians with diabetes and ~315 million with high BP (ICMR-INDIAB); 149 million aged 60+ (India Ageing Report 2023) |

Second patient type: a younger patient on a short course (antibiotics), on a smartphone; useful but not why the
store pays.

### Beneficiary and payer: "Suresh", 36, son in Bengaluru

| | |
|---|---|
| Goals | Know his mother took her medicines and collected her refill, without calling every day |
| Spends today | Eldercare subscriptions in India cost roughly ₹800–₹11,000 a month (Alserv, IVH, Emoha, Samarth) |
| Offer | Family plan: missed-dose and missed-refill alerts plus a weekly WhatsApp summary, ₹99 a month |

### Later customer: pharma brand manager (chronic therapy)

| | |
|---|---|
| Market | Chronic and sub-chronic therapies are 56 % of the Indian pharma market; heart, diabetes and cholesterol about 40 % |
| Wants | Patients staying on therapy; patient support programmes (HCAH and QMS are building one at scale) |
| Constraints | UCPMP 2024 bars pharma companies from paying cash or monetary grants to healthcare professionals; DPDP consent. Structure: the sponsor pays Vaido for a defined programme, nothing passes to the pharmacist, no brand switching, consented and anonymised reporting. **Legal review before selling.** |
| Price | No published per-patient prices found; need sponsor quotes |

## 4. Scoring sheet for chemists (100 points)

| Criterion | Points | Scoring |
|---|---|---|
| Regular chronic patients | 30 | 200+ = 30 · 100–199 = 22 · 70–99 = 10 · < 70 = disqualify |
| Billing software with phone numbers | 15 | Yes, exportable = 15 · Yes, not exportable = 8 · Paper = 0 |
| Pays for software today | 15 | ₹8k+/year = 15 · some = 8 · none = 0 |
| Trigger in last 6 months (chain or quick commerce nearby, lost regulars) | 15 | Clear = 15 · Vague = 7 · None = 0 |
| Language and location fit (Telugu, Kannada, Hindi area) | 15 | Beachhead city = 15 · same state = 10 · other = 5 |
| Reachable through a warm intro | 10 | Association or distributor intro = 10 · cold = 3 |

≥ 70 pursue now · 50–69 nurture · < 50 skip. Re-weight after 10 interviews.

## 5. Validation plan

**Before Sunday (yours):** show the 10-step demo to 2–3 chemists. Ask the owner questions below. Ask for an
intro to one more chemist or a pilot date. One real quote on stage is worth more than any slide.

**After the finale (2 weeks):** 20 chemist interviews in Hyderabad, 10 patients (through their chemist, with
consent), 5 family members. Target: 5 pilots of 30 days with 50+ patients each.

### Owner questions (past behaviour, no pitching until the end)

1. How many customers come every month for the same BP or sugar medicines? How do you know? Can I see it?
2. Tell me about the last regular who stopped coming. When did you notice? What did you do?
3. Last week, did anyone call patients to remind them about refills? Who, and how many?
4. Has a chain, an app or quick delivery taken any of your regulars? Tell me about the last one.
5. What software do you pay for? How much? Who chose it? When does it renew?
6. The last time you bought something over ₹5,000 for the shop, how did you decide?
7. *(End)* Show the demo with their numbers. Ask: pilot with 50 patients starting on a date? Intro to two chemists?

### Patient and family questions

- When did you last run out of a medicine before buying more? What happened?
- How do you remember your evening tablets? Who reminds you?
- Do you answer calls from numbers you don't know? Why or why not?
- *(Family)* The last time you worried about your parent's medicines, what did you do? What do you pay for today
  to look after them?

### What the pilot must measure (these drive the revenue model)

| Measure | Model assumes (base) |
|---|---|
| Enrolled chronic patients per store | 100 |
| Share of monthly refills that are late or missed today | 25 % |
| Share of those Vaido brings back | 30 % |
| Call answer rate, opt-outs (press 9) | Demo data is simulated (83 % answered), not real |
| Owner willingness to pay after 30 days | ₹699 blended |

---

## 6. Revenue estimate

### 6.1 Proposed pricing

| Plan | Price | For |
|---|---|---|
| Pilot | Free for 30 days, or 10 % of refills brought back for the first 3 months | Lowering the risk of the first yes |
| Starter | ₹499 / month, up to 100 patients | Most independent chemists |
| Standard | ₹899 / month, up to 250 patients | Busy chronic-heavy stores |
| Chain | ₹799 / store / month | 5+ stores, cross-store dashboard |
| Annual prepay | 2 months free | Cash flow, lower churn |
| Family plan | ₹99 / month, paid by the family | Alerts and weekly summary on WhatsApp |
| Pharma programme | Per enrolled patient, quoted per sponsor (year 2+) | Consented, anonymised adherence programmes |
| Delivery | ₹10 per prepaid delivery (year 2+) | UPI link when the patient presses 2 |

Blended store revenue assumed: ₹699 (base), ₹499 (conservative), ₹899 (ambitious). Rule of thumb: the plan costs
about ₹4–7 per patient a month and the pharmacy keeps about ₹10.5 per patient a month in margin (base).

### 6.2 Assumptions and confidence

| Input | Base (range) | Basis | Confidence |
|---|---|---|---|
| Enrolled chronic patients per store | 100 (60–150) | No data found; question 1 | Low |
| Monthly chronic refill value | ₹700 (500–900) | NCD care ₹688–1,389 a month incl. all costs (Springer); quick-commerce medicine orders ₹800–1,200 | Low–medium |
| Refills late or missed today | 25 % (20–30 %) | Indian non-adherence studies 18.7–74 % | Low |
| Share Vaido brings back | 30 % (20–40 %) | US automated refill-reminder calls linked to lower non-adherence (MedImpact, 29,472 members); no Indian data | Low |
| Pharmacy margin | 20 % | 16 % floor on price-controlled drugs; ~20 % average (THINK India study) | Medium |
| Family plan uptake | 30 % have family × 5 % pay × ₹99 | Eldercare plans ₹800–11,000/month; no conversion data | Low |
| Pharma programme | 10 % of patients × ₹30/month, year 2+ | No published prices | Very low |
| Prepaid delivery | 15 % of patients × ₹10, year 2+ | None | Low |
| Call cost | ₹0.40 per keypress call | ₹0.20 per 30-s pulse (unverified) | Low |
| WhatsApp message | ₹0.115 | Secondary sources | Medium |
| Helpline AI agent | 20 min/store/month × ₹3.90 | Sarvam ₹3.00–3.50/min + telephony | Medium |
| Customer acquisition cost | ₹2,000 per store | Field rep ₹25k/month + travel closing ~15 stores | Low |
| Monthly churn | 3 % (2–8 %) | Global SMB SaaS 3–7 %; no Indian data | Low |

### 6.3 Per store per month (year-3 mix)

| | Conservative | Base | Ambitious |
|---|---|---|---|
| Refills brought back | 2.4 | 7.5 | 18.0 |
| Their value (MRP) | ₹1,200 | ₹5,250 | ₹16,200 |
| Pharmacy's margin on them (20 %) | ₹240 | ₹1,050 | ₹3,240 |
| Store plan | ₹499 | ₹699 | ₹899 |
| Family plan | ₹12 | ₹148 | ₹894 |
| Pharma programmes | ₹45 | ₹300 | ₹1,125 |
| Prepaid delivery fee | ₹15 | ₹150 | ₹562 |
| **Vaido revenue per store** | **₹571** | **₹1,298** | **₹3,480** |
| Alternative: 10 % success fee instead of the plan | ₹120 | ₹525 | ₹1,620 |
| Vaido cost to serve | ₹181 | ₹250 | ₹335 |
| Vaido gross margin | 68 % | 81 % | 90 % |

Base revenue mix: store plan 54 %, pharma 23 %, delivery 12 %, family 11 %.

### 6.4 Market size

| | Stores | Revenue a year (base, all streams) |
|---|---|---|
| TAM: all retail pharmacies (~10 lakh; no official count) | 10,00,000 | ₹1,557 cr |
| SAM: in states Vaido already speaks for (Hindi states, AP, TS, KA), computerised, 100+ chronic patients | 1,32,500 | ₹206 cr |
| Beachhead: same filter, AP + Telangana | 17,500 | ₹27 cr |

SAM filters: 53 % population share × 50 % computerised (unverified) × 50 % chronic-heavy (assumed).

### 6.5 Three years

| Scenario | Year | Paying stores (end) | Patients enrolled | Revenue in the year | ARR at year end | Share of SAM |
|---|---|---|---|---|---|---|
| Conservative | Y1 | 120 | 7,200 | ₹3.7 L | ₹7.4 L | 0.1 % |
| | Y2 | 700 | 42,000 | ₹28.1 L | ₹47.9 L | 0.5 % |
| | Y3 | 2,000 | 1,20,000 | ₹92.5 L | ₹1.37 cr | 1.5 % |
| **Base** | Y1 | 300 | 30,000 | ₹15.3 L | ₹30.5 L | 0.2 % |
| | Y2 | 2,000 | 2,00,000 | ₹1.79 cr | ₹3.11 cr | 1.5 % |
| | Y3 | 6,000 | 6,00,000 | ₹6.23 cr | **₹9.34 cr** | 4.5 % |
| Ambitious | Y1 | 600 | 90,000 | ₹64.5 L | ₹1.29 cr | 0.5 % |
| | Y2 | 4,000 | 6,00,000 | ₹9.61 cr | ₹16.71 cr | 3.0 % |
| | Y3 | 12,000 | 18,00,000 | ₹33.41 cr | ₹50.12 cr | 9.1 % |

Pharma programmes and delivery start in year 2. Base year 1 needs ~25 new stores a month: two field reps, or
one rep plus a distributor partnership.

### 6.6 Unit economics and break-even

Base, year 1 (store plan + family plan only):

- Revenue ₹848 per store per month, gross margin 71 %, contribution ₹598 per month.
- CAC ₹2,000 → payback in 3.3 months. LTV at 3 % monthly churn ₹19,930 → LTV/CAC 10.

LTV/CAC is very sensitive to the two numbers we know least:

| Monthly churn | CAC ₹1,000 | CAC ₹2,000 | CAC ₹5,000 | CAC ₹10,000 |
|---|---|---|---|---|
| 2 % | 29.9 | 14.9 | 6.0 | 3.0 |
| 3 % | 19.9 | 10.0 | 4.0 | 2.0 |
| 5 % | 12.0 | 6.0 | 2.4 | 1.2 |
| 8 % | 7.5 | 3.7 | 1.5 | 0.7 |

Above 3 is healthy. Below 1 we lose money on every store.

**Break-even for the pharmacy** (enrolled patients at which margin on refills brought back covers the plan):
conservative 125, base 67, ambitious 42. This counts only one month's margin; a patient who would have left for
good is worth much more. It is why the ICP starts at ~70–100 regular chronic patients.

### 6.7 What the numbers say

1. **The store plan is the business.** Family, pharma and delivery add ~46 % in the base case, but none has any
   evidence yet. Pitch them as upside.
2. **Patient count decides the ROI**, so price by patients enrolled and qualify stores on it.
3. **A success fee earns less** (₹525 vs ₹699 base) and invites attribution disputes, but it makes the first yes
   easy. Use it for pilots, then move stores to a plan.
4. **Keep outbound calls as keypress IVR.** An LLM agent on every call would cost ~₹2,300 per store a month, more
   than the store pays. Use the AI agent only for inbound calls and voice replies.
5. **The pilot decides everything:** leakage × recovery × patients per store sets both the chemist's ROI and our
   revenue. Measure those three first.

### 6.8 Lines for the pitch

- "For a chemist with 100 regular BP and sugar patients, Vaido brings back about 7–8 missed refills a month,
  roughly ₹5,000 of sales, for a ₹699 plan." *(base-case estimate)*
- "We start with about 17,500 chronic-heavy chemists in Telangana and Andhra Pradesh, a ₹27 crore a year
  opportunity, and ₹206 crore in the states whose languages Vaido already speaks."
- "Base case: 6,000 stores and ₹9.3 crore ARR in three years, at 81 % gross margin, because reminders run on
  keypress calls, not expensive AI minutes."
- If asked about the numbers: "They're assumptions; our first pilot measures missed refills and how many we
  bring back."

---

## Sources

ICP method
- [HubSpot ICP template](https://hubspot.com/make-my-persona/ideal-customer-profile-template) · [Clearbit ICP template](https://clearbit.com/blog/ideal-customer-profile-template) · [Prospeo ICP scoring model](https://prospeo.io/s/ideal-customer-profile-template-b2b) · [DevriX ICP scoring](https://devrix.com/tutorial/ideal-customer-profile-template/) · [ZoomInfo: creating an ICP](https://pipeline.zoominfo.com/marketing/ideal-customer-profile)
- [Close: ICP vs buyer persona](https://close.com/blog/ideal-customer-profile-vs-buyer-persona) · [Userforge: persona vs ICP](https://userforge.com/personas/persona-vs-icp/) · [Miro: ICP vs buyer persona](https://miro.com/persona/ideal-customer-profile-vs-buyer-persona)
- [First Round: how Vanta, Clay and Retool found their ICP](https://review.firstround.com/how-vanta-clay-retool-found-icp) · [PostHog ICP framework](https://posthog.com/newsletter/ideal-customer-profile-framework) · [Lenny's Newsletter on ICP](https://www.lennysnewsletter.com/p/how-to-identify-your-ideal-customer-profile-icp) · [SaaStr on early PMF](https://www.saastr.com/dear-saastr-how-do-i-find-product-market-fit-in-the-early-days) · [a16z: define and refine ICP](https://a16z.com/framework-define-refine-icp/) · [Race Capital on ICP](https://medium.com/racecapital/defining-your-ideal-customer-profile-icp-41b7b58107de)
- [The Mom Test (PDF)](https://theforge.mcmaster.ca/wp-content/uploads/2024/02/The-Mom-Test.pdf) · [Mom Test summary](https://mtlynch.io/book-reports/the-mom-test/)

Market and personas
- [MediaNama: 12.4 lakh chemists](https://www.medianama.com/2026/05/223-chemist-strike-against-e-pharmacies-may-20-ai-generated-prescriptions/) · [Ken Research: India pharmacy retail](https://www.kenresearch.com/industry-reports/india-pharmacy-retail-market) · [Multibagg: pharmacy retail outlook](https://www.multibagg.ai/deep-dive/sector-analysis/india-pharmacy-retail-sector-outlook-nov-2026-MBSEC201-202611) · [Rentech: pharmacies by state](https://rentechdigital.com/smartscraper/business-report-details/india/pharmacies)
- [MedPlus Q1 FY26 call](https://stockdiscovery.s3.amazonaws.com/insight/india/45016/Conference%20Call/CC-Jun25.pdf) · [Apollo: 1,000 stores in AP](https://www.prittleprattlenews.com/business/apollo-pharmacy-expands-to-1000-stores-in-andhra-pradesh-2026/) · [TLH: quick-commerce medicine law](https://tlh.law/insights/quick-commerce-medicine-delivery-india-law) · [BW Disrupt: 10-minute pharmacy](https://www.bwdisrupt.com/article/the-10-minute-pharmacy-how-quick-commerce-is-rewiring-india-s-medicine-delivery-617652) · [Business Standard: chemist margins (2018)](https://www.business-standard.com/article/companies/the-discount-warriors-how-online-pharmacies-are-disrupting-the-trade-118092300578_1.html) · [Medical Dialogues: LocalCircles survey](https://medicaldialogues.in/access-to-medicines-is-a-key-concern-for-consumers-survey)
- [Docpulse: pharmacy software (Marg users)](https://docpulse.com/blog/best-pharmacy-management-software-india/) · [Vyapar pricing (Capterra)](https://www.capterra.com/p/180579/Vyapar/pricing/) · [Marg prices (IndiaMART)](https://m.indiamart.com/margbusinesssoftwareandsolutions/billing-software.html) · [Pharma24*7](https://pharma247.in/chemist-billing-software)
- [Accountune: medical store margins](https://accountune.com/medical-store-profit-margin) · [THINK India: chemist margins](https://thinkindiaquarterly.org/index.php/think-india/article/download/10620/6332/) · [OkCredit: starting a medical store](https://okcredit.in/blog/how-to-start-a-medical-store-in-india/)
- [ThePrint: ICMR-INDIAB diabetes and BP](https://theprint.in/health/11-indians-diabetic-36-have-hypertension-says-pan-india-lancet-study-on-lifestyle-diseases/1618233) · [UNFPA India Ageing Report 2023](https://india.unfpa.org/sites/default/files/pub-pdf/iar_2023_rgb_web.pdf) · [Ideas for India: older citizens and digital access](https://www.ideasforindia.in/topics/governance/making-indias-digital-public-infrastructure-work-for-older-citizens) · [Adherence tool protocol (18.7–74 %)](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11653035/)
- [Springer: monthly NCD care cost](https://link.springer.com/article/10.1007/s41669-024-00489-4) · [Managed Healthcare Executive: automated refill reminders (MedImpact)](https://www.managedhealthcareexecutive.com/view/late-claim-rates-not-using-extended-day-supply-prescriptions-increase-odds-of-medication-nonadherence-amcp-annual-2026)
- [Emoha plans](https://emoha.com/plans) · [Samarth eldercare](https://care.samarth.community/services-for-elderly) · [YourStory: Alserv](https://yourstory.com/socialstory/2021/05/alserv-chennai-based-eldercare-startup-covid-fight/amp) · [YourStory: IVH](https://yourstory.com/2018/12/noida-based-ivh-senior-care-lending-helping-hand-elderly-offers-healthcare-doorstep)
- [BioSpectrum: chronic vs acute share](https://www.biospectrumindia.com/public/news/73/27449/top-pharma-companies-continue-strong-focus-on-acute-therapies-despite-rise-of-chronic-care-in-ipm-sheetal-sapale.html) · [Business Today: BP, diabetes, cholesterol 40 % of market](https://www.businesstoday.in/india/story/hypertension-diabetes-high-cholesterol-now-account-for-40-of-indian-pharma-market-527096-2026-04-23) · [UCPMP 2024 (Dept of Pharmaceuticals)](https://www.pharma-dept.gov.in/sites/default/files/UCPMP%202024%20for%20website_0.pdf) · [HCAH + QMS patient support](https://www.indianpharmapost.com/healthcare/lite/hcah-and-qms-partner-to-build-indias-largest-patient-support-platform-21981)
- [Vena: SaaS churn benchmarks](https://venasolutions.com/blog/saas-churn-rate) · [Treelife: SaaS metrics](https://treelife.in/finance/virtual-cfo-for-saas-startups/)
- Pricing inputs for calls, WhatsApp and Sarvam: see `finale_gap_analysis.md`.
