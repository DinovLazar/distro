"""The Wisp shell extension's theme stylesheets, built from its light
stylesheet.css and the theme colours in tokens.json (D-7.04-7).

St, GNOME Shell's toolkit, has no CSS variables, so each theme other than
Wisp Paper gets its own stylesheet-theme-<name>.css with the same selectors
and only the colour declarations, each mapped from the Paper colour it
replaces to the theme's token, and marked !important: extension.js loads it
on top of stylesheet.css, and of two equally specific rules St keeps the one
loaded first. The taskbar dots, the red recording button and Will's desktop
glow stay as they are in every theme: they sit on the black top bar or on
the user's own windows.

Called by build_tokens.py.
"""

import re

# Parts of the extension that take the theme: the Super bar, the chat widget
# and Will's allow/deny questions.
THEMED = re.compile(r"^\.wisp-(spotlight|entry|results|row|footer|ghost|flying-prompt|widget|approval|tour)\b")
# Inside those, the widget's own status dots keep their colours.
UNTHEMED = re.compile(r"\.wisp-widget-dot-")

COLOUR = re.compile(r"#[0-9A-Fa-f]{6}\b|#[0-9A-Fa-f]{3}\b|rgba\(\s*\d+\s*,\s*\d+\s*,\s*\d+\s*,\s*[\d.]+\s*\)")


def hex_rgb(value: str) -> tuple:
    h = value.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(fg: str, bg: str, amount: float) -> str:
    """fg laid over bg at `amount` opacity, as #RRGGBB."""
    a, b = hex_rgb(fg), hex_rgb(bg)
    return "#" + "".join(f"{round(x * amount + y * (1 - amount)):02X}" for x, y in zip(a, b))


def mapper(colors: dict, rgb: dict, dark: bool):
    """Returns map(kind, value) -> new value for one theme. kind is 'bg',
    'fg' or 'line' (borders, box shadows, selection)."""
    c = colors
    fixed = {
        "#111214": "text", "#2A2C33": "text",
        "#5C5E66": "text-secondary", "#6B6E76": "text-tertiary", "#9A9CA3": "text-tertiary",
        "#3347C7": "accent-strong-hover", "#2B3CB0": "accent-strong-pressed",
        "#4F6BFF": "accent", "#F2F1ED": "surface-sunken", "#E4E3DE": "border", "#ECEBE7": "border",
        "#E9E8E3": "fill-hover", "#F5F4F1": "fill-hover",
        "#946000": "warning-text", "#8A5A00": "warning-text", "#1B7A48": "success-text",
        "#A8361F": "danger-text", "#C2412D": "danger-fill",
        "#F5B83D": "dot-yellow",  # the question card's yellow top edge
    }
    tints = {  # light tints, remade over the theme's surface
        "#EEF1FF": ("accent", 0.12), "#A7B5FF": ("accent-strong", 0.45),
        "#FFF6E3": ("dot-yellow", 0.14), "#FCEBC6": ("dot-yellow", 0.26), "#F9E2B0": ("dot-yellow", 0.34),
    }

    def rgba(triplet: str, alpha: float) -> str:
        return f"rgba({triplet}, {alpha:g})"

    def convert(prop: str, kind: str, value: str) -> str:
        v = value.upper() if value.startswith("#") else value
        if v.startswith("#") and len(v) == 4:
            v = "#" + "".join(ch * 2 for ch in v[1:])
        if v == "#FFFFFF":
            return c["surface"] if kind == "bg" else c["on-accent"]
        if v == "#3D55E6":
            return {"bg": c["accent-strong"], "fg": c["accent-text"], "line": c["focus-ring"]}[kind]
        if v == "#E4E3DE" and kind == "bg":
            return c["fill-active"]
        if v in fixed:
            return c[fixed[v]]
        if v in tints:
            key, amount = tints[v]
            return mix(c[key], c["surface"], amount)
        m = re.fullmatch(r"rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*([\d.]+)\s*\)", value)
        if m:
            r, g, b, a = int(m[1]), int(m[2]), int(m[3]), float(m[4])
            if (r, g, b) == (17, 18, 20):
                if prop == "box-shadow" or kind == "bg":  # shadows and the dimmed backdrop
                    return rgba(rgb["shadow-rgb"], min(0.6, a * 2.5) if dark else a)
                return rgba(rgb["tint-rgb"], a)
            if (r, g, b) == (79, 107, 255):
                return rgba(rgb["accent-rgb"], a)
            if (r, g, b) == (255, 255, 255):
                if kind == "fg":
                    return rgba(", ".join(str(x) for x in hex_rgb(c["on-accent"])), a)
                return rgba(", ".join(str(x) for x in hex_rgb(c["surface"])), a)
            if (r, g, b) == (245, 184, 61):
                return value
        raise ValueError(f"no theme mapping for {value} ({kind})")

    return convert


def kind_of(prop: str) -> str:
    if prop in ("background-color",):
        return "bg"
    if prop in ("color", "caret-color"):
        return "fg"
    return "line"


def rules(css: str):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        sels = [" ".join(s.split()) for s in selectors.split(",")]
        decls = []
        for d in body.split(";"):
            if ":" not in d:
                continue
            prop, value = d.split(":", 1)
            decls.append((prop.strip(), value.strip()))
        yield sels, decls


def build(tokens: dict, stylesheet) -> dict:
    css = stylesheet.read_text(encoding="utf-8")
    out = {}
    for name, theme in tokens["themes"].items():
        run = mapper(theme["color"], theme["rgb"], theme["scheme"] == "dark")
        lines = [
            f"/* Wisp shell theme: {theme['label']} ({theme['scheme']}). Loaded on top of",
            "   stylesheet.css by extension.js while this theme is on (D-7.04-7). */",
            "",
        ]
        for sels, decls in rules(css):
            keep = [s for s in sels if THEMED.search(s) and not UNTHEMED.search(s)]
            if not keep:
                continue
            body = []
            was_important = False
            for prop, value in decls:
                if not COLOUR.search(value):
                    continue
                important = "!important" in value
                value = value.replace("!important", "").strip()
                kind = kind_of(prop)
                new = COLOUR.sub(lambda m: run(prop, kind, m.group(0)), value)
                body.append(f"  {prop}: {new} !important;")
                was_important = was_important or important
            if was_important:
                # The light rule is !important too, and wins as the first
                # loaded; doubling its last class makes this one more specific.
                keep = [re.sub(r"(\.[\w-]+)$", r"\1\1", s) for s in keep]
            if body:
                lines.append(",\n".join(keep) + " {")
                lines += body
                lines += ["}", ""]
        out[name] = "\n".join(lines)
    return out
