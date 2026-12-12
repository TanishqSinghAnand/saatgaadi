// SaathGaadi grand-finale deck. Every number comes from deck_data.json (made by deck_data.py from the backend).
// Usage: node build_finale.js [out.pptx]
const pptxgen = require("pptxgenjs");
const fs = require("fs");
const path = require("path");

const D = JSON.parse(fs.readFileSync(path.join(__dirname, "deck_data.json"), "utf8"));
const SHOTS = path.join(__dirname, "screens-finale");
const OUT = process.argv[2] || path.join(__dirname, "SaathGaadi_Finale.pptx");

const DARK = "16302B", GREEN = "2E6B57", TINT = "EAF2EE", TURMERIC = "E9A23B", BRICK = "C0553A", BRICK_TINT = "FBEDE8";
const TEXT = "1D2A26", MUTED = "5B6B66", WHITE = "FFFFFF", PALE = "D7E6DF", HEAD = "Cambria", BODY = "Calibri";
const RS = (n) => "₹" + Math.round(n).toLocaleString("en-IN");
const B = D.bench.solvers;

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9"; // 10 x 5.625
pres.title = "SaathGaadi - Tech4Bharat 2026 Grand Finale";
pres.theme = { headFontFace: HEAD, bodyFontFace: BODY };
pres.defineSlideMaster({
  title: "CONTENT", background: { color: WHITE },
  objects: [
    { text: { text: "SaathGaadi  |  Team Fantastic Four  |  Tech4Bharat 2026 Grand Finale", options: { x: 0.5, y: 5.22, w: 7, h: 0.28, fontFace: BODY, fontSize: 10, color: MUTED, margin: 0 } } },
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
function card(s, x, y, w, h, fill = TINT) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: fill }, line: { color: fill }, rectRadius: 0.08, shadow: shadow() });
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
function box(s, x, y, w, h, t, fill, color, size = 12) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: fill }, line: { color: fill }, rectRadius: 0.06 });
  s.addText(t, { x, y, w, h, align: "center", valign: "middle", fontFace: BODY, fontSize: size, bold: true, color, margin: 3, isTextBox: true });
}

// ---------- 1. Title ----------
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addShape(pres.shapes.OVAL, { x: 6.6, y: -1.2, w: 5, h: 5, fill: { color: GREEN, transparency: 55 }, line: { color: GREEN, transparency: 55 } });
  s.addShape(pres.shapes.OVAL, { x: 7.9, y: 2.9, w: 3.2, h: 3.2, fill: { color: TURMERIC, transparency: 70 }, line: { color: TURMERIC, transparency: 70 } });
  txt(s, "TECH4BHARAT  |  GAVS HACKATHON 2026  |  GRAND FINALE", { x: 0.6, y: 0.75, w: 7.5, h: 0.3, fontSize: 12, bold: true, color: TURMERIC, charSpacing: 2 });
  s.addText("SaathGaadi", { x: 0.6, y: 1.25, w: 7, h: 1.0, fontFace: HEAD, fontSize: 54, bold: true, color: WHITE, margin: 0, isTextBox: true });
  txt(s, "Shared loads for rural freight, full both ways", { x: 0.6, y: 2.3, w: 7, h: 0.5, fontSize: 22, color: PALE });
  txt(s, [
    { text: "Problem statement: ", options: { bold: true, color: TURMERIC } }, { text: "5.3 Rural freight moves half-empty, late and at high cost", options: { color: WHITE, breakLine: true } },
    { text: "Track: ", options: { bold: true, color: TURMERIC } }, { text: "Applied AI Systems", options: { color: WHITE, breakLine: true } },
    { text: "Team: ", options: { bold: true, color: TURMERIC } }, { text: "Fantastic Four", options: { color: WHITE, breakLine: true } },
    { text: "Now: ", options: { bold: true, color: TURMERIC } }, { text: "a working prototype with voice AI, OR-Tools pooling and SMS", options: { color: WHITE } },
  ], { x: 0.6, y: 3.2, w: 7.6, h: 1.7, fontSize: 14, paraSpaceAfter: 4 });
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
  [["High freight per unit", "Farmers and small units pay for empty space on every trip."],
   ["Produce spoils while it waits", "Tomatoes, greens and milk lose value every hour a vehicle is late."],
   ["Empty trips back", "The empty return leg eats into a 1 to 2 vehicle owner's margin."]].forEach(([h, d], i) => {
    const x = 0.5 + i * 3.05;
    txt(s, h, { x, y: 3.5, w: 2.85, h: 0.35, fontSize: 15, bold: true, color: DARK });
    txt(s, d, { x, y: 3.88, w: 2.85, h: 0.9, fontSize: 13, color: MUTED });
  });
}

// ---------- 3. Who + insight ----------
{
  const s = content("Who lives with this", "Four groups lose on the same trip");
  [["Farmers", "Pay full-trip rates for part loads; produce spoils while waiting."],
   ["Small units", "Wait on raw material; every late delivery stops work."],
   ["Tempo and pickup owners", "1 or 2 vehicles, loads found by word of mouth, empty way back."],
   ["FPOs, traders, input dealers", "Move goods the other way and could fill the return leg."]].forEach(([h, d], i) => {
    const x = 0.5 + (i % 2) * 2.75, y = 1.5 + Math.floor(i / 2) * 1.75;
    card(s, x, y, 2.6, 1.55);
    txt(s, h, { x: x + 0.2, y: y + 0.18, w: 2.2, h: 0.55, fontSize: 14.5, bold: true, color: DARK });
    txt(s, d, { x: x + 0.2, y: y + 0.72, w: 2.2, h: 0.78, fontSize: 12.5, color: MUTED });
  });
  card(s, 6.15, 1.5, 3.35, 3.3, DARK);
  txt(s, "OUR INSIGHT", { x: 6.4, y: 1.7, w: 2.9, h: 0.3, fontSize: 12, bold: true, color: TURMERIC, charSpacing: 2 });
  txt(s, "The empty way back is hidden inside every fare.", { x: 6.4, y: 2.05, w: 2.9, h: 1.1, fontFace: HEAD, fontSize: 20, bold: true, color: WHITE });
  txt(s, "Transporters charge for the return trip they expect to drive empty. Fill that leg and fares drop for shippers while transporters earn more per km.", { x: 6.4, y: 3.2, w: 2.9, h: 1.5, fontSize: 12.5, color: PALE });
}

// ---------- 4. What we built ----------
{
  const s = content("Prototype round", "What we built since round 1");
  const items = [
    ["Voice in 4 languages", "Offline Whisper speech models; Hindi, Punjabi, Kannada, English, in native or Latin script."],
    ["OR-Tools pooling", "Real vehicles from home villages, capacity, pickup windows, perishables first, return loads."],
    ["4-solver benchmark", `Heuristic, OR-Tools, simulated annealing and a quantum-inspired QUBO, on ${D.bench.districts} random districts.`],
    ["Fair price engine", "Load x distance split, capped at 95% of a solo trip; transporters paid 10% more per km."],
    ["SMS through Twilio", "Book, confirm, offer and accept by plain SMS; tested against Twilio's API."],
    ["Mobile app, 2 districts", `Kolar (Karnataka) and Khanna (Punjab) demo districts; ${D.tests} automated tests.`],
  ];
  items.forEach(([h, d], i) => {
    const x = 0.5 + (i % 3) * 3.05, y = 1.45 + Math.floor(i / 3) * 1.8;
    card(s, x, y, 2.85, 1.6, i === 2 ? DARK : TINT);
    const dark = i === 2;
    circle(s, x + 0.2, y + 0.2, 0.42, "✓", dark ? TURMERIC : GREEN, dark ? DARK : WHITE, 14);
    txt(s, h, { x: x + 0.75, y: y + 0.25, w: 1.95, h: 0.5, fontSize: 14, bold: true, color: dark ? WHITE : DARK });
    txt(s, d, { x: x + 0.2, y: y + 0.78, w: 2.5, h: 0.78, fontSize: 12, color: dark ? PALE : MUTED });
  });
}

// ---------- 5. Live product ----------
{
  const s = content("Working prototype", "The SaathGaadi app, live on the backend");
  const shots = [["book", "Farmer books by voice", "Punjabi voice note to a booking"], ["trip", "Shared trip, fair price", "Real pickup times from OR-Tools"],
                 ["offers", "Transporter decides", "Paid both ways; return loads"], ["pool", "Pooling vs solo trips", "Live results, Khanna district"]];
  const PH = 2.88, PW = PH * 390 / 844, BZ = 0.06, GAP = (9 - 4 * (PW + 2 * BZ)) / 3;
  shots.forEach(([f, h, d], i) => {
    const x = 0.5 + i * (PW + 2 * BZ + GAP), y = 1.35;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w: PW + 2 * BZ, h: PH + 2 * BZ, fill: { color: "0E1F1B" }, line: { color: "0E1F1B" }, rectRadius: 0.12, shadow: shadow() });
    s.addImage({ path: path.join(SHOTS, f + ".png"), x: x + BZ, y: y + BZ, w: PW, h: PH, altText: h });
    txt(s, h, { x: x - 0.25, y: y + PH + 0.2, w: PW + 2 * BZ + 0.5, h: 0.28, fontSize: 12.5, bold: true, color: DARK, align: "center" });
    txt(s, d, { x: x - 0.25, y: y + PH + 0.47, w: PW + 2 * BZ + 0.5, h: 0.4, fontSize: 10.5, color: MUTED, align: "center" });
  });
}

// ---------- 6. End-to-end flow ----------
{
  const s = content("How a booking flows", "From a voice note to a confirmed truck");
  const steps = [["Voice note, call or SMS", "Any phone, any of 4 languages"], ["Speech to text", "Whisper, offline, with this district's village names as hints"],
                 ["Booking parser", "Goods, quantity, village, time; asks back what is missing"], ["Read-back, \"haanji\"", "Nothing is booked without a yes"],
                 ["OR-Tools pooling", "Shared trips inside pickup windows, return loads added"], ["Offer by SMS", "Driver replies YES T4 or NO T4; NO goes to the next"],
                 ["Confirmed by SMS", "Vehicle, pickup time and price to every shipper"]];
  const w = 1.18, gap = 0.12;
  steps.forEach(([h, d], i) => {
    const x = 0.5 + i * (w + gap), y = 1.55;
    card(s, x, y, w, 2.45, i === 4 ? DARK : TINT);
    circle(s, x + 0.38, y + 0.15, 0.42, i + 1, i === 4 ? TURMERIC : GREEN, i === 4 ? DARK : WHITE, 13);
    txt(s, h, { x: x + 0.1, y: y + 0.7, w: w - 0.2, h: 0.62, fontSize: 12.5, bold: true, color: i === 4 ? WHITE : DARK, align: "center" });
    txt(s, d, { x: x + 0.1, y: y + 1.34, w: w - 0.2, h: 1.05, fontSize: 10.5, color: i === 4 ? PALE : MUTED, align: "center" });
    if (i < steps.length - 1) arrow(s, x + w + 0.005, y + 1.22, x + w + gap - 0.005, y + 1.22);
  });
  txt(s, "Transporters who skip or cancel are replaced automatically; shippers are told by SMS. A JanAI Café operator handles anything the phone flow cannot.", { x: 0.5, y: 4.25, w: 9, h: 0.6, fontSize: 13, italic: true, color: GREEN });
}

// ---------- 7. Voice AI ----------
{
  const s = content("Applied AI: voice", "Speech AI that understands rural bookings");
  card(s, 0.5, 1.45, 4.35, 3.45);
  txt(s, "How it works", { x: 0.75, y: 1.6, w: 3.9, h: 0.3, fontSize: 15, bold: true, color: DARK });
  txt(s, [
    { text: "Two offline models: ", options: { bold: true } }, { text: "Whisper large-v3-turbo picks the language and handles Punjabi, Kannada and English; a Whisper model fine-tuned on Indian Hindi handles Hindi.", options: { breakLine: true } },
    { text: "Vocabulary hints: ", options: { bold: true } }, { text: "each note is decoded with the district's village names, crops and units in the caller's script.", options: { breakLine: true } },
    { text: "Booking parser: ", options: { bold: true } }, { text: "number words (vih = 20, ippattu aidu = 25), units (bori, mann, quintal, crate), fuzzy and transliterated village names.", options: { breakLine: true } },
    { text: "Language remembered ", options: { bold: true } }, { text: "per caller, so detection runs only once.", options: {} },
  ], { x: 0.75, y: 1.98, w: 3.9, h: 2.85, fontSize: 12, color: TEXT, paraSpaceAfter: 5 });
  const ex = [["Kall savere 12 bori aloo Doraha ton mandi", "Potato, 600 kg, Doraha, tomorrow 5-7 AM"],
              ["ਕੱਲ੍ਹ 15 ਕੁਇੰਟਲ ਕਣਕ ਸਮਰਾਲੇ ਤੋਂ", "Wheat, 1,500 kg, Samrala (Gurmukhi)"],
              ["कल सुबह 5 क्विंटल आलू समराला से", "Potato, 500 kg, Samrala (Devanagari)"],
              ["Naale beligge 20 crate tomato Malur inda", "Tomato, 500 kg, Malur (Kannada-English)"]];
  txt(s, "What it understands", { x: 5.15, y: 1.45, w: 4.3, h: 0.3, fontSize: 15, bold: true, color: DARK });
  ex.forEach(([said, got], i) => {
    const y = 1.85 + i * 0.66;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 5.15, y, w: 4.35, h: 0.56, fill: { color: i % 2 ? WHITE : TINT }, line: { color: "C9D8D1" }, rectRadius: 0.06 });
    txt(s, `“${said}”`, { x: 5.28, y: y + 0.05, w: 4.1, h: 0.25, fontSize: 11.5, color: DARK, bold: true });
    txt(s, "→ " + got, { x: 5.28, y: y + 0.29, w: 4.1, h: 0.25, fontSize: 11, color: GREEN });
  });
  txt(s, `Measured: a ${D.speech.audio_seconds} s voice note is transcribed in about ${D.speech.seconds} s on a laptop CPU; a GPU server brings this under 1 s.`, { x: 5.15, y: 4.55, w: 4.35, h: 0.45, fontSize: 11, italic: true, color: MUTED });
}

// ---------- 8. Pooling optimiser ----------
{
  const s = content("Applied AI: optimisation", "A pooling plan that respects real constraints");
  const rules = [["Real vehicles", "Each trip starts and ends at the owner's village; the empty drive counts."],
                 ["Capacity", "Mini truck 750 kg to 3,000 kg truck; never overloaded."],
                 ["Pickup windows", "Every pickup inside its window, at the mandi within an hour of it closing."],
                 ["Perishables first", "Milk, greens and tomatoes are picked up as late as possible."],
                 ["Return loads", "A second pass fills each vehicle's way home with fertiliser, seed and feed."],
                 ["Fair re-offers", "Each trip keeps a queue of the next-best vehicles if a driver says no."]];
  rules.forEach(([h, d], i) => {
    const x = 0.5 + (i % 2) * 2.9, y = 1.45 + Math.floor(i / 2) * 1.15;
    circle(s, x, y + 0.03, 0.4, i + 1, TURMERIC, DARK, 13);
    txt(s, h, { x: x + 0.52, y, w: 2.25, h: 0.3, fontSize: 14, bold: true, color: DARK });
    txt(s, d, { x: x + 0.52, y: y + 0.32, w: 2.25, h: 0.75, fontSize: 11.5, color: MUTED });
  });
  const k = D.demo.khanna.ortools;
  card(s, 6.45, 1.45, 3.05, 3.4, DARK);
  txt(s, "KHANNA DEMO, OR-TOOLS", { x: 6.7, y: 1.62, w: 2.6, h: 0.3, fontSize: 11, bold: true, color: TURMERIC, charSpacing: 1 });
  txt(s, `${k.solo_trips} → ${k.trips}`, { x: 6.7, y: 1.98, w: 2.6, h: 0.7, fontFace: HEAD, fontSize: 36, bold: true, color: WHITE });
  txt(s, "trips: solo vs pooled", { x: 6.7, y: 2.68, w: 2.6, h: 0.3, fontSize: 12, color: PALE });
  txt(s, [
    { text: `₹${k.cost_per_kg.toFixed(2)} vs ₹${k.solo_cost_per_kg.toFixed(2)} `, options: { bold: true, color: WHITE } }, { text: "per kg", options: { color: PALE, breakLine: true } },
    { text: `${k.km} vs ${k.solo_km} `, options: { bold: true, color: WHITE } }, { text: "vehicle km", options: { color: PALE, breakLine: true } },
    { text: `${k.late} `, options: { bold: true, color: WHITE } }, { text: "late pickups", options: { color: PALE } },
  ], { x: 6.7, y: 3.15, w: 2.6, h: 1.5, fontSize: 13, paraSpaceAfter: 6 });
}

// ---------- 9. Benchmark ----------
{
  const s = content("Measured performance", `4 solvers, ${D.bench.districts} random districts`);
  const names = ["App heuristic (round 1)", "OR-Tools", "Simulated annealing", "QUBO (quantum-inspired)"];
  const keys = ["heuristic", "ortools", "annealing", "qubo"];
  s.addChart(pres.charts.BAR, [
    { name: "Cost per kg, % lower", labels: names, values: keys.map((k) => B[k].cost_cut) },
    { name: "Vehicle km, % lower", labels: names, values: keys.map((k) => B[k].km_cut) },
  ], {
    x: 0.4, y: 1.35, w: 5.4, h: 3.55, barDir: "bar", barGrouping: "clustered", chartColors: [GREEN, TURMERIC],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", dataLabelFontSize: 10, dataLabelColor: TEXT,
    dataLabelFontFace: "+mn-lt", catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", legendFontFace: "+mn-lt",
    catAxisLabelColor: TEXT, catAxisLabelFontSize: 10.5, valAxisHidden: true, valAxisMaxVal: 70, valAxisMinVal: 0,
    valGridLine: { style: "none" }, catGridLine: { style: "none" }, showLegend: true, legendPos: "b", legendFontSize: 10.5, catAxisOrientation: "maxMin",
  });
  const H = (t) => ({ text: t, options: { bold: true, color: WHITE, fill: { color: DARK }, fontSize: 11, align: "center" } });
  const C = (t, o = {}) => ({ text: String(t), options: Object.assign({ fontSize: 11, color: TEXT, align: "center" }, o) });
  const bad = { color: BRICK, bold: true }, good = { color: GREEN, bold: true };
  const rows = [[H(""), H("Heur."), H("OR-Tools"), H("SA"), H("QUBO")],
    [C("Late trips", { align: "left" }), C(B.heuristic.late, bad), C(B.ortools.late, good), C(B.annealing.late, good), C(B.qubo.late, good)],
    [C("Vehicle booked twice", { align: "left" }), C(B.heuristic.clashes, bad), C(B.ortools.clashes, good), C(B.annealing.clashes, good), C(B.qubo.clashes, good)],
    [C("Fill rate out + back", { align: "left" }), C(B.heuristic.fill.toFixed(1) + "%"), C(B.ortools.fill.toFixed(1) + "%"), C(B.annealing.fill.toFixed(1) + "%"), C(B.qubo.fill.toFixed(1) + "%")],
    [C("Price-cap subsidy", { align: "left" }), C(B.heuristic.subsidy_pct.toFixed(1) + "%"), C(B.ortools.subsidy_pct.toFixed(1) + "%"), C(B.annealing.subsidy_pct.toFixed(1) + "%"), C(B.qubo.subsidy_pct.toFixed(1) + "%")]];
  s.addTable(rows, { x: 5.95, y: 1.45, w: 3.55, colW: [1.35, 0.5, 0.65, 0.45, 0.6], fontFace: BODY, rowH: 0.36, valign: "middle", border: { type: "solid", pt: 0.5, color: "C9D8D1" }, fill: { color: WHITE }, margin: 0.03 });
  txt(s, `Solo-trip fill rate: ${B.ortools.solo_fill}%. The round-1 heuristic looked cheap only by breaking rules: ${B.heuristic.late} late trips and ${B.heuristic.clashes} double bookings. OR-Tools keeps every trip on time and is cheapest.`, { x: 5.95, y: 3.4, w: 3.55, h: 1.5, fontSize: 11.5, color: MUTED });
}

// ---------- 10. Quantum-inspired ----------
{
  const s = content("Quantum-inspired", "Load pooling written as a QUBO");
  card(s, 0.5, 1.45, 5.0, 3.45);
  txt(s, "One binary variable per (load, vehicle). Minimise:", { x: 0.75, y: 1.6, w: 4.6, h: 0.3, fontSize: 13.5, bold: true, color: DARK });
  const terms = [["− savings", "Clarke-Wright km saved when two loads share a trip"], ["+ deadhead", "share of the drive from the owner's village"],
                 ["+ one vehicle each", "every load on exactly one vehicle (penalty)"], ["+ window clash", "loads that cannot share a pickup window (penalty)"],
                 ["+ capacity", "exact, using binary slack variables (penalty)"]];
  terms.forEach(([a, b], i) => {
    const y = 2.02 + i * 0.5;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.75, y, w: 1.55, h: 0.38, fill: { color: i === 0 ? GREEN : WHITE }, line: { color: "C9D8D1" }, rectRadius: 0.05 });
    txt(s, a, { x: 0.8, y: y + 0.08, w: 1.45, h: 0.25, fontSize: 11.5, bold: true, color: i === 0 ? WHITE : DARK, align: "center" });
    txt(s, b, { x: 2.45, y: y + 0.08, w: 2.95, h: 0.3, fontSize: 11.5, color: TEXT });
  });
  txt(s, `Kolar morning: ${D.qubo.variables} binary variables, ${D.qubo.quadratic_terms} couplings.`, { x: 0.75, y: 4.55, w: 4.6, h: 0.3, fontSize: 11, italic: true, color: MUTED });
  const stats = [[`${B.qubo.cost_cut}%`, "cheaper per kg than solo trips", `OR-Tools: ${B.ortools.cost_cut}%`],
                 [`₹${D.demo.kolar.qubo.cost_per_kg.toFixed(2)}`, "per kg on Kolar, same as OR-Tools", "and 0 late trips"],
                 ["Exact", "annealer energy = QUBO matrix energy", "checked by automated test"]];
  stats.forEach(([n, l, b], i) => {
    const y = 1.45 + i * 1.18;
    card(s, 5.8, y, 3.7, 1.02, i === 0 ? DARK : TINT);
    txt(s, n, { x: 6.0, y: y + 0.12, w: 1.35, h: 0.6, fontFace: HEAD, fontSize: 24, bold: true, color: i === 0 ? TURMERIC : GREEN });
    txt(s, l, { x: 7.35, y: y + 0.16, w: 2.05, h: 0.45, fontSize: 12, bold: true, color: i === 0 ? WHITE : DARK });
    txt(s, b, { x: 7.35, y: y + 0.62, w: 2.05, h: 0.3, fontSize: 11, color: i === 0 ? PALE : MUTED });
  });
}

// ---------- 11. Fair pricing ----------
{
  const t = D.price_trip;
  const s = content("Fair, visible pricing", "Every shipper sees how their share was set");
  const hdr = (x) => ({ text: x, options: { bold: true, color: WHITE, fill: { color: DARK }, fontSize: 12 } });
  const c = (x, o = {}) => ({ text: x, options: Object.assign({ fontSize: 12, color: TEXT }, o) });
  const rows = [[hdr("Shipper"), hdr("Load"), hdr("Km"), hdr("Share"), hdr("Pays"), hdr("Solo trip"), hdr("Saves")]];
  t.shares.forEach((r) => rows.push([c(`${r.shipper}, ${r.goods.toLowerCase()}`), c(`${r.kg} kg`), c(String(r.km)), c(`${r.share}%`), c(RS(r.pays)), c(RS(r.solo)), c(RS(r.saves), { bold: true, color: GREEN })]));
  s.addTable(rows, { x: 0.5, y: 1.45, w: 6.05, colW: [1.75, 0.7, 0.45, 0.6, 0.8, 0.9, 0.85], fontFace: BODY, border: { type: "solid", pt: 0.5, color: "C9D8D1" }, fill: { color: WHITE }, rowH: 0.38, valign: "middle", margin: 0.04 });
  const ty = 1.45 + 0.38 * rows.length + 0.12;
  txt(s, `Real OR-Tools trip ${t.id}, ${t.district}. Round trip pays the driver ${RS(t.fare)}; return loads (${t.back_goods.map((g) => g.toLowerCase()).join(", ")}) cover ${RS(t.earn_back)}; the rest is split by load x distance, capped at 95% of each shipper's solo trip, plus a 5% fee.`, { x: 0.5, y: ty, w: 6.05, h: 0.85, fontSize: 11, color: MUTED });
  txt(s, "Every shipper pays less than a solo trip; the transporter earns 10% more per km.", { x: 0.5, y: ty + 0.9, w: 6.05, h: 0.5, fontSize: 14, bold: true, color: GREEN });
  card(s, 6.85, 1.45, 2.65, 3.4, DARK);
  txt(s, "Transporter", { x: 7.1, y: 1.65, w: 2.2, h: 0.3, fontSize: 13, bold: true, color: TURMERIC });
  txt(s, "Full both ways", { x: 7.1, y: 2.0, w: 2.2, h: 0.5, fontFace: HEAD, fontSize: 20, bold: true, color: WHITE });
  txt(s, `${t.vehicle.owner}'s ${t.vehicle.type.toLowerCase()} (${t.vehicle.cap} kg) carries ${t.out_kg} kg to the mandi and ${t.back_kg} kg back, ${t.km} km, and earns ${RS(t.fare)}.`, { x: 7.1, y: 2.6, w: 2.2, h: 2.1, fontSize: 12.5, color: PALE });
}

// ---------- 12. SMS & ground ----------
{
  const s = content("Built for the ground", "Works on any phone, and earns trust");
  const left = [["Plain SMS", "Book, confirm, get offers and reply YES T4 / NO T4. Live-tested against Twilio's API."],
                ["Cheap messages", "Replies in Latin letters (GSM-7): one SMS segment, not three."],
                ["Voice-first", "No reading needed; four languages; JanAI Café for assisted booking."],
                ["Offline app", "The mobile app keeps working with its built-in engine and syncs later."]];
  const right = [["Price is visible", "Every shipper sees their share and the solo-trip price."],
                 ["Transporters choose", "Offers are never forced; a NO goes to the next vehicle."],
                 ["Signed webhooks", "Inbound SMS is checked against Twilio's signature; fakes are rejected."],
                 ["Minimal data", "Phone numbers masked in every log; nothing booked without a yes."]];
  const col = (items, x, head, fill) => {
    txt(s, head, { x, y: 1.45, w: 4.3, h: 0.35, fontSize: 16, bold: true, color: fill });
    items.forEach(([h, d], i) => {
      const y = 1.9 + i * 0.78;
      circle(s, x, y + 0.04, 0.32, "✓", fill, WHITE, 12);
      txt(s, h, { x: x + 0.45, y, w: 3.85, h: 0.3, fontSize: 14, bold: true, color: DARK });
      txt(s, d, { x: x + 0.45, y: y + 0.3, w: 3.85, h: 0.42, fontSize: 12, color: MUTED });
    });
  };
  col(left, 0.5, "Works on the ground", GREEN);
  col(right, 5.2, "Trust built in", BRICK);
}

// ---------- 13. Architecture ----------
{
  const s = content("Architecture", "What is running today");
  const ch = ["Mobile app (voice)", "SMS (Twilio)", "Phone call (IVR)", "JanAI Café"];
  ch.forEach((t, i) => box(s, 0.5, 1.45 + i * 0.82, 1.7, 0.6, t, TINT, DARK));
  box(s, 2.7, 1.7, 1.85, 0.9, "Speech: Whisper (offline)", GREEN, WHITE, 12);
  box(s, 2.7, 2.85, 1.85, 0.9, "Booking parser (4 languages)", GREEN, WHITE, 12);
  ch.forEach((_, i) => arrow(s, 2.22, 1.75 + i * 0.82, 2.68, i < 1 ? 2.15 : 3.3));
  arrow(s, 3.62, 2.62, 3.62, 2.83);
  box(s, 5.05, 1.45, 2.0, 1.0, "Pooling: OR-Tools / annealing / QUBO", DARK, WHITE, 12);
  box(s, 5.05, 2.65, 2.0, 0.7, "Fair price engine", TINT, DARK, 12);
  box(s, 5.05, 3.55, 2.0, 0.7, "Offers + re-offer queue", TINT, DARK, 12);
  arrow(s, 4.57, 3.3, 5.03, 1.95);
  arrow(s, 6.05, 2.47, 6.05, 2.63);
  arrow(s, 6.05, 3.37, 6.05, 3.53);
  box(s, 7.55, 2.65, 1.95, 0.7, "App: trips, prices, pool map", TINT, DARK, 12);
  box(s, 7.55, 3.55, 1.95, 0.7, "SMS out: offers, confirmations", GREEN, WHITE, 12);
  arrow(s, 7.07, 3.0, 7.53, 3.0);
  arrow(s, 7.07, 3.9, 7.53, 3.9);
  txt(s, [{ text: "Stack: ", options: { bold: true, color: DARK } }, { text: `Python FastAPI, Google OR-Tools, faster-whisper (CTranslate2 int8), Twilio, SQLite, installable mobile web app. ${D.tests} automated tests including a real voice note and Twilio's test API.`, options: { color: MUTED } }], { x: 0.5, y: 4.6, w: 9, h: 0.5, fontSize: 11.5 });
}

// ---------- 14. Business model ----------
{
  const s = content("Business model", "Paid from the savings it creates");
  const stats = [[`${B.ortools.cost_cut}%`, "lower cost per kg for shippers", "average over 30 districts"],
                 ["+10%", "more per km for transporters", "paid on both legs"],
                 ["5%", "platform fee", `covers the ${B.ortools.subsidy_pct}% price-cap top-up`]];
  stats.forEach(([n, l, b], i) => {
    const x = 0.5 + i * 3.05;
    card(s, x, 1.45, 2.85, 1.55, i === 0 ? DARK : TINT);
    txt(s, n, { x: x + 0.22, y: 1.55, w: 2.4, h: 0.7, fontFace: HEAD, fontSize: 34, bold: true, color: i === 0 ? TURMERIC : GREEN });
    txt(s, l, { x: x + 0.22, y: 2.28, w: 2.4, h: 0.32, fontSize: 13, bold: true, color: i === 0 ? WHITE : DARK });
    txt(s, b, { x: x + 0.22, y: 2.6, w: 2.4, h: 0.3, fontSize: 11.5, color: i === 0 ? PALE : MUTED });
  });
  const streams = [["Per-trip fee", "5% of what shippers pay, from the savings."], ["FPO and dealer plans", "Monthly fee for scheduled pickups and return-load access."],
                   ["Data partnerships", "Route demand for FPOs; verified trip history for lenders and insurers."], ["Local jobs", "JanAI Café operators earn on assisted bookings; route coordinators onboard drivers."]];
  streams.forEach(([h, d], i) => {
    const x = 0.5 + (i % 2) * 4.6, y = 3.2 + Math.floor(i / 2) * 0.85;
    circle(s, x, y + 0.04, 0.36, "₹", TURMERIC, DARK, 13);
    txt(s, h, { x: x + 0.5, y, w: 3.95, h: 0.3, fontSize: 13.5, bold: true, color: DARK });
    txt(s, d, { x: x + 0.5, y: y + 0.3, w: 3.95, h: 0.45, fontSize: 11.5, color: MUTED });
  });
}

// ---------- 15. Roadmap ----------
{
  const s = content("Next 90 days", "From prototype to a district pilot");
  const tl = [["Done", "Prototype: voice, OR-Tools, 4 solvers, SMS, app"], ["Month 1", "Live Twilio number + IVR; record real Hindi and Punjabi voice notes"],
              ["Month 2", "Pilot with one FPO in Khanna or Kolar: 20 transporters, 200 farmers"], ["Month 3", "Measure real fill, cost and on-time rate; onboard input dealers for return loads"]];
  s.addShape(pres.shapes.LINE, { x: 0.7, y: 1.72, w: 8.6, h: 0, line: { color: "B7C9C1", width: 2 } });
  tl.forEach(([d, t], i) => {
    const x = 0.5 + i * 2.35;
    circle(s, x + 0.08, 1.58, 0.28, "", i === 0 ? GREEN : TURMERIC);
    txt(s, d, { x, y: 1.98, w: 2.15, h: 0.28, fontSize: 13, bold: true, color: i === 0 ? GREEN : DARK });
    txt(s, t, { x, y: 2.28, w: 2.15, h: 0.85, fontSize: 12, color: MUTED });
  });
  card(s, 0.5, 3.3, 9, 1.65);
  txt(s, "Pilot success measures", { x: 0.75, y: 3.43, w: 8.5, h: 0.3, fontSize: 14, bold: true, color: DARK });
  [["Cost per kg", "vs the farmer's last solo trip"], ["Fill rate", "out and back, per vehicle"], ["On-time pickups", "inside the booked window"], ["Repeat use", "farmers and drivers in month 2 and 3"]].forEach(([h, d], i) => {
    const x = 0.75 + i * 2.2;
    txt(s, h, { x, y: 3.85, w: 2.05, h: 0.3, fontSize: 13, bold: true, color: GREEN });
    txt(s, d, { x, y: 4.17, w: 2.05, h: 0.55, fontSize: 11.5, color: MUTED });
  });
}

// ---------- 16. Close ----------
{
  const s = pres.addSlide({ masterName: "DARK" });
  s.addShape(pres.shapes.OVAL, { x: 7.6, y: -1.0, w: 3.2, h: 3.2, fill: { color: TURMERIC, transparency: 70 }, line: { color: TURMERIC, transparency: 70 } });
  s.addText("Full trucks. Fair prices. Both ways.", { x: 0.6, y: 0.5, w: 8.2, h: 0.8, fontFace: HEAD, fontSize: 32, bold: true, color: WHITE, margin: 0, isTextBox: true });
  const cols = [["Technical strength", [`Working prototype, ${D.tests} automated tests`, `OR-Tools: ${B.ortools.cost_cut}% cheaper, 0 late trips`, "Classical + quantum-inspired, benchmarked", "Offline speech AI in 4 languages, plus SMS"]],
                ["Entrepreneurial potential", ["Paid from the savings it creates", "Transporters earn more on both legs", "Same model repeats in every district", "Local jobs at JanAI Cafés"]]];
  cols.forEach(([h, items], i) => {
    const x = 0.6 + i * 4.45;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 1.55, w: 4.2, h: 2.45, fill: { color: "21423A" }, line: { color: "21423A" }, rectRadius: 0.08 });
    txt(s, h, { x: x + 0.25, y: 1.72, w: 3.7, h: 0.35, fontSize: 16, bold: true, color: TURMERIC });
    txt(s, items.map((t, k) => ({ text: t, options: { bullet: true, breakLine: k < items.length - 1 } })), { x: x + 0.25, y: 2.15, w: 3.75, h: 1.75, fontSize: 13, color: WHITE, paraSpaceAfter: 5 });
  });
  txt(s, "References: Tech4Bharat 2026 problem statement 5.3; NITI Aayog and RMI, Fast Tracking Freight in India (2021); Clarke and Wright (1964) savings method; Google OR-Tools; OpenAI Whisper; Twilio Messaging API.", { x: 0.6, y: 4.2, w: 8.8, h: 0.6, fontSize: 10.5, color: "B9CEC5" });
  txt(s, "Thank you  |  Team Fantastic Four", { x: 0.6, y: 4.9, w: 8.8, h: 0.35, fontSize: 14, bold: true, color: TURMERIC });
}

pres.writeFile({ fileName: OUT }).then((f) => console.log("WROTE " + f));
