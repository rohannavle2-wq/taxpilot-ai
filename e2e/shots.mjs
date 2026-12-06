import { chromium } from 'playwright';
const b = await chromium.launch();
const ctx = await b.newContext({ storageState: '.auth/demo.json', baseURL: 'http://127.0.0.1:8000', viewport: { width: 1280, height: 900 } });
const p = await ctx.newPage();
await p.goto('/'); await p.waitForTimeout(1600);
await p.screenshot({ path: '/tmp/v-dashboard.png' });
for (const [path, name] of [['/tax','tax'],['/invoices','invoices'],['/planning','planning'],['/expenses','expenses'],['/reports','reports'],['/assistant','assistant'],['/billing','billing']]) {
  await p.goto(path); await p.waitForTimeout(1500);
  await p.screenshot({ path: `/tmp/full-${name}.png`, fullPage: true });
}
const m = await b.newContext({ storageState: '.auth/demo.json', baseURL: 'http://127.0.0.1:8000', viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 });
const mp = await m.newPage();
await mp.goto('/'); await mp.waitForTimeout(1500);
await mp.screenshot({ path: '/tmp/v-mobile.png' });
await mp.screenshot({ path: '/tmp/full-mobile.png', fullPage: true });
console.log('done');
await b.close();
