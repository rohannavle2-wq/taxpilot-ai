import { chromium } from 'playwright';
const b = await chromium.launch();
const ctx = await b.newContext({ storageState: '.auth/demo.json', baseURL: 'http://127.0.0.1:8000', viewport: { width: 390, height: 844 } });
const p = await ctx.newPage();
const cdp = await ctx.newCDPSession(p);
await cdp.send('Network.enable');
// Slow 4G: 1.6 Mbps down, 750 kbps up, 150ms RTT
await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: 150, downloadThroughput: 1.6*1024*1024/8, uploadThroughput: 750*1024/8 });
const t0 = Date.now();
await p.goto('/', { waitUntil: 'load' });
await p.waitForTimeout(2500);
const m = await p.evaluate(() => {
  const n = performance.getEntriesByType('navigation')[0];
  const paints = Object.fromEntries(performance.getEntriesByType('paint').map(e => [e.name, Math.round(e.startTime)]));
  return { ttfb: Math.round(n.responseStart), fcp: paints['first-contentful-paint'], load: Math.round(n.loadEventEnd) };
});
console.log(JSON.stringify({ ...m, wall: Date.now() - t0 }));
await b.close();
