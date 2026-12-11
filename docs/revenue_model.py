"""Vaido revenue model: unit economics per store, market size, 3-year scenarios.

Every input is an ASSUMPTION (see docs/icp_and_revenue.md for where each comes from). Change a number, rerun:
    python3 docs/revenue_model.py
"""

SCENARIOS = {
    #                     conservative  base     ambitious
    "paying_stores_end": ([120, 700, 2000], [300, 2000, 6000], [600, 4000, 12000]),  # net of churn, end of Y1..Y3
    "store_plan_rs":      (499, 699, 899),     # blended subscription per store per month
    "enrolled_patients":  (60, 100, 150),      # long-term patients enrolled per store
    "refill_value_rs":    (500, 700, 900),     # one month of a chronic patient's medicines
    "leakage":            (0.20, 0.25, 0.30),  # share of monthly refills that are late / lost today
    "recovery":           (0.20, 0.30, 0.40),  # share of those Vaido brings back
    "family_share":       (0.20, 0.30, 0.40),  # enrolled patients with a family contact
    "family_conv":        (0.02, 0.05, 0.10),  # of those, family members who pay
    "family_price_rs":    (49, 99, 149),
    "pharma_share":       (0.05, 0.10, 0.15),  # enrolled patients on a sponsored brand (from year 2)
    "pharma_rs":          (15, 30, 50),        # paid by the sponsor per patient per month
    "delivery_share":     (0.05, 0.15, 0.25),  # refills delivered with a UPI prepay link (from year 2)
    "delivery_fee_rs":    (5, 10, 15),         # Vaido's fee per prepaid delivery
}
GROSS_MARGIN_PHARMACY = 0.20   # chemist's margin on MRP (studies: ~16-25%)
SMARTPHONE_SHARE = 0.40        # patients reached on WhatsApp instead of calls
CALLS_PER_PATIENT = 6          # 4 weekly checks + refill + ready, per month
COST_CALL_RS = 0.40            # telephony for a 45-s keypress call (unverified ₹0.20 / 30-s pulse)
COST_WA_RS = 0.115             # WhatsApp utility message
HELPLINE_MIN = 20              # inbound AI agent minutes per store per month
COST_AGENT_MIN_RS = 3.90       # Sarvam Voice Agents ₹3.50/min + telephony
FIELD_CAC_RS = 2000            # field rep (₹25k/month + travel) closing ~15 stores a month
MONTHLY_CHURN = 0.03           # SMB SaaS planning value (3-5 %)

PHARMACIES_INDIA = 1_000_000   # no official count: Ken Research "~10 lakh players"; AIOCD 12.4 lakh incl. distributors
LANG_STATES_SHARE = 0.53       # population share of states Vaido speaks (Hindi states + AP, TS, KA), rounded down
COMPUTERISED = 0.50            # use billing software with phone numbers (unverified; 52 % "some digital system")
CHRONIC_HEAVY = 0.50           # have 100+ regular long-term patients
TELUGU_SHARE = 0.07            # AP + Telangana: ~7 % of population (Census 2011), ~8.5 % of listed pharmacies


def per_store(i: int, year: int) -> dict:
    g = lambda k: SCENARIOS[k][i]
    n = g("enrolled_patients")
    recovered = n * g("leakage") * g("recovery")
    family = n * g("family_share") * g("family_conv") * g("family_price_rs")
    pharma = n * g("pharma_share") * g("pharma_rs") if year >= 2 else 0
    delivery = n * g("delivery_share") * g("delivery_fee_rs") if year >= 2 else 0
    cogs = (n * (1 - SMARTPHONE_SHARE) * CALLS_PER_PATIENT * COST_CALL_RS
            + n * SMARTPHONE_SHARE * CALLS_PER_PATIENT * COST_WA_RS + HELPLINE_MIN * COST_AGENT_MIN_RS)
    revenue = g("store_plan_rs") + family + pharma + delivery
    return {"recovered_refills": recovered, "recovered_rs": recovered * g("refill_value_rs"),
            "recovered_margin_rs": recovered * g("refill_value_rs") * GROSS_MARGIN_PHARMACY,
            "success_fee": recovered * g("refill_value_rs") * 0.10,
            "plan": g("store_plan_rs"), "family": family, "pharma": pharma, "delivery": delivery,
            "arpu": revenue, "cogs": cogs, "gross_margin": 1 - cogs / revenue}


def rs(x: float) -> str:
    if x >= 1e7:
        return f"₹{x / 1e7:,.2f} cr"
    if x >= 1e5:
        return f"₹{x / 1e5:,.1f} L"
    return f"₹{x:,.0f}"


def main() -> None:
    names = ("Conservative", "Base", "Ambitious")
    print("## Per store per month (year 3 mix)")
    print("| | " + " | ".join(names) + " |\n|---|---|---|---|")
    rows = [("Refills brought back", "recovered_refills", lambda v: f"{v:.1f}"),
            ("Their value (MRP)", "recovered_rs", rs), ("Pharmacy's margin on them (20 %)", "recovered_margin_rs", rs),
            ("Store plan", "plan", rs), ("Family plan", "family", rs), ("Pharma programmes", "pharma", rs),
            ("Prepaid delivery fee", "delivery", rs), ("**Vaido revenue (ARPU)**", "arpu", rs),
            ("Alternative: 10 % success fee instead of plan", "success_fee", rs),
            ("Vaido cost to serve", "cogs", rs), ("Vaido gross margin", "gross_margin", lambda v: f"{v:.0%}")]
    for label, k, f in rows:
        print(f"| {label} | " + " | ".join(f(per_store(i, 3)[k]) for i in range(3)) + " |")

    sam_stores = PHARMACIES_INDIA * LANG_STATES_SHARE * COMPUTERISED * CHRONIC_HEAVY
    beach = PHARMACIES_INDIA * TELUGU_SHARE * COMPUTERISED * CHRONIC_HEAVY
    base = per_store(1, 3)["arpu"] * 12
    print("\n## Market size (base ARPU, all streams)")
    print("| | Stores | Revenue a year |\n|---|---|---|")
    print(f"| TAM: all retail pharmacies | {PHARMACIES_INDIA:,.0f} | {rs(PHARMACIES_INDIA * base)} |")
    print(f"| SAM: Vaido's languages, computerised, chronic-heavy | {sam_stores:,.0f} | {rs(sam_stores * base)} |")
    print(f"| Beachhead: same filter, AP + Telangana | {beach:,.0f} | {rs(beach * base)} |")

    print("\n## Three years")
    print("| Scenario | Year | Paying stores (end) | Patients enrolled | Revenue in the year | ARR at year end | Share of SAM |")
    print("|---|---|---|---|---|---|---|")
    for i, name in enumerate(names):
        start = 0
        for y, end in enumerate(SCENARIOS["paying_stores_end"][i], 1):
            ps = per_store(i, y)
            avg = (start + end) / 2
            print(f"| {name} | Y{y} | {end:,} | {end * SCENARIOS['enrolled_patients'][i]:,} | "
                  f"{rs(avg * ps['arpu'] * 12)} | {rs(end * ps['arpu'] * 12)} | {end / sam_stores:.1%} |")
            start = end

    ps = per_store(1, 1)
    contrib = ps["arpu"] * ps["gross_margin"]
    print("\n## Unit economics (base, year 1: store plan + family plan only)")
    print(f"- ARPU {rs(ps['arpu'])}/month, gross margin {ps['gross_margin']:.0%}, contribution {rs(contrib)}/month")
    print(f"- CAC {rs(FIELD_CAC_RS)} -> payback {FIELD_CAC_RS / contrib:.1f} months")
    print(f"- LTV at {MONTHLY_CHURN:.0%} monthly churn: {rs(contrib / MONTHLY_CHURN)} -> LTV/CAC {contrib / MONTHLY_CHURN / FIELD_CAC_RS:.1f}")
    v = per_store(1, 1)
    print(f"- Pharmacy pays {rs(v['plan'])} and keeps {rs(v['recovered_margin_rs'])} margin on refills brought back "
          f"({v['recovered_margin_rs'] / v['plan']:.1f}x), before counting patients who would have left for good")


def break_even(i: int) -> float:
    """Enrolled patients at which the pharmacy's margin on refills brought back pays the store plan."""
    g = lambda k: SCENARIOS[k][i]
    return g("store_plan_rs") / (g("leakage") * g("recovery") * g("refill_value_rs") * GROSS_MARGIN_PHARMACY)


def sensitivity() -> None:
    ps = per_store(1, 1)
    contrib = ps["arpu"] * ps["gross_margin"]
    print("\n## Sensitivity: LTV/CAC (base year-1 contribution " + rs(contrib) + "/month)")
    cacs = (1000, 2000, 5000, 10000)
    print("| Monthly churn | " + " | ".join(f"CAC {rs(c)}" for c in cacs) + " |\n|---|" + "---|" * len(cacs))
    for churn in (0.02, 0.03, 0.05, 0.08):
        print(f"| {churn:.0%} | " + " | ".join(f"{contrib / churn / c:.1f}" for c in cacs) + " |")
    print("\n## Break-even for the pharmacy (patients needed so refill margin covers the plan)")
    for i, name in enumerate(("Conservative", "Base", "Ambitious")):
        print(f"- {name}: {break_even(i):.0f} enrolled long-term patients")


if __name__ == "__main__":
    main()
    sensitivity()
