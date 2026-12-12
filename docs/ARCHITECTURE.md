# SaathGaadi: architecture and detailed description

Team Fantastic Four, Tech4Bharat GAVS Hackathon 2026, problem statement 5.3 (rural freight moves half-empty, late and at high cost). Theme: Rural FMCG and Logistics. Track: Applied AI Systems.

Status of every claim in this document is stated plainly. Section 14 lists what is proven, what is synthetic and what is not built.

---

## 1. The problem and the idea

A farmer with 400 kg of cauliflower, or a small unit waiting on raw material, usually hires a whole vehicle for a part load. The driver is found by phone and may take hours to arrive. The vehicle then drives back empty, and the cost of that empty return is already inside the fare. Perishables lose value while they wait.

SaathGaadi does four things:

1. **Takes bookings the way rural users already communicate**: voice, SMS or a call, in Hindi, Punjabi or English.
2. **Pools loads** from nearby villages into one shared trip to the mandi (the wholesale market), respecting each load's pickup window.
3. **Fills the return leg** with goods the mandi's input dealers send back: fertiliser, seed, cattle feed, groceries.
4. **Splits the fare fairly**, never above what each shipper would have paid alone. Transporters accept or skip offers by SMS.

## 2. Actors

| Actor | What they do | Channel |
|---|---|---|
| Shipper (farmer, FPO member, small unit) | Books a load to the mandi, sees the shared trip and their price | Voice, text, SMS, the web app |
| Transporter (tempo, pickup, mini-truck owner) | Receives trip offers, accepts or skips | SMS (`YES T3` / `NO T3`), the app's Offers screen |
| Input dealer / return-load sender | Has goods to move from the mandi back to villages | Data in the district file (not a live user flow yet) |
| Mandi operator ("café operator") | Sees the pooled plan and metrics, gets alerted when a trip has no vehicle | The Pool screen |

## 3. System architecture

```
 CLIENTS
 ┌──────────────────────┐   ┌──────────────────┐   ┌───────────────────────┐
 │ Mobile web app (PWA) │   │ SMS via Twilio   │   │ IVR inbound endpoint  │
 │ voice / text / maps  │   │ signed webhook   │   │ (stub, no live calls) │
 └──────────┬───────────┘   └────────┬─────────┘   └───────────┬───────────┘
            │ HTTPS                  │ POST /api/sms/twilio    │
            ▼                        ▼                         ▼
 ┌───────────────────────────── FastAPI service ──────────────────────────────┐
 │  public_guard middleware (public mode: block reset/test-SMS, 90 POST/min)  │
 │                                                                            │
 │  VOICE PIPELINE            PLANNER                     OFFERS & NOTIFY     │
 │  audio ─► asr.py           pool(): choose solver        trip ─► queue of    │
 │  text  ─► nlu.parse()      ─► trips                     vehicles, accept /  │
 │  slots, confidence         ─► evaluate.price()          skip / cancel       │
 │  read-back / ask missing   ─► evaluate.summarize()      sms.render()        │
 │                                                          ─► Twilio REST     │
 └──────────────┬──────────────────────┬──────────────────────┬───────────────┘
                ▼                      ▼                      ▼
        SQLite (store.py)       District data (JSON)       Twilio (test mode)
        bookings, vehicles,     villages, mandi,           outbound SMS,
        pending, events,        windows, requests,         status, TwiML replies
        callers                 backhauls, vehicles
```

Everything runs in one Python process. The speech models load inside it and are warmed up at start.

## 4. Repository layout

```
apps/saathgaadi-web/        static mobile web app (index.html, app.js, engine.js, data.js, config.js, style.css, manifest.json)
services/saathgaadi-api/
  saathgaadi/
    api.py                  FastAPI app, all endpoints, planner state, SMS helpers
    domain.py               Load, Vehicle, Trip, District, constants, solo_price
    evaluate.py             price(), schedule(), baseline(), summarize()
    nlu.py                  language understanding
    asr.py                  speech recognition
    sms.py                  Twilio client, templates, signature check
    store.py                SQLite persistence
    synth.py                random district generator (benchmark)
    data/                   khanna_demo.json, jalandhar_demo.json
    solvers/                ortools_solver, annealing, qubo, heuristic, common
  scripts/                  download_models.py, make_khanna_demo.py, run_public.ps1 (repo root)
  bench/                    run_benchmark.py, compare_demo.py, results/
  tests/                    test_nlu, test_solvers, test_api, test_sms
deploy/                     make_space.py (Hugging Face bundle), README.md
docs/pitch/                 deck builders, screenshots, form answers
```

## 5. Data model

- **Load**: id, shipper, goods, kg, `frm` (village), `to`, pickup `window`, `perishable`, `type` (`out` = village to mandi, `back` = mandi to village).
- **Vehicle**: id, owner, type (Mini truck, Pickup, Tempo), registration, capacity in kg, home village (`base`).
- **District**: name, mandi, villages with (x, y) km coordinates, pickup windows in minutes (for example "Tomorrow 5-7 AM" is 300 to 420), the list of requests, backhauls (return loads), vehicles, sample sentences, and a home village.
- **Trip**: loads (`reqs`), return loads (`back`), vehicle, pickup order (`stops`), return drops (`drops`), status, queue of candidate vehicles, outbound and return km, fare, earnings, per-shipper `shares`, `back_shares`, and `subsidy`.

Distances are straight-line km between village coordinates times a road factor of 1.3.

## 6. The voice and language pipeline

### 6.1 Speech recognition (asr.py)
- **Engine:** faster-whisper (CTranslate2) with int8 weights, offline.
- **Models:** `openai/whisper-large-v3-turbo` for language identification and Punjabi and English. `vasista22/whisper-hindi-medium`, a Hindi fine-tune, is used when the caller is identified as speaking Hindi.
- **Vocabulary hint:** village names, crops and units are given as a prompt in the caller's script to bias recognition.
- **Caller memory:** each caller's language is stored, so later calls skip detection.
- **Decoding:** PyAV decodes browser audio (WebM/Opus and others) to 16 kHz mono.
- **Measured speed:** about 6.8 s to transcribe a 6 s clip on the development laptop. Models are loaded at start so the first call is not slower.
- **Not measured:** word error rate on real rural phone speech. Our one real-audio test used an English clip and a fake microphone in headless Chrome.

### 6.2 Language understanding (nlu.py)
Rule-based, deterministic, no LLM. This keeps it fast, offline and testable, but it only knows the patterns we wrote.

- **Languages and scripts:** Hindi, Punjabi, English, in native script or Roman script.
- **Numbers:** number words including compounds ("bees paanch" is 25, not 205), and Devanagari and Gurmukhi digits.
- **Units:** crate = 25 kg, bag/bori = 50 kg, quintal = 100 kg, mann = 40 kg, ton.
- **Suffix stripping:** handles forms such as "Doraha ton", "Kartarpur ton", "Samrala se".
- **Time-word guard:** a number next to a time word ("5 baje") is not taken as a quantity.
- **Village matching:** fuzzy and transliterated. Indic scripts are shifted to Devanagari, then to Latin with schwa deletion, then folded to a common key. Native-script aliases for each district's villages exist.
- **Output:** slots (goods, kg, from, to, window), each with a confidence score, plus `missing`, `unsure` and `complete`.
- **Dialogue:** a read-back in the caller's language ("I heard: Potato, 12 bori (600 kg), Doraha...") and a question for each missing slot. Yes/no replies are recognised in each language (haan, haanji, aho, nahi).

### 6.3 Voice booking flow
1. The app records audio and posts it to `/api/voice/audio` (or sends text to `/api/voice/parse`).
2. ASR returns text and a language. NLU extracts slots.
3. If a slot is missing or low-confidence, the app asks for it. If complete, it reads the booking back and waits for yes/no via `/api/voice/reply`.
4. On yes, a booking is created, the planner re-runs, and the shipper sees their trip.

## 7. The planner

### 7.1 Orchestration
The planner keeps the current plan, a status per trip (`offered`, `accepted`, `needs_vehicle`) and an index into each trip's vehicle queue. A new booking, a new transporter, a district change or a manual "re-run pooling" triggers a re-plan. A re-plan chooses one of four solvers (default OR-Tools).

### 7.2 OR-Tools solver (ortools_solver.py)
Built as a vehicle-routing problem solved in two passes.

**Outbound pass (per pickup window):**
- Nodes: the mandi (node 0), each vehicle's home village, and one node per load.
- Each route starts at its vehicle's home village and ends at the mandi.
- Arc cost is rupees per km times distance, in integer cost units (rupees x 10).
- A fixed cost per vehicle covers the trip fee plus the drive home from the mandi, so the solver does not open a vehicle needlessly.
- **Capacity dimension:** the load's kg against each vehicle's capacity.
- **Time dimension:** travel time (distance at 30 km/h, rounded up to whole minutes) plus 10 minutes of loading at each pickup. Routes can start up to 120 minutes before the window opens. Arrival at the mandi may be at most 60 minutes after the window closes.
- **Pickup windows:** each load's pickup must fall in its window.
- **Perishables:** a soft cost per minute for being picked up earlier than needed (the "on time" point is 30 minutes before the window closes), so perishables are collected late in the route and stay fresh.
- **Optional loads:** every load is a disjunction with a large drop penalty, so if no vehicle can take it the solver leaves it out instead of failing. Such loads fall back to a solo trip at full solo cost, and the benchmark counts them.

**Return pass:** each vehicle that goes to the mandi is routed home again, with return loads as optional pickups at the mandi. Dropping a return load costs about 60% of its solo price, which encourages the solver to carry it.

### 7.3 Other solvers (compared, not used by default)
- **Sweep heuristic**: ported from the original JavaScript planner. Fast (about 4 ms), but it ignores time windows and vehicle availability.
- **Simulated annealing**: moves and swaps loads between vehicles, with a repair step that reinserts any unplaced load into the best feasible vehicle.
- **QUBO annealing**: binary variables for load-to-vehicle assignment plus capacity slack bits. The objective combines Clarke-Wright savings, a dead-head term, a one-hot penalty, a window-clash penalty and a slack-encoded capacity penalty. A one-hot-preserving annealer solves it, with slack minimised out. A test checks that the energy equals the plan's real cost. The Khanna morning window gives 128 binary variables and 1013 quadratic terms.

### 7.4 Pricing (evaluate.py)
- **Trip fare:** (fixed Rs 400 + Rs 28 per km driven) x 1.10 (transporter premium).
- **Return loads** share the return cost, but a return-load shipper never pays more than 60% of their solo price.
- **Outbound split:** the remaining cost is split by kg x km each shipper's load travels. A water-fill step caps each shipper at 95% of their solo price (fee included) and redistributes the excess to others.
- **Platform subsidy:** if caps make the split short of the fare, the gap is the subsidy, shown openly. Benchmark subsidy is 2.8% of what shippers pay under OR-Tools.
- **Service fee:** 5% of shipper payments.
- **Solo price** for comparison: fixed Rs 400 + Rs 28 per km over the round trip, for the smallest vehicle that fits, driving back empty.

### 7.5 Schedule checker
Independent of the solver. For every trip it recomputes pickup times, checks each pickup is inside its window, checks arrival at the mandi against the 60-minute grace, and flags a vehicle assigned to two trips in the same window. This is why the weaknesses of the heuristic became visible.

## 8. Offers, SMS and notification flow
1. A planned trip gets an ordered queue of candidate vehicles. The first transporter is offered the trip.
2. `_offer_sms` sends one offer SMS per transporter per trip (deduplicated), with a short code, for example `T3`.
3. The transporter replies `YES T3` or `NO T3` to the Twilio webhook, or taps Accept / Skip in the app.
4. **Accept:** the trip becomes `accepted` and each shipper gets a confirmation (SMS if they have a phone on file, otherwise in the app).
5. **Skip or cancel:** the offer moves to the next vehicle in the queue. If none is left, the status becomes `needs_vehicle` and the mandi operator is alerted. A cancel after acceptance also sends shippers a "reassigned" message.
6. Events are written to the `events` table and shown on the screens.

**SMS details (sms.py):** Twilio REST through httpx; `X-Twilio-Signature` HMAC-SHA1 verification on the webhook (can be disabled for local tests); TwiML replies; phone numbers masked in logs; GSM-7 romanised templates in English, Hindi and Punjabi for booked, confirmed, reassigned, offer and no-vehicle messages; message-segment counting. **Only Twilio test credentials have been used.**

## 9. API reference

| Area | Endpoints |
|---|---|
| System | `GET /api/health`, `GET /api/district`, `POST /api/district/{key}`, `GET /api/metrics`, `GET /api/events`, `POST /api/reset` |
| Bookings | `GET /api/bookings`, `POST /api/bookings`, `GET /api/bookings/{id}/trip` |
| Voice | `POST /api/voice/parse`, `POST /api/voice/audio`, `POST /api/voice/reply`, `GET /api/voice/status` |
| Planning | `POST /api/pool?solver=`, `GET /api/trips`, `GET /api/trips/{id}`, `GET /api/qubo` |
| Transporters | `GET /api/transporters/{vid}/offers`, `POST /api/trips/{tid}/{accept|skip|cancel}`, `POST /api/transporters` |
| SMS / IVR | `POST /api/sms/twilio` (signed webhook), `POST /api/sms/inbound` (mock), `GET /api/sms/status`, `GET /api/sms/log`, `POST /api/sms/send` (test mode only), `POST /api/ivr/inbound` |

## 10. Persistence
SQLite with five tables: `bookings`, `vehicles`, `pending` (conversations in progress, per caller), `events`, `callers` (language per caller). Most tables store JSON blobs keyed by id, which keeps the demo simple but is not designed for scale.

## 11. Frontend (apps/saathgaadi-web)
- **Screens:** Book (voice and text, read-back, sample sentences), My trip (route, pickup time, your share, saving against solo, how the price was set, who shares the trip), Offers (transporter view), Pool (map, metrics against solo).
- **Backend selection:** tries `?api=`, the laptop URL, the cloud URL, then same-origin, and otherwise falls back to the built-in offline planner (`engine.js`) with a visible banner.
- **Installable:** web manifest, mobile viewport, language chip for hi / pa / en / kn.
- **Configuration:** `config.js` holds the laptop and cloud URLs, written by `scripts/publish_web.ps1` from `.env`.

## 12. Deployment topology
1. **Laptop server** (preferred): the full stack, with a tunnel for public access. The tunnel is not set up yet.
2. **Cloud server**: a free Hugging Face Space on ZeroGPU hardware, used CPU-only. `app.py` downloads the speech models (about 1.6 GB) from a separate model repo at start and runs the same FastAPI app on port 7860. It can sleep when idle.
3. **Offline preview** in the browser.
4. **Frontend**: static site on Vercel. No secrets are deployed; only the two backend URLs, which are public.
5. **Public mode** (`SAATHGAADI_PUBLIC=1`): blocks `/api/reset` and `/api/sms/send` and limits each client to 90 POSTs a minute.

## 13. Testing and benchmarking
- **85 automated tests**: NLU in three languages (including transliteration), solver feasibility, QUBO energy equals plan cost, API flows (booking, offers, district switch, audio upload: a synthesised English voice note through the real speech model), SMS signatures and webhooks, the transporter YES flow, public-mode limits. One live Twilio test uses test credentials.
- **Benchmark** (`bench/run_benchmark.py`): 30 random districts, 799 loads, 3 seconds per solve, same checker for every solver.

| Metric (mean over districts) | Heuristic | OR-Tools | Annealing | QUBO |
|---|---|---|---|---|
| Cost per kg lower than solo | 53.1% | 57.2% | 56.9% | 54.8% |
| Vehicle km lower than solo | 53.4% | 58.2% | 58.1% | 54.1% |
| Fill rate, out and back (solo 26.9%) | 62.0% | 61.9% | 62.2% | 57.2% |
| Late trips | 40 of 228 | 0 of 300 | 0 of 299 | 0 of 326 |
| Vehicle booked twice in one window | 70 | 0 | 0 | 0 |
| Loads sent solo | 0 of 799 | 8 | 10 | 17 |
| Platform subsidy | 0.8% | 2.8% | 2.2% | 6.2% |

- **Khanna demo (OR-Tools):** 24 solo trips became 7; cost per kg Rs 2.38 to Rs 1.15; km 1089 to 509; fill rate 55%; 0 late trips.
- **Jalandhar demo (OR-Tools):** 24 solo trips became 7; cost per kg Rs 3.78 to Rs 1.74; km 1673 to 724; fill rate 44%; 0 late trips.

## 14. What is proven, what is synthetic, what is missing

**Proven (by tests and the benchmark checker):** the pipeline works end to end; plans respect capacity, windows and vehicle availability; the QUBO formulation is internally consistent; webhook signatures verify; the app serves from three tiers.

**Synthetic:** all savings figures. Villages, loads, vehicles and prices are built by us. Published pooling studies report about 20 to 30%, so 57% is an upper bound until real data confirms it. Travel time is distance at 30 km/h with a road factor, not real roads (a routing engine such as OSRM would improve it).

**Not done:**
- No interviews with real farmers, transporters or FPOs.
- Speech accuracy on real Hindi or Punjabi phone audio is unmeasured. Whisper-style models are weaker than Indic models (Sarvam, IndicConformer) on telephone speech.
- No payment hold, OTP at pickup and drop, proof of delivery, ratings or vehicle and licence verification.
- SMS is test mode only. Real delivery in India needs TRAI DLT registration of senders and templates.
- No live voice-call (IVR) handling; only an inbound stub.
- Compliance gaps: DPDP consent and deletion, and vehicle-type rules (tractor-trolleys may not carry paid cargo in some states; our demos use commercial vehicles but the code does not enforce this).
- SQLite with JSON blobs and in-process state, one process, no horizontal scaling.

## 15. Roadmap
1. **Before the deadline:** talk to 2 or 3 transporters and an FPO; test speech on real voice notes; set the cloud default district to Khanna.
2. **After the finale:** OTP at pickup and drop with payment held until delivery; vehicle and licence checks; Indic speech model (Sarvam or IndicConformer) for noisy phone audio; keypad or keyword input for yes/no; DLT-registered SMS and a call/IVR provider with an Indian entity (Exotel or Plivo); real road distances; demand forecasting of mandi arrivals; a rupee spoilage cost in the objective; a fairness audit of the cost split using Shapley values.
3. **Business model:** stay a marketplace (avoids the legal duties of a goods transport agency); 5% fee on pooled trips; input dealers as a second revenue line for return-leg delivery; grow one mandi at a time through FPOs and mandi agents.

## 16. Demo script (local laptop, Khanna)

Start: `powershell -File scripts/run_demo.ps1`, then open http://127.0.0.1:8010/ (phone-sized window).

1. **Role screen.** Point out that the demo sign-in has no password and secures nothing. Tap **Reset demo** first; it works only from the laptop (the server refuses it from proxies, tunnels, other hosts and public mode).
2. **Farmer: Simran Kaur, Samrala.** Tap *New booking or repeat order*: 300 kg Potato, 5-7 AM, tick tomorrow plus one more day, then *Save repeat order*.
   - Only tomorrow's booking enters the planner; the other days show "Scheduled · pooled the day before".
   - The booking card shows ₹251 vs ₹1,479 solo, with 4 neighbours on Gurdev Singh's mini truck, status "waiting for driver".
3. **See trip and price.** Shows the stops and times, why the trip pooled, and how the share was set: fare = ₹400 + ₹28/km + 10% premium, then weight × distance share, 5% fee and the 95%-of-solo cap. The figures are tagged as a demo tariff.
4. **Switch role to driver: Gurdev Singh, V1.** The offer T1 shows stops, kg against 3000 kg, arrival time and payout. Accept it, and it moves to "Your accepted trips".
5. **Back to the farmer.** "Driver confirmed. Pickup at Samrala, 5:00 AM."
6. **Capacity-full case.** Book 4000 kg Paddy from Doraha, 9-11 AM, one time.
   - The card says honestly that no vehicle is booked, and explains why (larger than 3000 kg).
   - *See split option* previews two 2000 kg parts. This is a dry run, and the live plan is untouched.
   - *Confirm split* replaces the booking with two parts.
7. **Driver again.** The new 9-11 AM offer appears. *Highest payout first* reorders the list only; assignment is unchanged.
8. **Language button.** Cycles हिं / ਪੰ / EN. Hindi and Punjabi need a native-speaker review before the finale.
9. **Mandi view.** The Pool tab shows the map and metrics.

Re-offer rule: if a trip the driver accepted gains a new load on replan, it returns to "offered" and must be accepted again. Trips whose loads did not change keep their status.

Live vs simulated: the planner (OR-Tools), pricing maths, recurring logic and split preview run live on the local server. The tariff numbers, villages, distances, vehicles and seeded bookings are synthetic. No SMS or calls are sent in this flow.
