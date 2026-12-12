// Capture presentation screenshots of the command centre by driving the demo storyline.
// Usage: (dev server running on :5173)  node scripts/screenshots.mjs [--url http://localhost:5173]
import { mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import puppeteer from 'puppeteer-core';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const outDir = join(root, 'docs', 'screenshots');
mkdirSync(outDir, { recursive: true });
const base = process.argv.includes('--url') ? process.argv[process.argv.indexOf('--url') + 1] : 'http://localhost:5173';
const chrome =
  process.env.CHROME_PATH ||
  (process.platform === 'win32' ? 'C:/Program Files/Google/Chrome/Application/chrome.exe' : '/usr/bin/google-chrome');

const browser = await puppeteer.launch({
  executablePath: chrome,
  headless: true,
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--window-size=1680,960'],
  defaultViewport: { width: 1680, height: 960, deviceScaleFactor: 2 },
});
const page = await browser.newPage();
const errors = [];
page.on('console', (m) => {
  if (m.type() === 'error') errors.push(m.text());
});
page.on('pageerror', (e) => errors.push(String(e)));

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const waitMap = async () => {
  await page.waitForSelector('.map[data-ready="1"]', { timeout: 60_000 });
  await sleep(1500);
};
const shot = async (name) => {
  await sleep(700);
  await page.screenshot({ path: join(outDir, name) });
  console.info(`saved docs/screenshots/${name}`);
};
const demo = (fn, ...args) => page.evaluate(fn, ...args);

await page.goto(`${base}/?demo=1#/`, { waitUntil: 'domcontentloaded', timeout: 90_000 });
await waitMap();

// 1) Network cut: SOS stored locally and relayed hop by hop while the gateway has no backhaul.
await demo(() => window.__demo.runTo(9));
await shot('02-failure-simulator-offline.png');
await page.evaluate(() => (window.location.hash = '#/mobile'));
await sleep(1200);
await shot('06a-mobile-offline-sos-relaying.png');
await page.evaluate(() => (window.location.hash = '#/'));
await waitMap();

// 2) Gateway reconnects -> SOS uploaded, clustered with the neighbour's report, triaged P1.
await demo(() => window.__demo.runTo(14));
const sosId = await demo(() => [...window.__demo.world().incidents.values()].find((i) => i.isSos)?.id);
await demo((id) => window.__demo.select(id), sosId);
await shot('01-command-dashboard-sos-p1.png');

// 3) Relay chain for the SOS packet.
await page.evaluate(() => (window.location.hash = '#/relay'));
await waitMap();
await shot('03-relay-chain.png');

// 4) Conflicting road reports (Purv Marg: blocked vs open).
await page.evaluate(() => (window.location.hash = '#/'));
await waitMap();
const purvId = await demo(() => [...window.__demo.world().incidents.values()].find((i) => i.title.startsWith('Purv Marg'))?.id);
await demo((id) => window.__demo.select(id), purvId);
await shot('05-conflicting-reports.png');

// 5) Hazard-aware route: the dialysis patient in Manimajra is cut off - the fastest road
//    crosses the closed Madhya Marg choe crossing, so the ambulance is routed around it.
const medId = await demo(() => [...window.__demo.world().incidents.values()].find((i) => i.title.startsWith('Elderly dialysis'))?.id);
await demo((id) => window.__demo.select(id), medId);
const routeInfo = await demo((id) => {
  window.__demo.showRoute('AMB-04', id);
  const w = window.__demo.world();
  const r = w.route(w.resources.find((x) => x.id === 'AMB-04'), w.incidents.get(id));
  return { found: r.found, avoided: r.avoided.map((a) => `${a.name}:${a.verdict}`), via: r.viaSummary, eta: r.etaMin, fastest: r.baseline && Math.round(r.baseline.durationS / 60) };
}, medId);
console.info('route AMB-04 ->', medId, JSON.stringify(routeInfo));
await shot('04-safe-route-avoids-blocked-road.png');

// 6) Operator confirms + auto-assembles the response; responder goes EN ROUTE.
await demo(async (id) => {
  const w = window.__demo.world();
  await window.__demo.confirm(id, 'P1');
  const recs = w.recommend(w.incidents.get(id));
  await window.__demo.assign(id, recs.map((r) => r.candidates[0]?.resource.id).filter(Boolean));
  const a = w.assignments.find((x) => x.incidentId === id && x.resourceId === 'RT-07');
  if (a) {
    await window.__demo.mission(a.id, 'ACCEPTED');
    await window.__demo.mission(a.id, 'EN_ROUTE');
  }
  await window.__demo.tick();
  window.__demo.select(id);
}, sosId);
await shot('07-response-dispatched.png');

await page.evaluate(() => (window.location.hash = '#/mobile'));
await sleep(1500);
await shot('06b-mobile-after-sync-and-dispatch.png');

await browser.close();
if (errors.length) {
  console.warn(`browser console errors (${errors.length}):`);
  for (const e of errors.slice(0, 10)) console.warn('  ', e);
}
