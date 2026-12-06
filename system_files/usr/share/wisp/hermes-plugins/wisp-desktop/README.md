# wisp-desktop (Hermes Agent plugin)

Phase 2.06. Will's eyes and hands on the GNOME desktop (D-2.06-3). One tool, `desktop`, that calls the Wisp GNOME Shell extension (`desktop.js`, D-Bus `io.github.dinovlazar.Wisp.Desktop`) through `busctl --user`:

| Action | What it does |
|---|---|
| `screenshot` | The whole screen, at most 1280 px wide, handed to the model as a picture (a model that can't see tool pictures gets a file to give `vision_analyze`) |
| `windows`, `focus_window` | The open windows (app, title, where, which has the keyboard); bring one forward |
| `click`, `double_click`, `right_click`, `middle_click`, `move`, `drag`, `scroll` | The mouse, at pixel positions in the latest screenshot (the plugin turns them back into the screen's own) |
| `type`, `key` | Type text into whatever has the keyboard (never into a password box); press keys such as `ctrl+s` |
| `wait` | Wait up to 10 seconds |

Once per chat a short note tells Will how to use it, that `computer_use` (Hermes's own tool, cua-driver through accessibility) reads a window's buttons and fields by name, and never to type passwords.

**Asking first:** the wisp-autonomy plugin treats looking (`screenshot`, `windows`, `wait`) as free and every other action as "Use your mouse and keyboard", which asks on Careful only.

**On the screen:** while Will acts, the extension shows a glow round the screen with "Will is using your computer" and Stop.

**Turning it on:** `wisp-engine-setup` links it into `~/.hermes/plugins` and enables it once.

**Why not Hermes's computer_use for everything:** its driver, cua-driver, needs its own GNOME Shell helper for pixels, focus and input on Wayland, and its makers keep that helper off on GNOME 50 and newer (Wisp has 51) after session crashes. Without it cua-driver still reads windows through accessibility, which is what Wisp uses it for.
