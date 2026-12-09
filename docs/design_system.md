# Vaido design system (finale redesign, 9 Dec 2026)

## Why we changed the look
Round 2 used warm cream (#FFF8EE) with a terracotta accent. Anthropic's frontend-design skill lists exactly
that pairing as a default "AI-generated" look, and it read as a consumer wellness app, not a tool a pharmacy
owner trusts with revenue. The finale audience is pharmacists and owners first; the patient side is a phone call.

## Sources we followed
- Anthropic `frontend-design` skill: write the system down first, one memorable element, everything else quiet;
  structure must carry meaning; motion only on user actions plus one orchestrated moment; verb labels, sentence case.
- garden-skills `web-design-engineer` + its Apple-HIG recipe: 8-pt spacing, radius by hierarchy (12 / 16 / 24),
  near-invisible shadows, expo-out easing 150–250 ms for presses and ~400 ms for layout, 44 px targets, every state
  designed (hover, focus, active, disabled, loading, empty, error).
- Indian quick-commerce apps (Blinkit, Zepto, Swiggy, Zomato), from public teardowns: one bold brand colour,
  one big promise number in the header (their "10 minutes" = our "enrolled in 18 s" and "₹ refills kept"),
  a sticky cart-style summary that always shows the next action, chunky chips and steppers for fast input,
  live status feedback instead of spinners.
- Low-literacy HCI research in India (Medhi et al., ToCHI): text interfaces fail first-time low-literacy users;
  voice, pictures and local language are needed. So the patient never reads anything: every patient touchpoint
  is a call on a basic phone in their language, and the pharmacist screen is where the text lives.

## Revision 2 (9 Dec 2026, later): one shell, cobalt and saffron, a serif voice
Feedback: the first pass still felt generic, and the family view looked like a separate app.

What we read for this revision:
- Hackathon judging write-ups (Reskilll judging breakdown, Hack the North criteria): judges check "consistent fonts,
  no broken layouts" and open the demo on their phones; polish is often the tie-breaker; polish the main flow, not every screen.
- Typography guides (fontalternatives Geist vs Inter vs Satoshi; Lollypop enterprise SaaS rules): Inter has the tallest
  x-height (0.546) and is the safe choice for dense, numeric, multilingual UI; use tabular numerals; body 14-16 px;
  H1 24-32 px in product screens; line height 1.4+ in tables.
- Healthcare UI (Eleken; healthcare palette guides): calm palette, blue and teal read as trust, status never by colour
  alone (always icon + word), views per role, shallow navigation.
- Indian health apps (Tata 1mg, Medlife redesign write-ups): colour used only where it means something; one warm accent
  reserved for the main action.

Decisions:
- **One shell for every screen.** A dark sidebar (Pharmacy / Patient side / Present) on the counter, alerts, owner,
  patient phone, family, demo mode and the Round 2 patient app. On phones it becomes a bottom tab bar.
- **Family view rebuilt** in the same design: today's doses with icon + word status, alerts as a thread, the week strip,
  and a language switch (Telugu, Kannada, Hindi, English from i18n).
- **Round 2 screens adopt the theme** by remapping their CSS variables to the new tokens (no Round 2 feature removed).
- **Fonts, self-hosted for the offline demo:** Inter (UI, tabular numbers) and Instrument Serif (page titles, hero,
  big numbers) under the SIL Open Font License; Noto Sans Telugu / Kannada / Devanagari for Indian scripts.

## Revision 3 (9 Dec 2026): Pharmacy Teal
Chosen by the team: teal reads as "pharmacy" (the chemist's cross) and stays distinct from the green used for
taken/OK. Coral marks only active things (current tab, Next call); light warm surfaces use sand, never coral,
so nothing informational looks like an error.

## Tokens
| Role | Value | Use |
|---|---|---|
| Ink | `#0E1F22` | text |
| Sidebar | `#0A2A2E` | app shell |
| Canvas / Surface | `#F4F8F8` / `#FFFFFF` | page / cards |
| Brand: teal | `#0E7C7B` | primary actions, focus, links |
| Accent: coral | `#F26B4F` | active tab, Next call (with dark text) |
| Sand | `#FFF3E4` / ink `#8F4A14` | notices, dose-time highlights, consent script |
| OK: green | `#1A9E5C` | confirmed, enrolled, taken, resolved |
| Danger | `#D0342C` | problem reported, missed |

Type: Instrument Serif 400 for H1 (44 px screens, up to 68 px hero), Inter 400-700 for everything else, 13 / 15 / 16 / 17 / 20.
Spacing 4 / 8 / 12 / 16 / 20 / 24 / 32 / 48. Radius 10 controls, 16 cards, 20 panels, 999 pills.
Motion: 160 ms ease-out on press, 420 ms `cubic-bezier(.16,1,.3,1)` reveals, reduced motion honoured.

## The memorable element
The basic phone. It is the product's promise (works on any phone), so it is the hero on the home page,
it rings in demo mode, and the call reads as a chat transcript beside it.

## Patterns
- Counter = a cart. Medicines are line items you add from one search-style bar (type, say, photo, QR);
  each row is confirmed like "added to cart". A sticky summary panel shows the enrolment timer ring
  (target 20 s), what is still missing, and the one primary button.
- Inbox = an order queue. Initial avatar, severity badge, what the patient said as a quote bubble,
  "Call back" and "Resolve".
- Demo time is a separate dark floating pill, so judges can tell product UI from demo controls.
- The medical-advice line is always on screen, with a shield icon, never hidden.
