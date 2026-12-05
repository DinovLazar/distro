# Wisp spotlight (GNOME Shell extension)

Phases 2.02 to 2.04. Tap **Super** to open the spotlight; **double-tap Super** for GNOME's overview (D-2.02-1). The apps view stays on **Super+A**.

- Type an app name: Enter opens it.
- Type a file name: matches come from the Files app's search, like the GNOME overview.
- Type a sentence (3 or more words), or press **Ctrl+Enter**: the prompt flies to the right of the top bar and becomes a **taskbar dot** (Phase 2.03).
- An app that is not installed gets an "Ask Will to install" row.
- Escape or a click outside closes it.

## Taskbar dots (Phase 2.03)

One dot per active chat, on the right of the top bar just left of the tray, volume, network and power icons, in **two rows** filled column by column; the newest chat is on the right. Past 12 chats the oldest hide behind a "+N".

| Colour | Means (D-2.03-1) |
|---|---|
| White | Will is working |
| Yellow, blinking | Will needs you (an allow/deny) |
| Green | An answer is ready |
| Gray | Seen (or failed); the dot goes away 10 minutes later |

## Chat widget (Phase 2.04)

**Hover or click** the dots: a widget drops down with Will's icon, a summary ("2 working · 1 needs you"), and the **5 newest chats** with their name, status and time working (live). **Show all chats** under them opens the harness app (extended-view, Part 4, planned id `io.github.dinovlazar.Wisp.desktop`); until it exists it says so (D-2.04-1). Clicking a chat shows its answer as a notification until chat-view (Part 3) exists; a green dot then turns gray. The allow/deny popups are Phase 2.05.

## Files

| File | What it does |
|---|---|
| `extension.js` | Super key, the spotlight window, keyboard, fly animation, chat states |
| `dots.js` | The taskbar dots: layout, colours, blinking |
| `widget.js` | The chat widget that drops down from the dots |
| `search.js` | App search (GNOME's app index) and file search (Files' search provider) |
| `engine.js` | Talks to Will's engine: Hermes Agent's local API server |
| `stylesheet.css` | The look, from `design/tokens` |
| `wisp-mark.svg` | Copy of `design/logo/wisp-mark.svg` |
| `will-icon.svg` | Copy of `design/character/icon/will-icon.svg`, on the Ask Will row |

## Connecting Will's engine (until setup exists)

The image does not ship the engine yet. To test the prompt path in the VM, install Hermes Agent in your home folder and turn on its local API server:

```bash
curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash
hermes model                # pick a provider and paste an API key
cat >> ~/.hermes/.env <<EOT
API_SERVER_ENABLED=true
API_SERVER_KEY=$(openssl rand -hex 32)
EOT
hermes gateway              # leave running; listens on 127.0.0.1:8642
```

The key must be long and random: Hermes refuses to start the API server with a short one. Without the engine, sending a prompt shows "Will is not set up yet".

## Debugging

```bash
journalctl --user -f -o cat /usr/bin/gnome-shell     # extension logs
gnome-extensions info wisp-spotlight@dinovlazar.github.io
gnome-extensions disable wisp-spotlight@dinovlazar.github.io   # back to stock Super
```
