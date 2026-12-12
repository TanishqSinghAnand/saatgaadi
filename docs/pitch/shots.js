// Capture phone-sized screenshots of the SaathGaadi mobile app.
const puppeteer = require("D:/Coding/Hack-o-octa/node_modules/puppeteer-core");
const OUT = process.argv[3] || "D:/Coding/hackathons/SaathGaadi/docs/pitch/screens";
const BASE = process.argv[2] || "file:///D:/Coding/hackathons/SaathGaadi/apps/saathgaadi-web/index.html";
const CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe";

(async () => {
  const browser = await puppeteer.launch({ executablePath: CHROME, headless: true, args: ["--hide-scrollbars"] });
  const routes = process.argv[4] ? process.argv[4].split(",") : ["book?demo", "trip", "offers?demo", "pool"];
  for (const s of routes) {
    const page = await browser.newPage();
    await page.setViewport({ width: 390, height: 844, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
    const errs = [];
    page.on("pageerror", (e) => errs.push(e.message));
    await page.goto(BASE + "#" + s, { waitUntil: "load" });
    await page.evaluate(() => localStorage.clear());
    await page.reload({ waitUntil: "load" });
    await new Promise((r) => setTimeout(r, 2500));
    const name = s.split("?")[0];
    await page.screenshot({ path: `${OUT}/${name}.png` });
    console.log(name, errs.length ? "ERRORS: " + errs.join("; ") : "ok");
    await page.close();
  }
  await browser.close();
})();
