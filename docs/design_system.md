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

## Tokens
| Role | Value | Use |
|---|---|---|
| Ink | `#161A22` | text, dark surfaces (demo-time pill) |
| Muted | `#667085` | secondary text |
| Line | `#E4E7EC` | hairlines, inputs |
| Canvas | `#F4F5F7` | page background |
| Surface | `#FFFFFF` | cards, panels |
| Brand: Vaido green | `#0A7C59` | primary actions, confirmed, "kept" money. The green cross of an Indian chemist shop. |
| Accent: marigold | `#FFC233` | the one big number (timer, ₹ kept), "called / waiting" states |
| Danger | `#D92D20` | problems reported, missed, lost |

Type: Plus Jakarta Sans (Latin, geometric like the quick-commerce apps) with Noto Sans Telugu / Devanagari /
Kannada for patient text. Scale 13 / 15 / 17 / 20 / 24 / 32 / 44 / 56; tabular numerals for every number.
Spacing 4 / 8 / 12 / 16 / 24 / 32 / 48 / 64. Radius 10 controls, 16 cards, 24 panels, pills 999.
Shadow: cards `0 1px 2px rgba(16,24,40,.05)`; floating bars `0 12px 32px rgba(16,24,40,.16)`.
Motion: 160 ms ease-out on press and hover; 420 ms `cubic-bezier(.16,1,.3,1)` for reveals; honours reduced motion.
Icons: one stroke icon set (2 px, 24 px grid), no emoji in staff UI.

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
