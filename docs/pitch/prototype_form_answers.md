THEME
Rural FMCG and Logistics (Problem Statement 5.3)

PROJECT TITLE
SaathGaadi: voice-first shared freight for rural India

BRIEF EXPLANATION OF THE IDEA
In most villages a farmer with 400 kg of cauliflower hires a whole tempo to reach the mandi, and the tempo comes back empty. SaathGaadi lets that farmer book by speaking, texting or calling in Hindi, Punjabi, Kannada or English, with no app skills needed. We then pool loads from nearby villages into one shared trip, fit it to everyone's pickup window, and fill the empty return leg with fertiliser, seed or feed from the mandi's input dealers. Each shipper pays a fair share of the trip and never more than a solo hire would have cost. The transporter gets one SMS offer and answers YES or NO.

DESCRIBE YOUR PROPOSED SOLUTION AND WHAT MAKES IT INNOVATIVE
Three things work together. First, the booking is by voice or SMS. A farmer says "Kal subah 12 bori aloo Doraha se Khanna mandi bhejna hai" and the system pulls out the crop, quantity, village and time, reads it back in the same language, and asks only for what is missing. Second, an OR-Tools routing engine builds the shared trips. It respects vehicle capacity, pickup windows and mandi arrival time, and it deliberately picks up perishables last so they stay fresh. A second pass loads the return leg with input-dealer goods. Third, the pricing is explainable. The trip cost is split by kilograms times distance carried, capped at 95% of what the shipper would have paid alone, and any gap is shown as a platform subsidy instead of being hidden. Nobody ends up worse off, which is what makes pooling something a farmer will trust.
On a benchmark of 30 synthetic districts, pooling cut cost per kilogram by 57% and kilometres driven by 58%, with no late trips and no double-booked vehicles. We also tried a plain heuristic, simulated annealing and a QUBO formulation (the form a quantum annealer takes) against the same checker, and OR-Tools won. We report this comparison openly. These are synthetic districts, and published pooling studies show 20 to 30%, so we treat 57% as an upper bound that real data has to confirm.

WHAT TECH STACKS, TOOLS AND DATASET DID YOU USE?
Backend: Python, FastAPI, SQLite. Routing: Google OR-Tools (vehicle routing with capacity, time windows and drop penalties), plus our own annealing and QUBO solvers for comparison. Language: a rule-based NLU for Hindi, Punjabi, Kannada and English in native or Roman script, with number words, local units (bori, quintal, crate, mann) and fuzzy village-name matching. Speech: faster-whisper running whisper-large-v3-turbo, plus a Hindi fine-tuned Whisper, fully offline. Messaging: Twilio SMS (tested in sandbox with test credentials), with signed webhooks and GSM-7 templates in four languages. Front end: a mobile web app (installable PWA) with voice recording. Tests: 69 automated tests, including a check that our QUBO energy matches the plan's real cost.
Data: there is no public dataset of farm-gate part-loads, so we built two demo districts (Kolar in Karnataka and Khanna in Punjab) from real village locations, plus 30 randomly generated districts for benchmarking. Prices follow a simple tariff of a fixed charge plus a per-km rate.

HOW WOULD THIS SCALE OR SUSTAIN ITSELF BEYOND THE HACKATHON?
We stay a marketplace: we connect shippers and transporters and take a 5% fee on each pooled trip. The saving to the farmer is larger than the fee, and the return-leg income gives transporters a reason to join. Growth would go district by district around one mandi at a time, working through FPOs, input dealers and mandi commission agents who already know the farmers. Input dealers are a second revenue line, since they pay for reliable delivery to the village. The same engine works anywhere a mandi pulls from a ring of villages.
Before a real launch we would need to do the following: register SMS templates under TRAI DLT, handle consent and deletion under the DPDP Act, hold payment with the platform until pickup and delivery are confirmed by OTP, verify vehicles and drivers, and add Indic-language speech models trained on real phone audio. We also know tractor-trolleys are legally restricted from carrying paid cargo in some states, so we would route only to commercial vehicles there.

DID YOU TALK TO ANY MSME OWNERS OR USERS WHILE BUILDING?
[EDIT BEFORE SUBMITTING. Write only what is true. If you did not speak to anyone, write: "NA. We have not yet interviewed users. Our design is based on published research on why rural freight apps like Kisan Rath faded (low digital literacy, no linked services), which is why we chose voice and SMS, and the first thing we would do after the hackathon is pilot with one FPO and one transporter group."]

GITHUB REPOSITORY LINK
[Your repo URL. The code is not on GitHub yet, so it needs creating and pushing first.]

DEPLOYED APPLICATION LINK
[Optional. Leave blank unless it is hosted.]

DEMO VIDEO LINK
[A public YouTube URL. Suggested flow, about 2 minutes: speak a booking, see the read-back, see the pooled trip and fare split, show the transporter YES SMS, show the benchmark.]
