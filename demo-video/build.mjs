// Builds the narrated demo video: node demo-video/build.mjs [--human] [--audio-only] [--voice <edge-tts voice>] [--rate -5%]
// --human uses your own takes from recorder.mjs (demo-video/.voiceover) instead of a synthetic voice
// 1. edge-tts speaks each line of lines.json (cached in out/audio; only changed lines are regenerated)
// 2. a throwaway API server (port 8012, scratch DB) and headless Chrome play each scene for as long as its line
// 3. ffmpeg lays every line at its scene's start and writes out/saathgaadi-demo.mp4
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import { spawn, spawnSync } from "node:child_process";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const dir = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(dir, "..");
const out = path.join(dir, "out"), audioDir = path.join(out, "audio");
fs.mkdirSync(audioDir, { recursive: true });

const arg = (name, def) => { const i = process.argv.indexOf(name); return i > 0 ? process.argv[i + 1] : def; };
const VOICE = arg("--voice", "en-IN-NeerjaExpressiveNeural"), RATE = arg("--rate", "+0%");
const PORT = 8012, BASE = `http://127.0.0.1:${PORT}`;
const LEAD = 1000, GAP = 700, TAIL = 1800;  // ms of quiet before the first line, between lines, after the last
const CHROME = process.env.CHROME || "C:/Program Files/Google/Chrome/Application/chrome.exe";
const PUPPETEER = process.env.PUPPETEER_CORE || "puppeteer-core"; // from the root package.json: npm install
const EDGE_TTS = path.join(dir, ".venv", "Scripts", "edge-tts.exe");
const API_DIR = path.join(root, "services", "saathgaadi-api");

function ffbin(name) {
  if (process.env.FFMPEG_DIR) return path.join(process.env.FFMPEG_DIR, name + ".exe");
  const pk = path.join(process.env.LOCALAPPDATA || "", "Microsoft", "WinGet", "Packages");
  const pkg = fs.existsSync(pk) && fs.readdirSync(pk).find((d) => d.startsWith("Gyan.FFmpeg"));
  if (pkg) for (const sub of fs.readdirSync(path.join(pk, pkg))) {
    const p = path.join(pk, pkg, sub, "bin", name + ".exe");
    if (fs.existsSync(p)) return p;
  }
  return name;  // hope it is on PATH
}
const FFMPEG = ffbin("ffmpeg"), FFPROBE = ffbin("ffprobe");
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const run = (cmd, args) => { const r = spawnSync(cmd, args, { encoding: "utf8" }); if (r.status !== 0) throw new Error(`${path.basename(cmd)} failed: ${r.stderr || r.error}`); return r.stdout; };

// ---------- 1. voice ----------
const lines = JSON.parse(fs.readFileSync(path.join(dir, "lines.json"), "utf8"));
const spoken = (s) => s.replace(/SaathGaadi/g, "Saath Gaadi").replace(/OR-Tools/g, "O R Tools").replace(/FastAPI/g, "Fast A P I");
const HUMAN = process.argv.includes("--human");  // use the takes from recorder.mjs instead of edge-tts
if (HUMAN) {
  const takes = path.join(dir, ".voiceover"), missing = lines.filter((l) => !fs.existsSync(path.join(takes, `${l.id}.webm`))).map((l) => l.id);
  if (missing.length) { console.error(`No recorded take yet for ${missing.length} line(s): ${missing.join(", ")}\nRecord them with: node demo-video/recorder.mjs`); process.exit(1); }
}
for (const l of lines) {
  if (HUMAN) {
    // cut the Enter-key clicks at both ends, trim silence, and take out rumble; loudness is evened out in the final mix
    const src = path.join(dir, ".voiceover", `${l.id}.webm`), wav = path.join(audioDir, `${l.id}.human.wav`);
    if (!fs.existsSync(wav) || fs.statSync(wav).mtimeMs < fs.statSync(src).mtimeMs) {
      run(FFMPEG, ["-y", "-v", "error", "-i", src, "-ac", "1", "-ar", "48000", "-af",
        "atrim=start=0.15,areverse,atrim=start=0.3,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.2,areverse," +
        "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.1,highpass=f=80", wav]);
      console.log("cleaned take", l.id);
    }
    l.mp3 = wav;
    l.ms = Math.round(parseFloat(run(FFPROBE, ["-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", wav])) * 1000);
    continue;
  }
  const mp3 = path.join(audioDir, `${l.id}.mp3`), stamp = mp3 + ".key";
  const key = crypto.createHash("sha1").update([VOICE, RATE, spoken(l.say)].join("|")).digest("hex");
  if (!(fs.existsSync(mp3) && fs.existsSync(stamp) && fs.readFileSync(stamp, "utf8") === key)) {
    run(EDGE_TTS, ["--voice", VOICE, `--rate=${RATE}`, "--text", spoken(l.say), "--write-media", mp3]);
    fs.writeFileSync(stamp, key);
    console.log("voiced", l.id);
  }
  l.mp3 = mp3;
  l.ms = Math.round(parseFloat(run(FFPROBE, ["-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", mp3])) * 1000);
}
const speech = lines.reduce((a, l) => a + l.ms, 0);
const fmt = (ms) => `${Math.floor(ms / 60000)}:${String(Math.round(ms / 1000) % 60).padStart(2, "0")}`;
console.log(`${lines.length} lines, ${fmt(speech)} of speech, about ${fmt(speech + LEAD + TAIL + GAP * lines.length)} of video (${HUMAN ? "recorded takes" : `voice ${VOICE}, rate ${RATE}`})`);
if (process.argv.includes("--audio-only")) process.exit(0);
// Chrome plays this file as the microphone, so the voice booking goes through the real speech model
const micWav = path.join(out, "mic.wav");
const hindi = lines.find((l) => l.id === "voice-hindi");
// the take as recorded, not the trimmed narration copy: Whisper heard "gobhi" wrongly from the trimmed one
const micSrc = HUMAN ? path.join(dir, ".voiceover", "voice-hindi.webm") : hindi && hindi.mp3;
if (hindi) run(FFMPEG, ["-y", "-v", "error", "-i", micSrc, "-ac", "1", "-ar", "48000", "-c:a", "pcm_s16le", "-af", "adelay=250,apad=pad_dur=1", micWav]);

// ---------- 2. app run + screen recording ----------
const db = path.join(out, "demo.db");
for (const f of [db, db + "-wal", db + "-shm"]) fs.rmSync(f, { force: true });
const server = spawn(path.join(API_DIR, ".venv", "Scripts", "python.exe"), ["-m", "uvicorn", "saathgaadi.api:app", "--host", "127.0.0.1", "--port", String(PORT)],
  { cwd: API_DIR, env: { ...process.env, SAATHGAADI_DISTRICT: "khanna", SAATHGAADI_DB: db, SAATHGAADI_PUBLIC: "" }, stdio: "ignore" });
const stopServer = () => { try { server.kill(); } catch (e) {} };
process.on("exit", stopServer);
for (let i = 0; ; i++) {
  try { if ((await (await fetch(BASE + "/api/health")).json()).ok) break; } catch (e) {}
  if (i > 120) throw new Error("API server did not start on port " + PORT);
  await sleep(500);
}
await fetch(BASE + "/api/demo/reset", { method: "POST" });
if (hindi) {  // load both speech models now, and stop early if this take would not come out as a full booking
  const fd = new FormData();
  fd.append("audio", new Blob([fs.readFileSync(micWav)], { type: "audio/wav" }), "mic.wav"); fd.append("caller", "warmup"); fd.append("shipper", "Warmup");
  const j = await (await fetch(BASE + "/api/voice/audio", { method: "POST", body: fd })).json();
  const s = j.slots || {}, got = ["goods", "kg", "from"].filter((k) => s[k] && s[k].value);
  console.log(`speech check: "${j.asr && j.asr.text}" -> ${got.join(", ")} (${j.asr && j.asr.model}, ${j.asr && j.asr.seconds}s)`);
  if (got.length < 3) { stopServer(); throw new Error("The voice-hindi take did not give crop, quantity and village; re-record it"); }
}

const puppeteer = createRequire(import.meta.url)(PUPPETEER);
const browser = await puppeteer.launch({ executablePath: CHROME, headless: true, args: ["--hide-scrollbars", "--force-color-profile=srgb",
  ...(hindi ? ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", `--use-file-for-fake-audio-capture=${micWav.replace(/\\/g, "/")}%noloop`] : [])] });
const page = await browser.newPage();
await page.setViewport({ width: 1536, height: 864, deviceScaleFactor: 1.25 });  // desktop layout, recorded at 1920x1080
await page.evaluateOnNewDocument(() => {
  if (!sessionStorage.getItem("rec")) { localStorage.clear(); localStorage.setItem("sg_lang", "en"); sessionStorage.setItem("rec", "1"); }
  // a visible cursor and click ring, since the recording does not include the real pointer
  addEventListener("DOMContentLoaded", () => {
    const c = document.createElement("div");
    c.innerHTML = '<svg width="26" height="26" viewBox="0 0 24 24"><path d="M4 2v17l4.6-4.4 3.3 7 2.8-1.3-3.3-6.9H18z" fill="#221f1a" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg>';
    Object.assign(c.style, { position: "fixed", left: 0, top: 0, zIndex: 2147483647, pointerEvents: "none", transform: "translate(-80px,-80px)" });
    document.body.appendChild(c);
    addEventListener("mousemove", (e) => { c.style.transform = `translate(${e.clientX - 4}px,${e.clientY - 2}px)`; }, true);
    addEventListener("mousedown", (e) => {
      const r = document.createElement("div");
      Object.assign(r.style, { position: "fixed", left: e.clientX - 16 + "px", top: e.clientY - 16 + "px", width: "32px", height: "32px", borderRadius: "50%",
        border: "3px solid #d9a032", zIndex: 2147483646, pointerEvents: "none", transition: "transform .45s ease-out, opacity .45s ease-out" });
      document.body.appendChild(r);
      requestAnimationFrame(() => requestAnimationFrame(() => { r.style.transform = "scale(1.9)"; r.style.opacity = "0"; }));
      setTimeout(() => r.remove(), 500);
    }, true);
  });
});
page.on("pageerror", (e) => console.warn("  page error:", e.message));
await page.goto(BASE + "/#login", { waitUntil: "networkidle0" });
await page.waitForSelector("#s-login.on");

let mouse = { x: 760, y: 470 };
async function glide(x, y, ms = 650) {
  const from = { ...mouse }, n = Math.max(8, Math.round(ms / 16));
  for (let i = 1; i <= n; i++) {
    const t = i / n, e = t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2;  // ease in-out
    await page.mouse.move(from.x + (x - from.x) * e, from.y + (y - from.y) * e);
    await sleep(ms / n);
  }
  mouse = { x, y };
}
// move the cursor to an element (a selector or an element handle), scrolling it into view if needed, and optionally click it
async function point(target, { click = false, last = false, timeout = 10000 } = {}) {
  let el = target;
  if (typeof target === "string") {
    try { await page.waitForSelector(target, { visible: true, timeout }); } catch (e) { console.warn("  not found:", target); return false; }
    const els = await page.$$(target); el = last ? els.at(-1) : els[0];
  }
  if (!el) { console.warn("  not found: element"); return false; }
  const moved = await el.evaluate((e) => { const r = e.getBoundingClientRect(); const off = r.top < 70 || r.bottom > innerHeight - 20; if (off) e.scrollIntoView({ block: "center", behavior: "smooth" }); return off; });
  if (moved) await sleep(700);
  const b = await el.boundingBox();
  if (!b) return false;
  const x = b.x + Math.min(b.width / 2, 160), y = b.y + Math.min(b.height / 2, 28);
  await glide(x, y);
  if (click) { await sleep(180); await page.mouse.click(x, y); }
  return true;
}
const top = () => page.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" })).then(() => sleep(500));
const go = (hash) => page.evaluate((h) => { location.hash = h; }, hash).then(() => sleep(400));
// the first element matching `sel` whose text matches `re`
const textEl = (sel, re) => page.evaluateHandle((sel, src) => [...document.querySelectorAll(sel)].find((e) => new RegExp(src).test(e.textContent)) || null, sel, re).then((h) => h.asElement());
async function offline(on) {
  page.removeAllListeners("request");
  await page.setRequestInterception(on);
  if (on) page.on("request", (r) => (new URL(r.url()).pathname.startsWith("/api/") ? r.abort() : r.continue()));
  await page.reload({ waitUntil: "networkidle0" });
}
// a full-screen section card that fades in, covers the screen change underneath, and fades out
async function card(kicker, title, sub, ms = 2600) {
  await page.evaluate((kicker, title, sub, ms) => {
    const d = document.createElement("div");
    for (const [txt, css] of [[kicker, "font-size:20px;color:#6e675d"], [title, "font-size:72px;font-weight:600;color:#1e4436;margin:8px 0 12px"], [sub, "font-size:28px;color:#555047"]]) {
      const p = document.createElement("div"); p.textContent = txt; p.style.cssText = css; d.appendChild(p);
    }
    Object.assign(d.style, { position: "fixed", inset: 0, zIndex: 2147483647, background: "#f7f4ee", borderLeft: "16px solid #1e4436", display: "flex", flexDirection: "column",
      justifyContent: "center", paddingLeft: "12vw", font: '400 16px "Noto Sans", system-ui, sans-serif', opacity: 0, transition: "opacity .35s ease", pointerEvents: "none" });
    document.body.appendChild(d);
    requestAnimationFrame(() => requestAnimationFrame(() => { d.style.opacity = 1; }));
    setTimeout(() => { d.style.opacity = 0; setTimeout(() => d.remove(), 400); }, ms);
  }, kicker, title, sub, ms);
  await sleep(450);  // fully covered before the screen changes underneath
}

// Simran's booking and the trip and driver it was pooled onto, read from the live plan after the booking
let trip = null;
async function findTrip() {
  // the booking is saved and planned asynchronously after "Haan / Yes"; wait for it rather than racing the narration
  await page.waitForFunction(() => localStorage.getItem("sg_me") && /Booked\./.test(document.getElementById("chat").textContent), { timeout: 30000 })
    .catch(() => {});
  const me = await page.evaluate(() => localStorage.getItem("sg_me"));
  const trips = await (await fetch(BASE + "/api/trips")).json();
  const t = trips.find((x) => x.shares.some((s) => s.id === me));
  trip = t ? { id: t.id, vid: t.vehicle.id, owner: t.vehicle.owner, type: t.vehicle.type, reg: t.vehicle.reg } : null;
  console.log(`  Simran's booking ${me} is on ${trip ? `${trip.id}, ${trip.owner}'s ${trip.type} (${trip.vid})` : "no trip"}`);
  // without it the driver part would show someone else's trip, so stop rather than build a wrong video
  if (!trip) { await browser.close(); stopServer(); throw new Error("Simran's booking did not land on a trip; video not built"); }
}
// Simran's trip card on the driver's screen (in New offers or Accepted), or something inside it
const sim = (sel = "") => page.evaluateHandle((tid, sel) => {
  const c = [...document.querySelectorAll(".offer")].find((c) => (c.querySelector(".tid") || {}).textContent === tid);
  return c ? (sel ? c.querySelector(sel) : c) : null;
}, trip ? trip.id : "", sel).then((h) => h.asElement());
const simranCard = () => textEl("#fBookings .card", "Cauliflower");

// each scene starts with its line; `at(f)` waits until that fraction of the line has been spoken
const scenes = {
  "idea": async (at) => { await at(0.35); await point('.role-btn[data-role="farmer"]'); },
  "roles": async (at) => { await at(0.4); await point('.role-btn[data-role="farmer"]'); await at(0.6); await point('.role-btn[data-role="driver"]'); await at(0.8); await point('.role-btn[data-role="mandi"]'); },

  // ---- part 1: farmer ----
  "farmer-card": async (at) => { await card("Part 1 of 3", "Farmer", "Simran Kaur · Samrala"); await go("#farmer?role=farmer"); await page.waitForSelector("#fBookings .card"); await at(0.75); await point("#fSub"); },
  "farmer-home": async (at) => { await point("#fNext"); await at(0.35); await point("#fBookings .card"); await at(0.65); await point("#fOrders"); },
  "form": async (at) => {
    await top(); await point("#fNew", { click: true });
    for (const [f, sel] of [[0.25, "#fForm select[name=goods]"], [0.4, "#fForm input[name=kg]"], [0.52, "#fForm select[name=village]"], [0.64, "#fForm select[name=window]"], [0.78, "#fForm .days"]]) { await at(f); await point(sel); }
    await at(0.97); await point("#fCancel", { click: true });
  },
  "voice-start": async (at) => { await top(); await at(0.5); await point("#fVoice", { click: true }); },
  // real recording: tap the mic, the farmer speaks (the fake microphone plays voice-hindi), tap again to send
  "voice": async (at) => { await point("#mic"); await at(0.7); await point("#mic", { click: true }); },
  "voice-hindi": async (at) => { await at(1.0); await point("#mic", { click: true }); },
  "voice-meaning": async (at) => { await point("#chat .msg.me", { last: true }); },
  "voice-asr": async (at) => {
    await page.waitForFunction(() => document.querySelector("#chat .asr") || /Could not hear/.test(document.getElementById("chat").textContent), { timeout: 90000 });
    if (!(await page.$("#chat .asr"))) { await browser.close(); stopServer(); throw new Error("The app could not hear the recording; video not built"); }
    await point("#chat .asr", { last: true });
    await sleep(800);
    if (!(await page.$("#chat button.no"))) {  // the model missed a field, so the app asked a question instead of reading back
      const heard = await page.$eval("#chat", (e) => e.innerText.split("\n").find((x) => x.startsWith("\u201c")) || "");
      await browser.close(); stopServer(); throw new Error(`Whisper heard ${heard} and missed a field; video not built`);
    }
  },
  "readback": async (at) => { await point("#chat table.booking", { last: true }); await at(0.5); await point("#chat table.booking tr:nth-child(3)", { last: true }); },
  "ask": async (at) => { await at(0.4); await point("#chat button.no", { click: true, last: true }); await at(0.8); await point("#chat form.fix button.ok", { click: true, last: true }); },
  "confirm": async (at) => { await point("#chat button.ok", { last: true }); await at(0.45); await point("#chat button.ok", { click: true, last: true }); },
  "booked": async (at) => { await findTrip(); await point("#chat .msg:last-child b", { last: true }); await at(0.6); await point("#chat .msg:last-child .yesno button", { last: true }); },
  "trip-route": async (at) => { await point("#chat .yesno button", { click: true, last: true }); await at(0.35); await point("#tripStops li.me"); await at(0.7); await point("#tripStops li.mandi"); },
  "planner": async (at) => { await point("#whyCard"); },
  "price": async (at) => { await point("#pShare"); await at(0.55); await point("#pSave"); },
  "share": async (at) => { await point("#coShip"); await at(0.65); await point("#btnListen"); },
  "farmer-wait": async (at) => {
    await top(); await point('.tabs a[data-s="farmer"]', { click: true }); await page.waitForSelector("#fBookings .card");
    await at(0.4); await point(await simranCard()); await at(0.7); await point(await textEl("#fBookings .card .st", "waiting"));
  },

  // ---- part 2: the driver of Simran's trip ----
  "driver-card": async (at) => {
    await card("Part 2 of 3", "Driver", trip ? `${trip.owner} · ${trip.type} ${trip.reg}` : "Transporter");
    await go(`#offers?role=driver${trip ? "&v=" + trip.vid : ""}`); await page.waitForSelector("#offers .offer");
    await at(0.75); await point((await sim()) || "#offers .offer");
  },
  "driver-offer": async (at) => { await point((await sim(".pay")) || "#offers .offer .pay"); await at(0.45); await point((await sim(".sub")) || "#offers .offer .sub"); },
  "driver-simran": async (at) => {
    const li = await page.evaluateHandle((c) => c && [...c.querySelectorAll(".route li")].find((li) => /Simran/.test(li.textContent)), await sim());
    await point(li.asElement() || (await sim(".route")) || "#offers .offer .route"); await at(0.6); await point((await sim(".route li.mandi")) || "#offers .offer .route li.mandi");
  },
  "driver-pay": async (at) => { await point((await sim(".legs > div:first-child b")) || "#offers .offer .legs b"); await at(0.55); await point((await sim(".legs > div:last-child b")) || "#offers .offer .legs > div:last-child b"); },
  "driver-bars": async (at) => { await point((await sim(".legs .bar")) || "#offers .offer .legs .bar"); await at(0.5); await point((await sim(".legs .bar.back")) || "#offers .offer .legs .bar.back"); },
  "backhaul": async (at) => { await point((await sim(".back-line")) || (await page.$("#offers .back-line")) || (await sim(".legs .bar.back")) || "#offers .offer .legs .bar.back"); },
  "driver-accept": async (at) => {
    const btn = trip ? `#offers button[data-a="accept"][data-t="${trip.id}"]` : '#offers button[data-a="accept"]';
    await point(btn); await at(0.35); await point(btn, { click: true });
    await at(0.7); await point((await sim()) || "#accepted .offer");
  },
  "driver-skip": async (at) => {
    if (await page.$('#offers button[data-a="skip"]')) { await point('#offers button[data-a="skip"]'); await at(0.25); await point('#offers button[data-a="skip"]', { click: true }); }
    else await point("#reofferNote");
    await at(0.7); await point("#log li");
  },
  "driver-sms": async (at) => { await point("#log"); },

  // ---- back to the farmer ----
  "farmer-back": async (at) => { await card("Back to", "Farmer", "Simran's booking, after the driver accepts", 2000); await go("#farmer?role=farmer"); await page.waitForSelector("#fBookings .card"); },
  "farmer-confirmed": async (at) => { await point("#fNext"); await at(0.55); await point((await textEl("#fBookings .card .st", "confirmed")) || (await simranCard())); },
  "farmer-trip": async (at) => {
    const c = await simranCard(), b = c && (await c.$("button"));
    await point(b || '.tabs a[data-s="trip"]', { click: true }); await at(0.35); await point("#tripPill"); await at(0.65); await point("#tripVeh");
  },

  // ---- part 3: mandi ----
  "mandi-card": async (at) => { await card("Part 3 of 3", "Mandi", "Khanna Grain Market · every shared trip"); await go("#pool?role=mandi"); await page.waitForSelector("#map polyline"); await at(0.75); await point("#map"); },
  "mandi-backhaul": async (at) => { await point(".legend .lg.back"); await at(0.35); await point('#map polyline[stroke-dasharray="6 4"]'); await at(0.7); await point('#map polyline[stroke-dasharray="6 4"]', { last: true }); },
  "mandi-table": async (at) => { await point("table.cmp"); await at(0.45); await point("table.cmp tr.metric:nth-child(3)"); await at(0.75); await point("table.cmp tr.metric:nth-child(4)"); },
  "mandi-ledger": async (at) => {
    await point(".ledger li[data-trip]");
    for (const [f, n] of [[0.35, 2], [0.6, 3], [0.85, 4]]) { await at(f); await point(`.ledger li[data-trip]:nth-child(${n})`); }
  },
  "jalandhar": async (at) => {
    await top(); await point("#district"); await at(0.25);
    const t = Date.now();
    await page.select("#district", "jalandhar");
    await page.waitForFunction(() => document.getElementById("map").textContent.includes("Kartarpur"), { timeout: 20000 }).catch(() => console.warn("  district switch slow"));
    console.log(`  Jalandhar planned and drawn in ${((Date.now() - t) / 1000).toFixed(1)}s`);
    await at(0.7); await point("#map");
  },
  "language": async (at) => { await point("#lang"); await at(0.45); await point("#lang", { click: true }); await at(0.75); await point("#lang", { click: true }); },
  "tech": async (at) => { await point("#lang", { click: true }); await sleep(350); await point("#lang", { click: true }); await at(0.4); await point("#solver"); },
  "offline": async (at) => { await offline(true); await point("#offline"); await at(0.6); await point("#map"); },
  // back to Khanna, the district the rest of the story is about, as the network returns
  "business": async (at) => { await fetch(BASE + "/api/district/khanna", { method: "POST" }); await offline(false); await point("table.cmp"); },
  "next": async (at) => { await point("#map"); },
  "close": async (at) => { await top(); await point("#switchRole", { click: true }); await at(0.5); await point('.role-btn[data-role="farmer"]'); },
};

const video = path.join(out, "screen.webm");
const rec = await page.screencast({ path: video, ffmpegPath: FFMPEG, quality: 18, fps: 30 });
const t0 = Date.now();
await page.mouse.move(mouse.x, mouse.y);
await sleep(LEAD);
for (const l of lines) {
  const start = Date.now();
  l.at = start - t0;
  const at = (f) => sleep(Math.max(0, start + f * l.ms - Date.now()));
  try { await (scenes[l.id] || (async () => {}))(at); }
  catch (e) { if (/video not built/.test(e.message)) { console.error(e.message); process.exit(1); } console.warn(`  scene ${l.id}:`, e.message); }
  await sleep(Math.max(0, start + l.ms + GAP - Date.now()));
  console.log(`scene ${l.id.padEnd(14)} at ${(l.at / 1000).toFixed(1)}s, ${(l.ms / 1000).toFixed(1)}s line, ${((Date.now() - start - l.ms - GAP) / 1000).toFixed(1)}s over`);
}
await sleep(TAIL);
const total = Date.now() - t0;
await rec.stop();
await browser.close();
stopServer();

// ---------- 3. mix ----------
const file = path.join(out, "saathgaadi-demo.mp4");
const inputs = ["-i", video, ...lines.flatMap((l) => ["-i", l.mp3])];
const delays = lines.map((l, i) => `[${i + 1}:a]adelay=${l.at}:all=1[a${i}]`).join(";");
const mix = `${lines.map((_, i) => `[a${i}]`).join("")}amix=inputs=${lines.length}:normalize=0:duration=longest,loudnorm=I=-16:TP=-1.5[aud]`;
const vid = "[0:v]scale=1920:1080:flags=lanczos,fps=30,format=yuv420p[v]";
run(FFMPEG, ["-y", "-v", "error", ...inputs, "-filter_complex", `${delays};${mix};${vid}`, "-map", "[v]", "-map", "[aud]",
  "-t", (total / 1000).toFixed(2), "-c:v", "libx264", "-crf", "18", "-preset", "slow", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", file]);
// the raw webm has no duration header, so count its decoded length to check the narration lines up with the picture
const vlen = parseFloat(run(FFPROBE, ["-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", video])) / 30 * 1000;
fs.writeFileSync(path.join(out, "scenes.json"), JSON.stringify(lines.map(({ id, at, ms }) => ({ id, at, ms })), null, 1));
console.log(`\nWrote ${file}\nlength ${fmt(total)}; screen recording ${(vlen / 1000).toFixed(1)}s vs ${(total / 1000).toFixed(1)}s of wall time`);
