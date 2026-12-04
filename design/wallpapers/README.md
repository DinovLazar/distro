# Wallpapers

All wallpapers are 3840 x 2160 PNG, made from code in `src/` (render with headless Chromium; see below).

| File | Style |
|---|---|
| `wisp-silk.png` | Rendered 3D ribbon of thin stacked layers on dark ink |
| `wisp-lowpoly-fox.png` | Low-poly fox on a faceted background; its tail breaks into sparks, it watches the glowing wisp dot |
| `wisp-night-valley.png` | Illustrated moonlit lake and mountains, a cabin with warm windows, wisps over the water |
| `wisp-fox-moon.png` | Bold fox silhouette on a cliff against a huge striped blue moon with orbit rings |

The glowing dot in each one is the cursor dot from the Prompt mark. The fox is a mascot idea, not a decision.

## Rebuilding

`src/` holds one HTML page per wallpaper and `render.js` (Playwright). Serve `src/` over HTTP with `three@0.170` and `delaunator` in `node_modules/`, then run `node render.js <page> out.png 3840 2160`. Silk uses the query string `?x=0&y=0.15&rx=0&ry=0&rz=0.12&c0=%23182058&c1=%23a2afff&tw=3.0&gap=0.045&n=24&t0=0.2&w=3.2&sh=0.08`. Silk and the low-poly fox then get a light grain (Gaussian noise, sigma 2.2 and 1.6).
