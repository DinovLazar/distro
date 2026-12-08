"""Wisp's stylesheet for GNOME's own apps (Files, Settings, Text Editor and
the rest built with libadwaita), from tokens.json (D-7.04-9).

libadwaita lets a stylesheet change its colour variables and a few shapes,
not the layout. This sets Wisp Paper's colours, Wisp Night's in Dark (GTK
4.16 and later understand prefers-color-scheme), the exact Wisp blue in
place of GNOME's accent, and the Wisp app's softer shapes. Each user's
~/.config/gtk-4.0/gtk.css imports a copy (wisp-look-setup). Called by
build_tokens.py.
"""


def adw_vars(c: dict, rgb: dict, dark: bool) -> list:
    shade = f"rgba({rgb['shadow-rgb']}, {0.36 if dark else 0.07})"
    pairs = [
        ("accent-bg-color", c["accent-strong"]), ("accent-fg-color", c["on-accent"]), ("accent-color", c["accent-text"]),
        ("destructive-bg-color", c["danger-fill"]), ("destructive-fg-color", "#FFFFFF"), ("destructive-color", c["danger-text"]),
        ("success-color", c["success-text"]), ("warning-color", c["warning-text"]), ("error-color", c["danger-text"]),
        ("window-bg-color", c["canvas"]), ("window-fg-color", c["text"]),
        ("view-bg-color", c["surface"]), ("view-fg-color", c["text"]),
        ("headerbar-bg-color", c["surface"]), ("headerbar-backdrop-color", c["surface"]), ("headerbar-fg-color", c["text"]),
        ("headerbar-shade-color", shade),
        ("sidebar-bg-color", c["surface-sunken"]), ("sidebar-backdrop-color", c["surface-sunken"]), ("sidebar-fg-color", c["text"]),
        ("sidebar-shade-color", shade),
        ("secondary-sidebar-bg-color", c["canvas"]), ("secondary-sidebar-backdrop-color", c["canvas"]),
        ("secondary-sidebar-fg-color", c["text"]),
        ("card-bg-color", c["surface"]), ("card-fg-color", c["text"]),
        ("dialog-bg-color", c["canvas"]), ("dialog-fg-color", c["text"]),
        ("popover-bg-color", c["surface"]), ("popover-fg-color", c["text"]),
        ("thumbnail-bg-color", c["surface"]), ("thumbnail-fg-color", c["text"]),
        ("shade-color", shade),
    ]
    return [f"  --{k}: {v};" for k, v in pairs]


SHAPES = """
/* Soft shapes (design language section 6): sidebar rows and fields with
   10 px corners, 16 px menus, and in Files the folder view as a card on
   the sidebar's colour, with a pill path bar and rounder picked items.
   Selectors that a GNOME update renames simply stop matching. */
.navigation-sidebar > row { border-radius: 10px; }
entry, spinbutton { border-radius: 10px; }
popover > contents { border-radius: 16px; }

window.nautilus-window { background-color: var(--sidebar-bg-color); }
window.nautilus-window .content-pane {
  margin: 8px 8px 8px 0;
  border-radius: 18px;
  background-color: var(--view-bg-color);
  box-shadow: 0 1px 2px var(--shade-color), 0 6px 18px var(--shade-color);
}
window.nautilus-window .content-pane headerbar { background-color: transparent; box-shadow: none; }
window.nautilus-window .path-bar-box,
window.nautilus-window .path-bar { border-radius: 999px; }
window.nautilus-window gridview > child { border-radius: 14px; }
"""


def build(d: dict) -> str:
    night = d["themes"]["night"]
    out = [
        "/* Wisp colours and soft shapes for GNOME's apps (D-7.04-9): Wisp Paper,",
        "   and Wisp Night when Settings > Appearance is Dark. To go back to GNOME's",
        "   own look, remove the @import line from ~/.config/gtk-4.0/gtk.css. */",
        "",
        ":root {",
        *adw_vars(d["color"], d["rgb"], False),
        "}",
        "",
        "@media (prefers-color-scheme: dark) {",
        "  :root {",
        *["  " + line for line in adw_vars(night["color"], night["rgb"], True)],
        "  }",
        "}",
        SHAPES,
    ]
    return "\n".join(out)
