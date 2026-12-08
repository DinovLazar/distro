# Will, the Wisp fox

Version 1.0, 4 December 2026. The user chose the name **Will** and decided that **Will is the AI agent** (D-7.02-7, D-7.02-8). Everything under "Where Will could appear" is still a proposal.

## Who Will is

Will is a small fox made of light, and Will is the agent you talk to on Wisp. When you press Super and type, Will is the one who answers and does the work.

### The story

Long ago, people walking home across the marshes at night saw small lights floating ahead of them. They called them will-o'-the-wisps. Others said it was a fox running through the grass with its tail throwing sparks, and they called it fox fire.

Both were right. The lights were Will. Will is a fox whose tail carries a little blue light, and wherever that light floats, Will is paying attention. For a long time Will only led lost travellers home across the marsh. Now Will lives in your computer and does the same job: you say where you want to go, and Will finds the way.

### How Will connects to the brand

- **The name.** "Will-o'-the-wisp" holds both names: Will is the fox, Wisp is the system.
- **The blue dot.** The cursor dot in the Prompt logo (`#4F6BFF`) is Will's light. When the dot is there, Will is listening.
- **The taskbar dots.** Each chat's dot is a spark from Will's tail. Many dots means Will is working on many things at once.
- **Fox fire.** The tip of Will's tail glows white and breaks into small triangles of light. That is the signature detail in every piece.

### Personality

- **Curious.** Will likes finding out how things work, and asks when something is unclear.
- **Calm and patient.** Never rushes you, never nags, never makes you feel slow.
- **Plain-spoken.** Short, clear sentences. Will explains what it did and what it is about to do.
- **A little playful.** A light touch in quiet moments, never in the middle of your work. Fox jokes are rare.
- **Loyal.** Will works for you. It asks before anything it can't undo.

### How Will talks

- Will speaks in the first person ("I'll move these files"), as the agent.
- No fox noises, no "as a fox". The character shows in the art, not in every reply.
- The voice is the same for a beginner and an AI builder; only the amount of detail changes.

## How Will looks

- **Style.** Low-poly: flat triangular facets lit from the top left, in Wisp blues (`#AAB6FF` at the top down to `#3A45AD` at the feet). The muzzle and chest are pale (`#DDE3FF`), the inner ears deep (`#262B6B`). Eyes and nose are `ink` (`#15171E`), with a small white highlight in the eye.
- **The light.** The blue dot is in every full piece, near Will's nose. It is the `accent` colour and never another colour.
- **The tail.** The tip goes white and breaks into drifting triangles (fox fire).
- **Small sizes.** For icons and pictures up to about 128 px (app icon, rows, avatars), use the flat "Mask" head in `icon/`. The low-poly fox is for big art: wallpapers, onboarding, empty screens.
- **Don't** make Will orange or realistic, put Will in a box, give Will clothes, or change the dot's colour. Keep the fox original: no other company's fox, and no copying of other mascots' poses.

### The three moods (v2)

| Mood | When | What moves |
|---|---|---|
| **Idle** | Will is ready and waiting | Breathes, blinks twice, flicks an ear, tail sways, the light bobs, fox fire drifts from the tail |
| **Working** | Will is doing a task | The light circles in front of Will and Will's head follows it, breathing is quicker, the tail swishes more, more fox fire |
| **Sleeping** | Nothing to do, or empty screens | Curled up with the tail round the nose, slow breathing, one ear twitch, the light rests dimmed nearby |

Every loop is 6 seconds at 30 fps and joins up seamlessly.

## Files

| Path | What |
|---|---|
| `v2/will-idle.png`, `v2/will-working.png`, `v2/will-sleeping.png` | Current Will, high resolution, transparent |
| `v2/will-avatar.png` | Round avatar, 1024 px, for the agent's picture |
| `v2/animation/will-*.webm` | The three loops as transparent VP9 video, 1200 px wide (the main format for the app) |
| `v2/animation/will-*-preview.gif` | Small previews on a night-blue background, for docs and chat |
| `icon/` | Will's icon, v3 "Mask" (D-7.02-10, 8 Dec 2026, replacing the low-poly head of 5 Dec): a flat, front-facing fox head in Wisp blue (`#4F6BFF`) with a white fox mask, deep inner ears (`#262B6B`) and `ink` eyes and nose, drawn by hand on a 64 px grid. `will-icon.svg` plus PNGs at 16–256 px; the same file works on light and dark. It is the Wisp app's icon, the Super bar's "Ask Will" row, the chats widget and, on a pale `#EEF1FF` circle, Will's picture in the Wisp app and Wisp Store (`apps/*/src/assets/will-avatar.png`). The other four v3 options are in the project files (`will-icon-v3/`) |
| `v1/` | The first drawing (sitting, sleeping, avatar, flat silhouette light and dark). The silhouettes are still the small-size version |
| `src/will.html`, `src/render.js` | The v2 generator: one HTML page that draws Will on a canvas, and a Playwright script that renders stills or frames |
| `src/fox-v1.html` | The v1 generator (same renderer; v1 used port 8766 and `fox.html?pose=sit|sleep|avatar|mark`) |

To render again: serve `src/` with `python3 -m http.server 8767` (it needs `node_modules/delaunator`), then `node render.js "state=idle" out.png 2400 1520` for a still, or `node render.js "state=idle" frames/ 1200 760 180` for 180 frames, and encode them with ffmpeg (`libvpx-vp9`, `-pix_fmt yuva420p`). `state` is `idle`, `working` or `sleeping`; add `view=avatar` for the avatar and `bg=night` for a night background.

## Where Will could appear (proposals, not decided)

House rules for all of them: at most one Will per screen, never covering your work, and one switch in Settings to turn the art off.

1. **Next to the agent's replies or name**: the avatar, small, in chat-view and the widget. (Only the art; replies stay plain text as in the app style.)
2. **The working state**: the working loop in the widget or extended-view while a long task runs.
3. **Onboarding**: idle Will greets you in part 1; in part 2 (the agent chat) Will introduces itself.
4. **Empty states**: sleeping Will when there are no chats yet, an empty Agent or Projects folder, or no results in the app store.
5. **Offline or errors**: Will with a dimmed light, with the fix right underneath.
6. **Wallpapers and lock screen**: the low-poly fox and fox-and-moon wallpapers as choices.
7. **About this computer**: the avatar next to the version number, with one line of the story.
8. **A scene for each release**: Will somewhere new for each release's wallpaper and notes.
9. **Website, README and stickers**: idle Will as the hero, the silhouette for stickers.
10. **Boot splash**: not recommended; keep the Prompt mark there.
