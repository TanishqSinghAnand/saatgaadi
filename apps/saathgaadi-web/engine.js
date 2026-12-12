// SaathGaadi pooling engine: sweep clustering by direction + capacity, local improvement,
// back-haul insertion, transparent load-km price split, and a one-request-one-trip baseline.
window.SG_ENGINE = (function () {
  const D = window.SG_DATA;
  const ROAD = 1.3;            // straight line -> road km factor
  const FIXED = 400;           // Rs per trip (loading, driver time)
  const PER_KM = 28;           // Rs per vehicle km
  const BACKHAUL_RATE = 0.6;   // return-leg shippers pay 60% of a solo trip
  const PREMIUM = 0.10;        // transporters earn 10% more per km than a solo hire
  const FEE = 0.05;            // platform fee on shipper payments
  const MAX_ANGLE = 55;        // degrees: keep pooled pickups in one direction

  const xy = (v) => D.villages[v];
  const dist = (a, b) => { const p = xy(a), q = xy(b); return Math.hypot(p[0] - q[0], p[1] - q[1]) * ROAD; };
  const toMandi = (v) => dist(v, D.MANDI);
  const angle = (v) => { const p = xy(v); return (Math.atan2(p[1], p[0]) * 180) / Math.PI; };
  const angDiff = (a, b) => { const d = Math.abs(a - b) % 360; return d > 180 ? 360 - d : d; };
  const solo = (km) => FIXED + PER_KM * 2 * km; // hire a whole vehicle, pay for the empty return

  function routeKm(stops) {
    let km = 0;
    for (let i = 1; i < stops.length; i++) km += dist(stops[i - 1], stops[i]);
    return km;
  }
  function orderPickups(reqs) {
    // farthest village first, then nearest-neighbour toward the mandi
    const villages = [...new Set(reqs.map((r) => r.from))];
    villages.sort((a, b) => toMandi(b) - toMandi(a));
    const out = [villages.shift()];
    while (villages.length) {
      const last = out[out.length - 1];
      villages.sort((a, b) => dist(last, a) - dist(last, b));
      out.push(villages.shift());
    }
    return out;
  }
  function tripKm(t) {
    const stops = orderPickups(t.reqs);
    const outKm = routeKm([...stops, D.MANDI]);
    const home = stops[0];
    const drops = orderReturn(t.back, home);
    const retKm = routeKm([D.MANDI, ...drops, home]);
    return { stops, drops, outKm, retKm };
  }
  function orderReturn(back, home) {
    const vs = [...new Set(back.map((b) => b.to))];
    vs.sort((a, b) => toMandi(a) - toMandi(b));
    return vs.filter((v) => v !== home).concat(vs.includes(home) ? [home] : []);
  }
  const load = (rs) => rs.reduce((s, r) => s + r.kg, 0);

  function pool(requests, backhauls, vehicles) {
    const t0 = performance.now();
    const CAP = Math.max(...vehicles.map((v) => v.cap));
    const trips = [];
    const windows = [...new Set(requests.map((r) => r.window))];
    // 1. sweep: sort by direction, open a new trip when full or the direction turns too far
    for (const w of windows) {
      const rs = requests.filter((r) => r.window === w).sort((a, b) => angle(a.from) - angle(b.from));
      let cur = null;
      for (const r of rs) {
        if (!cur || load(cur.reqs) + r.kg > CAP || angDiff(angle(cur.reqs[0].from), angle(r.from)) > MAX_ANGLE) {
          cur = { window: w, reqs: [], back: [] };
          trips.push(cur);
        }
        cur.reqs.push(r);
      }
    }
    // 2. local improvement: move single requests between trips when total km drops
    let improved = true, passes = 0;
    while (improved && passes < 20) {
      improved = false; passes++;
      for (const a of trips) for (const r of [...a.reqs]) {
        if (a.reqs.length === 1) continue;
        for (const b of trips) {
          if (a === b || b.window !== a.window || load(b.reqs) + r.kg > CAP) continue;
          const before = tripKm(a).outKm + tripKm(b).outKm;
          a.reqs.splice(a.reqs.indexOf(r), 1); b.reqs.push(r);
          const after = tripKm(a).outKm + tripKm(b).outKm;
          if (after < before - 0.5) { improved = true; break; }
          b.reqs.pop(); a.reqs.push(r);
        }
      }
    }
    // 2b. merge nearby trips in the same window when one vehicle is cheaper than two
    const cost = (t) => { const k = tripKm(t); return FIXED + PER_KM * (k.outKm + k.retKm); };
    let merged = true;
    while (merged) {
      merged = false;
      outer: for (const a of trips) for (const b of trips) {
        if (a === b || a.window !== b.window || load(a.reqs) + load(b.reqs) > CAP) continue;
        const m = { window: a.window, reqs: [...a.reqs, ...b.reqs], back: [] };
        if (cost(m) < cost(a) + cost(b) - 150) { trips.splice(trips.indexOf(b), 1); a.reqs = m.reqs; merged = true; break outer; }
      }
    }
    // 3. back-haul: put each return load on the trip whose way home it fits best
    for (const bh of [...backhauls].sort((a, b) => b.kg - a.kg)) {
      let best = null, bestExtra = Infinity;
      for (const t of trips) {
        if (load(t.back) + bh.kg > CAP) continue;
        const home = orderPickups(t.reqs)[0];
        const extra = dist(D.MANDI, bh.to) + dist(bh.to, home) - dist(D.MANDI, home);
        if (extra < bestExtra) { bestExtra = extra; best = t; }
      }
      if (best && bestExtra < 18) best.back.push(bh); else bh.unassigned = true;
    }
    // 4. vehicles: nearest free vehicle that can carry the load is offered first
    const used = new Set();
    trips.forEach((t, i) => {
      t.id = "T" + (i + 1);
      Object.assign(t, tripKm(t));
      const need = Math.max(load(t.reqs), load(t.back));
      // nearest vehicle that fits, preferring the smallest that does (50 kg spare ~ 1 km)
      const score = (v) => dist(v.base, t.stops[0]) + (v.cap - need) / 50;
      t.queue = vehicles.filter((v) => v.cap >= need).sort((a, b) => score(a) - score(b));
      t.vehicle = t.queue.find((v) => !used.has(v.id)) || t.queue[0];
      used.add(t.vehicle.id);
      t.status = "offered";
      price(t);
    });
    const ms = performance.now() - t0;
    return { trips, ms, unassignedBack: backhauls.filter((b) => b.unassigned) };
  }

  function price(t) {
    // Transporter is paid the full round trip at a 10% better per-km rate than today.
    const tripFare = (FIXED + PER_KM * (t.outKm + t.retKm)) * (1 + PREMIUM);
    const retCost = tripFare * (t.retKm / (t.outKm + t.retKm));
    // Return-leg shippers split the return leg by kg x km, never more than 60% of their own solo trip.
    const bw = t.back.map((b) => b.kg * toMandi(b.to));
    const BW = bw.reduce((a, b) => a + b, 0) || 1;
    const backPay = t.back.map((b, i) => {
      const s = solo(toMandi(b.to));
      return { ...b, km: toMandi(b.to), solo: s, share: bw[i] / BW, base: Math.min(retCost * (bw[i] / BW), BACKHAUL_RATE * s) };
    });
    const backRevenue = backPay.reduce((s, b) => s + b.base, 0);
    const outboundPool = tripFare - backRevenue;
    const weights = t.reqs.map((r) => r.kg * toMandi(r.from));
    const W = weights.reduce((a, b) => a + b, 0);
    t.shares = t.reqs.map((r, i) => {
      const share = weights[i] / W;
      const pays = outboundPool * share * (1 + FEE);
      const s = solo(toMandi(r.from));
      return { ...r, km: toMandi(r.from), share, pays, solo: s, saves: s - pays };
    });
    t.backShares = backPay.map((b) => ({ ...b, pays: b.base * (1 + FEE), saves: b.solo - b.base * (1 + FEE) }));
    t.earnOut = outboundPool;
    t.earnBack = backRevenue;
    t.earn = tripFare;
    t.tripFare = tripFare;
    t.outLoad = load(t.reqs); t.backLoad = load(t.back);
    t.fill = (t.outLoad + t.backLoad) / (2 * t.vehicle.cap);
    t.emptyKm = t.back.length ? 0 : t.retKm;
  }

  function metrics(requests, backhauls, res) {
    const all = [...requests, ...backhauls.filter((b) => !b.unassigned)];
    const kg = all.reduce((s, r) => s + r.kg, 0);
    // baseline: every request hires its own vehicle (1500 kg tempo) and returns empty
    const baseKm = all.reduce((s, r) => s + 2 * toMandi(r.type === "out" ? r.from : r.to), 0);
    const baseEmpty = baseKm / 2;
    const basePay = all.reduce((s, r) => s + solo(toMandi(r.type === "out" ? r.from : r.to)), 0);
    const caps = [...new Set(D.vehicles.map((v) => v.cap))].sort((a, b) => a - b);
    const fitCap = (kg) => caps.find((c) => c >= kg) || caps[caps.length - 1];
    const baseFill = all.reduce((s, r) => s + r.kg / fitCap(r.kg), 0) / all.length / 2;
    const T = res.trips;
    const ourKm = T.reduce((s, t) => s + t.outKm + t.retKm, 0);
    const ourEmpty = T.reduce((s, t) => s + t.emptyKm, 0);
    const ourPay = T.reduce((s, t) => s + t.shares.reduce((a, x) => a + x.pays, 0) + t.backShares.reduce((a, x) => a + x.pays, 0), 0);
    const ourFill = T.reduce((s, t) => s + t.fill, 0) / T.length;
    return {
      trips: [all.length, T.length], km: [baseKm, ourKm], emptyKm: [baseEmpty, ourEmpty],
      costPerKg: [basePay / kg, ourPay / kg], fill: [baseFill, ourFill], kg,
    };
  }

  // very small rule-based parser standing in for the speech model's slot-filling step
  const GOODS = { tomato: "Tomato", tamatar: "Tomato", pyaz: "Onion", onion: "Onion", potato: "Potato", aloo: "Potato", milk: "Milk cans", doodh: "Milk cans",
    cauliflower: "Cauliflower", gobhi: "Cauliflower", peas: "Peas", matar: "Peas", paddy: "Paddy", jhona: "Paddy", wheat: "Wheat", kanak: "Wheat",
    maize: "Maize", makki: "Maize", mustard: "Mustard", sarson: "Mustard", kinnow: "Kinnow", cabbage: "Cabbage", carrot: "Carrot", gajar: "Carrot" };
  const UNITS = { crate: 25, crates: 25, kg: 1, quintal: 100, quintals: 100, bag: 50, bags: 50, bori: 50 };
  function parse(text) {
    const t = text.toLowerCase();
    const out = { raw: text, conf: {} };
    const q = t.match(/(\d+)\s*(crates?|kg|quintals?|bags?|bori)/);
    if (q) { out.kg = +q[1] * UNITS[q[2]]; out.qty = q[1] + " " + q[2]; out.conf.kg = 0.96; }
    for (const k in GOODS) if (t.includes(k)) { out.goods = GOODS[k]; out.conf.goods = 0.94; break; }
    for (const v in D.villages) if (v !== D.MANDI && t.includes(v.toLowerCase())) { out.from = v; out.conf.from = 0.92; break; }
    out.to = D.MANDI; out.conf.to = /mandi|apmc/.test(t) ? 0.97 : 0.7;
    const day = /\bkall?\b|tomorrow/.test(t) ? "Tomorrow" : "Today";
    const slot = /savere|subah|morning/.test(t) ? "5-7 AM" : "9-11 AM";
    out.window = day + " " + slot; out.conf.window = 0.9;
    out.lang = /kall|savere|\bton\b/.test(t) ? "Punjabi-English" : /\bkal\b|subah|bhejna|\bse\b/.test(t) ? "Hindi-English" : "English";
    out.perishable = ["Tomato", "Milk cans", "Cauliflower", "Peas", "Kinnow", "Cabbage", "Carrot"].includes(out.goods);
    return out;
  }
  return { pool, metrics, parse, dist, toMandi, solo, FEE };
})();
