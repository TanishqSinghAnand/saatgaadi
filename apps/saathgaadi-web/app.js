(function () {
  const D = window.SG_DATA, E = window.SG_ENGINE, I18N = window.SG_I18N;
  const $ = (id) => document.getElementById(id);
  const rs = (n) => "₹" + Math.round(n).toLocaleString("en-IN");
  const COLORS = ["#2e6b57", "#c0553a", "#3b7ea1", "#8a5cb8", "#d08a1e", "#4f8a3a", "#a33f6b", "#2f5d8a", "#7a6a2e"];
  const hhmm = (m) => { m = Math.round(m); const h = Math.floor(m / 60), mm = String(m % 60).padStart(2, "0"); return `${h > 12 ? h - 12 : h}:${mm} ${h >= 12 ? "PM" : "AM"}`; };
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  // Demo personas. Choosing a role is a presentation shortcut, not authentication.
  const FARMER = "Simran Kaur", DRIVER_V = "V1";
  const LOCAL = ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);

  // API base, tried in order: ?api=..., the laptop server, the cloud server (config.js), same origin, then the built-in offline engine
  let API = "";
  const HDR = { "ngrok-skip-browser-warning": "1" };  // lets an ngrok tunnel skip its browser interstitial
  const caller = localStorage.getItem("sg_caller") || "app-" + Math.random().toString(36).slice(2, 8);
  localStorage.setItem("sg_caller", caller);
  // offline bookings saved on this phone; dropped if they name villages the built-in district does not have (e.g. old Kolar data)
  const saved = JSON.parse(localStorage.getItem("sg_requests") || "null");
  const savedOk = Array.isArray(saved) && saved.every((r) => r && r.from in D.villages);

  const state = {
    live: false,
    requests: savedOk ? saved : D.requests.map((r) => ({ ...r })),
    me: localStorage.getItem("sg_me"),
    log: [], sampleIdx: 0, passed: new Set(), villages: D.villages, mandi: D.MANDI, vehicles: D.vehicles, windows: null,
    key: "khanna", home: "Samrala", samples: null, districts: [], lang: localStorage.getItem("sg_lang"),
    role: localStorage.getItem("sg_role"), tariff: null, sortPay: localStorage.getItem("sg_sort") === "1", msg: "",
  };

  // ---------- language ----------
  const L = () => I18N[state.lang] || I18N.en;  // missing keys fall back to English
  function t(key, vars = {}) {
    const s = L()[key] !== undefined ? L()[key] : I18N.en[key] !== undefined ? I18N.en[key] : key;
    return String(s).replace(/\{(\w+)\}/g, (m, k) => (vars[k] !== undefined ? vars[k] : m));
  }
  const dayNames = () => L().days || I18N.en.days;
  const winText = (w) => String(w).replace("Tomorrow", t("tomorrow"));
  function applyI18n() { document.querySelectorAll("[data-t]").forEach((el) => { el.textContent = t(el.dataset.t); }); }
  const LANGS = [["hi", "हिं"], ["pa", "ਪੰ"], ["en", "EN"]];
  function showLang() { $("lang").textContent = (LANGS.find((l) => l[0] === state.lang) || LANGS[2])[1]; applyI18n(); }
  $("lang").onclick = () => {
    const i = LANGS.findIndex((l) => l[0] === state.lang);
    state.lang = LANGS[(i + 1) % LANGS.length][0];
    localStorage.setItem("sg_lang", state.lang); showLang(); show();
  };
  let res = { trips: [], ms: 0 }, met = null;

  async function call(path, opts = {}) {
    const r = await fetch(API + path, { headers: { "Content-Type": "application/json", ...HDR }, ...opts });
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText);
    return r.json();
  }

  // ---------- data layer: live API, or the built-in engine when offline ----------
  function fromApi(j) {
    const vById = Object.fromEntries(state.vehicles.map((v) => [v.id, v]));
    return {
      id: j.id, window: j.window, status: j.status, vehicle: j.vehicle, stops: j.stops, drops: j.drops,
      reqs: j.shares.map((s) => ({ id: s.id, shipper: s.shipper, goods: s.goods, kg: s.kg, from: s.from })),
      back: j.back_shares.map((b) => ({ goods: b.goods, to: b.to, kg: b.kg })),
      shares: j.shares, earnOut: j.earn_out, earnBack: j.earn_back, earn: j.fare, tripFare: j.fare, subsidy: j.subsidy,
      outKm: j.out_km, retKm: j.ret_km, outLoad: j.out_load, backLoad: j.back_load, fill: j.fill,
      queue: j.queue.map((id) => vById[id]).filter(Boolean), times: j.pickup_times, arrive: j.arrive_mandi_minute,
    };
  }
  async function load() {
    if (state.live) {
      const [dist, trips, m, ev] = await Promise.all([call("/api/district"), call("/api/trips"), call("/api/metrics"), call("/api/events?limit=20")]);
      state.villages = dist.villages; state.mandi = dist.mandi; state.vehicles = dist.vehicles; state.windows = dist.windows;
      state.key = dist.key; state.home = dist.home; state.samples = dist.samples; state.districts = dist.available; state.tariff = dist.tariff;
      if (!LANGS.some((l) => l[0] === state.lang)) state.lang = "pa";  // both demo districts are in Punjab; also replaces an old saved "kn"
      res = { trips: trips.map(fromApi), ms: m.ms, solver: m.solver };
      const b = m.baseline, p = m.pooled;
      met = { trips: [b.trips, p.trips], km: [b.km, p.km], emptyKm: [b.empty_km, p.empty_km], costPerKg: [b.cost_per_kg, p.cost_per_kg],
              fill: [b.fill, p.fill], kg: p.kg, late: p.late_trips };
      state.log = ev.filter((e) => e.kind === "offer").map((e) => ({ text: e.text, sub: e.sub }));
    } else {
      const back = D.backhauls.map((x) => ({ ...x }));
      res = E.pool(state.requests, back, D.vehicles);
      res.solver = "built-in";
      met = E.metrics(state.requests, back, res);
      localStorage.setItem("sg_requests", JSON.stringify(state.requests));
    }
    if (!ME_V || !state.vehicles.some((v) => v.id === ME_V.id)) ME_V = state.vehicles.find((v) => v.id === DRIVER_V) || state.vehicles[0];
  }
  const tripOf = (rid) => res.trips.find((t) => t.reqs.some((r) => r.id === rid));

  // ---------- roles and routing ----------
  const SCREENS = { farmer: ["farmer", "book", "trip"], driver: ["offers", "pool"], mandi: ["pool"] };
  const HOME = { farmer: "farmer", driver: "offers", mandi: "pool" };
  const ROLE_OF = { farmer: "farmer", book: "farmer", trip: "farmer", offers: "driver", pool: "mandi" };
  function setRole(r) {
    state.role = r; localStorage.setItem("sg_role", r);
    if (r === "farmer") localStorage.setItem("sg_name", FARMER);  // voice bookings from this phone are Simran's
  }
  function roleLabel(name) {
    if (name === "login") return t("demo_signin").split(":")[0];
    if (state.role === "driver" && name !== "pool") return `${ME_V.owner} · ${ME_V.type} ${ME_V.reg}`;
    if (name === "pool") return `Mandi · ${state.mandi}`;
    return `${FARMER} · ${state.home}`;
  }
  function show() {
    let [name, q] = (location.hash.slice(1) || "").split("?");
    const params = new URLSearchParams(q || "");  // e.g. #trip?id=R3, #offers?demo&v=V5
    if (params.get("role") && SCREENS[params.get("role")]) setRole(params.get("role"));
    if (!state.role && ROLE_OF[name]) setRole(ROLE_OF[name]);  // an old deep link still opens its screen
    if (!state.role || name === "login" || !name) name = state.role && name !== "login" ? HOME[state.role] : "login";
    else if (!SCREENS[state.role].includes(name)) name = HOME[state.role];
    document.querySelectorAll(".screen").forEach((s) => s.classList.toggle("on", s.id === "s-" + name));
    document.querySelectorAll(".tabs a").forEach((a) => { a.hidden = !a.dataset.roles.split(" ").includes(state.role); a.classList.toggle("on", a.dataset.s === name); });
    $("tabs").hidden = name === "login";
    $("switchRole").hidden = name === "login";
    if (params.get("id")) state.me = params.get("id");
    if (params.get("v")) ME_V = state.vehicles.find((x) => x.id === params.get("v")) || ME_V;
    $("role").textContent = roleLabel(name);
    ({ login: renderLogin, farmer: renderFarmer, book: renderBook, trip: renderTrip, offers: renderOffers, pool: renderPool }[name])(params.has("demo"));
    window.scrollTo(0, 0);
  }
  window.addEventListener("hashchange", show);
  const online = () => { if (!state.live) $("offline").classList.add("on"); };
  window.addEventListener("online", online); window.addEventListener("offline", online);
  $("switchRole").onclick = () => { location.hash = "#login"; };

  // ---------- ROLE ENTRY ----------
  function renderLogin() {
    $("loginFarmer").textContent = `${FARMER} · ${state.home}`;
    $("loginDriver").textContent = `${ME_V.owner} · ${ME_V.type}, ${ME_V.cap} kg · ${ME_V.base}`;
    document.querySelectorAll(".role-btn").forEach((b) => (b.onclick = () => { setRole(b.dataset.role); location.hash = "#" + HOME[b.dataset.role]; }));
    $("resetBox").hidden = !(LOCAL && state.live && API === "");  // the server refuses it from anywhere else too
    $("resetMsg").textContent = state.msg; state.msg = "";
  }
  $("btnReset").onclick = async () => {
    $("btnReset").disabled = true;
    try {
      await call("/api/demo/reset", { method: "POST" });
      ["sg_me", "sg_requests"].forEach((k) => localStorage.removeItem(k));
      state.me = null; state.passed.clear(); state.demoDone = false; ME_V = null; $("chat").innerHTML = "";
      await load(); state.msg = t("reset_done");
    } catch (e) { state.msg = e.message; }
    $("btnReset").disabled = false; renderLogin();
  };

  // ---------- FARMER HOME ----------
  const GOODS = ["Potato", "Paddy", "Wheat", "Maize", "Cauliflower", "Peas", "Mustard", "Kinnow", "Milk cans", "Tomato", "Onion"];
  const pillOf = (st) => ({ offered: ["st_offered", "offered"], accepted: ["st_accepted", ""], needs_vehicle: ["st_needs_vehicle", "warn"], unplanned: ["st_unplanned", "warn"] }[st] || ["st_unplanned", "warn"]);
  function dateText(iso, weekday) {
    const d = new Date(iso + "T00:00:00"), tm = new Date(); tm.setDate(tm.getDate() + 1);
    const tomorrow = d.toDateString() === tm.toDateString();
    return `${dayNames()[weekday]} ${d.getDate()}${tomorrow ? " · " + t("tomorrow") : ""}`;
  }
  async function renderFarmer() {
    $("fHello").textContent = t("hello", { name: FARMER.split(" ")[0] });
    $("fSub").textContent = t("farmer_sub", { village: state.home, mandi: state.mandi });
    $("fMsg").innerHTML = state.msg ? `<div class="card muted">${esc(state.msg)}</div>` : ""; state.msg = "";
    if (!state.live) {
      $("fNext").innerHTML = `<div class="card muted">${esc(t("needs_server"))}</div>`;
      $("fBookings").innerHTML = $("fOrders").innerHTML = ""; return;
    }
    let f;
    try { f = await call(`/api/farmer?name=${encodeURIComponent(FARMER)}`); } catch (e) { $("fNext").innerHTML = `<div class="card muted">${esc(e.message)}</div>`; return; }
    const order = { unplanned: 0, needs_vehicle: 1, offered: 2, accepted: 3 };
    const bks = f.bookings.slice().sort((a, b) => (a.window > b.window) - (a.window < b.window) || ((a.trip && a.trip.pickup_minute) || 0) - ((b.trip && b.trip.pickup_minute) || 0));
    const next = bks.slice().sort((a, b) => order[a.state] - order[b.state])[0];
    let nx = t("next_none"), warn = false;
    if (next && (next.state === "unplanned" || next.state === "needs_vehicle")) { nx = t("next_unplanned", { kg: next.kg, goods: next.goods }); warn = true; }
    else if (next && next.state === "accepted") nx = t("next_accepted", { village: next.from, time: hhmm(next.trip.pickup_minute) });
    else if (next) nx = t("next_offered", { goods: next.goods, window: winText(next.window) });
    $("fNext").innerHTML = `<div class="card next ${warn ? "warn" : ""}"><b>${esc(t("next_title"))}</b>${esc(nx)}</div>`;
    $("fBookings").innerHTML = bks.map(bookingCard).join("") || `<div class="card muted">${esc(t("no_bookings"))}</div>`;
    $("fOrders").innerHTML = f.recurring.map(orderCard).join("") || `<div class="card muted">${esc(t("no_orders"))}</div>`;
    $("fBookings").querySelectorAll("button[data-split]").forEach((b) => (b.onclick = () => previewSplit(b.dataset.split, $("split-" + b.dataset.split))));
    $("fOrders").querySelectorAll("button[data-o]").forEach((b) => (b.onclick = () => orderAction(b, f.recurring.find((o) => o.id === b.dataset.o))));
  }
  function bookingCard(b) {
    const tr = b.trip, [pk, pc] = pillOf(b.state);
    const when = winText(b.window);
    let body;
    if (tr) {
      const n = tr.neighbours, veh = { owner: tr.vehicle.owner, type: tr.vehicle.type.toLowerCase() };
      body = `<div class="money"><div><small>${esc(t("you_pay"))}</small><br><b>${rs(tr.pays)}</b></div>
        <div style="text-align:right"><s>${esc(t("alone", { solo: rs(tr.solo) }))}</s><br><span class="save">${esc(t("you_save", { x: rs(tr.saves) }))}</span></div></div>
        <p>${esc(t("pickup_at", { time: hhmm(tr.pickup_minute) }))} · ${esc(t(n > 1 ? "with_n" : n ? "with_1" : "with_0", { n, ...veh }))}</p>
        <div class="row-btns"><button class="ghost" onclick="location.hash='#trip?id=${esc(b.id)}'">${esc(t("see_trip"))}</button></div>`;
    } else {
      body = `<p>${esc(t("unplanned_msg"))}</p>${b.too_big ? `<p><b>${esc(t("too_big_msg", { kg: b.kg, cap: b.max_cap }))}</b></p>` : ""}
        <p class="muted">${esc(t("fallback_opts"))}</p>
        ${b.too_big && !b.recurring ? `<div class="row-btns"><button data-split="${esc(b.id)}">${esc(t("split_btn"))}</button></div><div id="split-${esc(b.id)}"></div>` : ""}`;
    }
    return `<div class="card bk"><h4><span>${esc(b.goods)}, ${b.kg} kg</span><span class="pill ${pc}">${esc(t(pk))}</span></h4>
      <div class="sub">${esc(b.from)} → ${esc(state.mandi)} · ${esc(when)}${b.recurring ? " · ↻" : ""}</div>${body}</div>`;
  }
  async function previewSplit(bid, box) {
    box.innerHTML = `<div class="split">${esc(t("split_working"))}</div>`;
    let p;
    try { p = await call(`/api/bookings/${encodeURIComponent(bid)}/split/preview`, { method: "POST" }); }
    catch (e) { box.innerHTML = `<div class="split">${esc(e.message)}</div>`; return; }
    const parts = p.parts.map((x, i) => `<li><b>${esc(t("split_part", { i: i + 1, kg: x.kg }))}</b><br>${x.trip
      ? esc(t("split_on", { owner: x.trip.vehicle.owner, type: x.trip.vehicle.type.toLowerCase(), time: hhmm(x.trip.pickup_minute), pays: rs(x.trip.pays) }))
      : esc(t("split_none"))}</li>`).join("");
    const total = p.feasible ? `<p>${esc(t("split_total", { pays: rs(p.parts.reduce((s, x) => s + x.trip.pays, 0)), solo: rs(p.parts.reduce((s, x) => s + x.trip.solo, 0)) }))}</p>` : `<p>${esc(t("split_infeasible"))}</p>`;
    box.innerHTML = `<div class="split"><b>${esc(t("split_title"))}</b><p class="muted">${esc(t("split_note"))}</p><ul>${parts}</ul>${total}
      <div class="row-btns">${p.feasible ? `<button class="ok">${esc(t("split_confirm"))}</button>` : ""}<button class="ghost keep">${esc(t("split_keep"))}</button></div></div>`;
    box.querySelector(".keep").onclick = () => { box.innerHTML = ""; };
    const ok = box.querySelector(".ok");
    if (ok) ok.onclick = async () => {
      ok.disabled = true;
      try { await call(`/api/bookings/${encodeURIComponent(bid)}/split/confirm`, { method: "POST", body: JSON.stringify({ parts: p.parts.map((x) => x.kg) }) }); state.msg = t("split_after"); }
      catch (e) { state.msg = e.message; }
      await load(); renderFarmer();
    };
  }
  function orderCard(o) {
    const active = o.status === "active";
    const ups = o.upcoming.map((u) => `<li class="${u.state}"><span>${esc(dateText(u.date, u.weekday))}</span><span>${esc(t("u_" + u.state))}</span></li>`).join("");
    return `<div class="card bk"><h4><span>${esc(o.goods)}, ${o.kg} kg</span><span class="pill ${active ? "" : "offered"}">${esc(t(active ? "ord_active" : "ord_paused"))}</span></h4>
      <div class="sub">${esc(t("every", { days: o.days.map((d) => dayNames()[d]).join(", ") }))} · ${esc(o.village)} · ${esc(winText(o.window))}</div>
      <b class="muted">${esc(t("next7"))}</b><ul class="upc">${ups}</ul>
      <div class="row-btns"><button class="ghost" data-o="${esc(o.id)}" data-a="${active ? "pause" : "resume"}">${esc(t(active ? "pause" : "resume"))}</button>
        <button class="ghost" data-o="${esc(o.id)}" data-a="edit">${esc(t("edit"))}</button>
        <button class="warn" data-o="${esc(o.id)}" data-a="cancel">${esc(t("cancel_order"))}</button></div></div>`;
  }
  async function orderAction(btn, o) {
    const a = btn.dataset.a;
    if (a === "edit") return openForm(o);
    if (a === "cancel" && !btn.dataset.sure) { btn.dataset.sure = "1"; btn.textContent = t("cancel_sure"); return; }  // two taps instead of a browser dialog
    btn.disabled = true;
    try { await call(`/api/recurring/${encodeURIComponent(o.id)}/${a}`, { method: "POST" }); } catch (e) { state.msg = e.message; }
    await load(); renderFarmer();
  }
  function openForm(order) {
    const f = $("fForm"), o = order || { goods: "Potato", kg: 300, village: state.home, window: Object.keys(state.windows || {})[0], days: [] };
    const villages = Object.keys(state.villages).filter((v) => v !== state.mandi);
    const opt = (list, cur, label = (x) => x) => list.map((x) => `<option value="${esc(x)}" ${x === cur ? "selected" : ""}>${esc(label(x))}</option>`).join("");
    f.innerHTML = `<label>${esc(t("form_goods"))}</label><select name="goods">${opt(GOODS.includes(o.goods) ? GOODS : [o.goods, ...GOODS], o.goods)}</select>
      <label>${esc(t("form_kg"))} <span class="muted">${esc(t("form_kg_hint"))}</span></label><input name="kg" type="number" min="1" max="5000" step="1" value="${o.kg}" required>
      <label>${esc(t("form_village"))}</label><select name="village">${opt(villages, o.village)}</select>
      <label>${esc(t("form_window"))}</label><select name="window">${opt(Object.keys(state.windows || {}), o.window, winText)}</select>
      <label>${esc(t("form_repeat"))}</label><div class="days">${dayNames().map((d, i) => `<label><input type="checkbox" name="day" value="${i}" ${o.days.includes(i) ? "checked" : ""}>${esc(d)}</label>`).join("")}</div>
      <div class="row-btns"><button type="button" class="ghost" id="fCancel">${esc(t("cancel"))}</button><button type="submit" id="fSave"></button></div>`;
    const days = () => [...f.querySelectorAll("input[name=day]:checked")].map((x) => +x.value);
    const label = () => { $("fSave").textContent = t(order ? "save_edit" : days().length ? "save_repeat" : "save_once"); };
    f.querySelectorAll("input[name=day]").forEach((x) => (x.onchange = label)); label();
    $("fCancel").onclick = () => { f.hidden = true; };
    f.onsubmit = async (ev) => {
      ev.preventDefault();
      const v = Object.fromEntries(new FormData(f)), body = { goods: v.goods, kg: +v.kg, village: v.village, window: v.window };
      if (order && !days().length) { state.msg = t("form_repeat"); return renderFarmer(); }
      $("fSave").disabled = true;
      try {
        if (order) await call(`/api/recurring/${encodeURIComponent(order.id)}`, { method: "PUT", body: JSON.stringify({ farmer: FARMER, days: days(), ...body }) });
        else if (days().length) await call("/api/recurring", { method: "POST", body: JSON.stringify({ farmer: FARMER, days: days(), ...body }) });
        else await call("/api/bookings", { method: "POST", body: JSON.stringify({ shipper: FARMER, ...body }) });
        f.hidden = true;
      } catch (e) { state.msg = e.message; }
      $("fSave").disabled = false;
      await load(); renderFarmer();
    };
    f.hidden = false; f.scrollIntoView({ block: "start" });
  }
  $("fNew").onclick = () => ($("fForm").hidden ? openForm(null) : ($("fForm").hidden = true));
  $("fVoice").onclick = () => { location.hash = "#book"; };

  // ---------- BOOK ----------
  const SAMPLES = [
    "Kall savere 12 bori aloo Doraha ton Khanna mandi bhejne ne",
    "Kal subah 4 quintal gobhi Payal se Khanna mandi bhejna hai",
    "Tomorrow morning 12 crates peas from Sirhind to Khanna mandi",
  ];
  const LANG = { hi: "Hindi", en: "English", pa: "Punjabi" };
  function bubble(cls, html) {
    const d = document.createElement("div");
    d.className = "msg " + cls; d.innerHTML = html;
    $("chat").appendChild(d); d.scrollIntoView({ block: "end" }); return d;
  }
  function wave(sec) {
    let bars = "";
    for (let i = 0; i < 26; i++) bars += `<i style="height:${4 + Math.round(Math.abs(Math.sin(i * 1.7)) * 16)}px"></i>`;
    return `<div class="wave">${bars}<span>0:${String(sec).padStart(2, "0")}</span></div>`;
  }
  function renderBook(demo) {
    const samples = state.samples || SAMPLES;
    $("samples").innerHTML = samples.map((s, i) => `<button data-i="${i}">“${esc(s)}”</button>`).join("");
    $("samples").querySelectorAll("button").forEach((b) => (b.onclick = () => sendVoice(samples[+b.dataset.i])));
    if (demo && !$("chat").children.length) { sendVoice(samples[0], true); $("samples").innerHTML = ""; }
  }
  // normalise the server's and the built-in parser's output into one shape
  function slotsOf(p) {
    if (p.slots) {
      const s = p.slots;
      return { lang: LANG[p.lang], goods: s.goods.value, kg: s.kg.value, qty: s.kg.said, from: s.from.value, to: s.to.value,
               window: s.window.value, conf: { goods: s.goods.conf, kg: s.kg.conf, from: s.from.conf, to: s.to.conf, window: s.window.conf },
               missing: p.missing, say: p.say, perishable: p.perishable, text: p.text, stuck: p.stuck, unsure: p.unsure || [] };
    }
    return { lang: p.lang, goods: p.goods, kg: p.kg, qty: p.qty, from: p.from, to: p.to, window: p.window, conf: p.conf,
             missing: ["goods", "kg", "from"].filter((k) => !p[k]), say: null, perishable: p.perishable };
  }
  async function sendVoice(text, autoConfirm) {
    bubble("me", wave(4 + (text.length % 5)) + `“${esc(text)}”`);
    let p;
    try { p = slotsOf(state.live ? await call("/api/voice/parse", { method: "POST", body: JSON.stringify({ text, caller, shipper: localStorage.getItem("sg_name") || "App user" }) }) : E.parse(text)); }
    catch (e) { bubble("sys", "Could not understand that. Please try again."); return; }
    return showParsed(p, autoConfirm);
  }
  async function sendAudio(blob, secs) {
    const me = bubble("me", wave(Math.max(1, Math.round(secs))) + "<i>Listening…</i>");
    const fd = new FormData();
    fd.append("audio", blob, "note.webm"); fd.append("caller", caller);
    fd.append("shipper", localStorage.getItem("sg_name") || "App user"); if (state.lang) fd.append("lang", state.lang);
    let j;
    try {
      const r = await fetch(API + "/api/voice/audio", { method: "POST", body: fd, headers: HDR });
      j = await r.json(); if (!r.ok) throw new Error(j.detail || r.statusText);
    } catch (e) { me.innerHTML = wave(Math.round(secs)) + "<i>Could not hear that</i>"; bubble("sys", esc(e.message)); return; }
    me.innerHTML = wave(Math.round(secs)) + `“${esc(j.asr.text || "…")}”<span class="asr">${esc(j.asr.model)} · ${j.asr.seconds}s</span>`;
    if (!j.slots) { bubble("sys", esc(j.say)); return; }
    return showParsed(slotsOf(j));
  }
  const YES_WORD = { Hindi: "Haan / Yes", "Hindi-English": "Haan / Yes", Punjabi: "Haanji / Yes", "Punjabi-English": "Haanji / Yes" };
  function heardTable(p) {
    const c = (k) => (p[k] && p.conf[k] ? `<span class="conf">${Math.round(p.conf[k] * 100)}%</span>` : "");
    const v = (k, x) => (p[k] ? `<b>${esc(x)}</b>` : `<span class="muted">not heard yet</span>`);
    return `<table class="booking">
        <tr><td>Goods</td><td>${v("goods", p.goods)}${c("goods")}</td></tr>
        <tr><td>Quantity</td><td>${v("kg", `${p.qty || p.kg + " kg"} (${p.kg} kg)`)}${c("kg")}</td></tr>
        <tr><td>Pickup</td><td>${v("from", p.from)}${c("from")}</td></tr>
        <tr><td>Drop</td><td>${v("to", p.to)}${c("to")}</td></tr>
        <tr><td>When</td><td>${v("window", p.window)}${c("window")}</td></tr>
      </table>`;
  }
  // the farmer fixes what the speech model missed or guessed; the booking still needs their yes afterwards
  function fixForm(p) {
    const villages = Object.keys(state.villages).filter((v) => v !== state.mandi);
    const opt = (list, cur, blank) => (blank ? `<option value="">${blank}</option>` : "") + list.map((x) => `<option ${x === cur ? "selected" : ""}>${esc(x)}</option>`).join("");
    const box = bubble("sys", `${p.text ? `I heard: “${esc(p.text)}”<br>` : ""}Please pick or type what is wrong:
      <form class="form fix"><label>Goods</label><select name="goods">${opt(GOODS.includes(p.goods) || !p.goods ? GOODS : [p.goods, ...GOODS], p.goods, p.goods ? "" : "Choose…")}</select>
      <label>Quantity (kg)</label><input name="kg" type="number" min="1" max="5000" value="${p.kg || ""}">
      <label>Pickup village</label><select name="village">${opt(villages, p.from, p.from ? "" : "Choose…")}</select>
      <label>Pickup time</label><select name="window">${opt(Object.keys(state.windows || {}), p.window)}</select>
      <div class="yesno"><button type="submit" class="ok">Use these</button><button type="button" class="ghost restart">Start over</button></div></form>`);
    const f = box.querySelector("form");
    f.onsubmit = async (ev) => {
      ev.preventDefault();
      const v = Object.fromEntries(new FormData(f)), body = { caller };
      for (const k of ["goods", "village", "window"]) if (v[k]) body[k] = v[k];
      if (+v.kg > 0) body.kg = +v.kg;
      let r;
      try { r = await call("/api/voice/correct", { method: "POST", body: JSON.stringify(body) }); }
      catch (e) { bubble("sys", esc(e.message)); return; }
      f.remove(); showParsed(slotsOf(r));
    };
    box.querySelector(".restart").onclick = async () => {
      f.remove();
      await call("/api/voice/reply", { method: "POST", body: JSON.stringify({ text: "nahi", caller }) }).catch(() => {});
      bubble("sys", "Okay, please say it again.");
    };
  }
  async function showParsed(p, autoConfirm) {
    $("samples").innerHTML = "";
    document.querySelectorAll("#chat form.fix").forEach((f) => f.closest(".msg").remove());  // a newer turn replaces an open correction
    if (p.missing.length) {  // show what was kept from earlier turns, then ask for the next detail
      bubble("sys", `So far:${heardTable(p)}${esc(p.say || "Please say it again with the village and quantity.")}`);
      if (p.stuck && state.live) fixForm(p);  // the same question again: let the farmer pick it instead
      return;
    }
    const unsure = (p.unsure || []).filter((k) => k !== "to" && k !== "window");
    const sys = bubble("sys",
      `I heard (${p.lang}):${heardTable(p)}${unsure.length ? `<b>Please check: ${unsure.map((k) => ({ goods: "goods", kg: "quantity", from: "pickup village" }[k])).join(", ")}.</b> Tap Change if it is wrong.<br>` : ""}${p.say ? esc(p.say) : "Say <b>“haan”</b> or tap to confirm."}
      <div class="yesno"><button class="ok">${YES_WORD[p.lang] || "Yes"}</button><button class="ghost no">Change</button></div>`);
    const confirm = async () => {
      const yn = sys.querySelector(".yesno"); if (yn) yn.remove();
      let id;
      if (state.live) {
        const r = await call("/api/voice/reply", { method: "POST", body: JSON.stringify({ text: "haan", caller }) });
        id = r.booking_id;
      } else {
        id = "R" + (state.requests.length + 1) + "x";
        state.requests.push({ id, shipper: "You", goods: p.goods, kg: p.kg, from: p.from, to: D.MANDI, window: p.window.includes("5-7") ? D.W1 : D.W2, perishable: p.perishable, type: "out" });
      }
      state.me = id; localStorage.setItem("sg_me", id);
      await load();
      const t = tripOf(id);
      if (!t) { bubble("sys", `Saved, but no pooled vehicle can take this load in this window yet. No vehicle has been booked.<div class="yesno"><button class="ghost" onclick="location.hash='#farmer'">See options</button></div>`); return; }
      const mine = t.shares.find((s) => s.id === id), n = t.reqs.length - 1;
      bubble("sys", `Booked. Pooled with <b>${n} ${n === 1 ? "neighbour" : "neighbours"}</b> on ${esc(t.vehicle.owner)}'s ${esc(t.vehicle.type.toLowerCase())} (${esc(t.vehicle.reg)}).<br>Your share <b>${rs(mine.pays)}</b> instead of ${rs(mine.solo)} for a solo trip.<div class="yesno"><button class="ghost" onclick="location.hash='#trip'">See my trip</button></div>`);
    };
    sys.querySelector(".ok").onclick = confirm;
    sys.querySelector(".no").onclick = async () => {
      sys.querySelector(".yesno").remove();
      if (state.live) return fixForm(p);
      bubble("sys", "Okay, please say it again.");
    };
    if (autoConfirm) await confirm();
  }
  let rec = null;
  $("mic").onclick = async () => {
    const canRecord = state.live && navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder;
    if (!canRecord) { const s = state.samples || SAMPLES; sendVoice(s[state.sampleIdx % s.length]); state.sampleIdx++; return; }
    if (rec) { rec.stop(); return; }
    let stream;
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
    catch (e) { bubble("sys", "Microphone not allowed. Tap a sample sentence instead."); return; }
    const chunks = [], t0 = Date.now();
    rec = new MediaRecorder(stream);
    rec.ondataavailable = (e) => e.data.size && chunks.push(e.data);
    rec.onstop = () => {
      stream.getTracks().forEach((t) => t.stop());
      $("mic").classList.remove("rec"); $("micLabel").textContent = "Tap and speak"; rec = null;
      sendAudio(new Blob(chunks, { type: chunks[0] ? chunks[0].type : "audio/webm" }), (Date.now() - t0) / 1000);
    };
    rec.start(); $("mic").classList.add("rec"); $("micLabel").textContent = "Recording… tap to send";
    setTimeout(() => rec && rec.state === "recording" && rec.stop(), 30000);
  };

  // ---------- MY TRIP ----------
  function renderTrip() {
    // the farmer's own load: the one asked for, else Simran's first pooled load (live), else the demo's first load (offline)
    const simran = res.trips.flatMap((x) => x.reqs).filter((r) => r.shipper === FARMER);
    const meId = tripOf(state.me) ? state.me : state.live && state.role === "farmer" ? (simran[0] || {}).id : "R1";
    const tr = tripOf(meId) || (state.live && state.role === "farmer" ? null : res.trips[0]);
    $("whyCard").hidden = !tr;
    if (!tr) {
      $("tripTitle").textContent = t("trip_none");
      ["tripWin", "tripVeh", "tripStops", "pShare", "pSolo", "pSave", "pHow", "coShip"].forEach((k) => ($(k).innerHTML = ""));
      $("tripPill").hidden = true; return;
    }
    const me = tr.shares.find((s) => s.id === meId) || tr.shares[0];
    const [pk, pc] = pillOf(tr.status === "skipped" ? "offered" : tr.status || "offered");
    $("tripPill").hidden = false; $("tripPill").className = "pill " + pc; $("tripPill").textContent = t(pk);
    $("tripWin").textContent = winText(tr.window);
    $("tripTitle").textContent = `${me.goods}, ${me.kg} kg to ${state.mandi}`;
    $("tripVeh").textContent = `${tr.vehicle.owner} · ${tr.vehicle.type} ${tr.vehicle.reg} · ${Math.round(tr.outKm)} km`;
    let clock = 5 * 60 + 10;
    const stops = tr.stops.map((v, i) => {
      const here = tr.reqs.filter((r) => r.from === v);
      const mineHere = here.some((r) => r.id === me.id);
      const time = tr.times ? hhmm(tr.times[i].minute) : hhmm(clock);
      clock += 18;
      return `<li class="${mineHere ? "me" : ""}">${mineHere ? "<b>Your pickup: " + esc(v) + "</b>" : "Pickup: " + esc(v)}<small>${time} · ${[...new Set(here.map((r) => r.goods))].map(esc).join(", ")}</small></li>`;
    });
    stops.push(`<li class="mandi"><b>${esc(state.mandi)}</b><small>Arrive by ${tr.arrive ? hhmm(tr.arrive) : hhmm(clock)}</small></li>`);
    if (tr.back.length) stops.push(`<li class="back">Return load: ${tr.back.map((b) => esc(b.goods) + " to " + esc(b.to)).join(", ")}<small>Truck does not come back empty</small></li>`);
    $("tripStops").innerHTML = stops.join("");
    $("pShare").textContent = rs(me.pays);
    $("pSolo").textContent = rs(me.solo);
    $("pSave").textContent = t("you_save", { x: `${rs(me.saves)} (${Math.round((me.saves / me.solo) * 100)}%)` });
    $("pHowT").textContent = t("how_title");
    const T = state.tariff;
    if (T) {  // the real tariff and numbers this price came from
      const lines = [
        t("how_fare", { fare: rs(tr.tripFare), fixed: rs(T.fixed), per_km: rs(T.per_km), km: Math.round(tr.outKm + tr.retKm), prem: Math.round(T.premium * 100) }),
        t("how_mine", { kg: me.kg, km: Math.round(me.km), share: Math.round(me.share * 100) }),
        t("how_fee", { fee: Math.round(T.fee * 100), cap: Math.round(T.max_of_solo * 100) }),
      ];
      if (tr.earnBack > 0) lines.splice(1, 0, t("how_split", { back: rs(tr.earnBack), out: rs(tr.earnOut) }));
      if (me.capped) lines.push(t("how_capped"));
      if (tr.subsidy > 0) lines.push(t("how_subsidy", { sub: rs(tr.subsidy) }));
      $("pHow").innerHTML = lines.map((l) => `<span>${esc(l)}</span>`).join("");
    } else {
      $("pHow").innerHTML = `Round trip pays the driver ${rs(tr.tripFare)}. Return loads cover ${rs(tr.earnBack)}, leaving ${rs(tr.earnOut)} for loads to mandi, split by load (kg) x distance. Your share is <b>${Math.round(me.share * 100)}%</b>${me.capped ? ", capped so you always pay less than a solo trip" : ""}. Plus ${Math.round(E.FEE * 100)}% service fee.`;
    }
    const n = tr.reqs.length - 1, type = tr.vehicle.type.toLowerCase();
    const why = [n ? t("why_body", { n, window: winText(tr.window), type, load: tr.outLoad, cap: tr.vehicle.cap }) : t("why_alone", { type }),
      tr.back.length ? t("why_back", { back: tr.backLoad, goods: [...new Set(tr.back.map((b) => b.goods))].join(", ") }) : t("why_noback")];
    $("pWhy").innerHTML = why.map(esc).join("<br>");
    $("coShip").innerHTML = tr.shares.map((s) => `<div class="co"><div>${s.id === me.id ? "<b>You</b>" : esc(s.shipper.split(" ")[0])}<small>${esc(s.goods)}, ${s.kg} kg from ${esc(s.from)}</small></div><div><b>${rs(s.pays)}</b><small>${Math.round(s.share * 100)}% share</small></div></div>`).join("");
  }
  $("btnListen").onclick = () => { try { speechSynthesis.speak(new SpeechSynthesisUtterance($("pSave").textContent)); } catch (e) {} };

  // ---------- DRIVER: OFFERS ----------
  let ME_V = null;
  function myOffers() {
    if (state.live) return res.trips.filter((t) => t.vehicle.id === ME_V.id || state.passed.has(t.id));
    return res.trips.filter((t) => t.queue.some((v) => v.id === ME_V.id)).sort((a, b) => E.dist(ME_V.base, a.stops[0]) - E.dist(ME_V.base, b.stops[0])).slice(0, 3);
  }
  function addLog(text, sub) { state.log.unshift({ text, sub }); }
  function offerCard(tr, st) {
    const pill = st === "accepted" ? `<span class="pill">${esc(t("st_acc"))}</span>` : st === "skipped" ? `<span class="pill cancel">${esc(t("drv_passed"))}</span>` : `<span class="pill offered">${esc(t("st_new"))}</span>`;
    const btns = st === "accepted" ? `<button class="warn" data-a="cancel" data-t="${tr.id}">${esc(t("cancel_trip"))}</button>`
      : st === "skipped" ? "" : `<button class="skip" data-a="skip" data-t="${tr.id}">${esc(t("skip"))}</button><button data-a="accept" data-t="${tr.id}">${esc(t("accept"))}</button>`;
    const cap = ME_V.cap, fillOut = Math.min(100, Math.round((tr.outLoad / cap) * 100)), fillBack = Math.min(100, Math.round((tr.backLoad / cap) * 100));
    // only what the driver needs: first name, goods, kg and village; no phone numbers
    const stops = tr.stops.map((v, i) => `<li><b>${esc(v)}</b>${tr.times ? " · " + hhmm(tr.times[i].minute) : ""}<small>${tr.reqs.filter((r) => r.from === v).map((r) => `${esc(String(r.shipper).split(" ")[0])}: ${esc(r.goods)}, ${r.kg} kg`).join(" · ")}</small></li>`).join("");
    return `<div class="card offer"><h3>${tr.id} · ${esc(winText(tr.window))} ${pill}</h3>
      <div class="sub">${esc(t("km_round", { km: Math.round(tr.outKm + tr.retKm) }))}${tr.arrive ? " · " + esc(t("reach_by", { mandi: state.mandi.split(" ")[0], time: hhmm(tr.arrive) })) : ""}</div>
      <div class="legs"><div>${esc(t("to_mandi"))}<b>${rs(tr.earnOut)}</b>${esc(t("load_of", { kg: tr.outLoad, cap }))}<div class="bar"><i style="width:${fillOut}%"></i></div></div>
      <div class="back">${esc(t("return_load"))}<b>${tr.back.length ? rs(tr.earnBack) : esc(t("none"))}</b>${esc(t("load_of", { kg: tr.backLoad, cap }))}<div class="bar"><i style="width:${fillBack}%;background:#e9a23b"></i></div></div></div>
      <div class="cap-line">${esc(t("payout"))}: <b>${rs(tr.earn)}</b></div>
      <ul class="stops">${stops}<li><b>${esc(state.mandi)}</b></li></ul>
      ${tr.back.length ? `<div class="route">Back: ${tr.back.map((b) => esc(b.goods) + " to " + esc(b.to)).join(", ")}</div>` : ""}
      <div class="actions">${btns}</div></div>`;
  }
  async function renderOffers(demo) {
    $("role").textContent = `${ME_V.owner} · ${ME_V.type} ${ME_V.reg}`;
    const offers = myOffers();
    if (!state.live) offers.forEach((tr) => { if (!tr.forMe) { tr.forMe = true; tr.vehicle = ME_V; } });
    if (demo && !state.demoDone && offers.length) {
      state.demoDone = true;
      await act("accept", offers[0].id, true);
      if (offers[1]) await act("skip", offers[1].id, true);
      return renderOffers();
    }
    const statusOf = (tr) => (tr.vehicle.id === ME_V.id ? (tr.status || "offered") : "skipped");
    let fresh = offers.filter((tr) => statusOf(tr) === "offered");
    const acc = offers.filter((tr) => statusOf(tr) === "accepted"), passed = offers.filter((tr) => statusOf(tr) === "skipped");
    if (state.sortPay) fresh = fresh.slice().sort((a, b) => b.earn - a.earn);  // display order only
    $("offCount").textContent = fresh.length === 1 ? t("trip_1") : t("trips_n", { n: fresh.length });
    $("offEarn").textContent = rs(fresh.reduce((s, tr) => s + tr.earn, 0));
    $("sortRow").hidden = $("sortNote").hidden = !state.live;
    $("sortPay").checked = state.sortPay;
    $("offers").innerHTML = fresh.map((tr) => offerCard(tr, "offered")).join("") || `<div class="card muted">${esc(t("no_offers"))}</div>`;
    $("accH").hidden = false;
    $("accepted").innerHTML = acc.map((tr) => offerCard(tr, "accepted")).join("") + passed.map((tr) => offerCard(tr, "skipped")).join("")
      || `<div class="card muted">${esc(t("no_accepted"))}</div>`;
    $("reofferNote").hidden = !state.live;
    document.querySelectorAll("#offers button, #accepted button").forEach((b) => (b.onclick = () => act(b.dataset.a, b.dataset.t)));
    $("log").innerHTML = state.log.length ? state.log.map((l) => `<li>${esc(l.text)}<small>${esc(l.sub)}</small></li>`).join("") : '<li class="muted">No activity yet</li>';
  }
  $("sortPay").onchange = () => { state.sortPay = $("sortPay").checked; localStorage.setItem("sg_sort", state.sortPay ? "1" : "0"); renderOffers(); };
  async function act(a, id, quiet) {
    if (state.live) {
      try { await call(`/api/trips/${id}/${a}`, { method: "POST", body: JSON.stringify({ vehicle_id: ME_V.id }) }); if (a !== "accept") state.passed.add(id); }
      catch (e) { addLog(`Could not ${a} ${id}`, e.message); }
      await load();
    } else {
      const tr = res.trips.find((x) => x.id === id);
      const nxt = tr.queue.find((v) => v.id !== ME_V.id);
      if (a === "accept") { tr.status = "accepted"; addLog(`You accepted ${id}`, "Offline preview: nobody is actually notified"); }
      if (a === "skip") { tr.status = "skipped"; tr.vehicle = nxt || tr.vehicle; addLog(`You skipped ${id}`, `Re-offered to ${nxt.owner} (${nxt.reg})`); }
      if (a === "cancel") { tr.status = "skipped"; tr.vehicle = nxt || tr.vehicle; addLog(`You cancelled ${id}`, `Offered to ${nxt.owner} next (offline preview)`); }
    }
    if (!quiet) renderOffers();
  }

  // ---------- POOL ----------
  function renderPool() {
    const W = 360, H = 300, pad = 26, V = state.villages;
    const pts = Object.values(V), xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
    const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys);
    const P = (v) => { const [x, y] = V[v]; return [pad + ((x - minX) / (maxX - minX)) * (W - 2 * pad), H - pad - ((y - minY) / (maxY - minY)) * (H - 2 * pad)]; };
    let svg = "";
    res.trips.forEach((tr, i) => {
      const c = COLORS[i % COLORS.length];
      const out = [...tr.stops, state.mandi].map(P).map((p) => p.join(",")).join(" ");
      svg += `<polyline points="${out}" fill="none" stroke="${c}" stroke-width="3" stroke-linejoin="round" opacity=".85"/>`;
      const ret = [state.mandi, ...tr.drops, tr.stops[0]].map(P).map((p) => p.join(",")).join(" ");
      svg += `<polyline points="${ret}" fill="none" stroke="${tr.back.length ? "#e9a23b" : "#b0bdb7"}" stroke-width="${tr.back.length ? 2 : 1.5}" stroke-dasharray="${tr.back.length ? "6 4" : "2 4"}"/>`;
    });
    for (const v in V) {
      const [x, y] = P(v);
      if (v === state.mandi) svg += `<rect x="${x - 8}" y="${y - 8}" width="16" height="16" rx="3" fill="#16302b"/><text x="${x + 11}" y="${y + 4}" font-size="11" font-weight="700" fill="#16302b">${esc(v)}</text>`;
      else svg += `<circle cx="${x}" cy="${y}" r="4.5" fill="#fff" stroke="#16302b" stroke-width="1.5"/><text x="${x + 7}" y="${y - 6}" font-size="9.5" fill="#5b6b66">${esc(v)}</text>`;
    }
    $("map").innerHTML = svg;
    const pick = $("district");
    if (state.live && state.districts.length > 1) {
      pick.hidden = false;
      pick.innerHTML = state.districts.map((k) => `<option value="${k}" ${k === state.key ? "selected" : ""}>${k[0].toUpperCase() + k.slice(1)}</option>`).join("");
      pick.onchange = async () => {
        await call(`/api/district/${pick.value}`, { method: "POST" });
        state.lang = null; localStorage.removeItem("sg_lang"); state.me = null; ME_V = null; state.passed.clear();
        $("chat").innerHTML = ""; await load(); showLang(); renderPool();
      };
    }
    $("solver").textContent = `${res.trips.length} trips · ${res.solver === "ortools" ? "OR-Tools" : res.solver} · ${Math.max(1, Math.round(res.ms))} ms`;
    const pct = (a, b) => Math.round((1 - b / a) * 100);
    const tiles = [
      ["Trips needed", met.trips[1], met.trips[0], `-${pct(met.trips[0], met.trips[1])}%`],
      ["Fill rate (out + back)", Math.round(met.fill[1] * 100) + "%", Math.round(met.fill[0] * 100) + "%", `+${Math.round((met.fill[1] - met.fill[0]) * 100)} pts`],
      ["Cost per kg", "₹" + met.costPerKg[1].toFixed(2), "₹" + met.costPerKg[0].toFixed(2), `-${pct(met.costPerKg[0], met.costPerKg[1])}%`],
      ["Empty return km", Math.round(met.emptyKm[1]), Math.round(met.emptyKm[0]), `-${pct(met.emptyKm[0], met.emptyKm[1])}%`],
      ["Total vehicle km", Math.round(met.km[1]), Math.round(met.km[0]), `-${pct(met.km[0], met.km[1])}%`],
      met.late !== undefined ? ["Late pickups", met.late, "n/a", ""] : ["Loads moved", (met.kg / 1000).toFixed(1) + " t", "same", ""],
    ];
    $("metrics").innerHTML = tiles.map(([l, o, b, d]) => `<div class="metric"><div class="lbl">${l}</div><span class="ours">${o}${d ? `<span class="delta">${d}</span>` : ""}</span><span class="base">Solo trips: ${b}</span></div>`).join("");
  }
  $("btnRun").onclick = async () => {
    $("btnRun").disabled = true;
    if (state.live) await call("/api/pool?solver=ortools", { method: "POST" }).catch(() => {});
    await load(); renderPool(); $("btnRun").disabled = false;
  };

  (async () => {
    const cfg = window.SG_BACKENDS || {};
    const asked = new URLSearchParams(location.search).get("api");
    // on the demo laptop the local server comes first, unless ?api= asks for another
    const urls = [...new Set([asked, LOCAL ? "" : null, cfg.laptop, cfg.cloud, ""].filter((u) => u !== null && u !== undefined))];
    for (const u of urls) {
      try {
        const r = await fetch(u.replace(/\/$/, "") + "/api/health", { headers: HDR, signal: AbortSignal.timeout(4000) });
        if ((await r.json()).ok === true) { API = u.replace(/\/$/, ""); state.live = true; break; }
      } catch (e) { /* try the next server */ }
    }
    if (!state.live) { const b = $("offline"); b.textContent = "Offline preview: servers unreachable, using the built-in planner"; b.classList.add("on"); }
    await load(); showLang(); if (state.live) online(); show();
  })();
})();
