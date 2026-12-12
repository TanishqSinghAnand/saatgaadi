// End-to-end check of the command centre in LIVE mode against a running API.
// Usage: API on :8000 (seeded), command centre dev server on :5173, then
//   node scripts/e2e-live.mjs [--url http://localhost:5173] [--api http://localhost:8000]
// Credentials: E2E_EMAIL / E2E_PASSWORD, defaulting to the development seed account documented in
// scripts/seed_demo.py (in production the API refuses to seed demo accounts unless DEMO_PASSWORD is private).
import { mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import puppeteer from 'puppeteer-core';

const arg = (k, d) => (process.argv.includes(k) ? process.argv[process.argv.indexOf(k) + 1] : d);
const base = arg('--url', 'http://localhost:5173');
const apiBase = arg('--api', 'http://localhost:8000');
const EMAIL = process.env.E2E_EMAIL ?? 'command@demo.local';
const PASSWORD = process.env.E2E_PASSWORD ?? 'DemoPass!2026';
const outDir = join(dirname(fileURLToPath(import.meta.url)), '..', 'docs', 'screenshots');
mkdirSync(outDir, { recursive: true });

let failures = 0;
const check = (name, ok, detail = '') => {
  console.info(`${ok ? 'PASS' : 'FAIL'}  ${name}${detail ? `  (${detail})` : ''}`);
  if (!ok) failures++;
};

async function apiCall(path, token, init = {}) {
  const res = await fetch(`${apiBase}/api/v1${path}`, {
    ...init,
    headers: { 'content-type': 'application/json', ...(token ? { authorization: `Bearer ${token}` } : {}) },
  });
  if (!res.ok) throw new Error(`${path} -> ${res.status}`);
  return res.json();
}

// Fresh server state for a repeatable run.
const { accessToken } = await apiCall('/auth/login', null, { method: 'POST', body: JSON.stringify({ email: EMAIL, password: PASSWORD }) });
await apiCall('/demo/reset', accessToken, { method: 'POST' });

const browser = await puppeteer.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
  defaultViewport: { width: 1680, height: 960, deviceScaleFactor: 1 },
});
const page = await browser.newPage();
const consoleErrors = [];
page.on('pageerror', (e) => consoleErrors.push(String(e)));
page.on('console', (m) => m.type() === 'error' && consoleErrors.push(m.text()));
const demo = (fn, ...args) => page.evaluate(fn, ...args);

try {
  // 1. API reachable -> sign-in screen, then live data
  await page.goto(`${base}/#/`, { waitUntil: 'domcontentloaded' });
  await page.waitForSelector('[data-testid=login]', { timeout: 15_000 });
  check('login screen shown when the API is up', true);
  await page.type('input[type=email]', EMAIL);
  await page.type('input[type=password]', 'wrong-password');
  await page.click('button[type=submit]');
  await page.waitForSelector('.gate-card .err', { timeout: 10_000 });
  check('wrong password is rejected', (await page.$eval('.gate-card .err', (e) => e.textContent)).includes('incorrect'));
  await page.$eval('input[type=password]', (e) => {
    e.value = '';
  });
  await page.type('input[type=password]', PASSWORD);
  await page.click('button[type=submit]');
  await page.waitForSelector('[data-testid=source-live]', { timeout: 20_000 });
  check('signed in, top bar shows LIVE · API', true);

  const open = await apiCall('/incidents?status=open&limit=500', accessToken);
  const cards = await page.$$eval('.col.left .card', (els) => els.length);
  check('incident queue matches the server', cards === open.total, `${cards} cards, ${open.total} open on server`);

  // 2. Drive the server-side flood storyline from the dashboard
  await demo(() => window.__demo.runTo(14));
  const state = await demo(() => {
    const w = window.__demo.world();
    const sos = [...w.incidents.values()].find((i) => i.isSos);
    return { step: w.step, sos: sos && { id: sos.id, priority: sos.priority }, packets: w.packets.size, uploads: w.trace.filter((t) => t.kind === 'UPLOAD').length, acks: w.trace.filter((t) => t.kind === 'ACK_AT_ORIGIN').length };
  });
  check('storyline ran on the server (step 14)', state.step === 14, `step ${state.step}`);
  check('relayed SOS became a P1 incident', state.sos?.priority === 'P1', JSON.stringify(state.sos));
  check('relay trace shows uploads and the ACK back to the sender', state.uploads >= 3 && state.acks >= 1, `uploads ${state.uploads}, acks ${state.acks}`);

  // 3. Open the incident: reports, timeline and allocation suggestions come from the API
  await demo((id) => window.__demo.select(id), state.sos.id);
  await page.waitForFunction(
    (id) => {
      const w = window.__demo.world();
      return w.reportsOf(id).length > 0 && w.recommend(w.incidents.get(id)).length > 0;
    },
    { timeout: 15_000 },
    state.sos.id,
  );
  const detail = await demo((id) => {
    const w = window.__demo.world();
    return { reports: w.reportsOf(id).length, events: w.timeline(id).length, needs: w.recommend(w.incidents.get(id)).map((n) => n.type) };
  }, state.sos.id);
  check('incident detail loaded from the API', detail.reports >= 2 && detail.events > 0, JSON.stringify(detail));

  // 4. Confirm, route, dispatch and update the mission - all through the API
  await demo((id) => window.__demo.confirm(id, 'P1'), state.sos.id);
  const roadUnit = await demo((id) => {
    const w = window.__demo.world();
    return w.recommend(w.incidents.get(id)).flatMap((n) => n.candidates).find((c) => c.routable)?.resource.id ?? null;
  }, state.sos.id);
  await demo((r, id) => window.__demo.showRoute(r, id), roadUnit, state.sos.id);
  await page.waitForSelector('[data-testid=route-panel]', { timeout: 10_000 });
  const routeText = await page.$eval('[data-testid=route-panel]', (e) => e.textContent ?? '');
  check('route drawn from the server router', routeText.includes('server-astar'), routeText.slice(0, 90));
  await page.screenshot({ path: join(outDir, '08-live-api-mode.png') });

  const picks = await demo((id) => {
    const w = window.__demo.world();
    return w.recommend(w.incidents.get(id)).map((n) => n.candidates[0]?.resource.id).filter(Boolean);
  }, state.sos.id);
  await demo((id, r) => window.__demo.assign(id, r), state.sos.id, picks);
  let server = await apiCall(`/incidents/${state.sos.id}`, accessToken);
  check('dispatch saved on the server', server.incident.assignments.length === picks.length && server.incident.priorityConfirmed, `${server.incident.assignments.length} assignments`);
  const asg = server.incident.assignments[0];
  await demo((a) => window.__demo.mission(a, 'ACCEPTED'), asg.id);
  await demo((a) => window.__demo.mission(a, 'EN_ROUTE'), asg.id);
  server = await apiCall(`/incidents/${state.sos.id}`, accessToken);
  check('mission updates saved on the server', server.incident.assignments.find((a) => a.id === asg.id)?.status === 'EN_ROUTE');
  const audit = await apiCall('/audit?limit=50', accessToken);
  check('actions are in the audit log', audit.some((e) => /assign/i.test(e.action)) && audit.some((e) => /priority/i.test(e.action)), `${audit.length} entries`);

  // 5. API goes away -> last data stays, marked stale
  await page.setRequestInterception(true);
  page.on('request', (r) => (r.url().includes('/api/') ? r.abort() : r.continue()));
  await page.waitForSelector('[data-testid=source-stale]', { timeout: 25_000 });
  const stillThere = await page.$$eval('.col.left .card', (els) => els.length);
  check('API outage: data kept and marked STALE', stillThere > 0, `${stillThere} incidents still on screen`);
  await page.setRequestInterception(false);

  // 6. No backend -> local demo data
  const demoPage = await browser.newPage();
  await demoPage.goto(`${base}/?demo=1#/`, { waitUntil: 'domcontentloaded' });
  await demoPage.waitForSelector('.demo-badge', { timeout: 20_000 });
  check('?demo=1 runs on LOCAL DEMO DATA', (await demoPage.$eval('.demo-badge', (e) => e.textContent)).includes('LOCAL DEMO DATA'));

  // Network-level logs are expected here (the deliberate wrong password and the simulated outage).
  const realErrors = consoleErrors.filter((e) => !/Failed to load resource|WebSocket/i.test(e));
  check('no uncaught errors in the page', realErrors.length === 0, realErrors.slice(0, 3).join(' | '));
} catch (e) {
  check('e2e run completed', false, String(e));
} finally {
  await browser.close();
}
console.info(failures ? `\n${failures} check(s) failed` : '\nall checks passed');
process.exit(failures ? 1 : 0);
