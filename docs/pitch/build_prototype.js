// SaathGaadi prototype-round deck. Screens come from the demo video (screens-prototype/),
// numbers from the Khanna demo district as the app shows them.
// Usage (from docs/pitch): NODE_PATH=node_modules node build_prototype.js [out.pptx]
const pptxgen = require("pptxgenjs");
const path = require("path");
const fs = require("fs");

const OUT = process.argv[2] || path.join(__dirname, "SaathGaadi_Prototype.pptx");
const SHOTS = path.join(__dirname, "screens-prototype");
const APPLY_THEME = process.env.APPLY_THEME; // path to the pptx skill's scripts/apply_theme.js

// The app's own palette: forest, turmeric, terra, ink on paper.
const HEX = { ink: "221F1A", forest: "1E4436", paper: "F7F4EE", turmeric: "D9A032", terra: "A8452C", sage: "5E7F6E", muted: "6F6A60", line: "E4DED2", white: "FFFFFF", pale: "C9DCD2" };
const THEME = {
  name: "SaathGaadi",
  headFontFace: "Cambria",
  bodyFontFace: "Calibri",
  colors: {
    dk1: HEX.ink, lt1: HEX.white, dk2: HEX.forest, lt2: HEX.paper,
    accent1: HEX.forest, accent2: HEX.turmeric, accent3: HEX.terra, accent4: HEX.sage, accent5: HEX.muted, accent6: HEX.line,
    hlink: HEX.forest, folHlink: HEX.terra,
  },
};

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9"; // 10 x 5.625 in
pres.title = "SaathGaadi - Tech4Bharat GAVS 2026 prototype";
pres.author = "Team Fantastic Four";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;
const INK = C.text1, FOREST = C.text2, PAPER = C.background2, WHITE = C.background1;
const TURMERIC = C.accent2, TERRA = C.accent3, SAGE = C.accent4, MUTED = C.accent5, LINE = C.accent6;

pres.defineSlideMaster({
  title: "Title dark",
  background: { color: HEX.forest },
  objects: [],
});
pres.defineSlideMaster({
  title: "Content",
  background: { color: HEX.white },
  margin: [0.5, 0.5, 0.5, 0.5],
  objects: [
    { text: { text: "SaathGaadi  ·  Team Fantastic Four  ·  Tech4Bharat GAVS 2026", options: { x: 0.5, y: 5.2, w: 7, h: 0.25, fontSize: 9, color: MUTED, margin: 0 } } },
    { placeholder: { options: { name: "kicker", type: "body", x: 0.5, y: 0.32, w: 9, h: 0.26, fontSize: 11, bold: true, color: SAGE, margin: 0, valign: "top" }, text: "" } },
    { placeholder: { options: { name: "title", type: "title", x: 0.5, y: 0.58, w: 9, h: 0.62, fontSize: 28, bold: true, color: INK, margin: 0, valign: "top", align: "left" }, text: "" } },
  ],
  slideNumber: { x: 9.0, y: 5.2, w: 0.5, h: 0.25, fontSize: 9, color: MUTED, align: "right" },
});

let section = "";
const shadow = () => ({ type: "outer", color: "000000", blur: 8, offset: 2, angle: 90, opacity: 0.14 });
function content(kicker, title, notes) {
  const s = pres.addSlide({ masterName: "Content", sectionTitle: section });
  s.addText(kicker, { placeholder: "kicker" });
  s.addText(title, { placeholder: "title" });
  if (notes) s.addNotes(notes);
  return s;
}
function txt(s, text, o) {
  s.addText(text, Object.assign({ fontSize: 14, color: INK, margin: 0, valign: "top", isTextBox: true }, o));
}
function card(s, x, y, w, h, name, fill = PAPER) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: fill }, line: { color: fill }, rectRadius: 0.1, objectName: name });
}
// A screenshot in a white frame with a soft shadow, sized from its aspect ratio.
const ASPECT = { readback: 1590 / 720, booked: 820 / 1000, price: 1590 / 1080, "driver-simran": 1590 / 880, "farmer-confirmed": 1590 / 640, "mandi-backhaul": 1590 / 1000 };
function shot(s, name, x, y, { w, h }) {
  const a = ASPECT[name];
  if (w && !h) h = w / a;
  if (h && !w) w = h * a;
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x - 0.06, y: y - 0.06, w: w + 0.12, h: h + 0.12, fill: { color: WHITE }, line: { color: LINE, width: 0.75 }, rectRadius: 0.06, shadow: shadow(), objectName: `${name} frame` });
  s.addImage({ path: path.join(SHOTS, name + ".png"), x, y, w, h, altText: `SaathGaadi app screen: ${name.replace("-", " ")}`, objectName: `${name} screen` });
  return { w, h };
}
// The motif: a route. Round stops, a square for the mandi, joined by a line, the way the app draws a trip.
function stop(s, x, y, d, label, { fill = FOREST, color = WHITE, square = false, size = 12, name } = {}) {
  s.addShape(square ? pres.shapes.ROUNDED_RECTANGLE : pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill }, line: { color: fill }, rectRadius: square ? 0.05 : undefined, objectName: name || `stop ${label}` });
  if (label !== "") s.addText(String(label), { x, y, w: d, h: d, align: "center", valign: "middle", fontSize: size, bold: true, color, margin: 0, isTextBox: true });
}
function hline(s, x, y, w, color = SAGE, dash) {
  s.addShape(pres.shapes.LINE, { x, y, w, h: 0, line: { color, width: 2, dashType: dash || "solid" } });
}
function vline(s, x, y, h, color = SAGE) {
  s.addShape(pres.shapes.LINE, { x, y, w: 0, h, line: { color, width: 2 } });
}

// ---------- 1. Title ----------
section = "Opening";
pres.addSection({ title: section });
{
  const s = pres.addSlide({ masterName: "Title dark", sectionTitle: section });
  // A little district map: villages pooling into one mandi, a dashed return load going back.
  const V = [[6.4, 1.0], [8.9, 0.9], [6.1, 2.6], [9.1, 2.3], [6.9, 4.3], [8.7, 4.5]];
  const M = [7.75, 2.75];
  // flipV turns the top-left to bottom-right diagonal into the other one.
  const seg = (x, y, line) => s.addShape(pres.shapes.LINE, { x: Math.min(x, M[0]), y: Math.min(y, M[1]), w: Math.abs(M[0] - x), h: Math.abs(M[1] - y), flipV: (x < M[0]) !== (y < M[1]), line });
  V.forEach(([x, y], i) => seg(x, y, i === 5 ? { color: TURMERIC, width: 2.25, dashType: "dash" } : { color: HEX.pale, width: 1.5, transparency: 35 }));
  for (const [x, y] of V) stop(s, x - 0.11, y - 0.11, 0.22, "", { fill: HEX.pale, name: "village" });
  stop(s, M[0] - 0.2, M[1] - 0.2, 0.4, "", { fill: TURMERIC, square: true, name: "mandi" });
  txt(s, "Khanna Grain Market", { x: M[0] + 0.32, y: M[1] + 0.02, w: 1.9, h: 0.3, fontSize: 11, color: HEX.pale });

  txt(s, "SaathGaadi", { x: 0.6, y: 1.3, w: 5.2, h: 0.9, fontFace: THEME.headFontFace, fontSize: 48, bold: true, color: WHITE });
  txt(s, "Shared trucks for farm loads, booked by voice", { x: 0.6, y: 2.2, w: 5.6, h: 0.8, fontSize: 20, color: HEX.pale });
  txt(s, [
    { text: "Problem 5.3  ", options: { bold: true, color: TURMERIC } },
    { text: "Rural freight moves half-empty, late and at high cost", options: { color: WHITE } },
  ], { x: 0.6, y: 3.25, w: 5.0, h: 0.6, fontSize: 13 });
  txt(s, "Team Fantastic Four  ·  Tech4Bharat GAVS 2026  ·  Rural FMCG and logistics", { x: 0.6, y: 4.75, w: 6, h: 0.3, fontSize: 11, color: HEX.pale });
  s.addNotes("SaathGaadi pools small farm loads from nearby villages into shared trucks. Farmers book by speaking, drivers accept with one tap or an SMS, and the mandi sees every trip.");
}

// ---------- 2. Problem ----------
{
  const s = content("THE PROBLEM", "Small loads pay the most per kilo",
    "Every number on the right is from our Khanna demo district when every booking hires its own vehicle. The bookings are simulated and the tariff is a demo tariff.");
  const rows = [
    ["One farmer, one whole tempo", "A farmer with 400 kg of cauliflower hires a full vehicle to reach the mandi."],
    ["Half full out, empty back", "The tempo runs mostly empty to the mandi and fully empty on the way home."],
    ["Apps that expect typing", "Booking tools assume reading and smartphones, so many farmers never use them."],
  ];
  rows.forEach(([h, b], i) => {
    const y = 1.5 + i * 1.15;
    stop(s, 0.5, y, 0.42, i + 1, { fill: FOREST, size: 14 });
    txt(s, h, { x: 1.1, y: y - 0.02, w: 4.0, h: 0.32, fontSize: 16, bold: true });
    txt(s, b, { x: 1.1, y: y + 0.32, w: 4.0, h: 0.6, fontSize: 13, color: MUTED });
  });
  card(s, 5.6, 1.45, 3.9, 3.45, "solo baseline");
  txt(s, "When every booking goes solo", { x: 5.9, y: 1.65, w: 3.4, h: 0.3, fontSize: 13, bold: true, color: FOREST });
  const stats = [["29%", "average truck fill, out and back"], ["564 km", "driven empty on return trips"], ["₹2.41", "transport cost per kg"]];
  stats.forEach(([n, l], i) => {
    const y = 2.05 + i * 0.9;
    txt(s, n, { x: 5.9, y, w: 1.6, h: 0.6, fontFace: THEME.headFontFace, fontSize: 30, bold: true, color: TERRA, valign: "middle" });
    txt(s, l, { x: 7.5, y, w: 1.85, h: 0.6, fontSize: 12, color: INK, valign: "middle" });
  });
}

// ---------- 3. Idea ----------
{
  const s = content("THE IDEA", "One shared trip, and three people who gain from it",
    "One booking touches three people. The farmer pays less, the driver earns more per kilometre and gets paid for the ride back, and the mandi gets a clear view of tomorrow's arrivals.");
  const cols = [
    ["Farmer", "Books by saying one sentence in Punjabi, Hindi or English", "Shares the truck with neighbours and never pays more than 95% of a solo trip"],
    ["Driver", "Gets one clear offer: payout, stops in order, fill both ways", "Earns 10% more per km and is paid for the ride back. Accepts with a tap or an SMS"],
    ["Mandi", "Sees every pooled trip for tomorrow on one map", "A ledger lists the trips still waiting for a vehicle first"],
  ];
  const w = 2.8, gap = 0.3, x0 = 0.5, y = 2.0;
  hline(s, x0 + w / 2, 1.62, 2 * (w + gap), SAGE);
  cols.forEach(([h, a, b], i) => {
    const x = x0 + i * (w + gap);
    stop(s, x + w / 2 - 0.17, 1.45, 0.34, "", { fill: i === 2 ? TURMERIC : FOREST, square: i === 2, name: `${h} stop` });
    card(s, x, y, w, 2.85, `${h} card`);
    txt(s, h, { x: x + 0.25, y: y + 0.22, w: w - 0.5, h: 0.4, fontFace: THEME.headFontFace, fontSize: 20, bold: true, color: FOREST });
    txt(s, a, { x: x + 0.25, y: y + 0.75, w: w - 0.5, h: 0.95, fontSize: 14 });
    txt(s, b, { x: x + 0.25, y: y + 1.7, w: w - 0.5, h: 1.0, fontSize: 13, color: MUTED });
  });
}

// ---------- 4. Farmer: book by voice ----------
section = "The product";
pres.addSection({ title: section });
{
  const s = content("PART 1 · FARMER", "Booking a load takes one sentence",
    "Simran Kaur from Samrala says: kal subah 4 quintal gobhi Payal se Khanna mandi bhejna hai. The app reads back the crop, quantity, pickup, drop and time, with a confidence for each, and asks only for what is missing.");
  txt(s, "“Kal subah 4 quintal gobhi Payal se Khanna mandi bhejna hai”", { x: 0.5, y: 1.4, w: 9, h: 0.4, fontSize: 15, italic: true, color: FOREST });
  const steps = [
    ["Speak", "Crop, amount, village and time, in Punjabi, Hindi or English"],
    ["Check", "The app reads it back. A wrong field is fixed with a tap"],
    ["Booked", "Pooled with neighbours on one truck, price shown upfront"],
  ];
  vline(s, 0.71, 2.2, 2.2);
  steps.forEach(([h, b], i) => {
    const y = 2.0 + i * 1.0;
    stop(s, 0.5, y, 0.42, i + 1, { fill: i === 2 ? TURMERIC : FOREST, color: i === 2 ? INK : WHITE, square: i === 2, size: 14 });
    txt(s, h, { x: 1.1, y: y - 0.02, w: 2.4, h: 0.3, fontSize: 15, bold: true });
    txt(s, b, { x: 1.1, y: y + 0.3, w: 2.4, h: 0.6, fontSize: 12, color: MUTED });
  });
  shot(s, "readback", 3.75, 2.05, { w: 5.75 });
  txt(s, "Repeat orders and a normal form are there for anyone who prefers typing", { x: 3.75, y: 4.75, w: 5.75, h: 0.3, fontSize: 11, color: MUTED });
}

// ---------- 5. Fair price ----------
{
  const s = content("PART 1 · FARMER", "Every rupee of the price is shown",
    "The driver's pay is fixed first. Return-load customers cover part of it, and the rest is split between farmers by kilograms times distance carried. A 5% service fee is added, and nobody pays more than 95% of their own solo trip.");
  shot(s, "price", 0.5, 1.4, { h: 3.6 });
  const x = 6.15, w = 3.35;
  card(s, x, 1.4, w, 1.35, "Simran's share");
  txt(s, "Simran pays", { x: x + 0.25, y: 1.55, w: w - 0.5, h: 0.3, fontSize: 12, color: MUTED });
  txt(s, [{ text: "₹328 ", options: { fontSize: 34, bold: true, color: FOREST, fontFace: THEME.headFontFace } }, { text: " not ₹1,479", options: { fontSize: 15, color: TERRA } }], { x: x + 0.25, y: 1.82, w: w - 0.5, h: 0.6, valign: "middle" });
  txt(s, "for 400 kg, 19 km from Payal", { x: x + 0.25, y: 2.4, w: w - 0.5, h: 0.28, fontSize: 12, color: MUTED });
  const rules = [
    ["Driver paid first", "₹400 + ₹28 per km, 10% over a normal hire"],
    ["Split fairly", "Farmers split what is left by kg × km"],
    ["Capped", "5% fee included, never above 95% of a solo trip"],
  ];
  rules.forEach(([h, b], i) => {
    const y = 3.0 + i * 0.7;
    stop(s, x, y + 0.04, 0.22, "", { fill: i === 2 ? TURMERIC : FOREST, name: `rule ${i + 1}` });
    txt(s, h, { x: x + 0.38, y, w: w - 0.38, h: 0.26, fontSize: 13, bold: true });
    txt(s, b, { x: x + 0.38, y: y + 0.26, w: w - 0.38, h: 0.42, fontSize: 11, color: MUTED });
  });
}

// ---------- 6. Driver ----------
{
  const s = content("PART 2 · DRIVER", "The driver sees one clear offer and accepts it",
    "Jagtar Singh drives the mini truck that carries Simran's cauliflower. The offer shows the payout, how full the truck is both ways, and every pickup in order. Accepting by tap or by replying YES to the SMS flips Simran's screen to Driver confirmed.");
  shot(s, "driver-simran", 0.5, 1.4, { w: 5.6 });
  const x = 6.45, w = 3.05;
  const facts = [["₹2,293", "payout for a 60 km round trip"], ["2,250 kg", "of 3,000 kg filled to the mandi"]];
  facts.forEach(([n, l], i) => {
    txt(s, n, { x, y: 1.4 + i * 0.72, w: 1.55, h: 0.5, fontFace: THEME.headFontFace, fontSize: 22, bold: true, color: FOREST, valign: "middle" });
    txt(s, l, { x: x + 1.6, y: 1.4 + i * 0.72, w: w - 1.6, h: 0.5, fontSize: 12, color: MUTED, valign: "middle" });
  });
  txt(s, [{ text: "Accept with a tap, or reply ", options: {} }, { text: "YES T2", options: { bold: true, fontFace: "Courier New" } }, { text: " by SMS from a basic phone", options: {} }], { x, y: 2.95, w, h: 0.55, fontSize: 13 });
  card(s, x, 3.7, w, 1.2, "farmer confirmed");
  txt(s, "Simran's screen then shows", { x: x + 0.2, y: 3.82, w: w - 0.4, h: 0.26, fontSize: 11, color: MUTED });
  txt(s, "Driver confirmed. Pickup at Payal, 5:00 AM.", { x: x + 0.2, y: 4.1, w: w - 0.4, h: 0.65, fontSize: 14, bold: true, color: FOREST });
}

// ---------- 7. Mandi ----------
{
  const s = content("PART 3 · MANDI", "The mandi sees tomorrow's trips on one map",
    "OR-Tools groups bookings into shared trips that respect truck capacity, pickup windows and mandi arrival time. A second pass fills the ride home with fertiliser and seed from the mandi's input dealers.");
  shot(s, "mandi-backhaul", 0.5, 1.4, { h: 3.6 });
  const x = 6.5, w = 3.0;
  const notes = [
    [FOREST, "solid", "Loads to the mandi", "Bookings from nearby villages grouped into 7 trucks"],
    [TURMERIC, "dash", "Return loads", "Fertiliser and seed ride back to the villages"],
    [MUTED, "sysDot", "Empty returns", "Down from 564 km to 81 km"],
  ];
  notes.forEach(([c, d, h, b], i) => {
    const y = 1.5 + i * 1.05;
    hline(s, x, y + 0.14, 0.45, c, d);
    txt(s, h, { x: x + 0.6, y, w: w - 0.6, h: 0.3, fontSize: 14, bold: true });
    txt(s, b, { x: x + 0.6, y: y + 0.32, w: w - 0.6, h: 0.6, fontSize: 12, color: MUTED });
  });
  txt(s, "Switching district to Jalandhar replans in about 2 seconds", { x, y: 4.7, w, h: 0.4, fontSize: 11, color: MUTED });
}

// ---------- 8. Results ----------
section = "Results";
pres.addSection({ title: section });
{
  const s = content("RESULTS · KHANNA DEMO DISTRICT", "72% fewer trucks, and no late pickups",
    "Same bookings, planned two ways: everyone solo, or pooled by SaathGaadi. In the Jalandhar demo district the pattern holds: 23 trips become 6 and cost per kg falls from ₹2.35 to ₹1.13. Bookings are simulated and the tariff is a demo tariff.");
  const cards = [
    ["Trips needed", "25", "7", "−72%"],
    ["Cost per kg", "₹2.41", "₹1.12", "−53%"],
    ["Empty return km", "564", "81", "−86%"],
    ["Truck fill, out and back", "29%", "54%", "+25 pts"],
  ];
  const w = 2.07, gap = 0.24;
  cards.forEach(([label, before, after, change], i) => {
    const x = 0.5 + i * (w + gap), y = 1.5;
    card(s, x, y, w, 2.75, `${label} card`);
    txt(s, label, { x: x + 0.2, y: y + 0.2, w: w - 0.4, h: 0.5, fontSize: 13, bold: true, color: FOREST });
    txt(s, after, { x: x + 0.2, y: y + 0.75, w: w - 0.4, h: 0.8, fontFace: THEME.headFontFace, fontSize: 40, bold: true, color: FOREST, valign: "middle" });
    txt(s, [{ text: "solo ", options: { color: MUTED } }, { text: before, options: { color: TERRA, strike: "sngStrike" } }], { x: x + 0.2, y: y + 1.6, w: w - 0.4, h: 0.35, fontSize: 14 });
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x + 0.2, y: y + 2.1, w: 1.05, h: 0.38, fill: { color: WHITE }, line: { color: LINE, width: 0.75 }, rectRadius: 0.08, objectName: `${label} change` });
    txt(s, change, { x: x + 0.2, y: y + 2.1, w: 1.05, h: 0.38, fontSize: 13, bold: true, color: FOREST, align: "center", valign: "middle" });
  });
  txt(s, "Total vehicle km 1,128 → 509  ·  Late pickups 0  ·  Simulated bookings on real village locations, demo tariff", { x: 0.5, y: 4.5, w: 9, h: 0.3, fontSize: 11, color: MUTED });
}

// ---------- 9. How it works ----------
section = "How it is built";
pres.addSection({ title: section });
{
  const s = content("HOW IT WORKS", "From one spoken sentence to a confirmed pickup",
    "Each stop on this line is a module in the repo. Voice, SMS and the form all end up as the same booking, so the planner never cares how a farmer booked.");
  const stops = [
    ["Voice, SMS or form", "Whisper on our own server turns speech into text"],
    ["Language parser", "Punjabi, Hindi, English; bori, quintal, village spellings"],
    ["Pooling planner", "OR-Tools VRP: capacity, pickup windows, arrival time"],
    ["Return loads", "Second pass adds input-dealer goods to the ride home"],
    ["Fair price", "Driver pay first, split by kg × km, 95% cap"],
    ["Driver confirms", "Tap or SMS YES, farmer sees Driver confirmed"],
  ];
  const n = stops.length, x0 = 0.5, w = 9, step = w / n, y = 1.9;
  hline(s, x0 + step / 2, y + 0.21, step * (n - 1), SAGE);
  stops.forEach(([h, b], i) => {
    const cx = x0 + step * i + step / 2;
    const last = i === n - 1;
    stop(s, cx - 0.21, y, 0.42, i + 1, { fill: last ? TURMERIC : FOREST, color: last ? INK : WHITE, square: last, size: 14 });
    txt(s, h, { x: cx - step / 2 + 0.06, y: y + 0.65, w: step - 0.12, h: 0.55, fontSize: 13, bold: true, align: "center" });
    txt(s, b, { x: cx - step / 2 + 0.06, y: y + 1.2, w: step - 0.12, h: 1.2, fontSize: 11, color: MUTED, align: "center" });
  });
  card(s, 0.5, 4.2, 9, 0.62, "offline note");
  txt(s, [{ text: "No network?  ", options: { bold: true, color: FOREST } }, { text: "A smaller planner runs on the phone and keeps booking working until the server is back.", options: {} }], { x: 0.75, y: 4.2, w: 8.5, h: 0.62, fontSize: 13, valign: "middle" });
}

// ---------- 10. Tech stack ----------
{
  const s = content("TECH STACK", "Small, open tools that run cheaply",
    "No public dataset of farm-gate part loads exists, so we built two demo districts, Khanna and Jalandhar, from real village locations with simulated bookings and a simple tariff.");
  const cells = [
    ["Backend", "Python, FastAPI, SQLite"],
    ["Routing", "Google OR-Tools; simulated annealing and a QUBO model to compare"],
    ["Language", "Rule-based parser for native and Roman script, local units"],
    ["Speech", "faster-whisper on our own server, so audio stays with us"],
    ["SMS", "Twilio offers with YES / NO replies, tested in sandbox"],
    ["App", "Installable HTML, CSS and JS with Gurmukhi and Devanagari fonts"],
  ];
  const w = 2.85, h = 1.35, gx = 0.225, gy = 0.25;
  cells.forEach(([t, b], i) => {
    const x = 0.5 + (i % 3) * (w + gx), y = 1.45 + Math.floor(i / 3) * (h + gy);
    card(s, x, y, w, h, `${t} card`);
    stop(s, x + 0.22, y + 0.26, 0.16, "", { fill: i === 1 ? TURMERIC : FOREST, name: `${t} dot` });
    txt(s, t, { x: x + 0.5, y: y + 0.18, w: w - 0.7, h: 0.32, fontSize: 15, bold: true, color: FOREST });
    txt(s, b, { x: x + 0.22, y: y + 0.58, w: w - 0.44, h: 0.7, fontSize: 12 });
  });
  txt(s, "Data: two demo districts built from real village locations, with simulated bookings and a demo tariff", { x: 0.5, y: 4.7, w: 9, h: 0.3, fontSize: 11, color: MUTED });
}

// ---------- 11. Business ----------
section = "Scale";
pres.addSection({ title: section });
{
  const s = content("BUSINESS MODEL", "A 5% fee, well below what farmers save",
    "Revenue comes from a 5% fee on each shared trip and from input dealers who need reliable delivery into villages. We grow one mandi at a time through FPOs, input dealers and commission agents who already know the farmers.");
  card(s, 0.5, 1.45, 4.2, 3.45, "revenue");
  txt(s, "Who pays, and why they stay", { x: 0.75, y: 1.65, w: 3.7, h: 0.3, fontSize: 14, bold: true, color: FOREST });
  const rev = [
    ["Farmers", "5% fee inside a share that is still far below a solo trip"],
    ["Input dealers", "Pay for return-leg delivery of fertiliser and seed"],
    ["Drivers", "More per km and a paid ride home, so they keep coming back"],
  ];
  rev.forEach(([h, b], i) => {
    const y = 2.15 + i * 0.88;
    txt(s, h, { x: 0.75, y, w: 3.7, h: 0.28, fontSize: 13, bold: true });
    txt(s, b, { x: 0.75, y: y + 0.28, w: 3.7, h: 0.5, fontSize: 12, color: MUTED });
  });
  txt(s, "How it grows", { x: 5.1, y: 1.5, w: 4.4, h: 0.3, fontSize: 14, bold: true, color: FOREST });
  const grow = [
    ["Pilot", "One FPO and one transporter group at Khanna mandi"],
    ["Mandi by mandi", "Onboard through FPOs, input dealers and commission agents"],
    ["Any district", "The planner is not tied to a map: Jalandhar loads in ~2 s"],
  ];
  vline(s, 5.31, 2.1, 2.0);
  grow.forEach(([h, b], i) => {
    const y = 1.95 + i * 0.95;
    const last = i === 2;
    stop(s, 5.1, y, 0.42, i + 1, { fill: last ? TURMERIC : FOREST, color: last ? INK : WHITE, square: last, size: 14 });
    txt(s, h, { x: 5.7, y: y - 0.02, w: 3.8, h: 0.3, fontSize: 13, bold: true });
    txt(s, b, { x: 5.7, y: y + 0.28, w: 3.8, h: 0.5, fontSize: 12, color: MUTED });
  });
}

// ---------- 12. Before launch ----------
{
  const s = content("ROAD TO A REAL LAUNCH", "What we would add before real farmers rely on it",
    "The prototype runs on simulated bookings. These five pieces are what a live pilot needs for compliance, trust and accuracy.");
  const items = [
    ["DLT registration", "SMS templates registered so offers reach drivers"],
    ["DPDP Act", "Consent, and deletion of a farmer's data on request"],
    ["Held payments", "Money released only after an OTP-confirmed pickup"],
    ["Verified fleet", "Driver and vehicle documents checked before offers"],
    ["Real phone audio", "Speech models tuned on village calls, not studio audio"],
  ];
  const w = 1.66, gap = 0.17;
  hline(s, 0.5 + w / 2, 1.71, 4 * (w + gap), SAGE);
  items.forEach(([h, b], i) => {
    const x = 0.5 + i * (w + gap);
    stop(s, x + w / 2 - 0.21, 1.5, 0.42, i + 1, { fill: FOREST, size: 14 });
    card(s, x, 2.2, w, 2.1, `${h} card`);
    txt(s, h, { x: x + 0.15, y: 2.38, w: w - 0.3, h: 0.6, fontSize: 14, bold: true, color: FOREST });
    txt(s, b, { x: x + 0.15, y: 3.0, w: w - 0.3, h: 1.5, fontSize: 12 });
  });
}

// ---------- 13. Close ----------
section = "Close";
pres.addSection({ title: section });
{
  const s = pres.addSlide({ masterName: "Title dark", sectionTitle: section });
  txt(s, "One truck, many farmers, a fair share each", { x: 0.6, y: 1.35, w: 8.8, h: 0.9, fontFace: THEME.headFontFace, fontSize: 32, bold: true, color: WHITE });
  txt(s, "SaathGaadi turns 25 half-empty solo trips into 7 shared ones, and Simran pays ₹328 instead of ₹1,479.", { x: 0.6, y: 2.3, w: 7.8, h: 0.7, fontSize: 16, color: HEX.pale });
  const xs = [0.6, 2.1, 3.6];
  hline(s, 0.81, 3.71, 3.0, HEX.pale);
  xs.forEach((x, i) => stop(s, x, 3.5, 0.42, "", { fill: i === 2 ? TURMERIC : HEX.pale, square: i === 2, name: `close stop ${i + 1}` }));
  [["Live app", "saathgaadi-web.vercel.app"], ["Demo video", "youtu.be/0l-gJK6haks"], ["Code", "github.com/TanishqSinghAnand/saathgaadi"]].forEach(([k, v], i) =>
    txt(s, [{ text: k, options: { bold: true, color: TURMERIC } }], { x: 0.6, y: 4.08 + i * 0.32, w: 1.3, h: 0.3, fontSize: 13 }) ||
    txt(s, [{ text: v, options: { color: WHITE, hyperlink: { url: "https://" + v } } }], { x: 1.9, y: 4.08 + i * 0.32, w: 6, h: 0.3, fontSize: 13 }));
  txt(s, "Team Fantastic Four  ·  Tech4Bharat GAVS 2026", { x: 6.4, y: 5.1, w: 3.1, h: 0.25, fontSize: 10, color: HEX.pale, align: "right" });
  s.addNotes("Thank you. The code is public on GitHub and the demo video walks through the farmer, driver and mandi screens end to end.");
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  if (APPLY_THEME) await require(APPLY_THEME).applyTheme(OUT, THEME);
  console.log("Wrote", OUT);
})();
