# SaathGaadi API

Voice-first pooled rural freight (Tech4Bharat 2026, problem statement 5.3, Applied AI Systems).
Farmers book a load by voice in Hindi, Punjabi or English; an OR-Tools optimiser pools nearby loads
into shared trips inside pickup time windows and fills the empty way back with return loads; every shipper sees
a fair price that is always below a solo trip, and transporters accept or skip each trip.

## Run

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -e ".[dev,speech]"
.venv/Scripts/python.exe -m uvicorn saathgaadi.api:app --port 8010
```

Open http://localhost:8010 on a phone-size window: the mobile app (`apps/saathgaadi-web`) is served at `/`.
Without the server the app still works offline with its built-in engine.

Settings (environment variables): `SAATHGAADI_DISTRICT` (`khanna`, the default, or `jalandhar`), `SAATHGAADI_SOLVE_SECONDS` (default 2),
`SAATHGAADI_DB` (SQLite file), `SAATHGAADI_ASR_WARMUP` (`1` loads the speech models at start-up).

## Speech models (offline)

```bash
.venv/Scripts/python.exe scripts/download_models.py          # ~4.7 GB from Hugging Face
for m in openai__whisper-large-v3-turbo vasista22__whisper-hindi-medium; do
  .venv/Scripts/ct2-transformers-converter --model models/$m --output_dir models/$m-ct2-int8 \
      --quantization int8 --copy_files tokenizer_config.json preprocessor_config.json
done
cp models/openai__whisper-large-v3-turbo/tokenizer.json models/openai__whisper-large-v3-turbo-ct2-int8/
# the Hindi model ships without tokenizer.json; build it locally:
.venv/Scripts/python.exe -c "from transformers import WhisperTokenizerFast as T; T.from_pretrained('models/vasista22__whisper-hindi-medium').save_pretrained('models/tok')"
cp models/tok/tokenizer.json models/vasista22__whisper-hindi-medium-ct2-int8/
```

- `openai/whisper-large-v3-turbo` (MIT): language ID, and Punjabi / English transcription.
- `vasista22/whisper-hindi-medium` (Apache-2.0): Hindi transcription (fine-tuned on Indian Hindi).
- Both run int8 on CPU through faster-whisper. Each request gets a vocabulary hint in the caller's script
  (this district's villages, crops and units), which fixes most place-name errors.
- Language is detected only for a first-time caller and then remembered per caller. The app sends the language
  the user picked when it is Punjabi or Hindi; with an English screen it sends none, so the server detects it. On a laptop CPU a 5 s voice note takes about 6 s; a GPU server brings that under a second.

## SMS (Twilio)

Copy `.env.example` to `.env` (git-ignored) and fill in the **Test credentials** from Twilio Console →
Account → API keys & tokens → Test credentials (Test Account SID starts with `AC`). In test mode Twilio accepts
every API call like the live API but sends nothing and charges nothing; the sender is `+15005550006`.

- `POST /api/sms/twilio`: Twilio's inbound webhook (signature-checked; set `SAATHGAADI_PUBLIC_URL` to the public
  https address Twilio calls when running behind a tunnel). Bookings, yes/no confirmations, and transporters'
  `YES T3` / `NO T3` replies all arrive here; we answer with TwiML.
- Outbound: new trip offers to transporters (once per offer), "trip confirmed" to shippers when a driver accepts,
  "re-arranging" when a driver cancels, and an SMS receipt after a phone (IVR) booking.
- Messages are romanised (GSM-7, 160 chars per segment); phone numbers are masked in every log.
- `GET /api/sms/status`, `GET /api/sms/log`, `POST /api/sms/send` (test mode only).
- Receiving real SMS needs a Twilio trial/live number plus a public https URL for the webhook.

## What is where

| Path | What it does |
|---|---|
| `saathgaadi/domain.py` | Loads, vehicles, trips, districts, the cost model |
| `saathgaadi/solvers/ortools_solver.py` | OR-Tools: real vehicles from home villages, capacity, pickup windows, perishables first; second pass fills the way home with return loads |
| `saathgaadi/solvers/annealing.py` | Classical simulated annealing over load-to-vehicle assignments (move and swap moves) |
| `saathgaadi/solvers/qubo.py` | Quantum-inspired: load clustering written as a QUBO (Clarke-Wright savings, one-hot, window-conflict and slack-encoded capacity terms), solved by one-hot-preserving simulated annealing; `GET /api/qubo` exports it in the linear/quadratic form a quantum annealer accepts |
| `saathgaadi/solvers/common.py` | Shared routing of one group of loads, cost, repair (re-insert loads that break a rule) and plan finishing, so every solver is scored identically |
| `saathgaadi/solvers/heuristic.py` | The mobile app's original sweep heuristic, ported for comparison |
| `saathgaadi/evaluate.py` | Trip km, schedule check, fair price split (capped at 95% of a solo trip), metrics vs solo trips |
| `saathgaadi/nlu.py` | Transcript to booking: goods, quantity, village, time; Hindi, Punjabi, English in native or Latin script; number words; fuzzy and transliterated village names; read-backs |
| `saathgaadi/asr.py` | Audio to text with the two Whisper models |
| `saathgaadi/api.py` | FastAPI: bookings, voice notes, SMS/IVR webhooks (mock), pooling, prices, transporter offers, onboarding |
| `saathgaadi/synth.py`, `bench/` | Random districts and the benchmark |
| `saathgaadi/data/` | Demo districts, both in Punjab: Khanna and Jalandhar (built by `scripts/make_khanna_demo.py` and `scripts/make_jalandhar_demo.py`) |

## API (main routes)

`POST /api/voice/audio` (voice note) · `POST /api/voice/parse` (text) · `POST /api/voice/reply` (yes/no) ·
`POST /api/sms/inbound`, `POST /api/ivr/inbound` (mock telecom webhooks) · `POST /api/bookings` ·
`POST /api/pool?solver=ortools|annealing|qubo|heuristic` · `GET /api/qubo?full=true` · `GET /api/trips`, `/api/metrics`, `/api/events` ·
`GET /api/transporters/{vehicle}/offers` · `POST /api/trips/{id}/accept|skip|cancel` · `POST /api/transporters` (onboarding) ·
`POST /api/district/{khanna|jalandhar}` · `POST /api/reset`. Interactive docs: http://localhost:8010/docs

## Benchmark

```bash
.venv/Scripts/python.exe bench/run_benchmark.py 30 3     # 30 random districts, 3 s per OR-Tools solve
```

Results in `bench/results/benchmark.md`. Latest (30 districts, 3 s per solve), cost per kg vs solo trips:
OR-Tools −57.2%, simulated annealing −56.9%, QUBO annealing −54.8%, all with 0 late trips and 0 double-booked
vehicles. The ported app heuristic reaches −53.1% but only by breaking the rules: 40 late trips and 70 double bookings.
The demo-district rows in the saved results are from the earlier Kolar district; rerun the benchmark to get Khanna and Jalandhar rows.

## Tests

```bash
.venv/Scripts/python.exe -m pytest
```

85 tests: four solvers (including a check that the annealer's energy equals the QUBO matrix energy), pricing guarantees, language understanding in three languages and scripts, the API flows,
and a real voice note through the speech model (skipped when the models are not installed).
