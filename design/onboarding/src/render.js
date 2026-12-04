const {chromium}=require('playwright');
(async()=>{const b=await chromium.launch();const keys=['01-welcome','02-language','03-keyboard','04-internet','05-appearance','06-connect-ai','07-ready','07b-ready-skipped','08-will-hello','09-about-you','10-how-you-use','11-saved'];
const only=process.argv[2];const scale=+(process.argv[3]||1);
for(const k of keys){if(only&&!k.startsWith(only))continue;const p=await b.newPage({viewport:{width:1440,height:900},deviceScaleFactor:scale});
await p.goto('file://'+__dirname+'/index.html#'+k);await p.evaluate(()=>document.fonts.ready);await p.waitForTimeout(300);
await p.screenshot({path:__dirname+'/../'+k+'.png'});await p.close();}
await b.close();})();
