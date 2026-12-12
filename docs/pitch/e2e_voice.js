// End-to-end: a WAV file plays as the phone's microphone; tap the mic, "speak", tap again, wait for the booking.
// Usage: node e2e_voice.js <wav path> <district> <lang> <out.png>
const puppeteer = require("D:/Coding/Hack-o-octa/node_modules/puppeteer-core");
const [wav, district = "kolar", lang = "en", out = "e2e_voice.png"] = process.argv.slice(2);
const BASE = "http://localhost:8010/";

(async () => {
  const browser = await puppeteer.launch({
    executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe", headless: true,
    args: ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", `--use-file-for-fake-audio-capture=${wav}`, "--hide-scrollbars"],
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  const errs = [];
  page.on("pageerror", (e) => errs.push(e.message));
  page.on("console", (m) => console.log("console:", m.type(), m.text()));
  page.on("requestfinished", (r) => r.url().includes("/api/voice") && console.log("request:", r.method(), r.url(), r.response() && r.response().status()));
  await fetch(BASE + "api/reset", { method: "POST" });
  await fetch(BASE + `api/district/${district}`, { method: "POST" });
  await page.goto(BASE + "#book", { waitUntil: "networkidle0" });
  await page.evaluate((l) => { localStorage.clear(); localStorage.setItem("sg_lang", l); }, lang);
  await page.reload({ waitUntil: "networkidle0" });
  await page.click("#mic");
  await new Promise((r) => setTimeout(r, 6500));
  await page.click("#mic");
  const t0 = Date.now();
  try {
    await page.waitForFunction(() => document.querySelectorAll(".msg.sys").length >= 1 && !document.body.innerText.includes("Listening"), { timeout: 60000 });
  } catch (e) { console.log("TIMEOUT; mic class:", await page.$eval("#mic", (m) => m.className + " / " + m.innerText)); }
  console.log("answered in", ((Date.now() - t0) / 1000).toFixed(1), "s");
  console.log(await page.$$eval(".msg", (ms) => ms.map((m) => m.innerText.replace(/\s+/g, " ").trim()).join("\n")));
  await page.screenshot({ path: out });
  if (errs.length) console.log("PAGE ERRORS:", errs.join("; "));
  await browser.close();
})();
