# SaathGaadi

Shared trucks for farm loads, booked by voice.

Team Fantastic Four · Tech4Bharat GAVS 2026 · Problem 5.3: rural freight moves half-empty, late and at high cost

- Live app: https://saathgaadi-web.vercel.app
- Demo video (4:42): https://youtu.be/0l-gJK6haks
- Presentation: [`docs/pitch/SaathGaadi_Prototype.pptx`](docs/pitch/SaathGaadi_Prototype.pptx)

## The problem

A farmer near Khanna with 400 kg of cauliflower usually hires a whole tempo to the mandi. The tempo runs mostly empty to the mandi and fully empty on the way home, so the smallest farmers pay the most per kilo. Booking apps that expect typing and reading leave many of them out.

## What SaathGaadi does

One booking touches three people.

| Who | What they see |
|---|---|
| Farmer | Books by saying one sentence in Punjabi, Hindi or English, for example "kal subah chaar quintal gobhi Payal se Khanna mandi bhejna hai". The app reads the crop, quantity, village and time back, asks only for what is missing, and shows the price, who they share the truck with and why. |
| Driver | One clear offer: the payout, every pickup in order, and how full the truck is both ways. Accept with a tap, or reply `YES T2` to the SMS from a basic phone. |
| Mandi | Tomorrow's pooled trips on one map, with return loads, and a ledger that lists trips still waiting for a vehicle first. |

The price is open. The driver is paid first (₹400 plus ₹28 per km, 10% over a normal hire). Return-load customers cover part of that, farmers split the rest by kilograms times distance, a 5% service fee is included, and nobody pays more than 95% of their own solo trip.

## Results in the Khanna demo district

The same bookings planned two ways: every booking hiring its own vehicle, or pooled by SaathGaadi.

| | Solo | Pooled | Change |
|---|---|---|---|
| Trips needed | 25 | 7 | −72% |
| Cost per kg | ₹2.41 | ₹1.12 | −53% |
| Empty return km | 564 | 81 | −86% |
| Truck fill, out and back | 29% | 54% | +25 pts |
| Late pickups | n/a | 0 | |

In the demo, Simran Kaur pays ₹328 for 400 kg of cauliflower from Payal instead of ₹1,479 for a solo trip. The bookings are simulated on real village locations and the tariff is a demo tariff. The hosted site keeps its own copy of the demo bookings, so its figures differ slightly.

## How it works

1. **Voice, SMS or form.** Voice notes are transcribed by Whisper models running on our own server (`whisper-large-v3-turbo` for language detection, Punjabi and English; `whisper-hindi-medium` for Hindi), so audio never goes to an outside company.
2. **Language parser.** Rule-based, for Punjabi, Hindi and English in native or Roman script. It understands local units like bori and quintal, number words, and spelling variations of village names.
3. **Pooling planner.** Google OR-Tools solves a vehicle-routing problem with truck capacity, pickup time windows and mandi arrival time. We also wrote simulated annealing and a QUBO formulation to compare against it.
4. **Return loads.** A second pass puts fertiliser and seed from the mandi's input dealers on the ride home.
5. **Fair price.** Driver pay first, split by kg × km, capped at 95% of a solo trip.
6. **Driver confirms** in the app or by SMS (Twilio, tested in sandbox mode), and the farmer's screen changes to "Driver confirmed" with the pickup time.

If the network drops, a smaller planner built into the web app keeps booking working on the phone.

## Run it locally (Windows, PowerShell)

Needs Python 3.11 or newer and [uv](https://docs.astral.sh/uv/).

```powershell
cd services\saathgaadi-api
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -e ".[dev,speech]"
cd ..\..
.\scripts\run_demo.ps1
```

Open http://127.0.0.1:8010. The server also serves the web app, starts in the Khanna district, and has a "Reset demo to the start" button on the role screen.

- Voice notes need the speech models (about 4.7 GB). See [`services/saathgaadi-api/README.md`](services/saathgaadi-api/README.md). Without them, tap a sample sentence instead.
- If no server answers, the app falls back to its built-in planner and shows an offline notice.
- Tests: `cd services\saathgaadi-api; .venv\Scripts\python.exe -m pytest -k "not live_twilio"` (the live Twilio test needs real credentials).

## Repository layout

| Path | What it is |
|---|---|
| `apps/saathgaadi-web` | The web app: farmer, driver and mandi screens, in Punjabi, Hindi and English. Plain HTML, CSS and JavaScript, installable on a phone |
| `services/saathgaadi-api` | FastAPI backend: speech, language parser, planners, pricing, SMS. Its README lists every module and route |
| `docs/ARCHITECTURE.md` | Detailed design |
| `docs/pitch` | Presentation and the scripts that build it |
| `demo-video` | Voiceover recorder and the script that records the demo video from the running app |
| `deploy` | Packaging for the free Hugging Face Space that hosts the backend |
| `research_notes` | Notes on competitors, voice models, policy, payments and optimisation |
| `scripts` | Demo, public-mode and deploy helpers |

`apps/command-center`, `apps/mobile`, `services/api`, `packages`, `data`, `docs/slides`, `docs/screenshots`, `docker-compose.yml` and the root `package.json` belong to Disaster OS, an earlier prototype that shares this repository. They are not part of SaathGaadi.

## Limits we know about

- Bookings, vehicles and the tariff are simulated. We have not yet run a pilot with real farmers or drivers.
- The hosted backend runs on a free Hugging Face Space with a slow CPU. Voice notes there can take minutes, so use the sample sentences on the live site, or run locally (about 15 seconds per voice note on a laptop CPU).
- Before a real launch: DLT registration for SMS templates, consent and deletion under the DPDP Act, payment held until an OTP-confirmed pickup, verified drivers and vehicles, and speech models tuned on real phone audio.
