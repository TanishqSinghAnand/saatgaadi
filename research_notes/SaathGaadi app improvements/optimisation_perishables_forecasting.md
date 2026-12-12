# Optimisation, Perishables and Forecasting Evidence for SaathGaadi (rural freight pooling optimiser)

Scope note: research done 29 Nov 2026 with a capped budget (about 17 tool calls). Several primary PDFs (the Southampton Thai-mango thesis and the Gansterer and Hartl survey) could not be opened (HTTP 403 / unreadable PDF), so some findings come from search-result summaries of those sources and are flagged as such. Where no reliable number was found, it is listed under Gaps rather than estimated.

## 1. Collaborative logistics / load consolidation / milk-run for smallholders and FPOs: savings, fill rates, success and failure factors

### Takeaway
There is little peer-reviewed work that measures transport cost savings from pooling among smallholders specifically. Most quantified savings come from horizontal cooperation among carriers and firms, typically 20-30%. Smallholder and FPO studies report qualitative gains (lower transaction costs, better handling, less loss) and mixed impact. SaathGaadi's 57% saving per kg over solo trips is therefore far above the published collaborative-logistics range. It should be presented as an upper bound from synthetic data, not as an expected field result.

### Cited Findings
- A computational study of shared transportation services cites cost savings of about 20-30% from horizontal collaboration between carriers. These are logistics firms, not farmers, so treat it only as a benchmark — [Assignment constraints in shared transportation services (PMC8550314)](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8550314/)
- A Southampton PhD thesis on Thai mango supply chains models milk-run collection and a shared fleet for rural farmers. It compares three cost-allocation methods and concludes that the Shapley value is the fairest for splitting shared-fleet costs. This comes from a search summary only, because the PDF returned 403 and the savings percentages could not be read — [Univ. of Southampton thesis, eprints 473220](https://eprints.soton.ac.uk/473220/1/Final_thesis.pdf)
- Tata-Cornell Institute scoping review (Food Policy) of farm aggregation models: joint selling lowers transaction costs and helps farmers cut transport costs. The authors call for a "more rigorous research agenda" to confirm such models actually benefit farmers — [TCI, aggregation models review](https://tci.cornell.edu/?p=6832)
- TARINA policy brief (TCI): a lack of local markets and "costlier transport for small quantities" force smallholders to sell to local traders at low prices. This is the core problem pooling addresses — [TARINA Policy Brief No.15](https://tci.cornell.edu/wp-content/uploads/2021/08/TARINA-Policy_Brief_No.15.pdf)
- A NABARD-commissioned impact study of 6 FPOs in Gujarat (425 member households) reports gains from fewer post-harvest losses "due to better handling, transportation and storage" and from higher prices through aggregation and bulk sale. The excerpt gives no per-quintal transport figure — [SPUVVN Agro-Economic Centre / NABARD FPO study](https://www.spuvvn.edu/academic_centres/agro_economic_centre/research_studies/203_FPO_NABARD.pdf)
- NABARD's FPO ecosystem review says impact studies "present a mixed picture" of benefits to FPO members — [NABARD, Understanding FPOs' business ecosystem (2022)](https://www.nabard.org/Hindi/auth/writereaddata/tender/2709220406understanding-of-fpos-business-ecosystem-and-strategies-to-tap-potential.pdf)
- The TCI-BIRD "State of FPOs in India 2026" report is a recent source on how FPOs are doing operationally. It was found in search but not read — [TCI-BIRD State of FPOs in India 2026](https://tci.cornell.edu/wp-content/uploads/2026/02/TCI-BIRD-The-State-of-FPOs-in-India-2026.pdf)
- A 2025 Tanzanian study of horticultural smallholder groups found that information sharing within horizontal collaboration has a significant positive effect on operational performance. This supports coordination and information as success factors — [MUST repository / Business Management Review 2025](https://repository.must.ac.tz/bitstreams/082401e6-974d-4c1f-a305-dd6b694ce5c9/download)
- An AFCAP (UK aid) report on rural logistics for smallholders (Kenya and other horticulture chains) includes a first-mile and long-distance transport cost assessment. Only its table of contents was visible — [AFCAP GEN 060D](https://assets.publishing.service.gov.uk/media/57a08aa8e5274a27b20006d5/AFCAP-GEN-060D-Rural-Logistics-Smallholder-Farmers.pdf)
- A DFID Evidence-on-Demand note on aggregating farmer outputs is also relevant, but was not read — [EoD Aggregation of Farmer Outputs](https://assets.publishing.service.gov.uk/media/57a0895ae5274a27b2000035/EoD_HDYr3_80_April_16_Aggregation_Farmer_Outputs-3.pdf)
- Collaborative vehicle routing is reviewed comprehensively by Gansterer and Hartl, "Collaborative vehicle routing: a survey". The PDF could not be parsed and the venue (EJOR 2018, vol. 268) was not verified — [arXiv 1706.05254](https://arxiv.org/pdf/1706.05254)

### Inferences
- Calibrate the "pooled vs solo" saving against 20-30% (firm-level horizontal cooperation) as a conservative scenario, alongside the current 57%. The synthetic districts probably overstate savings because demand is fully known, everyone books, and no one cancels (see section 3).
- The evidence points to coordination, information sharing and trust as the levers, not routing quality alone. Product features that make the pooled plan visible (who rides with whom, the fare breakdown, the pickup ETA) are likely as important as solver gains.
- Fill rate (kg carried / vehicle capacity) and the share of loads pooled should be reported KPIs. No published smallholder fill-rate benchmark was found.

### Gaps
- No peer-reviewed India study was found that reports percentage transport cost savings or vehicle fill rates for FPO or village-level pooling of mandi trips.
- The Thai mango thesis savings numbers and the AFCAP cost tables could not be extracted (403 / TOC only).
- Search did not surface any documented failure cases with numbers (for example, collapse of pooling because of timing conflicts).

## 2. Cost allocation for shared trips: Shapley, nucleolus, proportional rules; is load x distance defensible?

### Takeaway
The standard reference is Guajardo and Rönnqvist (2016, ITOR), which catalogues more than 40 allocation methods. Most studies use one of three: the Shapley value (the most applied), proportional rules, or the nucleolus. Load x distance is a proportional rule. It is simple and explainable, but it is not guaranteed to be in the core (some sub-coalition could do better on its own), and it ignores each farmer's marginal effect on detours and time windows. The Shapley value is the fairness benchmark used in this literature, including the Thai smallholder milk-run case.

### Cited Findings
- Guajardo, M. and Rönnqvist, M. (2016), "A review on cost allocation methods in collaborative transportation", International Transactions in Operational Research 23(3): 371-392 — [dblp record](https://dblp.org/rec/journals/itor/GuajardoR16); [MaRDI record](https://portal.mardi4nfdi.de/wiki/Publication:2811933)
- That review identifies more than 40 methods. Most studies use the Shapley value, proportional methods, or the nucleolus, and the Shapley value is "generally the most applied". This is as reported by citing papers, since the review itself was not read — [search summary of citing works incl. arXiv 1706.05254](https://arxiv.org/pdf/1706.05254)
- Exact Shapley values need the cost of every sub-coalition (2^n route solves). Schulte et al. developed "Scalable Core and Shapley Value Allocation Methods for Collaborative Transportation", which computes the Shapley value iteratively for larger instances — [Schulte et al., ResearchGate PDF](https://www.researchgate.net/profile/Frederik_Schulte/publication/334508856_Scalable_Core_and_Shapley_Value_Allocation_Methods_for_Collaborative_Transportation/links/5d2ee1b8458515c11c36d576/Scalable-Core-and-Shapley-Value-Allocation-Methods-for-Collaborative-Transportation.pdf)
- "A Study of Proxies for Shapley Allocations of Transport Costs" (ANU, arXiv 1408.4901) treats the Shapley value as the ideal baseline and evaluates cheap proxies (distance-based and similar) that approximate it. This directly fits the question of whether load x distance is good enough — [arXiv 1408.4901](https://arxiv.org/pdf/1408.4901); [ANU repository](https://openresearch-repository.anu.edu.au/handle/1885/152870)
- A Southampton thesis on Thai mango smallholder milk-runs compared three allocation methods and chose the Shapley value as most suitable for a shared fleet (search summary only) — [Southampton thesis](https://eprints.soton.ac.uk/473220/1/Final_thesis.pdf)
- One collaborative-transport paper warns that profit-sharing schemes can carry "potential legal risks, e.g., against antitrust or competition laws". This applies to carriers more than to farmers pooling their own loads — [Springer CEJOR s10100-018-0530-2](https://link.springer.com/article/10.1007/s10100-018-0530-2)

### Inferences
- Keep load x distance as the explainable default, because farmers can verify it. Add two checks:
  - An individual-rationality check: each farmer pays less than solo. SaathGaadi already caps the fare below solo cost.
  - A core or "pairwise stability" check against small sub-coalitions, for example 2-3 farmers from the same village who could hire their own vehicle.
- For trips with few stops (typically 3-8 farmers), exact Shapley is computable. 8 farmers means 2^8 = 256 sub-route TSP solves, which OR-Tools can do in well under a second for tiny routes. The Shapley value could be shown as a "fairness audit" next to the proportional split, or used as a blend. Use a Shapley proxy (for example, the depot-distance-weighted rules evaluated in arXiv 1408.4901) when trips have more stops.
- Proportional load x distance under-charges loads that force big detours or tight early time windows, and over-charges loads on the main road. A marginal-detour component (Shapley-like) fixes this. Perishables picked up late with a penalty could also carry a small "time-priority" surcharge.

### Gaps
- No field study of farmers' fairness perceptions of different split rules in India was found.
- Specific numerical differences between the Shapley and proportional allocations in smallholder cases were not extracted.

## 3. Dynamic / online VRP with stochastic requests and cancellations; last-minute bookings

### Takeaway
The canonical references are Pillac, Gendreau, Guéret and Medaglia (2013, EJOR), which defines the "degree of dynamism" and splits methods into periodic and continuous re-optimisation, and Soeffker, Ulmer and Mattfeld (2021), which covers stochastic dynamic VRP with prescriptive analytics. A rolling-horizon scheme suits a prototype well: re-solve every N minutes, or at each new booking or cancellation, with already-dispatched stops frozen. Recent arXiv work benchmarks deep reinforcement learning against rolling-horizon re-optimisation for online multi-depot requests.

### Cited Findings
- Pillac, V., Gendreau, M., Guéret, C., Medaglia, A. (2013), "A review of dynamic vehicle routing problems", European Journal of Operational Research 225(1): 1-11. It introduces the "degree of dynamism" and reviews applications and solution methods — [IDEAS/RePEc](https://ideas.repec.org/a/eee/ejores/v225y2013i1p1-11.html); [CIRRELT-2011-62 working paper](https://www.cirrelt.ca/DocumentsTravail/CIRRELT-2011-62.pdf)
- Dynamic deterministic problems are "commonly tackled using two primary approaches: periodic reoptimization and continuous reoptimization" (citing Pillac et al. 2013). Psaraftis (1980) was the first to apply re-optimisation (dynamic programming) to the dynamic dial-a-ride problem — [secondary source summarising Pillac et al., search result](https://www.cirrelt.ca/DocumentsTravail/CIRRELT-2011-62.pdf)
- Soeffker, Ulmer and Mattfeld (2021) review stochastic dynamic vehicle routing with prescriptive analytics. They note that frequent, disruptive and stochastic information changes force providers "to dynamically renew their planning" — [search result; review in EJOR 2021, LJMU / TUM repositories](https://mediatum.ub.tum.de/doc/1765523/1765523.pdf)
- A recent arXiv paper, "Dynamic Multi-Depot Vehicle Routing with Online Requests: Event-Driven Transformer-DRL and Rolling-Horizon Benchmarking", uses rolling-horizon re-optimisation as the benchmark for learned policies on online requests (a multi-depot setting, which matches vehicles starting from owners' villages) — [arXiv 2608.13799](https://arxiv.org/pdf/2608.13799)
- The "Static and Stochastic VRPTW" line of work plans a priori routes that account for stochastic requests, as an alternative to pure re-optimisation — [ar5iv 1708.03151](https://ar5iv.arxiv.org/html/1708.03151)

### Inferences
- A practical design for SaathGaadi:
  1. Make an evening "plan of record" for the next day from confirmed bookings plus forecast "ghost" loads (sampled from historical arrivals; see section 6), so capacity is held back for likely late bookings.
  2. Re-optimise in a rolling horizon at each booking or cancellation event or every 15-30 minutes. Freeze stops already served or within X minutes of the vehicle, and warm-start OR-Tools from the previous solution (its routing library supports initial routes).
  3. Price late bookings by their marginal insertion cost, the cheapest-insertion delta, so the fare split stays fair.
- Add cancellation and no-show probabilities to the simulator (for example, 5-15% as scenarios, which is an assumption since no published farmer-level rate was found). Report savings under dynamism levels of 0%, 25% and 50% of requests arriving after the plan is made, following Pillac's degree-of-dynamism metric.

### Gaps
- No published rate of cancellations or no-shows for rural freight or agri pooling bookings in India was found.
- None of the dynamic VRP studies found evaluate smallholder or agri first-mile settings specifically.

## 4. Real road distances and travel times in rural India (OSRM/OSM, truck speeds, seasonality)

### Takeaway
OpenStreetMap coverage of Indian village roads is incomplete and uneven. Ola's mapping team cited "many streets and rural areas not mapped or poorly mapped" as a core reason to build its own maps, while still using OSRM as the routing engine. No validation study of OSRM travel-time error on Indian village roads was found. Measured long-haul truck speeds in India are low: TCI-IIM data show route averages rising from about 19.75 km/h (2011-12) to about 31.88 km/h (2014-15). The 30 km/h fixed speed is therefore plausible for highways but is probably optimistic for village roads, and Euclidean x 1.3 needs local calibration.

### Cited Findings
- Ola Maps write-up: OSM-based data had "incomplete mapping coverage", with many streets and rural areas not mapped or poorly mapped. Ola uses OSRM as its routing component — [Ola blog, Navigating India: the journey of Ola Maps](https://blog.olacabs.com/navigating-india-the-journey-of-ola-map/)
- A Kerala OSM contributor used a self-hosted OSRM instance to map-match commercial-vehicle GPS traces. Over two months they flagged 19 high-priority segments as possible unmapped roads. GPS traces from vehicle owners can therefore surface missing village roads — [OSM diary, Arjun kp](https://api.openstreetmap.org/user/Arjun%20kp/diary/408673)
- A 2015 OSM-India effort compared mapped road length by state with official figures. "Village roads" were hard to compare because the official category also includes urban roads — [OSM talk-in mailing list, Nov 2015](https://lists.openstreetmap.org/pipermail/talk-in/2015-November/002422.html); [PlaneMad OSM diary](https://api.openstreetmap.org/user/PlaneMad/diary/37790)
- A general review of OSM data quality — [Assessment of OpenStreetMap Data - A Review, arXiv 1309.6608](https://arxiv.org/pdf/1309.6608)
- TCI-IIM joint study (Ready Reckoner, 3rd ed.): average truck speed on monitored long-distance routes rose from 19.75 km/h (2011-12) to 31.88 km/h (2014-15). Waiting at warehouses, factories and hubs drags effective speeds down more than road condition — [TCI-IIM Ready Reckoner](https://www.tcifreight.in/pdf/study-reports/ready-reckoner-of-tci-iim-joint-study-report-3rd-edition.pdf)
- A Business Standard account puts a Delhi-Mumbai truck driver's typical speed around 45 km/h. This is anecdotal, a single trip — [Business Standard, Why freight moves so slowly on Indian roads (2016)](https://www.business-standard.com/article/current-affairs/why-freight-moves-so-slowly-on-indian-roads-116010500008_1.html)
- The World Bank's 2021 PMGSY impact evaluation reports better accessibility and shorter travel times, especially in hilly areas. Speed figures were not visible in the results — [World Bank Open Knowledge](https://openknowledge.worldbank.org/server/api/core/bitstreams/8e21abab-d9a1-5a4f-812c-cce37defab35/content)
- Asher and Novosad's NBER work on rural roads in India (PMGSY) is the main econometric source on rural road effects (found in search, not read in detail) — [NBER w25218 (search result)](https://www.nber.org/papers/w25218.pdf)

### Inferences
- Replace Euclidean x 1.3 with an OSRM (or Valhalla/GraphHopper) distance and duration matrix from an India OSM extract, using a "truck" or "tractor" profile. Keep Euclidean x a district-specific circuity factor as a fallback where OSM has no road snapped within roughly 500 m of a village.
- Use per-road-class speeds rather than a flat 30 km/h. A suggested sensitivity range, which is an assumption to tune since no published rural measurements were found:
  - unpaved or kachcha village tracks: 10-15 km/h
  - PMGSY single-lane blacktop: 20-30 km/h
  - state and national highways: 35-45 km/h
- Add a monsoon multiplier (for example, 1.2-1.5x travel time on unpaved roads from June to September, also an assumption) and road closures for flooded or unpaved links.
- Log vehicle GPS traces from real trips to learn speeds and correct the map, following the Kerala OSRM map-matching approach.

### Gaps
- No peer-reviewed measurements of truck or tempo speeds on PMGSY or village roads were found.
- No quantified OSM completeness figure for Indian village roads, and no OSRM travel-time error estimate for them, was found.
- No quantified seasonal (monsoon) travel-time penalty for rural Indian roads was found.

## 5. Perishables: post-harvest loss data, time and temperature effects, low-cost interventions, spoilage in the routing objective

### Takeaway
NABCONS (2022, for MoFPI) is the official current source. Tomato losses are about 11.6% (8.37% on farm plus 3.25% in marketing channels), onion about 7.3%, and vegetables span 4.87-11.61%. Annual loss values are roughly Rs 5,921 crore for tomato, Rs 5,734 crore for potato and Rs 5,156 crore for onion. Low-cost handling has large effects: crates instead of sacks or baskets cut losses from 30-40% to about 5% in Rwanda trials, and zero-energy cool chambers roughly double or triple tomato shelf life. The OR literature models spoilage as a time- and temperature-dependent kinetic decay cost in the routing objective. Such models show that late stops on long multi-stop routes lose the most quality.

### Cited Findings
**Loss rates (India, official)**
- NABCONS study: estimated post-harvest loss range for vegetables is 4.87-11.61% (Ministry reply to Parliament) — [Rajya Sabha PQ, 21 Mar 2025](https://rsdebate.nic.in/bitstream/123456789/759523/1/PQ_267_21032025_U2469_p195_p199.pdf); [Rajya Sabha PQ, 7 Feb 2025](https://rsdebate.nic.in/bitstream/123456789/758453/1/PQ_267_07022025_U572_p312_p312.pdf)
- Tomato has the second-highest loss after guava (15%), at 11.61% — [WRI India](https://wri-india.org/node/45201)
- Breakdown by stage from a trade-media table of NABCONS figures: tomato 11.62% (8.37% farm + 3.25% market), onion 7.27% (5.31% farm + 1.96% market) — [Global Agriculture](https://www.global-agriculture.com/india-region/indias-highest-post-harvest-losses-guava-and-tomato-among-the-worst-hit/)
- Monetary losses (Rs crore/year, Lok Sabha annexure): tomato 5,921.15, potato 5,733.84, onion 5,156.32 — [Lok Sabha AU1773](https://eparlib.sansad.in/bitstream/123456789/2984698/1/AU1773_tyKJYF.pdf); see also [Lok Sabha AU1976](https://eparlib.sansad.in/bitstream/123456789/3017416/1/AU1976_37fxUw.pdf)
- Caveat: a separate Lok Sabha annexure lists potato 5.18 and onion 7.57, in a context that could not be confirmed. These may be total loss percentages from a different table, so the overall potato % is unverified — [Lok Sabha annexure (search result)](https://eparlib.nic.in/bitstream/123456789/2501891/1/AU1872.pdf)

**Containers and handling**
- Rwanda: crates reduced post-harvest losses from 40% with woven sacks to 5%, and from 30% with traditional baskets to 5% — [UC Davis Postharvest blog, Plastic crates for fresh produce](https://blog.horticulture.ucdavis.edu/node/7046)
- Nigeria: rectangular woven baskets cut tomato in-transit losses from 13.22% (conical basket) to 3.58% — [search result, CIGR Journal](https://cigrjournal.org/index.php/Ejounral/article/download/6925/3777)
- India (Goyal et al., short-distance transport): damage did not differ significantly between plastic crates, CFB and wooden boxes, while bamboo baskets gave the highest damage — [Agricultural Engineering Today](https://indianjournals.com/article/aet-28-1and2-002); related [ICAR JAE, Effect of long distance transport on farm fresh tomatoes](https://epubs.icar.org.in/index.php/JAE/article/view/14298)
- India: reusable plastic crates replaced woven baskets in tomato chains, but broken crates create sharp edges that damage produce — [TCI](https://tci.cornell.edu/?p=9187)
- ICAR-IIHR (storage, not transport): spoilage of 10.95% in polyethylene bags, 8.70% in CFB boxes and 7.65% in plastic crates — [search result, ICAR epubs](https://epubs.icar.org.in/index.php/IndHort/article/download/123801/46862/472893)

**Cooling and temperature**
- Zero-energy cool chamber (ZECC), developed at IARI in 1985 (Roy and Khurdiya). A JARQ study measured tomato shelf life of 16 days in a ZECC vs 7 days at room temperature, and 28 days with hot-water plus silver-ion treatment. Eggplant was 9 vs 4 days — [JARQ 46(3)](https://www.jstage.jst.go.jp/article/jarq/46/3/46_257/_article)
- Coastal Odisha (Rayaguru et al.): the ZECC extended storage life of potato, tomato, brinjal, mango, banana and spinach by 3-15 days over ambient — [PMC3551005](https://pmc.ncbi.nlm.nih.gov/articles/PMC3551005)
- Tomato storage conditions compared: ambient 27±2 °C, ZECC 17±2 °C at 82% RH, and refrigeration 10±2 °C. A ZECC gives roughly 10 °C of cooling — [SciELO Braz. Arch. Biol. Technol.](https://scielo.br/j/babt/a/634TkjDXzFzK7WRKkWkQrTm)
- Tomato shelf life is about 7 days at ambient temperature — [ICAR IJAgS](https://epubs.icar.org.in/index.php/IJAgS/article/download/110904/43397/338594)

**Spoilage in routing models**
- Stellingwerf et al. (2021) embed a time- and temperature-dependent kinetic quality model in a VRP. Longer multi-stop routes hurt food quality, especially for products delivered late in the route — [search result; WUR / Kent repositories](https://kar.kent.ac.uk/id/document/3405013)
- A post-harvest VRPTW with precooling models dynamic, temperature-dependent quality decay rates after harvest, because field heat must be removed fast — [search result, WUR edepot](https://edepot.wur.nl/675716)
- Farshchi (METU thesis) uses a perishable pickup-and-delivery VRP with soft time windows. Its objective is variable transport cost + fixed vehicle cost + food-quality degradation cost + time-window violation cost, solved by MILP, heuristics and a genetic algorithm — [METU Open](https://open.metu.edu.tr/bitstream/handle/11511/89677/12626140.pdf)
- Logistics Research (2018) builds a damage-minimising VRP in which damage comes mainly from vibration that depends on road condition. This is relevant to kachcha roads — [DOAJ](https://doaj.org/article/275d0083a24b42edac628f4f1b283ecb)
- "The quality-driven vehicle routing problem: model and application to a case of cooperative logistics" combines quality and cooperation — [AGRIS/FAO record](https://agris.fao.org/search/ar/records/669f727900eb85b7d72d0e82)

### Inferences
- Replace the soft "pick perishables late" penalty with an explicit spoilage cost. For each perishable load i:
  - loss_i = value_i x (1 - exp(-k_c(T) x t_i)), where t_i is the time from pickup to mandi arrival (on-vehicle time) plus any pre-pickup waiting time.
  - k_c is a crop-specific rate scaled by temperature (Q10 ~ 2-3 is a standard assumption for respiration, not sourced here).
  - Calibrate k_c so that a typical 4-8 hour farm-to-mandi chain reproduces the NABCONS marketing-stage loss (for example, about 3.25% for tomato and about 1.96% for onion).
  - In OR-Tools, approximate this with a per-node, time-dependent soft upper bound on the time dimension, or a linear cost on cumul(time) for perishable nodes via SetCumulVarSoftUpperBound / span cost. This converts spoilage into rupees comparable with fuel cost.
- Add a packaging attribute to each booking (crate, sack, loose). Multiply the loss rate by about 1x for crates and 5-8x for sacks, based on the Rwanda 5% vs 30-40% figures. Nudge farmers toward crates by showing them the rupee loss avoided.
- Add vehicle attributes: "shaded/covered" and "reefer tempo". Lower k for those vehicles. Let the solver send high-value perishables to reefer or covered vehicles via vehicle-node compatibility (allowed vehicles per node).
- Milk is a special case: it needs chilling within a few hours. Treat it as a hard maximum ride time. No sourced number was found here; standard dairy practice says chill quickly after milking.

### Gaps
- The full NABCONS 2022 crop tables (potato, leafy greens, milk loss %) were not read directly. Potato's overall loss % is unverified.
- No ICAR-CIPHET loss figures (the 2015 study) were retrieved in this pass.
- No data on Ecozen solar cold rooms (loss reduction, cost per kg, adoption) was found.
- No India-specific measured relationship was found between time-to-market (hours) or temperature and percentage loss in first-mile transport. The kinetic parameters above must be assumed and calibrated.
- No data on milk loss or quality (bacterial count vs hours to chilling) was retrieved.

## 6. Forecasting mandi arrivals and prices from Agmarknet / e-NAM

### Takeaway
Indian studies using AGMARKNET data consistently find LSTM-type models beating ARIMA, SARIMA and Holt-Winters on single-market, single-crop series. Reported price MAPEs are around 5% (for example, 4.87% for jute). Arrivals forecasting is explicitly flagged as under-studied. The evidence is narrow (short samples, single markets, inconsistent metrics), so a gradient-boosting or seasonal-naive baseline is a reasonable first step for a prototype.

### Cited Findings
- Jute, four West Bengal markets (ICAR journal): compared ARIMA, ANN, SVM, Random Forest and LSTM. LSTM was best for arrivals (RMSE 14.32, MAE 11.87) and prices (average RMSE 12.53, MAPE 4.87%). The paper notes arrivals forecasting is less studied — [ICAR epubs JISAS 185933](https://epubs.icar.org.in/index.php/JISAS/article/view/185933)
- Groundnut, Rajkot and Junagadh (Gujarat): a stacked LSTM gave the lowest RMSE and MAPE and the highest directional accuracy. The authors note ARIMA remains a useful benchmark — [ICAR epubs IJAgS 163270](https://epubs.icar.org.in/index.php/IJAgS/article/view/163270)
- Onion, Bengaluru: compared SARIMA, Holt-Winters and LSTM on RMSE and MAPE. LSTM was best, especially in volatile periods — [UAS Bangalore journal PDF](https://www.uasbangalore.edu.in/wp-content/uploads/2025/06/18.pdf)
- Apple, multiple states (AGMARKNET): LSTM beat ETS and SARIMA, with R² 0.7886. This is a preprint, not peer reviewed — [Preprints.org](https://www.preprints.org/frontend/manuscript/bd9701d5784b67c1b5dd608dda26f381/download_pub)
- Meteorological factors and crop price volatility (soybean, brinjal) cite literature in which hybrid ARIMAX-LSTM lowers MAPE relative to traditional methods. Weather is therefore a useful exogenous feature — [arXiv 2503.11690](https://arxiv.org/html/2503.11690v1)
- Further ICAR time-series forecasting papers on AGMARKNET data — [ICAR epubs JISAS 171425](https://epubs.icar.org.in/index.php/JISAS/article/download/171425/62405/487778)

### Inferences
- Start with a per-mandi, per-commodity daily arrivals model built on AGMARKNET history:
  - features: day of week, mandi holidays and market days, festival calendar, lagged arrivals, lagged modal price, rainfall
  - model: LightGBM or seasonal-naive
  - target: about 10-20% MAPE on arrivals, which is an assumption since no published arrivals MAPE benchmark exists apart from the jute RMSE
- Upgrade to LSTM only if it measurably helps.
- Uses inside SaathGaadi:
  1. Demand forecasting of bookings. Village-level bookings correlate with mandi arrivals and harvest windows. Forecast tomorrow's expected kg per village to pre-position vehicles, or to ask owners to be available the evening before.
  2. "Best mandi/day" advice. Forecast the modal price at 2-3 reachable mandis, then rank by expected net price = price x (1 - spoilage loss) - pooled freight per kg. This makes mandi choice a decision variable: a multi-depot or alternative-destination VRP where each load can go to one of several mandi nodes (OR-Tools disjunctions).
  3. Glut avoidance. When arrivals are forecast to spike (price crash risk), show a warning or suggest holding storable crops (onion, potato).
  4. Ghost loads for the rolling-horizon planner (section 3), sampled from the forecast distribution.
- Report forecast uncertainty (quantiles) rather than point estimates. Noisy forecasts can lead farmers into bad decisions.

### Gaps
- No national or multi-commodity benchmark of arrivals forecasting on Agmarknet/e-NAM was found.
- No study was found that uses mandi forecasts to drive vehicle routing or pre-positioning in India.
- No e-NAM-specific forecasting accuracy figures were found.

## 7. Quantum-inspired and annealing approaches to vehicle routing: honest state of the art

### Takeaway
On CVRP, published quantum-annealer results are clearly worse than classical state-of-the-art heuristics. One study's best QA solution for A-n32-k5 was 972 vs a best-known 784, about 24% worse. Hybrid D-Wave approaches that only look competitive are usually compared with older metaheuristics or other hybrids, not with HGS, LKH-3 or OR-Tools-class solvers. A 2024 benchmark found D-Wave's hybrid solver competitive mainly on binary quadratic problems, with performance degrading as constraints are added. The Fujitsu Digital Annealer is strong on general QUBO benchmarks, but no rigorous VRP benchmark against modern classical solvers was found. SaathGaadi's result (OR-Tools beating the QUBO annealer) matches the literature.

### Cited Findings
- "Performance of Commercial Quantum Annealing Solvers for the Capacitated Vehicle Routing Problem" (arXiv 2309.05564): the QA best solutions were well above the best-known values on three instances, for example 972 vs 784 on A-n32-k5 — [arXiv 2309.05564](https://arxiv.org/pdf/2309.05564)
- Quinton, Myhr, Barani, Crespo del Granado and Zhang (2024), "Quantum annealing versus classical solvers" (arXiv 2409.05542). On a unit-commitment MILP:
  - full scale (44,544 vars): D-Wave found no feasible solution in 50 runs at the 20 s default. Its best was 5.7x10^6 at 400 s, vs Gurobi's 1.23x10^6 (0.05% gap) in 180 s.
  - reduced (1,418 vars): D-Wave was about 2.4% from optimal in about 5 s, vs Gurobi under 1 s.
  - D-Wave matched CPLEX and Gurobi on large single-constraint binary LPs, and beat them on a 500-variable binary quadratic program.
  - Conclusion: D-Wave is competitive "only for a limited set of problems", and performance degrades with more constraints.
  — [arXiv 2409.05542v2](https://arxiv.org/html/2409.05542v2)
- Hybrid quantum-classical VRP and CVRP solvers on D-Wave Leap (2020) reported quality similar to or better than "well-known metaheuristics" (not state-of-the-art solvers) — [PMC7304725 / ICCS 2020](https://pmc.ncbi.nlm.nih.gov/articles/PMC7304725); [Springer LNCS](https://link.springer.com/10.1007/978-3-030-50433-5_42)
- Hybrid tabu search with D-Wave Advantage solving per-route TSP subproblems as QUBOs (2025) reached optimal or near-optimal results on several CVRP instances. It was compared against other hybrid algorithms, not leading classical solvers — [arXiv 2501.12652](https://arxiv.org/html/2501.12652v2)
- Early hybrid method for CVRP on a D-Wave annealer, tested on standard CVRP datasets (Feld et al.) — [arXiv 1811.07403](https://arxiv.org/pdf/1811.07403)
- Fujitsu Digital Annealer: a 2023 Scientific Reports study compares DA, D-Wave hybrid and Gurobi on an application scheduling problem, with promising DA results. A University of Toronto study (arXiv 2012.12264) found DA competitive on large general QUBO instances. Neither is a VRP benchmark. Fujitsu's own Technical Review shows a routing-like field-service planning case vs Gurobi (figures not extracted) — [Nature Sci Rep s41598-023-45668-1](https://www.nature.com/articles/s41598-023-45668-1.pdf); [arXiv 2012.12264](https://arxiv.org/pdf/2012.12264); [Fujitsu Technical Review](https://www.fujitsu.com/global/documents/about/resources/publications/technicalreview/topics/article010.pdf)
- A benchmark of an Ising machine on Max-Cut (2025) is relevant context for quantum-inspired hardware claims — [arXiv 2507.22117](https://arxiv.org/html/2507.22117v1)

### Inferences
- Position the QUBO annealer honestly:
  - as an experimental benchmark arm, and as a sub-problem solver where QUBO fits naturally: small assignment or clustering of loads to vehicles, or a TSP within one small route
  - not as the production solver
- Capacity and time windows need penalty terms in a QUBO. Penalty terms are the documented weak spot, since performance degrades with constraints (arXiv 2409.05542).
- A credible hackathon claim: "OR-Tools is ~57% cheaper than solo on synthetic districts. Our quantum-inspired annealer reaches X% of OR-Tools quality, which matches published findings that annealers trail classical CVRP solvers (for example, a 24% gap on A-n32-k5)."
- If time permits, add a stronger classical reference (PyVRP or HGS-CVRP) to show OR-Tools' gap to the state of the art. That library was not researched here.

### Gaps
- No rigorous head-to-head study was found of Fujitsu DA or D-Wave hybrid against HGS, LKH-3 or OR-Tools on standard CVRPTW benchmarks.
- The Fujitsu Technical Review routing figures were not extracted.
