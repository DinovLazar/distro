# wisp-agent-folder (Hermes Agent plugin)

Phase 6.01. Will's agent folder is `~/Will`, pinned in the Files sidebar (D-6.01-1). It holds Will's brain as plain files (D-6.01-2), and they are live: what you change there, Will follows in his next chat (D-6.01-3).

| In ~/Will | How Will gets it |
|---|---|
| `Personality.md` | Hermes reads it as its `SOUL.md` (`~/.hermes/SOUL.md` is a link to it) |
| `Memory/` (`USER.md`, `MEMORY.md`) | Hermes's notebooks (`~/.hermes/memories` is a link to it), used while memory is on |
| `Skills/` | Hermes's skills folder (`~/.hermes/skills` is a link to it) |
| `Instructions.md`, `How I use Wisp.md` | This plugin: once per chat, and again when either changes, `pre_llm_call` passes them on with a short note on where the folder is and where software comes from (Flathub, then Fedora, then the Ubuntu and Arch boxes, D-1.05-4) |
| `Recordings/` | The skill recordings (Phase 4.07); `~/.local/share/wisp/recordings` is a link to it for older code |
| `Current.md`, `History/` | Will's recent memory (Phase 6.03): the `wisp-recent` plugin writes it after his replies and reads it into every new chat |
| `Crons.md`, `MCP apps.md`, `Projects.md`, `Skills.md` | Lists written by `wisp-agent-folder lists` from Hermes's and Wisp's own records whenever they change (`wisp-agent-folder.path`) |

Keys (`.env`, `auth.json`), logs, caches and the chat database stay in `~/.hermes` (D-6.01-2).

`/usr/libexec/wisp/wisp-agent-folder setup` makes the folder before Will's engine starts (`wisp-engine-setup`); see its header for the details, including how it moves what Hermes already had. Text in `<!-- -->` comments is not passed on, so the starter files add nothing until you write in them.

The wisp-autonomy plugin counts `Personality.md`, `Instructions.md`, `How I use Wisp.md` and `Memory/` as Will's own rules: Will changes them only after you say yes, on every autonomy level.

## Turning it on in Hermes

On Wisp it is linked and enabled by `wisp-engine-setup`. On a hand-installed Hermes: `ln -s /usr/share/wisp/hermes-plugins/wisp-agent-folder ~/.hermes/plugins/` and `hermes plugins enable wisp-agent-folder`.

## Tests

```bash
python3 -m unittest discover -s tests     # from the repo root
```
