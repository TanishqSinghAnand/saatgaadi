// SaathGaadi grand-finale deck. Every number comes from deck_data.json (made by deck_data.py from the backend).
// Usage: node build_finale.js [out.pptx]
const pptxgen = require("pptxgenjs");
const fs = require("fs");
const path = require("path");

const D = JSON.parse(fs.readFileSync(path.join(__dirname, "deck_data.json"), "utf8"));
const SHOTS = path.join(__dirname, "screens-finale");
const OUT = process.argv[2] || path.join(__dirname, "SaathGaadi_Mentor.pptx");

const DARK = "16302B", GREEN = "2E6B57", TINT = "EAF2EE", TURMERIC = "E9A23B", BRICK = "C0553A", BRICK_TINT = "FBEDE8";
const TEXT = "1D2A26", MUTED = "5B6B66", WHITE = "FFFFFF", PALE = "D7E6DF", HEAD = "Cambria", BODY = "Calibri";
const RS = (n) => "₹" + Math.round(n).toLocaleString("en-IN");
const B = D.bench.solvers;

const pres = new pptxgen();
pres.layout = "LAYOUT_16x9"; // 10 x 5.625
pres.title = "SaathGaadi - mentor update";
pres.theme = { headFontFace: HEAD, bodyFontFace: BODY };
pres.defineSlideMaster({
  title: "CONTENT", background: { color: WHITE },
  objects: [
    { text: { text: "SaathGaadi  |  Team Fantastic Four  |  Mentor update", options: { x: 0.5, y: 5.22, w: 7, h: 0.28, fontFace: BODY, fontSize: 10, color: MUTED, margin: 0 } } },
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


const K = D.demo.khanna.ortools, KO = D.demo.kolar.ortools, O = B.ortools;
const pct = (a, b) => Math.round(100 * (1 - a / b));

// 1. Title
{
  const s = pres.addSlide({ masterName: "DARK" });
  txt(s, "TECH4BHARAT 2026  |  PROTOTYPE UPDATE", { x: 0.6, y: 0.9, w: 8, h: 0.3, fontSize: 12, bold: true, color: TURMERIC, charSpacing: 2 });
  s.addText("SaathGaadi", { x: 0.6, y: 1.35, w: 7, h: 1.0, fontFace: HEAD, fontSize: 54, bold: true, color: WHITE, margin: 0, isTextBox: true });
  txt(s, "Voice-first shared freight for rural India", { x: 0.6, y: 2.4, w: 8, h: 0.5, fontSize: 22, color: PALE });
  txt(s, "Team Fantastic Four  |  Problem 5.3: rural freight moves half-empty, late and at high cost", { x: 0.6, y: 3.3, w: 8.5, h: 0.4, fontSize: 14, color: WHITE });
  txt(s, "Live demo: saathgaadi-web.vercel.app", { x: 0.6, y: 3.85, w: 8, h: 0.4, fontSize: 14, bold: true, color: TURMERIC });
}

// 2. Problem and idea
{
  const s = content("Problem and idea", "Farmers pay for a whole truck and it returns empty");
  card(s, 0.5, 1.5, 4.4, 3.3, BRICK_TINT);
  txt(s, "Today", { x: 0.75, y: 1.7, w: 4, h: 0.35, fontSize: 16, bold: true, color: BRICK });
  txt(s, ["A 400 kg load hires a full vehicle", "Drivers are found by phone and wait hours", "The truck drives back empty, and its cost sits inside the fare", "Produce spoils while it waits"].map((t) => ({ text: t, options: { bullet: true, breakLine: true } })), { x: 0.75, y: 2.15, w: 4, h: 2.5, fontSize: 14, paraSpaceAfter: 6 });
  card(s, 5.1, 1.5, 4.4, 3.3);
  txt(s, "SaathGaadi", { x: 5.35, y: 1.7, w: 4, h: 0.35, fontSize: 16, bold: true, color: GREEN });
  txt(s, ["Book by voice, SMS or call in Hindi, Punjabi, Kannada or English", "Loads from nearby villages pool into one trip", "The empty return leg carries fertiliser, seed and feed", "Each shipper pays a fair share, never more than a solo hire"].map((t) => ({ text: t, options: { bullet: true, breakLine: true } })), { x: 5.35, y: 2.15, w: 4, h: 2.5, fontSize: 14, paraSpaceAfter: 6 });
}

// 3. How it works
{
  const s = content("How it works", "From a spoken booking to an SMS offer");
  const st = [["1  Speak or text", "Hindi, Punjabi, Kannada, English"], ["2  Understand", "Crop, quantity, village, time; read back"], ["3  Pool", "OR-Tools: capacity, pickup windows, mandi time"], ["4  Price", "Split by kg x km, capped below solo cost"], ["5  Offer", "Transporter replies YES or NO by SMS"]];
  st.forEach(([h, d], i) => {
    const x = 0.5 + i * 1.82;
    card(s, x, 1.55, 1.68, 1.75);
    txt(s, h, { x: x + 0.12, y: 1.68, w: 1.45, h: 0.5, fontSize: 13, bold: true, color: DARK });
    txt(s, d, { x: x + 0.12, y: 2.25, w: 1.45, h: 1.0, fontSize: 11.5, color: MUTED });
  });
  txt(s, "Built with", { x: 0.5, y: 3.65, w: 3, h: 0.3, fontSize: 14, bold: true, color: GREEN });
  txt(s, "Python, FastAPI, SQLite  |  Google OR-Tools (plus annealing and QUBO solvers for comparison)  |  faster-whisper speech models, offline  |  Twilio SMS (test mode)  |  installable mobile web app  |  " + D.tests + " automated tests", { x: 0.5, y: 3.98, w: 9, h: 0.9, fontSize: 13, color: TEXT });
}

// 4. Screens
{
  const s = content("The prototype", "Four screens, one booking flow");
  const shots = [["book", "Book by voice"], ["trip", "See the shared trip"], ["offers", "Transporter offers"], ["pool", "Mandi pool view"]];
  shots.forEach(([f, cap], i) => {
    const x = 0.7 + i * 2.2, h = 3.3, w = h * 390 / 844;
    s.addImage({ path: path.join(SHOTS, f + ".png"), x: x + (1.9 - w) / 2, y: 1.45, w, h, shadow: shadow() });
    txt(s, cap, { x, y: 4.85, w: 1.9, h: 0.3, fontSize: 12, bold: true, color: DARK, align: "center" });
  });
}

// 5. Results
{
  const s = content("Results", "Khanna demo: " + K.solo_trips + " solo trips become " + K.trips);
  [[K.solo_trips + " to " + K.trips, "trips"], ["Rs " + K.solo_cost_per_kg.toFixed(2) + " to " + K.cost_per_kg.toFixed(2), "cost per kg (" + pct(K.cost_per_kg, K.solo_cost_per_kg) + "% lower)"], [K.solo_km + " to " + K.km, "km driven (" + pct(K.km, K.solo_km) + "% lower)"], [String(K.late), "late trips"]].forEach(([v, l], i) => {
    const y = 1.5 + i * 0.82;
    card(s, 0.5, y, 3.6, 0.7);
    txt(s, v, { x: 0.65, y: y + 0.08, w: 3.3, h: 0.3, fontSize: 17, bold: true, color: GREEN });
    txt(s, l, { x: 0.65, y: y + 0.4, w: 3.3, h: 0.25, fontSize: 11.5, color: MUTED });
  });
  txt(s, "Kolar demo: " + pct(KO.cost_per_kg, KO.solo_cost_per_kg) + "% lower cost per kg, " + KO.late + " late trips.", { x: 0.5, y: 4.85, w: 3.8, h: 0.3, fontSize: 11.5, color: MUTED });
  s.addChart(pres.charts.BAR, [{ name: "Cost per kg lower (%)", labels: ["Heuristic", "OR-Tools", "Annealing", "QUBO"], values: ["heuristic", "ortools", "annealing", "qubo"].map((k) => B[k].cost_cut) },
    { name: "Km driven lower (%)", labels: ["Heuristic", "OR-Tools", "Annealing", "QUBO"], values: ["heuristic", "ortools", "annealing", "qubo"].map((k) => B[k].km_cut) }],
    { x: 4.4, y: 1.4, w: 5.1, h: 3.4, barDir: "col", chartColors: [GREEN, TURMERIC], showLegend: true, legendPos: "b", legendFontSize: 11, showValue: true, dataLabelFontSize: 10, valAxisMaxVal: 70, valAxisMinVal: 0, valAxisLabelFontSize: 10, catAxisLabelFontSize: 11, showTitle: true, title: "30 synthetic districts, " + O.loads + " loads", titleFontSize: 12 });
}

// 6. Solver check
{
  const s = content("Honest comparison", "OR-Tools wins once time windows are checked");
  const hd = { bold: true, color: WHITE, fill: { color: DARK }, align: "center" };
  const names = [["Sweep heuristic", "heuristic"], ["OR-Tools", "ortools"], ["Annealing", "annealing"], ["QUBO annealing", "qubo"]];
  const rows = [[{ text: "Solver", options: hd }, ...["Cost cut", "Km cut", "Late trips", "Double-booked", "Sent solo"].map((t) => ({ text: t, options: hd }))]];
  names.forEach(([n, k]) => rows.push([{ text: n, options: { bold: true } }, B[k].cost_cut + "%", B[k].km_cut + "%", B[k].late + " of " + B[k].trips, String(B[k].clashes), B[k].solo_fallback + " of " + B[k].loads].map((c) => (typeof c === "string" ? { text: c, options: { align: "center" } } : c))));
  s.addTable(rows, { x: 0.5, y: 1.5, w: 9, colW: [2.0, 1.2, 1.2, 1.5, 1.5, 1.6], fontFace: BODY, fontSize: 13, color: TEXT, border: { type: "solid", color: PALE, pt: 1 }, rowH: 0.45 });
  txt(s, "The plain heuristic looked cheap, but " + B.heuristic.late + " of its " + B.heuristic.trips + " trips ran late and " + B.heuristic.clashes + " double-booked a vehicle. Every solver is checked by the same schedule checker.", { x: 0.5, y: 3.95, w: 9, h: 0.8, fontSize: 14, color: TEXT });
}

// 7. Limits and next
{
  const s = content("Limits and next steps", "What is proven and what is not");
  card(s, 0.5, 1.5, 4.4, 3.3, BRICK_TINT);
  txt(s, "Not yet proven", { x: 0.75, y: 1.7, w: 4, h: 0.35, fontSize: 16, bold: true, color: BRICK });
  txt(s, ["The " + Math.round(O.cost_cut) + "% saving is on synthetic data; published pooling studies show 20 to 30%", "No interviews with real users yet", "Speech accuracy not measured on real Hindi or Punjabi calls", "SMS runs in Twilio test mode; real India SMS needs DLT registration"].map((t) => ({ text: t, options: { bullet: true, breakLine: true } })), { x: 0.75, y: 2.15, w: 4, h: 2.6, fontSize: 13.5, paraSpaceAfter: 6 });
  card(s, 5.1, 1.5, 4.4, 3.3);
  txt(s, "Next", { x: 5.35, y: 1.7, w: 4, h: 0.35, fontSize: 16, bold: true, color: GREEN });
  txt(s, ["Talk to 2 or 3 transporters and an FPO", "Test speech on real voice notes", "OTP at pickup and drop, payment held until delivery", "Check vehicle types and licences", "Pilot around one mandi"].map((t) => ({ text: t, options: { bullet: true, breakLine: true } })), { x: 5.35, y: 2.15, w: 4, h: 2.6, fontSize: 13.5, paraSpaceAfter: 6 });
}

pres.writeFile({ fileName: OUT }).then((f) => console.log("WROTE", f));
