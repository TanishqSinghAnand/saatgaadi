const pptxgen = require("pptxgenjs");
const path = require("path");

const SHOTS = "D:/Coding/hackathons/SaathGaadi/docs/pitch/screens";
const OUT = process.argv[2] || path.join(__dirname, "SaathGaadi_Deck.pptx");

// Palette: deep field green, turmeric accent, brick for problems
const DARK = "16302B";
const GREEN = "2E6B57";
const TINT = "EAF2EE";
const TURMERIC = "E9A23B";
const BRICK = "C0553A";
const BRICK_TINT = "FBEDE8";
const TEXT = "1D2A26";
const MUTED = "5B6B66";
const WHITE = "FFFFFF";
const HEAD = "Cambria";
const BODY = "Calibri";


// ---- numbers from the working prototype's engine, so slides match the app ----
const SIM = (() => {
  const fs = require("fs"), vm = require("vm");
  const dir = "D:/Coding/hackathons/SaathGaadi/apps/saathgaadi-web/";
  const ctx = { window: {}, performance: { now: () => Date.now() } };
  vm.createContext(ctx);
  for (const f of ["data.js", "engine.js"]) vm.runInContext(fs.readFileSync(dir + f, "utf8"), ctx);
  const D = ctx.window.SG_DATA, E = ctx.window.SG_ENGINE;
  const back = D.backhauls.map((b) => ({ ...b }));
  const reqs = D.requests.map((r) => ({ ...r }));
  const res = E.pool(reqs, back, D.vehicles);
  const m = E.metrics(reqs, back, res);
  const trip = res.trips.find((t) => t.reqs.some((r) => r.id === "R1"));
  return { m, trip, nOut: reqs.length, nBack: back.length, nVeh: D.vehicles.length };
})();
const RS = (n) => "\u20B9" + Math.round(n).toLocaleString("en-IN");

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9"; // 10 x 5.625
pres.title = "SaathGaadi - Tech4Bharat 2026";
pres.theme = { headFontFace: HEAD, bodyFontFace: BODY };

pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: WHITE },
  objects: [
    { text: { text: "SaathGaadi  |  Tech4Bharat 2026  |  PS 5.3 Rural Freight", options: { x: 0.5, y: 5.22, w: 6, h: 0.28, fontFace: BODY, fontSize: 10, color: MUTED, margin: 0 } } },
    { placeholder: { options: { name: "kicker", type: "body", x: 0.5, y: 0.35, w: 9, h: 0.3, fontFace: BODY, fontSize: 11, bold: true, color: TURMERIC, charSpacing: 2, margin: 0 }, text: "" } },
    { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.62, w: 9, h: 0.65, fontFace: HEAD, fontSize: 30, bold: true, color: DARK, margin: 0, valign: "top", align: "left" }, text: "" } },
  ],
  slideNumber: { x: 9.1, y: 5.22, w: 0.4, h: 0.28, fontFace: BODY, fontSize: 10, color: MUTED, align: "right" },
});

pres.defineSlideMaster({ title: "DARK", background: { color: DARK }, objects: [] });

const shadow = () => ({ type: "outer", color: "000000", blur: 6, offset: 2, angle: 90, opacity: 0.12 });

function content(kicker, title) {
  const s = pres.addSlide({ masterName: "CONTENT" });
  s.addText(kicker.toUpperCase(), { placeholder: "kicker" });
  s.addText(title, { placeholder: "title" });
  return s;
}
function card(s, x, y, w, h, fill = TINT, name = "card") {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: fill }, line: { color: fill }, rectRadius: 0.08, shadow: shadow(), objectName: name });
}
function circle(s, x, y, d, label, fill = TURMERIC, color = DARK, size = 14) {
  s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { color: fill } });
  s.addText(String(label), { x, y, w: d, h: d, align: "center", valign: "middle", fontFace: BODY, fontSize: size, bold: true, color, margin: 0, isTextBox: true });
}
function txt(s, text, o) {
  s.addText(text, Object.assign({ fontFace: BODY, fontSize: 14, color: TEXT, margin: 0, valign: "top", isTextBox: true }, o));
}
function arrow(s, x1, y1, x2, y2, color = GREEN) {
  s.addShape(pres.shapes.LINE, { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1), h: Math.abs(y2 - y1), flipV: y2 < y1, line: { color, width: 1.5, endArrowType: "triangle" } });
}

// ---------- 1. Title ----------
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addShape(pres.shapes.OVAL, { x: 6.6, y: -1.2, w: 5, h: 5, fill: { color: GREEN, transparency: 55 }, line: { color: GREEN, transparency: 55 } });
  s.addShape(pres.shapes.OVAL, { x: 7.9, y: 2.9, w: 3.2, h: 3.2, fill: { color: TURMERIC, transparency: 70 }, line: { color: TURMERIC, transparency: 70 } });
  txt(s, "TECH4BHARAT  |  GAVS HACKATHON 2026", { x: 0.6, y: 0.8, w: 7, h: 0.3, fontSize: 12, bold: true, color: TURMERIC, charSpacing: 2 });
  s.addText("SaathGaadi", { x: 0.6, y: 1.35, w: 7, h: 1.0, fontFace: HEAD, fontSize: 54, bold: true, color: WHITE, margin: 0, isTextBox: true });
  txt(s, "Shared loads for rural freight, full both ways", { x: 0.6, y: 2.4, w: 7, h: 0.5, fontSize: 22, color: "D7E6DF" });
  txt(s, [
    { text: "Theme: ", options: { bold: true, color: TURMERIC } }, { text: "Rural FMCG and Logistics", options: { color: WHITE, breakLine: true } },
    { text: "Problem statement: ", options: { bold: true, color: TURMERIC } }, { text: "5.3 Rural freight moves half-empty, late and at high cost", options: { color: WHITE, breakLine: true } },
    { text: "Track: ", options: { bold: true, color: TURMERIC } }, { text: "Applied AI Systems", options: { color: WHITE, breakLine: true } },
    { text: "Team: ", options: { bold: true, color: TURMERIC } }, { text: "Fantastic Four", options: { color: WHITE } },
  ], { x: 0.6, y: 3.3, w: 7.5, h: 1.6, fontSize: 14, paraSpaceAfter: 4 });
}

// ---------- 2. Problem ----------
{
  const s = content("The problem", "A small load still pays for a full truck");
  const steps = ["Harvest is ready", "Phone a driver you know", "Wait for hours, sometimes a day", "Pay a full trip for a part load", "Truck goes back empty"];
  const w = 1.62, gap = 0.215, y = 1.55;
  steps.forEach((t, i) => {
    const x = 0.5 + i * (w + gap);
    card(s, x, y, w, 1.25, i === 4 ? BRICK_TINT : TINT);
    circle(s, x + 0.15, y + 0.15, 0.36, i + 1, i === 4 ? BRICK : TURMERIC, i === 4 ? WHITE : DARK, 12);
    txt(s, t, { x: x + 0.15, y: y + 0.6, w: w - 0.3, h: 0.6, fontSize: 13, bold: true, color: DARK });
    if (i < 4) arrow(s, x + w + 0.02, y + 0.62, x + w + gap - 0.02, y + 0.62);
  });
  txt(s, "What it costs today", { x: 0.5, y: 3.08, w: 9, h: 0.3, fontSize: 16, bold: true, color: BRICK });
  const costs = [
    ["High freight per unit", "Farmers and small units pay for empty space on every trip."],
    ["Produce spoils while it waits", "Tomatoes, greens and milk lose value every hour a vehicle is late."],
    ["Empty trips back", "The empty return leg eats into a 1 to 2 vehicle owner's margin."],
  ];
  costs.forEach(([h, d], i) => {
    const x = 0.5 + i * 3.05;
    txt(s, h, { x, y: 3.5, w: 2.85, h: 0.35, fontSize: 15, bold: true, color: DARK });
    txt(s, d, { x, y: 3.88, w: 2.85, h: 0.9, fontSize: 13, color: MUTED });
  });
  s.addNotes("Today's process is a phone call to a known driver. Loads going the same way are never combined, and a cancellation means starting over.");
}

// ---------- NEW who+insight ----------
{
  const s = content("Who lives with this", "Four groups lose on the same trip");
  const people = [
    ["Farmers", "Pay full-trip rates for part loads; produce spoils while waiting."],
    ["Small units", "Wait on raw material; every late delivery stops work."],
    ["Tempo and tractor owners", "1 or 2 vehicles, loads found by word of mouth, empty way back."],
    ["FPOs, traders, input dealers", "Move goods the other way and could fill the return leg."],
  ];
  people.forEach(([h, d], i) => {
    const x = 0.5 + (i % 2) * 2.75, y = 1.5 + Math.floor(i / 2) * 1.75;
    card(s, x, y, 2.6, 1.55);
    txt(s, h, { x: x + 0.2, y: y + 0.18, w: 2.2, h: 0.55, fontSize: 14.5, bold: true, color: DARK });
    txt(s, d, { x: x + 0.2, y: y + 0.72, w: 2.2, h: 0.78, fontSize: 12.5, color: MUTED });
  });
  card(s, 6.15, 1.5, 3.35, 3.3, DARK);
  txt(s, "OUR INSIGHT", { x: 6.4, y: 1.7, w: 2.9, h: 0.3, fontSize: 12, bold: true, color: TURMERIC, charSpacing: 2 });
  txt(s, "The empty way back is hidden inside every fare.", { x: 6.4, y: 2.05, w: 2.9, h: 1.1, fontFace: HEAD, fontSize: 20, bold: true, color: WHITE });
  txt(s, "Transporters charge for the return trip they expect to drive empty. Fill that leg and fares drop for shippers while transporters earn more per km.", { x: 6.4, y: 3.2, w: 2.9, h: 1.5, fontSize: 12.5, color: "D7E6DF" });
}

// ---------- 5. Solution ----------
{
  const s = content("Our solution", "Pool loads, fill the way back, price fairly");
  const pillars = [
    ["01", "Pool nearby loads", "Requests going the same way are grouped into shared trips with pickup windows and capacity checks."],
    ["02", "Fill the return leg", "Before a trip is offered, we look for back-haul loads like fertiliser, seed or factory material."],
    ["03", "Price you can check", "Each shipper's share is split by weight and distance and shown next to the solo-trip price."],
  ];
  pillars.forEach(([n, h, d], i) => {
    const x = 0.5 + i * 3.05;
    card(s, x, 1.6, 2.85, 2.65);
    txt(s, n, { x: x + 0.25, y: 1.8, w: 2.4, h: 0.6, fontFace: HEAD, fontSize: 34, bold: true, color: TURMERIC });
    txt(s, h, { x: x + 0.25, y: 2.45, w: 2.4, h: 0.4, fontSize: 17, bold: true, color: DARK });
    txt(s, d, { x: x + 0.25, y: 2.9, w: 2.4, h: 1.25, fontSize: 13, color: MUTED });
  });
  txt(s, "Booked by voice in local languages. Works on a basic phone. Transporters always choose their loads.", { x: 0.5, y: 4.45, w: 9, h: 0.45, fontSize: 14, italic: true, color: GREEN });
}

// ---------- NEW prototype ----------
{
  const s = content("Working prototype", "The SaathGaadi mobile app, running");
  const shots = [
    ["book", "Farmer books by voice", "Kannada-English voice note turned into a booking"],
    ["trip", "Shared trip and fair price", "Pickup order, return load and price split"],
    ["offers", "Transporter decides", "Earnings for both legs; skips re-offered"],
    ["pool", "Pooling vs solo trips", "Live pooling results on demo district data"],
  ];
  const PH = 2.88, PW = PH * 390 / 844, B = 0.06, GAP = (9 - 4 * (PW + 2 * B)) / 3;
  shots.forEach(([f, h, d], i) => {
    const x = 0.5 + i * (PW + 2 * B + GAP), y = 1.35;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: PW + 2 * B, h: PH + 2 * B, fill: { color: "0E1F1B" }, line: { color: "0E1F1B" }, rectRadius: 0.12, shadow: shadow() });
    s.addImage({ path: SHOTS + "/" + f + ".png", x: x + B, y: y + B, w: PW, h: PH, altText: h });
    txt(s, h, { x: x - 0.25, y: y + PH + 0.2, w: PW + 2 * B + 0.5, h: 0.28, fontSize: 12.5, bold: true, color: DARK, align: "center" });
    txt(s, d, { x: x - 0.25, y: y + PH + 0.47, w: PW + 2 * B + 0.5, h: 0.4, fontSize: 10.5, color: MUTED, align: "center" });
  });
}

// ---------- 7. AI core ----------
{
  const s = content("Applied AI core", "Three models, each benchmarked");
  const cols = [
    ["Speech in Indian languages", "Mixed-language speech recognition (AI4Bharat / Bhashini models) fine-tuned for Kannada-English and Hindi-English bookings.", "Measured on: word error rate, booking field accuracy"],
    ["Demand forecasting", "Model trained on mandi arrivals (Agmarknet / e-NAM), harvest calendars, mandi days and past bookings.", "Measured on: forecast error per area, vehicles placed ahead"],
    ["Pooling optimiser", "Prototype: direction sweep, local search, trip merging and return-load matching, solved in milliseconds. Next: OR-Tools with time windows, simulated annealing and a quantum-inspired QUBO version.", "Measured on: fill rate, cost per kg, empty km, runtime"],
  ];
  cols.forEach(([h, d, m], i) => {
    const x = 0.5 + i * 3.05;
    card(s, x, 1.5, 2.85, 3.45, i === 2 ? DARK : TINT);
    const dark = i === 2;
    txt(s, h, { x: x + 0.22, y: 1.7, w: 2.45, h: 0.6, fontSize: 16, bold: true, color: dark ? WHITE : DARK });
    txt(s, d, { x: x + 0.22, y: 2.35, w: 2.45, h: 1.7, fontSize: 12.5, color: dark ? "D7E6DF" : MUTED });
    txt(s, m, { x: x + 0.22, y: 4.1, w: 2.45, h: 0.7, fontSize: 12, bold: true, color: TURMERIC });
  });
}

// ---------- 8. Architecture ----------
{
  const s = content("Architecture", "Small services, any phone, works offline");
  const box = (x, y, w, h, t, fill, color, size = 12.5) => {
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: fill }, line: { color: fill }, rectRadius: 0.06 });
    s.addText(t, { x, y, w, h, align: "center", valign: "middle", fontFace: BODY, fontSize: size, bold: true, color, margin: 2, isTextBox: true });
  };
  // channels
  const ch = ["Phone call / IVR", "WhatsApp voice", "JanAI Café app", "SMS"];
  ch.forEach((t, i) => box(0.5, 1.45 + i * 0.85, 1.7, 0.62, t, TINT, DARK));
  box(2.75, 2.1, 1.75, 1.5, "Speech + booking service", GREEN, WHITE, 13);
  ch.forEach((_, i) => arrow(s, 2.22, 1.76 + i * 0.85, 2.73, 2.85));
  box(5.05, 1.45, 1.9, 0.95, "Demand forecast", TINT, DARK, 13);
  box(5.05, 2.65, 1.9, 1.15, "Pooling + routing engine", DARK, WHITE, 13);
  box(5.05, 4.0, 1.9, 0.62, "Fair price calculator", TINT, DARK, 13);
  arrow(s, 4.52, 2.85, 5.03, 3.2);
  arrow(s, 6.0, 2.42, 6.0, 2.63);
  arrow(s, 6.0, 3.82, 6.0, 3.98);
  box(7.5, 2.0, 2.0, 0.9, "Dispatch: transporter accept / skip", GREEN, WHITE, 12.5);
  box(7.5, 3.2, 2.0, 0.9, "Shipper updates by voice and SMS", TINT, DARK, 12.5);
  arrow(s, 6.97, 3.2, 7.48, 2.45);
  arrow(s, 6.97, 3.25, 7.48, 3.65);
  txt(s, [{ text: "Tech stack: ", options: { bold: true, color: DARK } }, { text: "Python FastAPI, Google OR-Tools, AI4Bharat / Bhashini speech, LightGBM forecasting, PostgreSQL + PostGIS, OpenStreetMap + OSRM routing, installable mobile web app (prototype) then Android, IVR and SMS gateway (mocked in prototype)", options: { color: MUTED } }], { x: 0.5, y: 4.72, w: 9, h: 0.45, fontSize: 11 });
}

// ---------- NEW compare ----------
{
  const s = content("Why SaathGaadi", "Better than today's options");
  const Y = (t) => ({ text: t, options: { color: GREEN, bold: true, fontSize: 13, align: "center" } });
  const N = (t) => ({ text: t, options: { color: BRICK, bold: true, fontSize: 13, align: "center" } });
  const P = (t) => ({ text: t, options: { color: "9A7A2E", bold: true, fontSize: 13, align: "center" } });
  const L = (t) => ({ text: t, options: { color: TEXT, fontSize: 13 } });
  const H = (t, fill = DARK) => ({ text: t, options: { bold: true, color: WHITE, fill: { color: fill }, fontSize: 13, align: "center" } });
  const rows = [
    [H(""), H("Phone a known driver"), H("City truck-booking apps"), H("SaathGaadi", GREEN)],
    [L("Book by voice in local language"), Y("Yes"), N("No"), Y("Yes")],
    [L("Works on a basic phone, weak network"), Y("Yes"), N("No"), Y("Yes")],
    [L("Combines part loads"), N("No"), P("Partly"), Y("Yes")],
    [L("Fills the return leg"), N("No"), P("Partly"), Y("Yes")],
    [L("Shows how the price was set"), N("No"), P("Partly"), Y("Yes")],
    [L("Recovers from cancellations"), N("No"), P("Partly"), Y("Yes")],
    [L("Built for villages and tractors"), Y("Yes"), N("No"), Y("Yes")],
  ];
  s.addTable(rows, { x: 0.5, y: 1.45, w: 9, colW: [3.6, 1.8, 1.8, 1.8], fontFace: BODY, rowH: 0.42, valign: "middle", border: { type: "solid", pt: 0.5, color: "C9D8D1" }, fill: { color: WHITE }, margin: 0.06 });
}

// ---------- 10. Fair pricing ----------
{
  const s = content("Fair, visible pricing", "Every shipper can see how their share was set");
  const t = SIM.trip;
  const hdr = (x) => ({ text: x, options: { bold: true, color: WHITE, fill: { color: DARK }, fontSize: 12 } });
  const c = (x, o = {}) => ({ text: x, options: Object.assign({ fontSize: 12, color: TEXT }, o) });
  const rows = [[hdr("Shipper"), hdr("Load"), hdr("Km"), hdr("Share"), hdr("Pays"), hdr("Solo trip"), hdr("Saves")]];
  t.shares.forEach((r) => rows.push([c(r.shipper + ", " + r.goods.toLowerCase()), c(r.kg + " kg"), c(String(Math.round(r.km))), c(Math.round(r.share * 100) + "%"), c(RS(r.pays)), c(RS(r.solo)), c(RS(r.saves), { bold: true, color: GREEN })]));
  s.addTable(rows, { x: 0.5, y: 1.45, w: 6.05, colW: [1.75, 0.7, 0.45, 0.6, 0.8, 0.9, 0.85], fontFace: BODY, border: { type: "solid", pt: 0.5, color: "C9D8D1" }, fill: { color: WHITE }, rowH: 0.38, valign: "middle", margin: 0.04 });
  const ty = 1.45 + 0.38 * rows.length + 0.12;
  txt(s, `Round trip pays the driver ${RS(t.tripFare)}. Return loads (${[...new Set(t.back.map((b) => b.goods.toLowerCase()))].join(", ")}) cover ${RS(t.earnBack)}. The remaining ${RS(t.earnOut)} is split by load (kg) x distance, plus a 5% service fee. Numbers from the prototype's demo run.`, { x: 0.5, y: ty, w: 6.05, h: 0.7, fontSize: 11, color: MUTED });
  txt(s, "Every shipper pays less than a solo trip, and the transporter earns 10% more per km.", { x: 0.5, y: ty + 0.78, w: 6.05, h: 0.6, fontSize: 14, bold: true, color: GREEN });
  card(s, 6.85, 1.45, 2.65, 3.35, DARK);
  txt(s, "Transporter", { x: 7.1, y: 1.65, w: 2.2, h: 0.3, fontSize: 13, bold: true, color: TURMERIC });
  txt(s, "Paid for both legs", { x: 7.1, y: 2.0, w: 2.2, h: 0.75, fontFace: HEAD, fontSize: 20, bold: true, color: WHITE });
  txt(s, `${t.vehicle.owner}'s ${t.vehicle.type.toLowerCase()} earns ${RS(t.tripFare)} for ${Math.round(t.outKm + t.retKm)} km and carries ${t.backLoad} kg back instead of driving home empty.`, { x: 7.1, y: 2.85, w: 2.2, h: 1.8, fontSize: 12.5, color: "D7E6DF" });
}

// ---------- 11. Benchmark ----------
{
  const s = content("Prototype results", "Pooling vs one farmer, one trip");
  const M = SIM.m;
  const pct = (a, b) => Math.round((1 - b / a) * 100);
  const stats = [
    [Math.round(M.fill[1] * 100) + "%", "vehicle fill rate, out and back", `solo trips: ${Math.round(M.fill[0] * 100)}%`],
    [pct(M.costPerKg[0], M.costPerKg[1]) + "%", "lower cost per kg", `\u20B9${M.costPerKg[1].toFixed(2)} vs \u20B9${M.costPerKg[0].toFixed(2)} per kg`],
    [pct(M.km[0], M.km[1]) + "%", "fewer vehicle km", `${Math.round(M.km[1])} km vs ${Math.round(M.km[0])} km`],
  ];
  stats.forEach(([n, l, b], i) => {
    const x = 0.5 + i * 3.05;
    card(s, x, 1.5, 2.85, 1.85);
    txt(s, n, { x: x + 0.25, y: 1.62, w: 2.4, h: 0.8, fontFace: HEAD, fontSize: 40, bold: true, color: GREEN });
    txt(s, l, { x: x + 0.25, y: 2.45, w: 2.4, h: 0.35, fontSize: 14, bold: true, color: DARK });
    txt(s, b, { x: x + 0.25, y: 2.82, w: 2.4, h: 0.4, fontSize: 12, color: MUTED });
  });
  txt(s, `Measured by our working prototype on simulated Kolar district demand: ${SIM.nOut} loads to mandi, ${SIM.nBack} return loads, ${SIM.nVeh} vehicles. ${M.trips[0]} solo trips became ${M.trips[1]} pooled trips. Field data is the next step.`, { x: 0.5, y: 3.45, w: 9, h: 0.5, fontSize: 12, italic: true, color: BRICK });
  txt(s, [
    { text: "Baseline: ", options: { bold: true, color: DARK } },
    { text: "every load hires the smallest vehicle that fits and the vehicle returns empty, which is how it works today.", options: { color: MUTED, breakLine: true } },
    { text: "Next: ", options: { bold: true, color: DARK } },
    { text: "test on real FPO and transporter trips; also track on-time pickups, cancellation recovery time and classical vs quantum-inspired solver quality.", options: { color: MUTED } },
  ], { x: 0.5, y: 4.0, w: 9, h: 1.0, fontSize: 13, paraSpaceAfter: 6 });
}

// ---------- 9. Built for rural reality & trust ----------
{
  const s = content("Built for the ground", "Works where the loads are, and earns trust");
  const left = [
    ["Voice-first, local languages", "No reading or typing. Mixed languages are fine."],
    ["Any phone", "Plain calls and SMS work on a basic keypad phone."],
    ["Offline-first", "Field app keeps working and syncs later."],
    ["Assisted path", "JanAI Café operators book for people who need help."],
  ];
  const right = [
    ["Price is visible", "Every shipper sees how their share was set."],
    ["Transporters choose", "Loads are offered, never forced."],
    ["Consent and minimal data", "Clear voice consent. Only what a booking needs."],
    ["Mocks are labelled", "Prototype payment and e-NAM links are marked."],
  ];
  const col = (items, x, head, fill) => {
    txt(s, head, { x, y: 1.45, w: 4.3, h: 0.35, fontSize: 16, bold: true, color: fill });
    items.forEach(([h, d], i) => {
      const y = 1.9 + i * 0.78;
      circle(s, x, y + 0.04, 0.32, "✓", fill, WHITE, 12);
      txt(s, h, { x: x + 0.45, y, w: 3.85, h: 0.3, fontSize: 14, bold: true, color: DARK });
      txt(s, d, { x: x + 0.45, y: y + 0.3, w: 3.85, h: 0.4, fontSize: 12.5, color: MUTED });
    });
  };
  col(left, 0.5, "Works on the ground", GREEN);
  col(right, 5.2, "Trust built in", BRICK);
}

// ---------- NEW risks ----------
{
  const s = content("Feasibility and risks", "Built on open tools, with a plan for each risk");
  txt(s, [
    { text: "Feasible today: ", options: { bold: true, color: GREEN } },
    { text: "Google OR-Tools, AI4Bharat / Bhashini speech models, OpenStreetMap roads and public Agmarknet / e-NAM data are all open. Telecom, payment and e-NAM links are mocked and labelled in the prototype.", options: { color: TEXT } },
  ], { x: 0.5, y: 1.4, w: 9, h: 0.6, fontSize: 13 });
  const H = (t) => ({ text: t, options: { bold: true, color: WHITE, fill: { color: DARK }, fontSize: 13 } });
  const R = (t) => ({ text: t, options: { bold: true, color: DARK, fontSize: 12.5 } });
  const M = (t) => ({ text: t, options: { color: TEXT, fontSize: 12.5 } });
  const rows = [
    [H("Risk"), H("How we handle it")],
    [R("Transporters don't sign up"), M("Free to join, paid on both legs, onboarded through FPOs and café operators they already know")],
    [R("Demand is uncertain"), M("Forecast 1 to 3 days ahead, re-pool every few minutes, keep spare capacity on peak mandi days")],
    [R("Speech errors in mixed languages"), M("Every booking is read back for a yes; fall back to a café operator; fine-tune on local recordings")],
    [R("Neighbours distrust the split"), M("Simple formula shown to everyone, next to the solo-trip price")],
    [R("Perishable produce waits too long"), M("Perishability penalty in the optimiser puts tomatoes and milk first")],
  ];
  s.addTable(rows, { x: 0.5, y: 2.1, w: 9, colW: [2.8, 6.2], fontFace: BODY, rowH: 0.45, valign: "middle", border: { type: "solid", pt: 0.5, color: "C9D8D1" }, fill: { color: WHITE }, margin: 0.06 });
}

// ---------- NEW business + impact ----------
{
  const s = content("Business model and impact", "Paid from the savings it creates");
  const streams = [
    ["Per-kg pooling fee", "Small fee per pooled trip. Shippers still pay less than a solo trip."],
    ["Bulk subscriptions", "FPOs, input dealers and small factories pay monthly for scheduled pickups."],
    ["Data and partnerships", "Demand insight for FPOs; verified trip history for insurers and lenders."],
  ];
  streams.forEach(([h, d], i) => {
    const y = 1.5 + i * 1.12;
    card(s, 0.5, y, 5.6, 0.96);
    circle(s, 0.72, y + 0.24, 0.48, "₹", TURMERIC, DARK, 16);
    txt(s, h, { x: 1.4, y: y + 0.12, w: 4.5, h: 0.3, fontSize: 15, bold: true, color: DARK });
    txt(s, d, { x: 1.4, y: y + 0.45, w: 4.5, h: 0.45, fontSize: 12.5, color: MUTED });
  });
  card(s, 6.45, 1.5, 3.05, 3.3, DARK);
  txt(s, "IMPACT AND SCALE", { x: 6.7, y: 1.68, w: 2.6, h: 0.3, fontSize: 12, bold: true, color: TURMERIC, charSpacing: 2 });
  txt(s, [
    { text: "Shippers: ", options: { bold: true, color: WHITE } }, { text: "lower freight, less spoilage", options: { color: "D7E6DF", breakLine: true } },
    { text: "Transporters: ", options: { bold: true, color: WHITE } }, { text: "free to join, paid both ways", options: { color: "D7E6DF", breakLine: true } },
    { text: "New jobs: ", options: { bold: true, color: WHITE } }, { text: "café operators and route coordinators", options: { color: "D7E6DF", breakLine: true } },
    { text: "Scale: ", options: { bold: true, color: WHITE } }, { text: "pilot district, then district clusters, then a state network", options: { color: "D7E6DF" } },
  ], { x: 6.7, y: 2.05, w: 2.6, h: 2.65, fontSize: 12.5, paraSpaceAfter: 7 });
}

// ---------- 14. Roadmap ----------
{
  const s = content("Roadmap and field validation", "What we build next, what we ask");
  const tl = [["20 Nov", "Idea + working mobile prototype"], ["23 Nov - 30 Nov", "Real speech model in 2 languages"], ["1 - 8 Dec", "OR-Tools solver, test on real trips"], ["9 - 15 Dec", "IVR and SMS, transporter onboarding"], ["27 Dec", "Grand finale demo"]];
  s.addShape(pres.shapes.LINE, { x: 0.7, y: 1.72, w: 8.6, h: 0, line: { color: "B7C9C1", width: 2 } });
  tl.forEach(([d, t], i) => {
    const x = 0.5 + i * 1.9;
    circle(s, x + 0.08, 1.58, 0.28, "", i === 4 ? GREEN : TURMERIC);
    txt(s, d, { x, y: 1.98, w: 1.75, h: 0.28, fontSize: 12, bold: true, color: GREEN });
    txt(s, t, { x, y: 2.28, w: 1.75, h: 0.6, fontSize: 12.5, color: DARK });
  });
  card(s, 0.5, 3.05, 9, 1.95);
  txt(s, "Questions we take to farmers and transporters", { x: 0.75, y: 3.18, w: 8.5, h: 0.3, fontSize: 14, bold: true, color: DARK });
  const q = ["How long does finding a vehicle take today?", "How full is a trip, going and coming back?", "What happens when a transporter cancels?", "Would neighbours share, and how to split cost?", "How do transporters find return loads?", "Part-load cost vs a full trip?"];
  q.forEach((t, i) => {
    const x = 0.75 + (i % 2) * 4.3, y = 3.58 + Math.floor(i / 2) * 0.45;
    txt(s, (i + 1) + ".  " + t, { x, y, w: 4.15, h: 0.4, fontSize: 12.5, color: MUTED });
  });
}

// ---------- NEW close ----------
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addShape(pres.shapes.OVAL, { x: 7.6, y: -1.0, w: 3.2, h: 3.2, fill: { color: TURMERIC, transparency: 70 }, line: { color: TURMERIC, transparency: 70 } });
  s.addText("Full trucks. Fair prices. Both ways.", { x: 0.6, y: 0.5, w: 8.2, h: 0.8, fontFace: HEAD, fontSize: 32, bold: true, color: WHITE, margin: 0, isTextBox: true });
  const cols = [
    ["Technical strength", ["Working mobile prototype with live pooling", "Benchmarked against solo trips", "Classical vs quantum-inspired solvers", "Voice-first, offline-first, any phone"]],
    ["Entrepreneurial potential", ["Paid from the savings it creates", "Transporters earn on both legs", "Same model repeats in every district", "Creates local jobs at JanAI Cafés"]],
  ];
  cols.forEach(([h, items], i) => {
    const x = 0.6 + i * 4.45;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.55, w: 4.2, h: 2.45, fill: { color: "21423A" }, line: { color: "21423A" }, rectRadius: 0.08 });
    txt(s, h, { x: x + 0.25, y: 1.72, w: 3.7, h: 0.35, fontSize: 16, bold: true, color: TURMERIC });
    txt(s, items.map((t, k) => ({ text: t, options: { bullet: true, breakLine: k < items.length - 1 } })), { x: x + 0.25, y: 2.15, w: 3.75, h: 1.75, fontSize: 13.5, color: WHITE, paraSpaceAfter: 5 });
  });
  txt(s, "References: Tech4Bharat 2026 problem statement 5.3 (thegavshackathon.com); Agmarknet (agmarknet.gov.in); e-NAM (enam.gov.in); AI4Bharat (ai4bharat.org); Bhashini (bhashini.gov.in); Google OR-Tools (developers.google.com/optimization); OpenStreetMap (openstreetmap.org)", { x: 0.6, y: 4.2, w: 8.8, h: 0.6, fontSize: 10.5, color: "B9CEC5" });
  txt(s, "Thank you", { x: 0.6, y: 4.9, w: 8.8, h: 0.35, fontSize: 14, bold: true, color: TURMERIC });
}

pres.writeFile({ fileName: OUT }).then((f) => console.log("WROTE " + f));
