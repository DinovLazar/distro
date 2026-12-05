const { chromium } = require('playwright');
const fs = require('fs'); const path = require('path');
const { APPS, PACKS } = require('./icons.js');
const OUT = process.argv[2];
const css = `*{box-sizing:border-box;margin:0}body{font-family:Inter,sans-serif;background:#FAFAF8;color:#111214;-webkit-font-smoothing:antialiased}
.cap{font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:#5C5E66;font-weight:600}
.h1{font-size:40px;font-weight:700;letter-spacing:-.025em;margin-top:8px}
.blurb{font-size:17px;color:#5C5E66;margin-top:8px;line-height:1.5}
.pill{display:inline-block;font-size:13px;padding:6px 12px;border-radius:999px;background:#F2F1ED;color:#5C5E66;margin-left:12px;vertical-align:middle;font-weight:500;letter-spacing:0}
.dark{background:#22262B;border-radius:20px;padding:40px 48px 34px;display:flex;justify-content:space-between}
.card{background:#fff;border-radius:20px;box-shadow:0 1px 2px rgba(17,18,20,.06),0 12px 32px rgba(17,18,20,.10)}
.ic{display:flex;flex-direction:column;align-items:center;gap:14px;font-size:15px;font-weight:500}
.ic img{display:block}
.dark .ic{color:#C9CCD3}
.sizes{display:flex;flex-direction:column;gap:18px}
.row{display:flex;gap:16px;align-items:center}
.lab{font-size:12px;color:#5C5E66;width:44px;font-family:'JetBrains Mono',monospace}
.mark{width:28px;height:28px}`;
const uri = (s) => 'data:image/svg+xml;base64,' + Buffer.from(s).toString('base64');
const mark = fs.readFileSync(require('path').join(__dirname, '../../logo/wisp-mark.svg'), 'utf8');
(async () => {
  const b = await chromium.launch();
  const page = await b.newPage({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: 2 });
  const all = {};
  for (const p of PACKS) {
    const icons = {}; APPS.forEach((a) => (icons[a.id] = p.make[a.id]()));
    all[p.key] = icons;
    const dir = path.join(OUT, `${p.letter.toLowerCase()}-${p.key}`, 'svg'); fs.mkdirSync(dir, { recursive: true });
    for (const a of APPS) fs.writeFileSync(path.join(dir, `${a.id}.svg`), icons[a.id]);
    const big = APPS.map((a) => `<div class="ic"><img src="${uri(icons[a.id])}" width="184" height="184"><span>${a.label}</span></div>`).join('');
    const mid = APPS.map((a) => `<div class="ic"><img src="${uri(icons[a.id])}" width="96" height="96"><span>${a.label}</span></div>`).join('');
    const sizes = [48, 32, 24].map((s) => `<div class="row"><span class="lab">${s} px</span>${APPS.map((a) => `<div style="width:48px;display:flex;justify-content:center"><img src="${uri(icons[a.id])}" width="${s}" height="${s}"></div>`).join('')}</div>`).join('');
    const html = `<html><head><style>${css}</style></head><body><div id="shot" style="width:1600px;padding:56px 64px 64px">
      <div style="display:flex;justify-content:space-between;align-items:flex-start">
        <div><div class="cap">Wisp icons · style ${p.letter}</div><div class="h1">${p.name}<span class="pill">${p.after}</span></div><div class="blurb">${p.blurb}</div></div>
        <img class="mark" src="${uri(mark)}" style="width:40px;height:40px;margin-top:6px">
      </div>
      <div class="dark" style="margin-top:36px">${big}</div>
      <div class="card" style="margin-top:28px;padding:36px 48px;display:flex;justify-content:space-between;align-items:center">
        <div style="display:flex;gap:44px">${mid}</div>
        <div class="sizes">${sizes}</div>
      </div></div></body></html>`;
    await page.setContent(html); await page.evaluate(() => document.fonts.ready);
    await (await page.$('#shot')).screenshot({ path: path.join(OUT, `${p.letter.toLowerCase()}-${p.key}`, `preview-${p.letter.toLowerCase()}-${p.key}.png`) });
    // 256 px PNGs
    for (const a of APPS) {
      await page.setContent(`<html><body style="margin:0;background:transparent"><img id="i" src="${uri(icons[a.id])}" width="256" height="256" style="display:block"></body></html>`);
      await (await page.$('#i')).screenshot({ path: path.join(OUT, `${p.letter.toLowerCase()}-${p.key}`, `${a.id}-256.png`), omitBackground: true });
    }
  }
  // overview
  const rows = PACKS.map((p) => `<div class="card" style="display:flex;align-items:center;padding:28px 36px;gap:32px;margin-top:22px">
      <div style="width:230px"><div class="cap">Style ${p.letter}</div><div style="font-size:26px;font-weight:700;letter-spacing:-.02em;margin-top:6px">${p.name}</div><div style="font-size:13px;color:#5C5E66;margin-top:6px">${p.after}</div></div>
      <div style="display:flex;gap:26px;flex:1">${APPS.map((a) => `<img src="${uri(all[p.key][a.id])}" width="128" height="128">`).join('')}</div>
      <div style="background:#22262B;border-radius:16px;padding:18px 20px;display:grid;grid-template-columns:repeat(5,44px);gap:12px">${APPS.map((a) => `<img src="${uri(all[p.key][a.id])}" width="44" height="44">`).join('')}</div>
    </div>`).join('');
  const labels = `<div style="display:flex;gap:26px;margin-left:298px;margin-top:26px">${APPS.map((a) => `<div style="width:128px;text-align:center;font-size:14px;color:#5C5E66;font-weight:500">${a.label}</div>`).join('')}</div>`;
  await page.setContent(`<html><head><style>${css}</style></head><body><div id="shot" style="width:1600px;padding:56px 64px 64px">
    <div class="cap">Wisp icons v1</div><div class="h1">Three styles, same five apps</div>${labels}${rows}</div></body></html>`);
  await page.evaluate(() => document.fonts.ready);
  await (await page.$('#shot')).screenshot({ path: path.join(OUT, 'overview-all-three.png') });
  await b.close();
})();
