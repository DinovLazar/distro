# Wallpapers

All wallpapers are 3840 x 2160 PNG, made from code in `src/` (render with headless Chromium; see below).

| File | Style |
|---|---|
| `wisp-silk.png` | Rendered 3D ribbon of thin stacked layers on dark ink |
| `wisp-lowpoly-fox.png` | Low-poly fox on a faceted background; its tail breaks into sparks, it watches the glowing wisp dot |
| `wisp-night-valley.png` | Illustrated moonlit lake and mountains, a cabin with warm windows, wisps over the water |
| `wisp-fox-moon.png` | Bold fox silhouette on a cliff against a huge striped blue moon with orbit rings |
| `wisp-green-valley.png` | Daytime green version of the lake valley, with sun, birds and a wooden cabin |
| `wisp-hills-forest.png` | Soft layered paper hills (green). Colourways: `-sea`, `-autumn`, `-dusk`, `-rose`, `-night` |
| `wisp-ferns.png` | Close-up fern fronds in a sunlit forest with soft bokeh |
| `wisp-floating-isle.png` | 3D low-poly floating island with trees, a pond and a Wisp-blue-roofed cottage |
| `wisp-ripple-light.png`, `wisp-ripple-dark.png` | The Prompt mark in 3D with rings spreading from the cursor dot |
| `wisp-glass-light.png`, `wisp-glass-dark.png` | A frosted-glass Prompt mark on soft colour blends |
| `wisp-storybook-stream.png` | Hand-drawn storybook style: daytime stream, wooden footbridge, big framing tree, mushrooms |
| `wisp-storybook-waterfall.png` | Hand-drawn storybook style: waterfall glade at golden hour, birches, ferns, fireflies |

## In the OS image

Every PNG here is copied into the image at `/usr/share/backgrounds/wisp/` (Containerfile) and listed in Settings > Appearance by `system_files/usr/share/gnome-background-properties/wisp.xml`, where Glass and Ripple each show as one tile that follows light and dark mode. The default from boot is Glass (D-7.03-8), set in `system_files/usr/share/glib-2.0/schemas/zz0-wisp.gschema.override`. A new wallpaper needs an entry in `wisp.xml` too, with the next number in front of its name: Settings sorts by name, and the numbers keep Wisp's wallpapers ahead of the stock ones (D-7.03-9).

The glowing dot in each one is the cursor dot from the Prompt mark. The fox became Will, the Wisp character and AI agent (D-7.02-7, D-7.02-8).

## Rebuilding

`src/` holds one HTML page per wallpaper and `render.js` (Playwright). Serve `src/` over HTTP with `three@0.170` and `delaunator` in `node_modules/`, then run `node render.js <page> out.png 3840 2160`. `story1.html` and `story2.html` share the brushes in `sb.js`; they are rendered at 7680 x 4320 and downscaled (Lanczos) to 3840 x 2160. `layers.html` takes `?pal=forest|sea|autumn|dusk|rose|night`; `logo3d.html` (ripple) and `glass.html` take `?theme=light|dark`. Silk uses the query string `?x=0&y=0.15&rx=0&ry=0&rz=0.12&c0=%23182058&c1=%23a2afff&tw=3.0&gap=0.045&n=24&t0=0.2&w=3.2&sh=0.08`. Silk and the low-poly fox then get a light grain (Gaussian noise, sigma 2.2 and 1.6).
