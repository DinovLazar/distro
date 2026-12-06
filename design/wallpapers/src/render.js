const { chromium } = require('playwright');
(async () => {
  const [,, html, out, w='3840', h='2160'] = process.argv;
  const b = await chromium.launch({ args: ['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist'] });
  const p = await b.newPage({ viewport: { width: +w, height: +h }, deviceScaleFactor: 1 });
  p.on('console', m => console.log('[page]', m.text()));
  p.on('pageerror', e => console.log('[err]', e.message));
  await p.goto('http://localhost:8765/' + html, {waitUntil:'commit', timeout:0});
  await p.waitForFunction('window.done === true', null, { timeout: 300000 });
  await p.screenshot({ path: out, type: 'png' });
  await b.close();
})();
