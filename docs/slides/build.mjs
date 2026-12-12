// Builds the slide PNGs (problem & solution, flowchart, supporting images, feasibility & market) in the deck's light infographic style.
// Each slide is 1904 x 900: exactly the free area under the CU logo header of a 1920 x 1080 Canva page
// (place each PNG at X 8, Y 172, W 1904, H 900). Rendered at 2x so text stays sharp when projected.
// Usage (repo root):  node docs/slides/build.mjs
import { readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import puppeteer from 'puppeteer-core';

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, '..', '..');
const SW = 1904;
const SH = 900;

// ---------------------------------------------------------------- icons (lucide, ISC licence)
const iconCache = new Map();
function icon(name, color = '#1b2f55', size = 18, stroke = 2) {
  if (!iconCache.has(name)) {
    let src = readFileSync(join(root, 'node_modules/lucide-react/dist/esm/icons', `${name}.mjs`), 'utf8');
    const alias = src.match(/export \{ default \} from '\.\/([\w-]+)\.mjs'/); // renamed icons re-export the new name
    if (alias) src = readFileSync(join(root, 'node_modules/lucide-react/dist/esm/icons', `${alias[1]}.mjs`), 'utf8');
    const m = src.match(/const __iconData = (\{[\s\S]*?\n\});/);
    if (!m) throw new Error(`icon ${name} not parsed`);
    const { node: nodes } = Function(`return ${m[1]}`)();
    iconCache.set(
      name,
      nodes
        .map(([tag, attrs]) => `<${tag} ${Object.entries(attrs).filter(([k]) => k !== 'key').map(([k, v]) => `${k}="${v}"`).join(' ')}/>`)
        .join(''),
    );
  }
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="${color}" stroke-width="${stroke}" stroke-linecap="round" stroke-linejoin="round">${iconCache.get(name)}</svg>`;
}
const badge = (name, bg, size = 44) => `<i class="badge" style="background:${bg};width:${size}px;height:${size}px">${icon(name, '#fff', size * 0.55, 2.2)}</i>`;

// ---------------------------------------------------------------- palette (sampled from the deck)
const T = {
  pink: { bg: '#fdecef', line: '#f4c6cf', acc: '#e5384f', ink: '#8f1f2e' },
  blue: { bg: '#e7f2fd', line: '#bfdcf6', acc: '#1f6fd8', ink: '#164b8f' },
  lav: { bg: '#efeafc', line: '#d8cdf6', acc: '#7a4fd6', ink: '#4a2a9a' },
  mint: { bg: '#e8f8ee', line: '#bfe9cf', acc: '#22a356', ink: '#1c6b3d' },
  cream: { bg: '#fdf6df', line: '#f1df9f', acc: '#efa214', ink: '#8a5a00' },
  ice: { bg: '#e4f4fa', line: '#bde3f1', acc: '#1a93c9', ink: '#0f5f86' },
  rose: { bg: '#fde9f0', line: '#f5c6d8', acc: '#d6336c', ink: '#8e1d48' },
};

const css = `
*{box-sizing:border-box;margin:0;padding:0}
body{background:#cfd6df;font-family:'Segoe UI',Inter,Arial,sans-serif;color:#1b2f55;-webkit-font-smoothing:antialiased}
.slide{position:relative;width:${SW}px;height:${SH}px;background:#fff;overflow:hidden;margin:0 0 40px}
.titlebar{position:absolute;left:8px;right:8px;top:8px;height:78px;background:linear-gradient(180deg,#173d70,#122f58);border-radius:12px;color:#fff;text-align:center;padding-top:7px}
.titlebar h1{font-size:34px;font-weight:800;line-height:1.1;letter-spacing:.2px}
.titlebar p{font-size:18px;color:#d6e3f5;margin-top:3px}
.badge{font-style:normal;display:inline-grid;place-items:center;border-radius:50%;flex:none}
.num{font-style:normal;display:inline-grid;place-items:center;width:38px;height:38px;border-radius:50%;color:#fff;font-weight:800;font-size:20px;flex:none;box-shadow:0 1px 2px #0002}
.strip{position:absolute;left:8px;right:8px;bottom:8px;height:110px;border:2px solid #dbe4f0;border-radius:12px;background:#f7faff}
.strip .st{position:absolute;left:50%;top:-17px;transform:translateX(-50%);background:#173d70;color:#fff;font-weight:700;font-size:18px;padding:4px 22px;border-radius:8px;white-space:nowrap}
.strip .items{display:flex;gap:10px;padding:22px 12px 0}
.strip .it{flex:1;display:flex;gap:10px;align-items:center;background:#fff;border:1px solid #e1e8f2;border-radius:10px;padding:8px 10px;height:74px}
.strip .it b{display:block;font-size:17px;color:#1b2f55;line-height:1.2}
.strip .it span{display:block;font-size:15px;color:#4a5a70;line-height:1.25}
/* flowchart */
.lane{position:absolute;left:8px;right:8px;border-radius:12px;border:2px solid}
.lanelabel{position:absolute;left:8px;width:190px;border-radius:11px 0 0 11px;color:#fff;padding:12px 14px;display:flex;flex-direction:column;justify-content:center;gap:5px}
.lanelabel b{font-size:18px;letter-spacing:.3px;line-height:1.15}
.lanelabel span{font-size:15px;opacity:.95;line-height:1.25}
.node{position:absolute;width:204px;height:108px;background:#fff;border:2px solid;border-radius:11px;padding:10px;display:flex;gap:8px;align-items:flex-start;box-shadow:0 1px 4px #0f2b501a;z-index:2}
.node svg{flex:none;margin-top:1px}
.node b{display:block;font-size:18px;line-height:1.15;color:#1b2f55}
.node span{display:block;font-size:15px;line-height:1.25;color:#4a5a70;margin-top:3px}
.node.hot{box-shadow:0 0 0 4px #e5384f33}
.dlabel{position:absolute;width:140px;height:88px;display:grid;place-items:center;text-align:center;font-size:18px;font-weight:700;color:#1b2f55;z-index:3;line-height:1.1}
.note{position:absolute;background:#ffffffe6;border:1.5px dashed;border-radius:10px;padding:9px 12px;font-size:16px;color:#33445a;line-height:1.35;z-index:2}
.note b{color:#1b2f55}
.alabel{position:absolute;font-size:16px;font-weight:700;z-index:3;background:#ffffffe6;padding:0 5px;border-radius:5px;white-space:nowrap;line-height:22px}
/* screenshot cards */
.card{position:absolute;border:2px solid;border-radius:12px;padding:12px;display:flex;flex-direction:column}
.card .ch{display:flex;gap:10px;align-items:center;margin-bottom:8px;min-height:52px}
.card .ch b{display:block;font-size:24px;color:#1b2f55;line-height:1.15}
.card .ch span{display:block;font-size:17px;color:#4a5a70;line-height:1.3}
.card .ch.inline{min-height:40px}
.card .ch.inline div{display:flex;align-items:baseline;gap:16px}
.crop{overflow:hidden;border-radius:10px;border:1px solid #0b1a2c40;box-shadow:0 3px 10px #0b1a2c33;background:#0b0f14;flex:none;align-self:center}
.crop img{display:block;max-width:none}
.phone{overflow:hidden;flex:none;align-self:center;-webkit-mask-image:linear-gradient(#000 88%,transparent);mask-image:linear-gradient(#000 88%,transparent)}
.phone img{display:block}
.bul{list-style:none;font-size:17px;color:#33445a;line-height:1.3;margin-top:4px}
.bul li{display:flex;gap:8px;align-items:flex-start;margin-top:6px}
.bul li svg{flex:none;margin-top:2px}
.callout{position:absolute;z-index:5;background:#fff;border:2px solid;border-radius:9px;padding:5px 10px;font-size:17px;font-weight:700;box-shadow:0 2px 8px #0b1a2c55;white-space:nowrap}
/* text slides (problem & solution, feasibility & market) */
.wrap{position:absolute;left:8px;right:8px;top:96px;bottom:8px;display:grid;gap:12px}
.box{border:2px solid;border-radius:12px;padding:12px;display:flex;flex-direction:column;gap:10px;min-height:0}
.sech{display:flex;align-items:center;gap:12px;flex:none}
.sech .tag{font-weight:800;font-size:20px;letter-spacing:.06em;color:#fff;padding:5px 14px;border-radius:8px;white-space:nowrap}
.sech .sub{font-size:17px;color:#4a5a70;line-height:1.3}
.sub2{font-size:15px;font-weight:800;letter-spacing:.06em;color:#173d70;flex:none}
.ic{background:#fff;border:1.5px solid;border-radius:11px;padding:10px 12px;display:flex;gap:10px;align-items:flex-start;min-height:0}
.ic .hd{display:flex;align-items:center;gap:8px;margin-bottom:4px}
.ic .hd svg{flex:none}
.ic .hd b{font-size:20px;color:#1b2f55;line-height:1.15}
.ic p b,.ic div>b{color:#1b2f55}
.ic p{font-size:17px;color:#3d4d63;line-height:1.32}
.ic .num{width:32px;height:32px;font-size:17px}
.chips{display:flex;flex-wrap:wrap;align-items:center;gap:6px;margin-top:7px}
.pill2{display:inline-flex;align-items:center;gap:5px;font-size:14px;font-weight:700;padding:3px 10px;border-radius:999px;white-space:nowrap}
.stat{display:flex;gap:14px;align-items:center;background:#fff;border:1.5px solid;border-radius:11px;padding:9px 14px}
.stat .big{font-size:32px;font-weight:800;line-height:1;white-space:nowrap;min-width:122px}
.stat p{font-size:16px;color:#3d4d63;line-height:1.3}
.src{font-size:12.5px;color:#7a879a;flex:none}
.brand{display:flex;align-items:baseline;gap:12px}
.brand b{font-size:32px;font-weight:800;color:#173d70;line-height:1}
.brand i{font-style:normal;font-size:17px;font-weight:700;color:#1c7c45}
.aud{display:flex;gap:8px}
.aud div{flex:1;display:flex;gap:8px;align-items:center;background:#fff;border:1.5px solid #d4e6dc;border-radius:10px;padding:6px 10px;font-size:15px;color:#3d4d63;line-height:1.2}
.aud div b{display:block;font-size:16px;color:#1b2f55}
.quote{display:flex;gap:12px;align-items:center;background:#173d70;color:#fff;border-radius:11px;padding:10px 16px;font-size:17px;line-height:1.35;flex:none}
.steps3{display:flex;align-items:center;gap:8px}
.steps3 .st3{flex:1;background:#fff;border:1.5px solid;border-radius:10px;padding:8px 10px;text-align:center;font-size:15.5px;color:#3d4d63;line-height:1.25}
.steps3 .st3 b{display:block;font-size:17px;color:#1b2f55;margin-top:4px}
.li2{display:flex;gap:10px;align-items:center;font-size:17px;color:#3d4d63;line-height:1.3}
.li2 b{color:#1b2f55}
table.cmp{width:100%;border-collapse:separate;border-spacing:0;font-size:16px;background:#fff;border:1.5px solid #dfe6ef;border-radius:10px;overflow:hidden}
table.cmp th{background:#173d70;color:#fff;font-size:15px;font-weight:700;padding:7px 10px;text-align:left}
table.cmp td{padding:6px 10px;border-top:1px solid #edf1f6;color:#33445a;white-space:nowrap}
table.cmp tr.us td{background:#e8f8ee;font-weight:700;color:#1b2f55}
table.cmp td span{display:inline-flex;align-items:center;gap:6px}
/* methodology pipeline */
.pipe{position:absolute;left:8px;right:8px;top:96px;height:656px;display:grid;grid-template-columns:repeat(7,1fr);column-gap:16px}
.stepc{border:2px solid;border-radius:12px;padding:10px 11px;display:flex;flex-direction:column;gap:9px;position:relative;min-width:0}
.stepc .sh{display:flex;gap:8px;align-items:flex-start}
.stepc .sh b{font-size:21px;line-height:1.15;color:#1b2f55}
.stepc .desc{font-size:17px;color:#3d4d63;line-height:1.3}
.stepc ul{list-style:none;font-size:17px;color:#33445a;line-height:1.3;display:flex;flex-direction:column;gap:8px}
.stepc li{display:flex;gap:7px}
.stepc li::before{content:'';flex:none;width:6px;height:6px;border-radius:50%;background:#8a96a8;margin-top:8px}
.stepc .ex{margin-top:auto;background:#ffffffb3;border:1.5px dashed;border-radius:10px;padding:8px 10px;font-size:16px;color:#1b2f55;line-height:1.3}
.stepc .ex small{display:block;font-size:12.5px;font-weight:800;letter-spacing:.06em;margin-bottom:3px}
.stepc .lbl{text-align:center;font-size:14px;font-weight:800;letter-spacing:.04em;padding:7px 4px;border-radius:8px}
.stepc .go{position:absolute;right:-17px;top:300px;z-index:3}
.vis{background:#fff;border:1.5px solid;border-radius:10px;padding:10px;display:flex;flex-direction:column;gap:9px}
.vrow{display:flex;align-items:center;gap:8px;font-size:16.5px;color:#1b2f55;font-weight:600;line-height:1.2}
.vrow svg{flex:none}
.prio{display:inline-grid;place-items:center;min-width:34px;font-size:14px;font-weight:800;color:#fff;border-radius:6px;padding:2px 5px}
/* implementation */
.comp{border:2px solid;border-radius:12px;padding:12px;display:flex;flex-direction:column;gap:9px;min-width:0}
.comp .ch{display:flex;gap:10px;align-items:center}
.comp .ch b{display:block;font-size:21px;color:#1b2f55;line-height:1.15}
.comp .ch span{display:block;font-size:16px;color:#4a5a70}
.feat{display:grid;grid-template-columns:1fr 1fr;grid-auto-rows:1fr;gap:8px;flex:1}
.feat div{display:flex;gap:8px;align-items:center;background:#fff;border:1px solid #e1e8f2;border-radius:8px;padding:6px 8px;font-size:15.5px;color:#1b2f55;font-weight:600;line-height:1.2}
.feat div svg{flex:none}
.conn{display:flex;flex-direction:column;justify-content:center;align-items:center;gap:18px;text-align:center;font-size:15px;font-weight:700;color:#173d70;line-height:1.25}
.conn .ln{width:100%;display:flex;align-items:center}
.conn .ln i{flex:1;height:0;border-top:3px solid #2f6fd8}
.conn .ln i.d{border-top-style:dashed;border-color:#7a4fd6}
.flow{display:grid;grid-template-columns:repeat(6,1fr);column-gap:30px}
.fn{background:#fff;border:1.5px solid;border-radius:11px;padding:9px 10px;position:relative;display:flex;flex-direction:column;gap:5px}
.fn .fh{display:flex;gap:8px;align-items:center}
.fn .fh b{display:block;font-size:17px;color:#1b2f55;line-height:1.15}
.fn .fh span{display:block;font-size:14.5px;color:#4a5a70;line-height:1.2}
.fn p{font-size:15.5px;color:#3d4d63;line-height:1.3}
.fn .go{position:absolute;right:-28px;top:26px}
.tiles{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
.tile{display:flex;gap:10px;align-items:center;background:#fff;border:1.5px solid #e1e8f2;border-radius:10px;padding:8px 10px}
.tile b{display:block;font-size:16px;color:#1b2f55;line-height:1.2}
.tile span{display:block;font-size:15px;color:#4a5a70;line-height:1.25}
`;

const titlebar = (t, s) => `<div class="titlebar"><h1>${t}</h1><p>${s}</p></div>`;
const stripHtml = (title, items) =>
  `<div class="strip"><div class="st">${title}</div><div class="items">${items
    .map(([ic, c, b, s]) => `<div class="it">${badge(ic, c)}<div><b>${b}</b><span>${s}</span></div></div>`)
    .join('')}</div></div>`;
const cardHead = (n, t, title, sub, inline = false) =>
  `<div class="ch${inline ? ' inline' : ''}"><i class="num" style="background:${t.acc}">${n}</i><div><b>${title}</b><span>${sub}</span></div></div>`;
const li = (t, text) => `<li>${icon('circle-check', t.acc, 19, 2.4)}<span>${text}</span></li>`;

/** Show region [x, y, w, h] (source pixels) of an image whose natural width is natW, scaled to width dw. */
function crop(src, natW, [x, y, w, h], dw) {
  const s = dw / w;
  return `<div class="crop" style="width:${Math.round(dw)}px;height:${Math.round(h * s)}px"><img src="${src}" style="width:${Math.round(natW * s)}px;margin-left:${-Math.round(x * s)}px;margin-top:${-Math.round(y * s)}px"></div>`;
}
const cropToHeight = (src, natW, box, dh) => crop(src, natW, box, (dh * box[2]) / box[3]);

// ---------------------------------------------------------------- slide 6: flowchart
const LANEH = 160;
const LANE = [0, 1, 2, 3].map((i) => ({ top: 96 + i * (LANEH + 6), y: 96 + i * (LANEH + 6) + LANEH / 2 }));
const COL = [0, 1, 2, 3, 4, 5, 6].map((i) => Math.round(206 + 120 + i * 240.3));
const NW = 102; // node half-width
const NH = 54; // node half-height
const DW = 70; // diamond half-width
const DH = 44; // diamond half-height

function node(col, lane, ic, title, sub, t, extra = '') {
  return `<div class="node ${extra}" style="left:${COL[col] - NW}px;top:${LANE[lane].y - NH}px;border-color:${t.line}">${icon(ic, t.acc, 24, 2.2)}<div><b>${title}</b><span>${sub}</span></div></div>`;
}
function diamond(col, lane, text, t) {
  const cx = COL[col];
  const cy = LANE[lane].y;
  return {
    svg: `<polygon points="${cx - DW},${cy} ${cx},${cy - DH} ${cx + DW},${cy} ${cx},${cy + DH}" fill="#fff" stroke="${t.acc}" stroke-width="2.5"/>`,
    html: `<div class="dlabel" style="left:${cx - DW}px;top:${cy - DH}px">${text}</div>`,
  };
}

function slideFlow() {
  const lanes = [
    { t: T.pink, title: 'CITIZEN PHONE', sub: 'works fully offline', ic: 'smartphone' },
    { t: T.lav, title: 'NEARBY PHONES', sub: 'P2P mesh over Bluetooth + Wi-Fi', ic: 'bluetooth' },
    { t: T.mint, title: 'SERVER', sub: 'FastAPI + PostgreSQL / PostGIS', ic: 'server' },
    { t: T.cream, title: 'COMMAND CENTRE & RESPONDER', sub: 'AI suggests, humans decide', ic: 'users' },
  ];
  const lanesHtml = lanes
    .map(
      (l, i) => `
    <div class="lane" style="top:${LANE[i].top}px;height:${LANEH}px;background:${l.t.bg};border-color:${l.t.line}"></div>
    <div class="lanelabel" style="top:${LANE[i].top}px;height:${LANEH}px;background:${l.t.acc}">${icon(l.ic, '#fff', 26, 2.2)}<b>${l.title}</b><span>${l.sub}</span></div>`,
    )
    .join('');
  const [yA, yB, yC, yD] = LANE.map((l) => l.y);
  const d1 = diamond(2, 0, 'Internet?', T.pink);
  const d2 = diamond(3, 0, 'Phone<br>nearby?', T.pink);
  const d3 = diamond(4, 1, 'Gateway<br>online?', T.lav);
  const loopA = LANE[0].top + 12;
  const loopB = LANE[1].top + 9;
  const A = '#2f6fd8';
  const right = (c) => COL[c] + NW;
  const left = (c) => COL[c] - NW - 2;
  const arrows = [
    // lane A: SOS -> saved -> Internet? -(no)-> Phone nearby? -(no)-> retry
    `M${right(0)} ${yA} H${left(1)}`,
    `M${right(1)} ${yA} H${COL[2] - DW - 2}`,
    `M${COL[2] + DW} ${yA} H${COL[3] - DW - 2}`,
    `M${COL[3] + DW} ${yA} H${left(4)}`,
    // retry loops back to "Internet?"
    `M${COL[4]} ${yA - NH} V${loopA} H${COL[2]} V${yA - DH - 2}`,
    // Internet? yes -> direct upload -> verify
    `M${COL[2]} ${yA + DH} V${yC - 18} H${left(4)}`,
    // Phone nearby? yes -> relay
    `M${COL[3]} ${yA + DH} V${yB - NH - 2}`,
    // relay -> Gateway online?
    `M${right(3)} ${yB} H${COL[4] - DW - 2}`,
    // gateway no -> next hop (back into relay)
    `M${COL[4]} ${yB - DH} V${loopB} H${COL[3] + 55} V${yB - NH - 2}`,
    // gateway yes -> verify
    `M${COL[4]} ${yB + DH} V${yC - NH - 2}`,
    // lane C
    `M${right(4)} ${yC} H${left(5)}`,
    `M${right(5)} ${yC} H${left(6)}`,
    // triage -> operator
    `M${COL[6]} ${yC + NH} V${yD - NH - 2}`,
    // lane D, right to left
    ...[6, 5, 4, 3, 2].map((c) => `M${COL[c] - NW} ${yD} H${COL[c - 1] + NW + 2}`),
  ]
    .map((d) => `<path d="${d}" fill="none" stroke="${A}" stroke-width="2.6" marker-end="url(#ah)"/>`)
    .join('');
  const ackX = SW - 18;
  const dashed = `<path d="M${right(6)} ${yD} H${ackX} V${yA} H${right(6) + 2}" fill="none" stroke="${T.cream.acc}" stroke-width="2.6" stroke-dasharray="8 6" marker-end="url(#ah2)"/>`;
  const markers = `<marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="${A}"/></marker>
    <marker id="ah2" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="${T.cream.acc}"/></marker>`;
  const nodes = [
    node(0, 0, 'siren', 'Citizen presses SOS', 'people · injuries · GPS location', T.pink, 'hot'),
    node(1, 0, 'database', 'Saved on the phone', 'STORED LOCALLY, survives restart', T.pink),
    node(4, 0, 'refresh-ccw', 'Retry later', 'with backoff, never deleted', T.pink),
    node(6, 0, 'circle-check', 'Citizen notified', 'ACKNOWLEDGED + safe route', T.pink),
    node(3, 1, 'bluetooth', 'Relay to next phone', 'hop +1 · TTL −1 · no duplicates', T.lav),
    node(4, 2, 'shield-check', 'Verify message', 'checksum, signature, drop duplicates', T.mint),
    node(5, 2, 'git-merge', 'Merge duplicate reports', 'same place, time and type', T.mint),
    node(6, 2, 'brain', 'Triage P1 – P3', 'score with visible reasons', T.mint),
    node(6, 3, 'badge-check', 'Operator confirms', 'or changes the priority', T.cream),
    node(5, 3, 'ambulance', 'Best units suggested', 'boat · team · ambulance by ETA', T.cream),
    node(4, 3, 'send', 'Dispatch mission', 'to the responder app', T.cream),
    node(3, 3, 'route', 'Safe route', 'avoids closed and flooded roads', T.cream),
    node(2, 3, 'clipboard-check', 'En route → resolved', 'status updates queue offline', T.cream),
    node(1, 3, 'chart-column', 'Metrics + audit log', 'every action recorded', T.cream),
  ].join('');
  const labels = [
    [COL[2] + DW + 14, yA - 30, 'no', '#c0392b'],
    [COL[3] + DW + 14, yA - 30, 'no', '#c0392b'],
    [COL[2] + 60, loopA - 11, 'retry when a network or a phone appears', A],
    [COL[2] + 30, yC - 48, 'yes → upload directly', '#1c7c45'],
    [COL[3] + 10, yB - NH - 40, 'yes', '#1c7c45'],
    [COL[3] + 75, loopB - 11, 'no → next hop', T.lav.acc],
    [COL[4] + 10, yB + DH + 10, 'yes', '#1c7c45'],
    [COL[5] + 20, yB - 11, 'ACK goes back to the citizen →', T.cream.ink],
  ]
    .map(([x, y, s, c]) => `<div class="alabel" style="left:${x}px;top:${y}px;color:${c}">${s}</div>`)
    .join('');
  const noteW = COL[2] - 24 - 214;
  const notes = `
    <div class="note" style="left:214px;top:${yB - 38}px;width:${noteW}px;border-color:${T.lav.acc}"><b>Mesh rules:</b> every message carries an ID, priority, TTL and checksum. Phones drop duplicates and stop at TTL 0.</div>
    <div class="note" style="left:214px;top:${yC - 38}px;width:${noteW}px;border-color:${T.mint.acc}"><b>Server rules:</b> the same SOS uploaded twice is acknowledged twice but stored once. Conflicting reports are kept.</div>
    <div class="note" style="left:214px;top:${yD - 38}px;width:${COL[1] - NW - 214 - 24}px;border-color:${T.cream.acc}"><b>Responder app</b> keeps the mission and route offline.</div>`;
  const strip = stripHtml('Graceful Degradation at Every Step', [
    ['wifi-off', T.pink.acc, 'Internet down', 'Phones relay over the mesh'],
    ['refresh-ccw', T.lav.acc, 'Gateway down', 'Messages wait and retry'],
    ['brain', T.mint.acc, 'AI service down', 'Rule-based triage takes over'],
    ['route', T.blue.acc, 'Routing API down', 'Offline routing on bundled map'],
    ['activity', T.cream.acc, 'Live updates down', 'Dashboard polls, marks stale'],
    ['bell-ring', T.rose.acc, 'Push down', 'Alerts shown from offline cache'],
  ]);
  return `<section class="slide" id="flowchart">
    ${titlebar('Flowchart of Disaster Management OS', 'From SOS to rescue: every step keeps working when the internet is down')}
    ${lanesHtml}
    <svg width="${SW}" height="${SH}" style="position:absolute;left:0;top:0;z-index:1"><defs>${markers}</defs>${d1.svg}${d2.svg}${d3.svg}${arrows}${dashed}</svg>
    ${d1.html}${d2.html}${d3.html}${nodes}${labels}${notes}${strip}
  </section>`;
}

// ---------------------------------------------------------------- slide 7: command centre (zoomed crops)
const SHOT = (n) => `../screenshots/${n}`;
function slideCommand() {
  // Row 1: relay path of one SOS (full width)
  const relayW = SW - 16 - 28;
  const row1 = `<div class="card" style="left:8px;top:96px;width:${SW - 16}px;background:${T.lav.bg};border-color:${T.lav.line}">
      ${cardHead(1, T.lav, 'One SOS relayed with no internet', 'Citizen A had no signal → two phones carried it → a gateway uploaded it → command centre (3 hops) → ACK back', true)}
      ${crop('assets/relay-chain.png', 2400, [0, 76, 2400, 214], relayW)}
    </div>`;
  // Row 2: three zoomed panels
  const top2 = 346;
  const cw = (SW - 16 - 24) / 3;
  const ih = 462; // image area height
  const card = (i, t, n, title, sub, body) =>
    `<div class="card" style="left:${8 + i * (cw + 12)}px;top:${top2}px;width:${cw}px;height:${SH - 8 - top2}px;background:${t.bg};border-color:${t.line}">${cardHead(n, t, title, sub)}${body}</div>`;
  const iw = cw - 28;
  const routePanel = crop(SHOT('04-safe-route-avoids-blocked-road.png'), 3360, [1767, 1554, 867, 307], iw);
  const routeMapH = ih - Math.round((307 * iw) / 867) - 8;
  const mapSrcH = Math.round((routeMapH * 1021) / iw);
  const routeMap = crop(SHOT('04-safe-route-avoids-blocked-road.png'), 3360, [659, 1168 - mapSrcH, 1021, mapSrcH], iw);
  const row2 = [
    card(0, T.blue, 2, 'AI triage shows its reasons', 'P1 · score 172 · every point explained · operator confirms',
      cropToHeight(SHOT('01-command-dashboard-sos-p1.png'), 3360, [1767, 235, 867, 686], ih)),
    card(1, T.pink, 3, 'Conflicting reports are kept', '7 say blocked, 2 say open → treat as blocked until verified',
      cropToHeight(SHOT('05-conflicting-reports.png'), 3360, [1767, 1213, 867, 689], ih)),
    card(2, T.mint, 4, 'Safe route around a blocked road', 'Madhya Marg BLOCKED → ambulance detours: 14 min, not 9',
      `<div style="position:relative;align-self:center">${routeMap}<div class="callout" style="left:12px;top:12px;border-color:${T.mint.acc};color:${T.mint.ink}">cyan = safe route</div></div><div style="height:8px;flex:none"></div>${routePanel}`),
  ].join('');
  return `<section class="slide" id="command">
    ${titlebar('Supporting Images: Command Centre Prototype', 'Real screens from our working prototype · Chandigarh flood scenario · synthetic demo data · map © OpenStreetMap contributors')}
    ${row1}${row2}
  </section>`;
}

// ---------------------------------------------------------------- slide 8: citizen & responder app
function slideMobile() {
  const phones = [
    ['phone-home-offline.png', 664, T.pink, 'Disaster-mode home', 'Works with no internet', ['One big SOS button, minimal typing', 'Alerts in English · हिन्दी · ਪੰਜਾਬੀ']],
    ['phone-sos-acknowledged.png', 663, T.lav, 'SOS never gets lost', 'Every step shown honestly', ['Stored on the phone, relayed 3 hops', 'DELIVERED only after the server ACK']],
    ['phone-alert-action.png', 663, T.cream, 'Alert → action', 'You are inside the flood zone', ['Best safe shelter: 4.4 km, ~13 min', 'Tells you which roads to avoid']],
    ['phone-responder-mission.png', 664, T.ice, 'Responder mission', 'P1 · 4 people · 1 critical', ['Route avoids closed roads', 'Status updates queue offline']],
  ];
  const cw = (SW - 16 - 36) / 4;
  const iw = cw - 28;
  const ih = 638;
  const cards = phones
    .map(
      ([img, natW, t, title, sub, bullets], i) => `
    <div class="card" style="left:${8 + i * (cw + 12)}px;top:96px;width:${cw}px;height:${SH - 8 - 96}px;background:${t.bg};border-color:${t.line}">
      ${cardHead(i + 1, t, title, sub)}
      <div class="phone" style="width:${iw}px;height:${ih}px"><img src="assets/${img}" style="width:${iw}px;height:${Math.round((1390 * iw) / natW)}px"></div>
      <ul class="bul">${bullets.map((b) => li(t, b)).join('')}</ul>
    </div>`,
    )
    .join('');
  return `<section class="slide" id="mobile">
    ${titlebar('Supporting Images: Citizen & Responder App', 'An SOS that never gets lost, alerts that say what to do, missions that work offline · UI prototype · synthetic demo data')}
    ${cards}
  </section>`;
}

// ---------------------------------------------------------------- slide 2: problem & solution
const BRAND = 'Sahaya';
const TAGLINE = 'Offline. Connected. Safer.';

/** Numbered white card with a coloured icon, title and body text (text slides). */
const ic = (n, t, ico, title, body, extra = '') =>
  `<div class="ic" style="border-color:${t.line}"><i class="num" style="background:${t.acc}">${n}</i><div style="min-width:0"><div class="hd">${icon(ico, t.acc, 22, 2.2)}<b>${title}</b></div><p>${body}</p>${extra}</div></div>`;
const pill = (text, bg, fg) => `<span class="pill2" style="background:${bg};color:${fg}">${text}</span>`;
const arrowR = (c = '#2f6fd8', s = 20) => icon('arrow-right', c, s, 2.6);

function slideProblem() {
  const P = [T.pink, T.cream, T.lav, T.blue, T.ice, T.rose];
  const problems = [
    ['wifi-off', 'Networks fail first', 'Towers lose power and fibre; calls and data jam exactly when help is needed.'],
    ['message-square-warning', 'SOS gets lost', 'A help request typed with no signal never leaves the phone, and the sender can’t tell if anyone got it.'],
    ['files', 'Information chaos', 'Reports scattered across calls, WhatsApp and agencies: duplicates and contradictions (“road open” vs “road blocked”).'],
    ['scale', 'No objective priorities', 'An overloaded control room can’t tell which of hundreds of reports is life-threatening.'],
    ['map-pin-off', 'Unsafe evacuation', 'The nearest shelter may be full or flooded, and normal maps don’t know which roads are closed.'],
    ['users', 'Families in the dark', 'No simple way to say “I’m safe” or to coordinate missing-person searches.'],
  ];
  const stats = [
    ['322 mm', T.blue, 'of rain in 24 h in Chandigarh on 9 July 2023, a July record. Sukhna Lake floodgates opened; Baltana and Zirakpur flooded.'],
    ['23 / 23', T.pink, 'Punjab districts declared flood-hit in 2025, with 1,900+ villages inundated.'],
    ['~24 h', T.lav, 'mobile and internet blackout across Jammu & Kashmir in August 2025 after heavy rain and fibre cuts.'],
  ];
  const left = `<div class="box" style="background:${T.pink.bg};border-color:${T.pink.line}">
      <div class="sech"><span class="tag" style="background:${T.pink.acc}">THE PROBLEM</span><span class="sub">In a disaster, the systems people rely on fail exactly when they are needed most.</span></div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;flex:1">${problems.map(([ico, t, b], i) => ic(i + 1, P[i], ico, t, b)).join('')}</div>
      <div class="sub2">WHY IT MATTERS HERE</div>
      ${stats.map(([big, t, text]) => `<div class="stat" style="border-color:${t.line}"><span class="big" style="color:${t.acc}">${big}</span><p>${text}</p></div>`).join('')}
      <div class="src">Sources: The Tribune (Jul 2023; 2025), Wikipedia “2025 Punjab floods”, Deccan Herald (Aug 2025)</div>
    </div>`;
  const ladder = ['STORED LOCALLY', 'RELAYING', 'DELIVERED', 'ACKNOWLEDGED'];
  const fallbacks = [
    ['AI', 'rules'],
    ['Online routing', 'offline'],
    ['Live updates', 'polling'],
    ['Push', 'in-app alerts'],
  ];
  const right = `<div class="box" style="background:${T.mint.bg};border-color:${T.mint.line}">
      <div class="sech"><span class="tag" style="background:${T.mint.acc}">THE SOLUTION</span>
        <div class="brand">${icon('life-buoy', '#173d70', 30, 2.4)}<b>${BRAND}</b><i>${TAGLINE}</i></div>
      </div>
      <div style="font-size:18px;color:#1b2f55;font-weight:600;flex:none">An offline-first coordination layer for citizens, responders and the command centre.</div>
      <div class="aud">
        <div>${badge('smartphone', T.pink.acc, 38)}<span><b>Citizens</b>report and stay safe</span></div>
        <div>${badge('ambulance', T.cream.acc, 38)}<span><b>Responders</b>get guidance and act</span></div>
        <div>${badge('monitor', T.blue.acc, 38)}<span><b>Command centre</b>sees everything, coordinates</span></div>
      </div>
      <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:10px;flex:1">
        ${ic(1, T.lav, 'bluetooth', 'Works without internet', 'Phones form a local mesh (Google Nearby Connections: Bluetooth + Wi-Fi). An SOS hops phone to phone until any device reaches a network.', `<div class="chips" style="gap:4px;flex-wrap:nowrap">${['Phone', 'Phone', 'Gateway'].map((s) => pill(s, T.lav.bg, T.lav.ink)).join(arrowR(T.lav.acc, 15))}${arrowR(T.lav.acc, 15)}${icon('cloud-upload', T.lav.acc, 22, 2.2)}</div>`)}
        ${ic(2, T.mint, 'shield-check', 'Never loses a message', 'Every action is saved on the phone first. It says “delivered” only after the server confirms.', `<div class="chips">${ladder.map((s) => pill(s, T.mint.bg, T.mint.ink)).join('')}</div>`)}
        ${ic(3, T.blue, 'map', 'One operational picture', 'A live command-centre map. Duplicate reports are merged automatically; every incident shows its source, confidence and any conflicting evidence.')}
      </div>
      <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:10px;flex:1">
        ${ic(4, T.pink, 'brain', 'Explainable triage', 'P1 / P2 / P3 with the reasons shown: people trapped, critical injury, inside flood zone.', `<div class="chips">${pill('P1', '#e5384f', '#fff')}${pill('P2', '#ef8a14', '#fff')}${pill('P3', '#d9ad00', '#fff')}</div>`)}
        ${ic(5, T.cream, 'route', 'Right team, safe route', 'Best ambulance, boat or rescue team by road travel time; routes avoid closed roads and flood zones, offline too.')}
        ${ic(6, T.rose, 'bell-ring', 'Alert → action', 'Warnings say which shelter to go to and which roads to avoid; families can mark “I’m safe”.')}
        ${ic(7, T.ice, 'layers', 'Graceful degradation', 'If a service fails, a simpler one takes over:', `<div style="font-size:16.5px;color:#33445a;line-height:1.5;margin-top:3px">${fallbacks.map(([a, b]) => `<div>${a} ${arrowR(T.ice.acc, 14)} <b>${b}</b></div>`).join('')}</div>`)}
      </div>
      <div class="quote">${icon('quote', '#9fc2ff', 26, 2.2)}<span>We don’t replace 112 or official alerts. We are the resilient layer that keeps citizens, responders and the control room connected when the normal network fails.</span></div>
    </div>`;
  return `<section class="slide" id="problem">
    ${titlebar('Problem & Solution', `Networks fail first in a disaster. ${BRAND} keeps citizens, responders and the command centre connected anyway`)}
    <div class="wrap" style="grid-template-columns:760px 1fr">${left}${right}</div>
  </section>`;
}

// ---------------------------------------------------------------- slide 9: feasibility & market use
function slideFeasibility() {
  const feas = [
    [T.blue, 'smartphone', 'Uses phones people already own', 'Over 90% of Indian smartphones run Android. Google Nearby Connections ships with Google Play services: no new hardware, no telecom changes.'],
    [T.mint, 'server', 'Proven, free building blocks', 'Open-source stack, OpenStreetMap roads, PostgreSQL. One API container plus one database; it can run on a laptop in an emergency operations centre if the cloud is down.'],
    [T.cream, 'radio-tower', 'Plugs into what exists', 'Reads Common Alerting Protocol (CAP) alerts, the standard behind India’s SACHET platform (C-DOT for NDMA, live in 34 States/UTs), and turns them into actions.'],
    [T.lav, 'satellite-dish', 'Honest limits, with mitigations', 'Phone-to-phone range is tens of metres per hop. Multi-hop relaying extends reach; gateway devices (police vans, shelters with satellite backhaul) close the gaps.'],
    [T.rose, 'lock', 'Secure by design', 'Role-based access, signed messages and an audit trail. Exact family locations are never shared; missing-person details are restricted.'],
  ];
  const left = `<div class="box" style="background:${T.blue.bg};border-color:${T.blue.line}">
      <div class="sech"><span class="tag" style="background:${T.blue.acc}">FEASIBILITY</span><span class="sub">Real tools, on phones people already have.</span></div>
      <div style="display:grid;grid-template-rows:repeat(5,1fr);gap:10px;flex:1">${feas.map(([t, ico, title, body], i) => ic(i + 1, t, ico, title, body)).join('')}</div>
      <div class="src">Sources: StatCounter (mobile OS share, India); PIB (SACHET, Common Alerting Protocol)</div>
    </div>`;
  const segs = [
    [T.blue, 'landmark', 'Government', 'State & district disaster authorities, municipal bodies, police, fire and SDRF control rooms'],
    [T.mint, 'graduation-cap', 'Institutions', 'Universities (starting with our campus), hospitals, industrial areas, housing societies'],
    [T.cream, 'hand-heart', 'NGOs & volunteers', 'Relief logistics and needs tracking'],
    [T.pink, 'smartphone', 'Citizens', 'Free app: SOS, alerts, shelters and family safety'],
  ];
  const yes = `<span>${icon('circle-check', '#22a356', 19, 2.4)}Yes</span>`;
  const no = `<span style="color:#8a96a8">${icon('circle-x', '#e5384f', 19, 2.2)}No</span>`;
  const part = (s) => `<span>${icon('triangle-alert', '#efa214', 19, 2.2)}${s}</span>`;
  const rows = [
    ['Mesh chat apps (e.g. Bridgefy)', yes, part('Chat only'), no, no],
    ['Alert broadcasts (SMS, cell broadcast)', part('Receive only'), no, no, no],
    ['Emergency call & SOS apps', no, yes, part('Control room only'), no],
    ['Navigation apps', no, no, no, part('No closure / flood data')],
  ];
  const step = (ico, title, sub) => `<div class="st3" style="border-color:${T.mint.line}">${icon(ico, T.mint.acc, 26, 2)}<b>${title}</b>${sub}</div>`;
  const right = `<div class="box" style="background:${T.lav.bg};border-color:${T.lav.line}">
      <div class="sech"><span class="tag" style="background:${T.lav.acc}">MARKET USE</span><span class="sub">Connecting citizens, empowering responders, building safer communities.</span></div>
      <div class="sub2">WHO USES IT</div>
      <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:10px">${segs.map(([t, ico, title, body], i) => ic(i + 1, t, ico, title, body)).join('')}</div>
      <div class="li2">${badge('mountain', T.ice.acc, 32)}<span><b>Also:</b> mass gatherings, mines, hill and trekking routes with poor coverage.</span></div>
      <div style="display:grid;grid-template-columns:1fr 1.3fr;gap:10px;flex:1">
        <div class="ic" style="border-color:${T.cream.line};flex-direction:column;align-items:stretch;gap:10px">
          <div class="hd">${icon('indian-rupee', T.cream.acc, 22, 2.4)}<b>Business model</b></div>
          ${[
            ['heart', 'Free citizen app'],
            ['key-round', 'Annual licence per district or institution command centre'],
            ['handshake', 'CSR and disaster-resilience grants'],
            ['wrench', 'Setup, training and integration services'],
          ]
            .map(([i2, s]) => `<div class="li2">${badge(i2, T.cream.acc, 30)}<span>${s}</span></div>`)
            .join('')}
        </div>
        <div class="ic" style="border-color:${T.mint.line};flex-direction:column;align-items:stretch;gap:10px">
          <div class="hd">${icon('target', T.mint.acc, 22, 2.4)}<b>Go-to-market</b></div>
          <div class="steps3">${step('school', 'Campus pilot', 'our university')}${arrowR(T.mint.acc, 22)}${step('building-2', 'Chandigarh tricity', 'before the monsoon')}${arrowR(T.mint.acc, 22)}${step('landmark', 'State authorities', 'SDMAs')}</div>
          <div style="font-size:17px;color:#3d4d63"><b>Adoption through mock drills</b>, measured by:</div>
          <div class="chips" style="margin-top:0">${['SOS delivery rate in outages', 'Time from SOS to dispatch', 'Duplicate reports merged'].map((s) => pill(s, T.mint.bg, T.mint.ink)).join('')}</div>
        </div>
      </div>
      <div class="sub2">HOW WE DIFFER</div>
      <table class="cmp"><thead><tr><th>Existing option</th><th>Works without internet</th><th>Two-way reporting</th><th>Triage + dispatch</th><th>Hazard-aware routing</th></tr></thead>
      <tbody>${rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join('')}</tr>`).join('')}
      <tr class="us"><td>${BRAND}</td><td>${yes}</td><td>${yes}</td><td>${yes}</td><td>${yes}</td></tr></tbody></table>
    </div>`;
  return `<section class="slide" id="feasibility">
    ${titlebar('Feasibility & Market Use', 'Built on phones people already own and free, proven technology, with a clear path from a campus pilot to state authorities')}
    <div class="wrap" style="grid-template-columns:640px 1fr">${left}${right}</div>
  </section>`;
}

// ---------------------------------------------------------------- slide 3: methodology pipeline
function slideMethodology() {
  // The same SOS from the Chandigarh flood demo, followed through all seven steps.
  const DEMO_SOS = [
    'Citizen A, no signal: “4 people trapped, 1 badly injured”',
    '15:52 saved on the phone: STORED LOCALLY',
    'Phone B → Phone C → gateway: 3 hops, TTL 8 → 5',
    '16:00 gateway uploads; checksum OK; ACK sent back',
    'Merged with a neighbour’s report: P1, score 172',
    'Boat 02, Rescue Team 07 and Ambulance 04 suggested',
    '16:02 Citizen A’s phone shows ACKNOWLEDGED',
  ];
  const vrow = (ico, c, text) => `<div class="vrow">${icon(ico, c, 20, 2.2)}<span>${text}</span></div>`;
  const pr = (p, bg, text) => `<div class="vrow"><span class="prio" style="background:${bg}">${p}</span><span>${text}</span></div>`;
  const steps = [
    [T.pink, 'Data collection & incident reporting', 'Collect real-time information from many sources.',
      [vrow('users', T.pink.acc, 'Citizen reports'), vrow('siren', T.pink.acc, 'One-tap SOS'), vrow('megaphone', T.pink.acc, 'Official alerts (CAP)'), vrow('ambulance', T.pink.acc, 'Responder reports')],
      ['Text, photos, voice and GPS location', 'English, Hindi or Punjabi', 'Works offline: saved on the phone', 'Validated and formatted on entry'], 'MULTI-SOURCE INPUT'],
    [T.blue, 'Local-first storage & validation', 'Store and check every action on the device first.',
      [vrow('database', T.blue.acc, 'SQLite on the phone'), vrow('shield-check', T.blue.acc, 'Validated + checksummed'), vrow('layers', T.blue.acc, 'Outbox ordered by priority')],
      ['Nothing is lost without internet', 'Survives app restarts', 'Queued until a link appears', 'Low-battery mode: text before media'], 'RELIABLE OFFLINE STORAGE'],
    [T.lav, 'Peer-to-peer communication', 'Share and relay data between nearby phones.',
      [vrow('bluetooth', T.lav.acc, 'Bluetooth + Wi-Fi (Nearby)'), vrow('repeat', T.lav.acc, 'Store-and-forward hops'), vrow('copy-x', T.lav.acc, 'Duplicates dropped')],
      ['Reaches areas with no coverage', 'TTL and hop count stop loops', 'ACK travels back to the sender', 'Gateways (vans, shelters) bridge to the internet'], 'MESH NETWORK RELAY'],
    [T.mint, 'Synchronisation with server', 'Upload and sync when any connection is available.',
      [vrow('cloud-upload', T.mint.acc, 'Auto-upload on any link'), vrow('badge-check', T.mint.acc, 'Server ACK = delivered'), vrow('refresh-ccw', T.mint.acc, 'Retry with backoff')],
      ['Same SOS twice → stored once', 'Conflicts kept and flagged, never overwritten', 'Phones pull alerts and missions', 'Late, stale updates never overwrite newer ones'], 'EVENTUAL CONSISTENCY'],
    [T.cream, 'Incident triage & intelligence', 'Turn raw reports into structured, prioritised incidents.',
      [pr('P1', '#e5384f', 'Critical'), pr('P2', '#ef8a14', 'High'), pr('P3', '#d9ad00', 'Standard')],
      ['Extract type, location, people affected', 'Merge duplicate reports', 'Show reasons and confidence', 'Works without AI: rule-based fallback'], 'PRIORITISED DATA'],
    [T.ice, 'Resource allocation & coordination', 'Match incidents with the best available units.',
      [vrow('ambulance', T.ice.acc, 'Nearest unit by road ETA'), vrow('route', T.ice.acc, 'Avoids closed roads'), vrow('house', T.ice.acc, 'Safe shelters only')],
      ['Hazard-aware safe routes', 'Matches skills and equipment', 'Assign and track missions', 'Operator confirms every dispatch'], 'EFFICIENT RESPONSE'],
    [T.rose, 'Response, recovery & continuous update', 'Track progress, close incidents and support recovery.',
      [vrow('circle-check', T.rose.acc, 'Assigned'), vrow('circle-check', T.rose.acc, 'En route'), vrow('circle-check', T.rose.acc, 'On scene'), vrow('circle-check', T.rose.acc, 'Resolved')],
      ['Live status for everyone', 'Audit trail and history', 'Update maps, shelters and resources', 'Lessons learned for preparedness'], 'CLOSURE & IMPROVEMENT'],
  ];
  const cols = steps
    .map(
      ([t, title, desc, vis, bullets, label], i) => `<div class="stepc" style="background:${t.bg};border-color:${t.line}">
      <div class="sh"><i class="num" style="background:${t.acc};width:32px;height:32px;font-size:17px">${i + 1}</i><b>${title}</b></div>
      <div class="desc">${desc}</div>
      <div class="vis" style="border-color:${t.line}">${vis.join('')}</div>
      <ul>${bullets.map((b) => `<li>${b}</li>`).join('')}</ul>
      <div class="ex" style="border-color:${t.acc}"><small style="color:${t.ink}">DEMO · ONE SOS</small>${DEMO_SOS[i]}</div>
      <div class="lbl" style="background:${t.line};color:${t.ink}">${label}</div>
      ${i < steps.length - 1 ? `<div class="go">${icon('arrow-right', '#2f6fd8', 18, 3)}</div>` : ''}
    </div>`,
    )
    .join('');
  const strip = stripHtml('Key Principles of the Methodology', [
    ['shield', T.blue.acc, 'Graceful degradation', 'Core functions work offline'],
    ['database', T.mint.acc, 'Local-first design', 'Never lose critical information'],
    ['share-2', T.lav.acc, 'Redundant communication', 'Peer-to-peer, store-and-forward'],
    ['badge-check', T.cream.acc, 'Data verification', 'Combine sources, show confidence'],
    ['target', T.pink.acc, 'Explainable intelligence', 'Show why a priority was given'],
    ['users', T.ice.acc, 'People-centric', 'For citizens, responders, operators'],
  ]);
  return `<section class="slide" id="methodology">
    ${titlebar('Methodology of Disaster Management OS', 'A resilient, offline-first, people-centric disaster response system: seven steps from report to recovery')}
    <div class="pipe">${cols}</div>${strip}
  </section>`;
}

// ---------------------------------------------------------------- slide 4: implementation
function slideImplementation() {
  const f = (ico, c, text) => `<div>${icon(ico, c, 20, 2.2)}<span>${text}</span></div>`;
  const comp = (n, t, title, sub, body, extra = '') =>
    `<div class="comp" style="background:${t.bg};border-color:${t.line};${extra}"><div class="ch"><i class="num" style="background:${t.acc}">${n}</i><div><b>${title}</b><span>${sub}</span></div></div>${body}</div>`;
  const mode = (t, title, items) =>
    `<div style="background:#fff;border:1.5px solid ${t.line};border-radius:10px;padding:8px 10px;display:flex;flex-direction:column;gap:6px"><div style="font-size:14.5px;font-weight:800;color:${t.ink};letter-spacing:.05em">${title}</div>${items.map(([ico, s]) => `<div class="vrow">${icon(ico, t.acc, 19, 2.2)}<span>${s}</span></div>`).join('')}</div>`;
  const mobile = comp(1, T.blue, 'Mobile app (React Native)', 'Citizen & responder app, Android-first',
    `<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px">
       ${mode(T.blue, 'CITIZEN MODE', [['siren', 'One-tap SOS'], ['file-check', 'Report incident'], ['circle-check', 'I’m safe'], ['house', 'Find shelter'], ['map', 'Offline map']])}
       ${mode(T.blue, 'RESPONDER MODE', [['clipboard-check', 'Assigned missions'], ['navigation', 'Safe-route navigation'], ['activity', 'Status updates'], ['wifi-off', 'Works offline']])}
     </div>
     <div class="chips" style="margin-top:0">${['SQLite outbox', 'Kotlin Nearby module', 'EN · हिन्दी · ਪੰਜਾਬੀ', 'Low-battery mode'].map((s) => pill(s, '#fff', T.blue.ink)).join('')}</div>`);
  const backend = comp(2, T.mint, 'Backend services (FastAPI)', 'API, real-time and core logic',
    `<div class="feat">${[['server', 'REST API'], ['zap', 'WebSocket real-time'], ['brain', 'Incident & triage engine'], ['ambulance', 'Resource allocation'], ['route', 'Map & A* routing'], ['lock', 'Auth & role-based access'], ['refresh-ccw', 'Sync with devices (ACK)'], ['scroll-text', 'Audit log']].map(([i2, s]) => f(i2, T.mint.acc, s)).join('')}</div>`);
  const cc = comp(3, T.cream, 'Command centre web dashboard', 'React + Vite + TypeScript',
    `<div class="feat">${[['map', 'Live incident map'], ['badge-check', 'Triage & verification'], ['users', 'Resource allocation'], ['navigation', 'Responder tracking'], ['house', 'Shelter management'], ['chart-column', 'Analytics & metrics'], ['activity', 'Disaster simulation'], ['shield-check', 'Stale-data warnings']].map(([i2, s]) => f(i2, T.cream.acc, s)).join('')}</div>`);
  const sub = (s) => `<span style="font-weight:500;color:#4a5a70">${s}</span>`;
  const conn1 = `<div class="conn">
      <div>HTTPS / WebSocket<br>${sub('when online')}<div class="ln" style="margin-top:6px">${icon('arrow-left', '#2f6fd8', 18, 3)}<i></i>${icon('arrow-right', '#2f6fd8', 18, 3)}</div></div>
      <div><div class="ln" style="margin-bottom:6px">${icon('arrow-left', '#7a4fd6', 18, 3)}<i class="d"></i>${icon('bluetooth', '#7a4fd6', 22, 2.4)}<i class="d"></i>${icon('arrow-right', '#7a4fd6', 18, 3)}</div>Store & forward<br>${sub('via nearby phones when offline')}</div>
    </div>`;
  const conn2 = `<div class="conn"><div>HTTPS / WebSocket<div class="ln" style="margin:6px 0">${icon('arrow-left', '#2f6fd8', 18, 3)}<i></i>${icon('arrow-right', '#2f6fd8', 18, 3)}</div>${sub('real-time updates')}</div></div>`;
  const nodes = [
    [T.blue, 'smartphone', 'Mobile devices', 'React Native', 'Create reports, SOS and status updates'],
    [T.mint, 'database', 'Local data', 'SQLite outbox', 'Saved first; works without internet'],
    [T.lav, 'bluetooth', 'Peer-to-peer', 'Google Nearby Connections', 'Store-and-forward relay between phones'],
    [T.ice, 'cloud-upload', 'Sync layer', 'push · pull · ack', 'Uploads when a link appears; de-duplicates'],
    [T.cream, 'server', 'Backend server', 'FastAPI', 'Triage, allocation, routing and auth'],
    [T.pink, 'layers', 'Database', 'PostgreSQL + PostGIS', 'Incidents, resources, geo queries, audit'],
  ];
  const flow = nodes
    .map(
      ([t, ico, title, s, text], i) =>
        `<div class="fn" style="border-color:${t.line}"><div class="fh">${badge(ico, t.acc, 36)}<div><b>${title}</b><span>${s}</span></div></div><p>${text}</p>${i < nodes.length - 1 ? `<div class="go">${icon(i === nodes.length - 2 ? 'arrow-left-right' : 'arrow-right', '#2f6fd8', 24, 3)}</div>` : ''}</div>`,
    )
    .join('');
  const tile = ([ico, b, s], c) => `<div class="tile">${badge(ico, c, 36)}<div><b>${b}</b><span>${s}</span></div></div>`;
  const stack = [
    ['smartphone', 'Mobile app', 'React Native + Kotlin module'],
    ['database', 'Phone storage', 'SQLite'],
    ['bluetooth', 'Peer-to-peer', 'Google Nearby Connections'],
    ['monitor', 'Web dashboard', 'React + Vite + TypeScript'],
    ['map', 'Maps', 'MapLibre + OpenStreetMap'],
    ['route', 'Routing', 'A* on the OSM road graph, offline'],
    ['server', 'Backend', 'FastAPI (Python)'],
    ['layers', 'Database', 'PostgreSQL + PostGIS'],
    ['git-merge', 'ORM & migrations', 'SQLAlchemy + Alembic'],
  ];
  const deploy = [
    ['package', 'Docker', 'containerised services'],
    ['layers', 'docker-compose', 'one-command local stack'],
    ['git-merge', 'GitHub', 'version control'],
    ['workflow', 'CI/CD', 'GitHub Actions: tests + lint'],
  ];
  return `<section class="slide" id="implementation">
    ${titlebar('Implementation of Disaster Management OS', 'From architecture to deployment: how the pieces fit together')}
    <div class="wrap" style="grid-template-rows:auto auto 1fr">
      <div style="display:grid;grid-template-columns:1fr 132px 1fr 132px 1fr;gap:8px">${mobile}${conn1}${backend}${conn2}${cc}</div>
      ${comp(4, T.lav, 'System architecture & data flow', 'Every action is saved on the phone first, then travels by internet or by nearby phones', `<div class="flow">${flow}</div>`, 'background:#f7f4fe')}
      <div style="display:grid;grid-template-columns:1.85fr 1fr;gap:12px">
        ${comp(5, T.mint, 'Technology stack', 'Free, open and proven building blocks', `<div class="tiles">${stack.map((x) => tile(x, T.mint.acc)).join('')}</div>`)}
        ${comp(6, T.blue, 'Deployment & DevOps', 'Runs anywhere: cloud, or a laptop in the control room', `<div class="tiles" style="grid-template-columns:1fr 1fr">${deploy.map((x) => tile(x, T.blue.acc)).join('')}</div>`)}
      </div>
    </div>
  </section>`;
}

// ---------------------------------------------------------------- slide 5: methodology & implementation summary
function slideMethodImpl() {
  const states = [
    ['#22a356', 'ONLINE'],
    ['#d99a00', 'LIMITED'],
    ['#ef7a14', 'OFFLINE — 4 PEERS'],
    ['#e5384f', 'OFFLINE — QUEUED LOCALLY'],
  ];
  const meth = [
    [T.blue, 'shield', 'Design for the bad case', 'Four connectivity states, always visible on screen.', `<div class="chips">${states.map(([c, s]) => `<span class="pill2" style="background:#fff;border:1.5px solid ${c};color:${c}">● ${s}</span>`).join('')}</div>`],
    [T.mint, 'database', 'Local-first', 'Every action goes to the phone database and outbox first, then to the internet, a nearby phone or a later retry, until the server acknowledges it.'],
    [T.lav, 'repeat', 'Store-and-forward relay', 'Each message has an ID, priority, TTL, hop count, checksum and signature. Phones drop duplicates, cut the TTL each hop and never send it back.'],
    [T.pink, 'zap', 'Priority bandwidth', 'SOS and critical messages go first; photos and audio wait.', `<div class="chips" style="gap:5px">${[['SOS', '#e5384f'], ['Critical', '#ef7a14'], ['Important', '#d99a00'], ['Photos', '#8a96a8'], ['Audio', '#8a96a8']].map(([s, c]) => pill(s, c, '#fff')).join('')}</div>`],
    [T.cream, 'git-merge', 'Conflict-safe sync', 'The server accepts duplicates safely, keeps all evidence and flags contradictions instead of overwriting them.'],
    [T.ice, 'brain', 'Decision support, humans decide', 'Duplicates merged by distance, time, type and text; triage shows its reasons. Trust by source: official > responder-verified > several citizens > one citizen.'],
    [T.rose, 'route', 'Hazard-aware routing', 'A* on the real road network: closed roads are impassable, flood zones are penalised, full or unsafe shelters are excluded.'],
  ];
  const impl = [
    [T.blue, 'smartphone', 'Android app', 'React Native + Kotlin module for Google Nearby Connections; SQLite outbox; offline map; English / Hindi / Punjabi; low-battery mode.'],
    [T.cream, 'monitor', 'Command centre (web)', 'React + TypeScript + MapLibre; live updates over WebSocket with polling fallback; keeps working on last-known data and labels it stale.'],
    [T.mint, 'server', 'Backend', 'FastAPI (Python), PostgreSQL + PostGIS, role-based login (citizen / responder / command / admin) and an audit log.'],
    [T.lav, 'repeat', 'One shared relay engine', 'The TypeScript engine runs on phones and in the simulator; the Python server is checked against the same test vectors.'],
    [T.ice, 'map', 'Real map data', 'OpenStreetMap roads of Chandigarh–Mohali–Panchkula: 4,296 junctions and 6,116 road segments; demo flood zones on the Sukhna Choe, N-Choe and Ghaggar.'],
    [T.pink, 'sparkles', 'AI is optional', 'An LLM for report extraction, summaries and translation, with a rule-based fallback so everything works without it.'],
    [T.rose, 'activity', 'Failure simulator', 'Switches the network ONLINE / DEGRADED / OFFLINE and really blocks API calls, so judges can watch messages queue, relay and sync.'],
    [T.blue, 'package', 'Deployment', 'Docker; web on Vercel or Netlify; API on Render or Railway; managed PostgreSQL.'],
  ];
  const grid = (items) => items.map(([t, ico, title, body, extra = ''], i) => ic(i + 1, t, ico, title, body, extra)).join('');
  return `<section class="slide" id="methimpl">
    ${titlebar('Methodology & Implementation', 'Local-first, store-and-forward, safe and human-centred: built on one shared engine, real maps and a failure simulator')}
    <div class="wrap" style="grid-template-columns:1fr 1fr">
      <div class="box" style="background:${T.blue.bg};border-color:${T.blue.line}">
        <div class="sech"><span class="tag" style="background:${T.blue.acc}">METHODOLOGY</span><span class="sub">How the system stays useful when everything goes wrong.</span></div>
        <div style="display:grid;grid-template-columns:1fr 1fr;grid-template-rows:repeat(4,1fr);gap:10px;flex:1">${grid(meth)}
          <div class="quote" style="flex-direction:column;align-items:flex-start;justify-content:center;gap:6px">${icon('quote', '#9fc2ff', 28, 2.2)}<span>Every feature has a fallback. The system degrades step by step and never fails silently.</span></div>
        </div>
      </div>
      <div class="box" style="background:${T.mint.bg};border-color:${T.mint.line}">
        <div class="sech"><span class="tag" style="background:${T.mint.acc}">IMPLEMENTATION</span><span class="sub">How we are building it.</span></div>
        <div style="display:grid;grid-template-columns:1fr 1fr;grid-template-rows:repeat(4,1fr);gap:10px;flex:1">${grid(impl)}</div>
      </div>
    </div>
  </section>`;
}

const html = `<!doctype html><html><head><meta charset="utf-8"><title>Disaster Management OS slides</title><style>${css}</style></head>
<body>${slideProblem()}${slideMethodology()}${slideImplementation()}${slideMethodImpl()}${slideFlow()}${slideCommand()}${slideMobile()}${slideFeasibility()}</body></html>`;
const out = join(here, 'slides.html');
writeFileSync(out, html);

const browser = await puppeteer.launch({
  executablePath: process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe',
  headless: true,
  defaultViewport: { width: SW, height: 1000, deviceScaleFactor: 2 },
});
const page = await browser.newPage();
await page.goto(pathToFileURL(out).href, { waitUntil: 'load' });
await page.evaluate(() => document.fonts.ready);
for (const [id, name] of [
  ['problem', 'slide-02-problem-solution.png'],
  ['methodology', 'slide-03-methodology.png'],
  ['implementation', 'slide-04-implementation.png'],
  ['methimpl', 'slide-05-methodology-implementation.png'],
  ['flowchart', 'slide-06-flowchart.png'],
  ['command', 'slide-07-command-centre.png'],
  ['mobile', 'slide-08-mobile-app.png'],
  ['feasibility', 'slide-09-feasibility-market.png'],
]) {
  const el = await page.$(`#${id}`);
  await el.screenshot({ path: join(here, name) });
  console.info(`saved docs/slides/${name}`);
}
await browser.close();
