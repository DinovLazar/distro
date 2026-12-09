# Onboarding mockups (v1)

First-run onboarding for Wisp, in two parts (see `product-spec.md`, "First-run onboarding", and roadmap Phase 7.06). Approved by the user on 4 Dec 2026 (D-7.06-1). These are design mockups at 1440 × 900 (rendered at 2×), not working code.

## Part 1: set up the computer (full screen)

| File | Screen |
|---|---|
| `01-welcome.png` | Welcome, with the two parts named |
| `02-language.png` | Language |
| `03-keyboard.png` | Keyboard layout, with a preview and a typing test |
| `04-internet.png` | Wi‑Fi |
| `05-appearance.png` | Light, Dark or Automatic, plus Larger text |
| `06-connect-ai.png` | Connect AI: a subscription sign-in or an API key. **"Skip AI setup for now"** skips this and all of Part 2 |
| `07-ready.png` | Ready, with "Meet Will" |
| `07b-ready-skipped.png` | Ready, when AI was skipped: AI is off, turn it on later with Super or Settings |

## Part 2: meet Will (chat-view on the desktop)

| File | Screen |
|---|---|
| `08-will-hello.png` | Will introduces himself and asks how he should talk (personality) |
| `09-about-you.png` | A short form about the user |
| `10-how-you-use.png` | What Wisp will be used for, and how much Will may do on his own |
| `11-saved.png` | Summary of the files saved to the agent folder |

Part 2 also has a "Skip intro" button in the window header.

## Still open

- Which subscriptions can really be signed in to from Wisp (Q18). Claude, ChatGPT and Gemini are shown as examples only.
- The rest of what Will asks (Q21), the agent folder's location, Will's final art (the fox avatar is a placeholder) and the dark theme.
- The user's name and job in screens 9–11 are sample text.

## Source

`src/index.html` draws every screen (one per URL hash). `node src/render.js` re-renders all PNGs with Playwright; `node src/render.js 06 2` renders one at 2×. `wall.jpg` is a reduced copy of the hills-forest wallpaper and `fox.png` is the v1 fox avatar.

## Built (Phase 7.06, round 2)

The round 2 picks (D-7.06-2 to 7) are built in the Wisp app: `apps/wisp-chat/src/components/Setup.svelte` (Part 1) and `IntroCard.svelte` in the chat (Part 2, Meet Will). Compared with v1: no language or keyboard pages (the installer asks), Wi‑Fi and Time zone only when needed, a Try the Super key page, Wisp's colours on the Look page, Claude by API key only, and Meet Will adds the memory question and a first job.
