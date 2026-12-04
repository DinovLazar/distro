# Wisp spotlight (GNOME Shell extension)

Phase 2.02. Tap **Super** to open the spotlight; **double-tap Super** for GNOME's overview (D-2.02-1). The apps view stays on **Super+A**.

- Type an app name: Enter opens it.
- Type a file name: matches come from the Files app's search, like the GNOME overview.
- Type a sentence (3 or more words), or press **Ctrl+Enter**: the prompt flies to the top-right corner, becomes a dot while Will works, and Will's answer arrives as a notification. This dot and notification stand in for the taskbar dots (2.03), the widget (2.04) and chat-view (Part 3).
- An app that is not installed gets an "Ask Will to install" row.
- Escape or a click outside closes it.

How app/file text is told apart from a prompt (Q17) is still open; the code follows the recommended option until the user picks.

## Files

| File | What it does |
|---|---|
| `extension.js` | Super key, the spotlight window, keyboard, fly animation, stand-in dot |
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
