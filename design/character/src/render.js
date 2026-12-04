// node render.js <query> <out.png|outdir> <w> <h> [frames]
const { chromium } = require('playwright');
(async () => {
  const [,, q, out, w='2048', h='1400', frames='0'] = process.argv;
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: +w, height: +h }, deviceScaleFactor: 1 });
  p.on('pageerror', e => console.log('[err]', e.message));
  await p.goto('http://localhost:8767/will.html?' + q);
  await p.waitForFunction('window.done === true');
  const n=+frames;
  if(!n){ await p.screenshot({ path: out, omitBackground: true }); }
  else { require('fs').mkdirSync(out,{recursive:true});
    for(let i=0;i<n;i++){ await p.evaluate(t=>window.frame(t), 6*i/n);
      await p.screenshot({ path: `${out}/f${String(i).padStart(4,'0')}.png`, omitBackground: true }); } }
  await b.close();
})();
