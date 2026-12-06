import { chromium } from 'playwright';
const b = await chromium.launch();
const ctx = await b.newContext({ storageState: '.auth/demo.json', baseURL: 'http://127.0.0.1:8000', viewport: { width: 1280, height: 900 } });
const p = await ctx.newPage();
const sizes = [];
p.on('response', async (r) => {
  try {
    const h = await r.allHeaders();
    const len = Number(h['content-length'] || 0);
    if (len) sizes.push([new URL(r.url()).pathname, len]);
  } catch {}
});
const t0 = Date.now();
await p.goto('/', { waitUntil: 'networkidle' });
const wall = Date.now() - t0;
const nav = await p.evaluate(() => {
  const n = performance.getEntriesByType('navigation')[0];
  const paints = performance.getEntriesByType('paint').map(e => [e.name, Math.round(e.startTime)]);
  const lcp = performance.getEntriesByType('largest-contentful-paint');
  return {
    ttfb: Math.round(n.responseStart), domContentLoaded: Math.round(n.domContentLoadedEventEnd),
    load: Math.round(n.loadEventEnd), transferSize: n.transferSize, paints,
    lcp: lcp.length ? Math.round(lcp[lcp.length - 1].startTime) : null,
  };
});
console.log('wall networkidle ms:', wall);
console.log('nav:', JSON.stringify(nav));
const total = sizes.reduce((s, [, l]) => s + l, 0);
console.log('requests:', sizes.length, 'encoded bytes:', total, `(${(total/1024).toFixed(1)} KB)`);
console.log('biggest:', sizes.sort((a,b)=>b[1]-a[1]).slice(0,5).map(([p,l])=>`${p}=${(l/1024).toFixed(1)}KB`).join(' '));
await b.close();
