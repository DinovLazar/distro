// Writes the Wisp-Flat and Wisp-Facet icon themes and their contact sheets.
// Usage: node build-theme.js <icons-root, e.g. system_files/usr/share/icons> <sheet-dir>
const fs = require('fs'), path = require('path');
const { CTX, ALIASES, draw } = require('./theme.js');
const [root, sheets] = process.argv.slice(2);
const THEMES = [
  { style: 'flat', dir: 'Wisp-Flat', name: 'Wisp Flat', comment: 'Wisp default icons: flat colours, each icon shaped like its object' },
  { style: 'facet', dir: 'Wisp-Facet', name: 'Wisp Facet', comment: 'Wisp low-poly icons, cut into facets like Will' },
];
const CONTEXT = { apps: 'Applications', places: 'Places', devices: 'Devices', mimetypes: 'MimeTypes' };
for (const t of THEMES) {
  const base = path.join(root, t.dir);
  fs.rmSync(base, { recursive: true, force: true });
  const dirs = Object.keys(CTX).map((c) => `scalable/${c}`);
  let idx = `[Icon Theme]\nName=${t.name}\nComment=${t.comment}\nInherits=Adwaita,hicolor\nExample=folder\nDirectories=${dirs.join(',')}\n`;
  for (const c of Object.keys(CTX)) {
    idx += `\n[scalable/${c}]\nSize=128\nMinSize=8\nMaxSize=512\nType=Scalable\nContext=${CONTEXT[c]}\n`;
    const d = path.join(base, 'scalable', c); fs.mkdirSync(d, { recursive: true });
    for (const n of CTX[c]) {
      fs.writeFileSync(path.join(d, `${n}.svg`), draw(t.style, n) + '\n');
      for (const a of (ALIASES[c] || {})[n] || []) if (!CTX[c].includes(a)) fs.symlinkSync(`${n}.svg`, path.join(d, `${a}.svg`));
    }
  }
  fs.writeFileSync(path.join(base, 'index.theme'), idx);
}
if (sheets) {
  const { chromium } = require('playwright');
  (async () => {
    const b = await chromium.launch();
    const page = await b.newPage({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: 2 });
    for (const t of THEMES) {
      const groups = Object.entries(CTX).map(([c, names]) => `<div class="cap">${CONTEXT[c]}</div><div class="grid">${names.map((n) =>
        `<div class="cell"><img src="data:image/svg+xml;base64,${Buffer.from(draw(t.style, n)).toString('base64')}"><span>${n.replace(/^(org|com|io)\.[^.]+\./, '').replace(/^dinovlazar\./, '')}</span></div>`).join('')}</div>`).join('');
      await page.setContent(`<html><head><style>*{margin:0;box-sizing:border-box}body{font-family:Inter;background:#FAFAF8;color:#111214}
        .cap{font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:#5C5E66;font-weight:600;margin:26px 0 12px}
        .grid{display:grid;grid-template-columns:repeat(10,1fr);gap:18px 8px;background:#fff;border-radius:20px;padding:24px;box-shadow:0 1px 2px rgba(17,18,20,.06),0 12px 32px rgba(17,18,20,.10)}
        .cell{display:flex;flex-direction:column;align-items:center;gap:8px}.cell img{width:84px;height:84px}
        .cell span{font-size:11px;color:#5C5E66;text-align:center;word-break:break-all;max-width:130px}</style></head>
        <body><div id="s" style="width:1600px;padding:48px 64px 56px"><div class="cap" style="margin:0">Wisp icons</div>
        <div style="font-size:40px;font-weight:700;letter-spacing:-.025em;margin-top:6px">${t.name}${t.style === 'flat' ? ' · default' : ' · option in Settings'}</div>${groups}</div></body></html>`);
      await page.evaluate(() => document.fonts.ready);
      await (await page.$('#s')).screenshot({ path: path.join(sheets, `${t.dir.toLowerCase()}-sheet.png`) });
    }
    await b.close();
  })();
}
