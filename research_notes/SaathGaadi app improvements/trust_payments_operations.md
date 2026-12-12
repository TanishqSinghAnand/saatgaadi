# Trust, Payments, and Marketplace Operations for SaathGaadi (Rural Pooled Freight, India)

Research notes, compiled 29 Nov 2026. Method: about 20 web searches and fetches. Most search results were summaries of secondary sources. Where a figure comes from a company, vendor, or single user review, it is labelled **[company claim]**, **[vendor claim]**, or **[anecdote]**. Primary documents (NPCI circulars, MicroSave and CGAP PDFs, the GSMA report itself) were mostly not retrieved in full. Anything not found is listed under Gaps rather than guessed.

---

## 1. How small truck/tempo owners are paid, how freight platforms handle payments, and digital payment adoption among truckers and farmers

### Takeaway
UPI is now the main digital rail in India: a record 25.47 billion transactions in October 2026. It is also the most preferred mode for a plurality (about 38%) of rural and semi-urban users, but cash is still common. Spot freight between strangers usually runs on "advance + balance on unloading", often paid outside the app by GPay. That is exactly where advance-fee fraud shows up. NPCI ended P2P UPI "collect" requests in October 2025, so SaathGaadi should collect money through merchant-side flows (dynamic QR, payment links or intent, merchant collect) rather than person-to-person requests.

### Cited Findings
- UPI processed a record 25.47 billion transactions worth about INR 31.53 lakh crore in October 2026, up from 24.07 billion in September and a then-record 24.51 billion in August 2026, per NPCI data reported by news media. These are secondary reports; sources conflict on June 2026 (22.72 bn vs 19.46 bn). — [Entrepreneur India](https://india.entrepreneur.com/?p=101219); [StartupTalky Aug 2026](https://startuptalky.com/india-upi-transactions-august-2026-record-volume/); [Open Magazine May 2026](https://openthemagazine.com/business/upi-hits-record-232-billion-transactions-in-may-2026-what-the-latest-npci-data-reveals)
- UPI handled about 21,860 crore (218.6 bn) transactions in FY26. — [Business Today](https://www.businesstoday.in/india/story/upi-processes-21860-crore-transactions-in-fy26-peak-growth-seen-in-dec-jan-months-523412-2026-03-31)
- No official NPCI rural-share figure for UPI volume was found.
- EY–CII (Dec 2024, n=1,033): UPI is the most preferred payment mode for about 38% of people in rural and semi-urban India. 19% preferred cash only, and 11% did not prefer UPI. — [EY newsroom](https://www.ey.com/en_in/newsroom/2024/12/upi-most-preferred-payment-mode-for-38-percent-indians-in-rural-and-semi-urban-areas-96-percent-demonstrate-strong-inclination-to-save-and-invest-ey-and-cii-report)
- Academic studies attribute rural cash preference to familiarity, immediacy, and independence from network infrastructure. Non-adoption is linked to network problems and security fears. Regional adoption figures vary widely and are often poorly sourced (e.g., a UP paper claims 62% of rural people rely on traditional methods). — [Digital Payment Experience in Rural India (AJHS)](https://www.ashs-human.net/app/download/15101269627/ajhs.e3005.1.004.pdf?t=1790658681); [ResearchGate UP study](https://www.researchgate.net/publication/405513353_Challenges_in_the_Adoption_of_Digital_Payment_in_Rural_Areas_of_Uttar_Pradesh_A_Comprehensive_Analysis)
- Survey of UPI adoption among street vendors (n=188): 79.3% had adopted UPI. This is a comparable informal micro-enterprise group, not truckers. — [CDEDSE/KRF report](http://cdedse.org/wp-content/uploads/2025/12/KRF-Group-10.pdf)
- **NPCI ended P2P collect requests from 1 Oct 2025** (circular dated 29 Jul 2025), citing fraud. Banks and apps may not initiate, route, or process P2P collect. **Merchant collect requests continue**, as do QR, UPI ID, and account-number payments. Post-1-Oct enforcement was not separately confirmed in the search results. — [Business Today](https://www.businesstoday.in/personal-finance/banking/story/npci-to-tighten-upi-rules-peer-to-peer-collect-feature-to-end-in-october-489244-2025-08-13); [YourStory](https://yourstory.com/2025/08/npci-to-ends-p2p-collect-requests-on-upi-by-october-amid-fraud-concerns); [Outlook Business](https://www.outlookbusiness.com/news/npci-to-stop-upi-p2p-collect-requests-from-oct-1-to-combat-fraud)
- Advance + balance is the norm on Vahak-type spot marketplaces. A user reports a transporter demanding a 50% advance "to his GPay", paid INR 20,000, and the transporter then went unreachable. A Play Store reviewer says the app pushes shippers to pay half upfront or risk cancellation. Another Vahak user testimonial says the balance was released the same day after unloading. **[anecdote]** — [MouthShut review](https://mouthshut.com/review/Vahak-App-review-poqqntutlmp); [Vahak Play Store](https://play.google.com/store/apps/details?id=search.find.lorries.invite.transporter.add.lorries.deliveries.codenicely.search.vahak&hl=en_IN)
- Freight platforms advertise UPI, cards, net banking, and "partial advance payments" as options. No adoption data was given. **[company claim]** — [XPL Network](https://www.xplnetwork.com/home); [Nexdigm truck aggregator report](https://www.nexdigm.com/market-research/insights/blog/india-truck-aggregator-industry/)
- Fleets traditionally give drivers cash advances for trip expenses. Vendors now pitch UPI-enabled prepaid cards and wallets as replacements. **[vendor claim]** — [Omnicard blog](https://omnicard.in/blogs/what-tools-can-help-indian-logistics-firms-replace-cash-advances-to-drivers-with-digital-cards-or-wallets-)
- A freight-platform blog discusses a proposed 0.4% UPI MDR as a cost issue for spot freight payments. Its status as policy is unverified. — [Trukky blog](https://www.trukky.com/blog/upi-mdr-of-0-4-percent-logistics/)
- Contract (not spot) freight: Indian small fleets reportedly wait 60–90 days for freight payments while paying fuel daily. Some vendors pitch TReDS and invoice factoring. **[vendor claim, India]** — [InvoiceFollowups](https://invoicefollowups.com/blog/invoice-factoring-for-logistics-and-transport-india). US comparison: carriers wait 30–90 days after POD; factoring advances 90–95% within 24 h for a 2–5% fee. — [FreightWaves](https://www.freightwaves.com/news/managing-cash-to-keep-the-wheels-turning); [AtoB](https://atob.com/blog/freight-factoring)
- US survey: 93% of truckers said they would use instant payments if offered. This is a US sample and only indicative. — [PYMNTS](https://www.pymnts.com/real-time-payments/2024/data-shows-93-percent-of-truckers-would-use-instant-payments-if-offered/)
- Fleets with fewer than five trucks reportedly meet about 85% of India's logistics requirements and often operate without a formal banking relationship. Cash dependence is attributed partly to "a lot of middlemen", and to drivers insisting on cash "due to lack of trust or unavailability of a legit payment mode". **[opinion piece, not peer-reviewed]** — [Forbes Finance Council, Oct 2025](https://www.forbes.com/councils/forbesfinancecouncil/2025/10/28/payments-infrastructure-for-trucking-is-an-overlooked-opportunity-in-india/)
- BlackBuck's IPO industry report says operating expenses (fuel, tolls, etc.) make up almost 80% of a typical truck operator's spending, and that the cash basis of these transactions limits visibility. **[company document]** — [BlackBuck Industry Report](https://bb-website-public-assets.s3.ap-south-1.amazonaws.com/legal-assets/pdf/Industry+Report.pdf)
- FASTag is the most widely used digital payment tool in trucking. Mandatory FASTag partly digitised a cash-based system. Truckers are GST-exempt, so lenders lack a standard invoice to verify trips. **[blog]** — [D91 Labs](https://d91labs.substack.com/p/credit-for-truck-drivers-using-fastag)
- An academic chapter on Indian trucking quotes interviews showing deductions along the payment chain leave drivers with less than the expected trip payment, with low visibility ("nobody will know"). — [Springer: Sociotechnical Dimension of Trucking in India](https://link.springer.com/chapter/10.1007/978-3-031-12825-7_7)
- Adjacent group: Bengaluru auto-rickshaw operator-drivers show limited digital payment use, and cash persists because cash-out is costly or inconvenient. — [PEAK Urban brief (2021)](https://www.peak-urban.org/sites/default/files/2021-04/peak_brief_digital_financial_inclusion_rickshaw.pdf); [Oxford TSU](https://www.tsu.ox.ac.uk/news/210517-rise-cashless-tech-india.html)
- BlackBuck (Zinka) has an RBI prepaid payment instrument (PPI) authorisation for a subsidiary and an NBFC licence for another. This suggests the large incumbent treats trucker payments and credit as a core moat. — [BlackBuck FY25 Annual Report intimation](https://bb-website-public-assets.s3.ap-south-1.amazonaws.com/legal-assets/pdf/Corporate+Announcements/Intimation_Annual+Report+FY+2024-25.pdf)

### Inferences
- **Recommendation: platform-held payments ("soft escrow").** Each shipper pays its pooled share into the platform before or at pickup, using a dynamic UPI QR or payment link from a payment aggregator, with cash accepted via the driver or a village agent. Transporters get a guaranteed small advance (e.g., fuel money) when pickup is confirmed. The balance goes out by UPI payout when delivery is confirmed. This removes the "pay 50% to my GPay" pattern that drives fraud on open load boards.
- Do not design around P2P UPI collect requests: they are no longer allowed. Use merchant-side collection (payment links, intent or QR, merchant collect) via a licensed payment aggregator.
- Keep cash as a first-class option (driver or agent collects, platform records it, settles net). EY–CII shows a meaningful cash-only minority in rural areas. Fast transporter payout (same day) is a differentiator against the 60–90-day contract-freight norm.
- UPI AutoPay or mandates are unlikely to fit one-off seasonal farmer shipments. They may fit a transporter subscription, if SaathGaadi ever charges supply-side fees. No direct evidence was found.
- For the hackathon, simulate this flow (payment-link stub plus a ledger of advance, balance, and refund states) rather than integrating a real payment aggregator.

### Gaps
- No primary survey of Indian truck or tempo owners' payment modes (cash vs UPI share, typical advance %) was found. MicroSave (MSC), CGAP, and Dvara publications on truckers or farmers' digital payments were not surfaced by search.
- No verified data on how Porter, BlackBuck, or Vahak structure escrow or payout timing (e.g., T+0 vs T+1 payouts to drivers).
- No NPCI or RBI rural-specific UPI penetration figure.
- Status of the 0.4% UPI MDR proposal not verified.

---

## 2. Trust mechanisms that work in rural India: ratings, verified badges, KYC (DigiLocker/Vahan/Sarathi), FPO/village intermediaries, call centres, community vouching

### Takeaway
Document verification of vehicle RC (Vahan) and driving licence (Sarathi) is technically easy. Many payment-aggregator and KYC vendors wrap these registries, and ULIP exposes them to logistics players. DigiLocker holds DL/RC documents. But "verified" badges alone did not stop advance-fee fraud on Vahak. The evidence points to verification plus platform-controlled money plus quick human recourse. Independent evidence on agent or sahayak models and on ratings in rural freight was thin.

### Cited Findings
- Vahak markets its transporters as "KYC and GST verified to reduce fraud". **[company claim]** — [Vahak load marketplace](https://www.vahak.in/marketplace/load)
- Despite the verified claim, users report advance-payment scams. In one case the reported transporter "is still active" after the complaint to support. Another alleges callers demanding money to send a vehicle after a load was posted. **[anecdote; some reviews several years old]** — [MouthShut](https://mouthshut.com/review/Vahak-App-review-poqqntutlmp); [AppBrain reviews](https://www.appbrain.com/app/vahak-lcv-truck-booking/search.find.lorries.invite.transporter.add.lorries.deliveries.codenicely.search.vahak)
- RC verification APIs check a registration number against VAHAN/RTO records (owner, registration status, validity). Typical vendors are Cashfree, Arya.ai, and HyperVerge. Fleet onboarding uses RC checks to link drivers to vehicles, with periodic re-checks. **[vendor docs]** — [Cashfree RC verification](https://www.cashfree.com/rc-verification/); [Cashfree API docs](https://www.cashfree.com/docs/secure-id/ovd/vehicle-rc); [HyperVerge Vahan API](https://hyperverge.co/in/integrations-marketplace/vahan-api/)
- DL verification APIs look up a licence by number and date of birth, or by OCR of an uploaded image. Some offer DigiLocker-based retrieval. **[vendor docs]** — [Meon DL verification](https://meon.co.in/dl-verification-api)
- TrackoBit reports direct VAHAN and SARATHI verification via ULIP (Unified Logistics Interface Platform, the government logistics data platform). — [TrackoBit](https://trackobit.com/blog/vahan-sarathi-verification)
- MoRTH has a data-sharing policy (Aug 2025) covering Vahan (vehicle registration) and Sarathi (DL) datasets. Eligibility and consent terms were not retrieved. — [MoRTH Data Sharing Policy 2025](https://morth.nic.in/sites/default/files/circulars_document/Data-Sharing-policy-20082025-merged.pdf)
- DigiLocker holds DL and RC records, and QR codes allow offline verification by officials. There is a push to phase out physical DLs. — [Autocar Pro](https://www.autocarpro.in/news-national/digilocker-aims-phase-physical-driving-licences-india-21663)
- Common Indian driver and transporter checks are DL, RC, GST (OTP-based), and Aadhaar-based ID. Vendors report identity fraud in transport rising fourfold from 2023 to 2025, to 2.15% of verification transactions. **[vendor claims]** — [Surepass](https://surepass.io/?p=9002); [Shufti Pro](https://shuftipro.com/blog/identity-verification-for-transport-industry/)
- Government precedent: the Kisan Rath app (MoA&FW, launched 17 Apr 2020) lets farmers and traders post part or full loads and transporters respond with quotes. Farmers can **rate the transporter after the trip**. Over 1.5 lakh farmers and traders registered within a week; 5.7 lakh trucks from five aggregators and 20,000 tractors from 14,000 Custom Hiring Centres were registered. These are registration counts, not completed trips. The app disclaims responsibility for price or service quality. — [PIB](https://pib.gov.in/PressReleasePage.aspx?PRID=1619207); [PIB](https://pib.gov.in/PressReleasePage.aspx?PRID=1617919); [Kisan Rath App Store](https://apps.apple.com/in/app/kisan-rath/id1509456833)
- Field anecdote from Kisan Rath: drivers refused trips during lockdown fearing police detention. Vehicle availability was uneven despite large registered supply. — [Deccan Herald](https://www.deccanherald.com/india/amid-coronavirus-lockdown-centre-unveils-truck-booking-app-for-farmers-826646.html)
- Porter driver-side complaint: arbitrary account suspension based on unverified customer complaints. This shows the risk of one-sided ratings. **[anecdote, third-party summary]** — [Marlvel app review](https://marlvel.ai/apps/com-theporter-android-driverapp)
- **Village agent model (DeHaat):**
  - Scale: 11,000+ DeHaat Centres and 503 FPOs across 12 states. — [NITI Aayog Frontier Tech](https://frontiertech.niti.gov.in/story/dehaats-ai-enabled-agriculture-network-driving-market-access-and-efficiency-for-1-8-million-farmers/)
  - How agents work: centres are run by local micro-entrepreneurs serving a 3–5 km radius. The minimum qualification is 12th pass plus smartphone use, and agents contribute INR 3–5 lakh working capital. DeHaat claims they earn INR 20–25K a month. **[company claim]** — [Inc42](https://inc42.com/infocus/farming-3-0-india-mission-agritech/will-dehaats-full-stack-model-overcome-the-challenge-of-low-margins-in-the-agritech-sector)
  - Origins: started with pilots in Bihar, Odisha, and eastern UP (168 micro-entrepreneurs serving about 65,000 farmers in 2019). — [Entrepreneur India](https://india.entrepreneur.com/technology/agritech-start-up-dehaat-helps-farmers-grow-and-earn-better/351089)
  - Trust rationale: investors frame local agents as the answer to farmers' experience of "fast-talking agents" selling counterfeit inputs or gouging on price. No independent measure of farmer trust was found. — [Peak XV](https://peakxv.com/?p=426)
- GSMA (agri, India): in the IFFCO Kisan Sanchar mAgri service, only 13% of users and 2% of active users were women. Device access or ownership is a prerequisite for digital agri platforms. This supports intermediated (non-app) channels. — [GSMA](https://www.gsma.com/solutions-and-impact/connectivity-for-good/mobile-for-development/blog/bridging-the-gender-gap-in-agriculture-can-agricultural-vas-address-the-issue/)

### Inferences
- **Recommendation: tiered "Verified" badge for transporters.** Tier 1 is phone OTP plus RC verification (Vahan, via a payment aggregator or KYC vendor) plus DL verification (Sarathi or DigiLocker). Tier 2 adds bank account penny-drop (needed anyway for payouts). Tier 3 is "FPO-vouched": the FPO or village coordinator has used this driver before. Show the badge in the SMS offer to shippers ("Ramesh, Tata Ace MH12.., RC verified, 14 trips").
- Verification without money control is not enough; Vahak's complaints show this. Pair verification with platform-held payments (Section 1) and a rule that shippers never pay transporters directly beyond what the platform shows.
- **Recommendation: FPO or village coordinator as the trust anchor on the shipper side.** The FPO books on behalf of members, collects cash, and handles disputes. This fits low smartphone ownership among women (Section 7) and the SMS-first design. Evidence for this model's effectiveness specifically in freight was not found; it is an inference from the mAgri gender data and general practice.
- Ratings: keep them simple (thumbs up/down plus reason codes such as late, no-show, rude, or damage) and two-way. Do not auto-suspend on a single complaint; Porter drivers' grievances show the backlash.
- Provide a missed-call or IVR helpline number in every SMS, since rural users may not use in-app chat. This is an inference; no direct evaluation was found.

### Gaps
- No independent evaluation found of agent, sahayak, or micro-entrepreneur models applied to freight booking. DeHaat's input and advisory agent network is the closest precedent, and its figures are self-reported.
- Exact eligibility and cost for direct Vahan/Sarathi API access by a startup was not confirmed. Vendor per-call pricing was not retrieved.
- No study found on rating-system effectiveness in Indian rural or freight platforms. Academic literature on trust in emerging-market platforms was not retrieved.
- The Kisan Rath evaluation papers (ICAR JAEM, MANAGE) were found but their findings were not retrieved: [ICAR KRISHI record](https://krishi.icar.gov.in/ohs-2.3.1/index.php/record/view/942800); [JAEM article](https://epubs.icar.org.in/index.php/JAEM/article/view/159460).

---

## 3. No-shows, cancellations and reliability: how Porter, BlackBuck, Vahak, Uber Freight, etc. handle them

### Takeaway
Published policies mostly penalise shipper cancellations (Porter: INR 50 after partner assignment; Uber Freight: a TONU fee within 24 h of pickup, about USD 150–500). Driver-side reliability is managed with incentives (Porter: weekly incentives, referral bonuses, return-trip benefits) and escalating lockouts or fees (CitizenShipper). Public Indian driver-penalty rules were not found. No source directly quantified reliability as the main churn driver in Indian freight.

### Cited Findings
- **Porter (customer side):** A cancellation fee of INR 50 may be charged if the customer cancels after a partner is assigned. The terms say cancellations after allocation may incur a fee "basis Porter's policies". **[company policy]** — [Porter Spot FAQ](https://porter.in/spot-faq); [Porter Terms of Service](https://porter.in/terms-of-service)
- **Porter (driver side):** The app promises "weekly incentives, referral bonuses and return trip benefits". **[company claim]** — [Porter Driver Partner App, Play Store](https://play.google.com/store/apps/details?id=com.theporter.android.driverapp&hl=en_IN)
- **Porter commission:** Up to 30% of the billed amount depending on location (per Wikipedia). One driver review says a 15–20% cut. **[unverified, conflicting]** — [Wikipedia: Porter (company)](https://en.wikipedia.org/wiki/Porter_(company)); [Sarkari Bakery explainer](https://sarkaribakery.com/how-to-become-a-porter-partner-in-india/)
- Driver complaints about Porter include being denied orders when an incentive programme is running, and arbitrary suspensions. **[anecdote]** — [Marlvel review summary](https://marlvel.ai/apps/com-theporter-android-driverapp)
- **Uber Freight (US):** No penalty if the shipper cancels more than 24 h before pickup. Within 24 h with a carrier assigned, a TONU (Truck Ordered Not Used) fee applies. The fee compensates the carrier's wasted time, fuel, and lost opportunity; the scheduling party (shipper or broker) pays. The industry range is USD 150–500, higher if the truck is already on site. — [Uber Freight](https://www.uberfreight.com/?p=997992); [ATS](https://www.atsinc.com/blog/truck-order-not-used-tonu-charge-explained); [FreightCenter](https://freightcenter.com/truck-order-not-used-tonu-fee)
- **CitizenShipper (US freight marketplace):** Drivers with a consistent cancellation rate above 20% face escalating penalties on repeat lockouts, from 150% of the most recent booking fee (2nd lockout within 4 weeks) up to 400% (5th within 16 weeks). Penalties expire after 4 weeks. — [CitizenShipper help](https://help.citizenshipper.com/hc/en-us/articles/115004605063-Cancelled-shipments-policy)
- **GoShare (US delivery):** Has an explicit delivery-professional cancellation policy aimed at reducing accept-then-cancel. — [GoShare](https://goshare.co/delivery-professional-cancellation-policy/)
- **Uber (rides, UK):** Cancellation-fee policy changes, and random waiver experiments on a subset of cancellations. — [Uber blog](https://www.uber.com/en-GB/blog/changes-to-cancellation-fees/); [Uber help](https://help.uber.com/h/6bec690f-ee35-40ba-96ee-c38a8ae796e0)
- **Vahak:** A user alleges the app pushes shippers to pay half upfront "or risk cancellation", and that the commission is about 24% of booking value. **[anecdote, unverified]** — [Vahak Play Store reviews](https://play.google.com/store/apps/details?id=search.find.lorries.invite.transporter.add.lorries.deliveries.codenicely.search.vahak&hl=en_IN)
- Kisan Rath showed that large registered supply did not guarantee vehicles turned up (driver refusals during lockdown). — [Deccan Herald](https://www.deccanherald.com/india/amid-coronavirus-lockdown-centre-unveils-truck-booking-app-for-farmers-826646.html)

### Inferences
- **Recommendation: reliability score plus graduated consequences, not deposits, for the prototype.** Track acceptance-then-cancel rate and no-show count per transporter. Cancellations more than X hours before pickup carry no penalty. A late cancellation drops the driver lower in the offer queue for N days. Repeated no-shows (e.g., 3 in 30 days) lead to a temporary lockout, which expires (CitizenShipper model). A security deposit is likely a barrier for small tempo owners; this is an inference with no direct evidence found.
- **Shipper-side TONU equivalent:** If the pool cancels after the transporter has started driving, pay the transporter a small "dry-run" fee from the shippers' advances (Uber Freight TONU logic, scaled to INR). This protects supply-side trust, which matters because SaathGaadi already promises transporters the full round trip.
- **Reliability bonus:** On-time pickup streaks raise offer priority and could earn a small bonus funded from the 5% fee (Porter-style weekly incentives).
- The existing re-offer-on-skip logic should have a cutoff time. If no vehicle is confirmed by T-minus-N hours, notify shippers (and the FPO coordinator) so they can make other arrangements. Perishable produce cannot wait.
- Keep a short standby list of vehicles that receive a backup offer at a premium if the primary cancels late.

### Gaps
- No published BlackBuck, Vahak, or Ola driver-cancellation penalty rules were found.
- No Indian data or survey showing reliability (no-shows) as the primary churn driver for shippers or truckers. This remains a hypothesis.
- No evidence on whether security deposits work for small Indian transporters.

---

## 4. Proof of pickup/delivery (OTP, photo, weight slips) and goods-in-transit insurance for small loads

### Takeaway
Inland transit insurance can be bought per trip in India, and farmers carrying their own produce are eligible. Broker sites quote about INR 590 per transit for INR 10 lakh cover for general cargo, plus 18% GST. No embedded, per-farmer, small-ticket transit cover for pooled agri loads was found. Porter-style OTP handover and photo PODs are standard in the industry, but no primary policy document was retrieved for them.

### Cited Findings
- Inland transit insurance is available to individuals, including farmers transporting saleable crops in their own vehicle. — [GIBL](https://www.gibl.in/marine-insurance/inland-transit-insurance/); [SecureNow](https://securenow.in/insuropedia/inland-transit-insurance-complete-guide/)
- A single-transit policy suits occasional shipments; its premium is calculated for that trip only. — [Tata AIG premium guide](https://www.tataaig.com/knowledge-center/marine-insurance/how-to-calculate-transit-insurance-premium); [Ditto](https://joinditto.in/articles/general/transit-insurance/)
- Indicative price: about INR 590–591 per transit for INR 10 lakh cover. **[broker marketing, general cargo]** — [Policybazaar](https://www.policybazaar.com/commercial-insurance/transit-insurance/); [Policybazaar article](https://www.policybazaar.com/corporate-insurance/articles/insurance-for-transporting-goods-in-india/)
- Transit premiums are not tariff-fixed. They depend on cargo value, distance, mode, clause tier (ITC A/B/C), goods type, packaging, and the number of loading, unloading, or transfer events. — [Tata AIG](https://www.tataaig.com/knowledge-center/marine-insurance/how-to-calculate-transit-insurance-premium); [Tata Nexarc](https://blog.tatanexarc.com/logistics/what-is-transit-insurance/)
- GST on general insurance premiums is 18%. — [Ditto](https://joinditto.in/articles/general/transit-insurance/)
- Crop insurance (PMFBY) subsidises premiums but covers crops in the field, not goods in transit. — [Wikipedia: Agricultural insurance in India](https://en.wikipedia.org/wiki/Agricultural_insurance_in_India)
- Weight records: digital records of weight, grade, and price reduce scope for short weighing and disputes. Farmers should keep the e-NAM Lot ID as "your only handle" in a dispute. — [All Research Journal 2026](https://allresearchjournal.com/archives/?ArticleId=14248&issue=10&part=D&vol=12&year=2026); [Krishi Center](https://krishicenter.com/2026/11/06/e-nam-how-farmers-register-and-sell-beyond-the-local-mandi/)
- Kisan Rath disclaims responsibility for service quality; the government aggregator offered no POD or damage-liability layer. — [Kisan Rath App Store](https://apps.apple.com/in/app/kisan-rath/id1509456833)

### Inferences
- **Recommendation: three-step digital POD on a low-end phone or SMS.**
  1. **Pickup:** Each shipper gets a 4-digit OTP by SMS and reads it to the driver. Entering it confirms pickup and triggers the transporter's advance. The driver photographs each farmer's bags, with bag count and a declared weight from the village kanta slip if one exists.
  2. **Mandi drop:** The mandi gate or weighbridge weight (kanta parchi or e-NAM Lot ID) is recorded against each shipper's share. Delivery OTP comes from the FPO coordinator or commission agent.
  3. Balance payout to the transporter is released on delivery OTP.

  Weight-at-origin vs weight-at-mandi then becomes the evidence base for shrinkage disputes.
- **Insurance:** For a hackathon, show an opt-in "Transit cover" toggle as a roadmap item priced as a small % of declared value. Do not claim a real product. A realistic route is one annual open or floater inland transit policy held by the platform or the FPO, allocated per trip. Broker per-transit quotes for INR 10 lakh cover suggest the per-farmer cost would be small, but small-ticket minimum premiums are unknown.
- Since many loads are well under INR 1 lakh, the platform could start with a capped "SaathGaadi damage guarantee" funded from the platform fee (e.g., up to INR X per shipper for verified loss with photo evidence). This is an inference with no precedent found.

### Gaps
- No embedded-insurance startup offering per-trip goods-in-transit cover for small Indian agri loads was found (searches did not surface Digit/Acko-style partner products for freight). Minimum premium for small sums insured is unknown.
- Porter, BlackBuck, and Vahak POD (OTP, photo, e-POD) procedures and damage-claim caps were not retrieved from primary sources.
- No data on produce damage rates in tempo transport to mandis.

---

## 5. Disputes over weight and quality at the mandi; how aggregators handle spoilage/shrinkage liability

### Takeaway
Under e-NAM, weighment dispute resolution is the mandi's responsibility. Farmers distrust mandi quality assaying, which is often visual and under-equipped, and researchers repeatedly recommend APMC-level, time-bound dispute mechanisms. SaathGaadi should not adjudicate price or quality. It should own transit evidence (origin weight, photos, timestamps) so it can separate in-transit shrinkage or damage from mandi-side disputes.

### Cited Findings
- Under e-NAM guidelines, weighment dispute resolution remains the mandi's duty. Electronic weighbridges record weight but do not remove all error. **[vendor white paper]** — [Hindustan Scale white paper](https://www.hindustanscale.com/white-paper/white-paper-on-fair-weight-is-fair-price-digitise-the-kaata/)
- MicroSave's 2019 eNAM study (three states): farmers do not trust quality tests conducted by mandi officials, and officials lack the skills and expertise to conduct them. — [MicroSave eNAM report (2019)](https://www.microsave.net/wp-content/uploads/2019/06/190624_eNAM-report.pdf)
- Haryana e-NAM study (DES/MoA): over three-fourths of farmers and traders were satisfied with the mandi's cleaning and weighing facilities. Some markets (e.g., Panipat) lacked a proper gate entry system with electronic weighing. — [DESAgri Research Study 2018/01](https://desagri.gov.in/wp-content/uploads/2024/04/2018-19-Electronic-National-Agricultural-Market-e-NAM-A-Review-of-Performance-and-Prospects-in-Haryana.pdf)
- Lot-level quality testing depends on the lab and equipment at the mandi where the lot is weighed. Local mandis often rely on visual grading without calibrated moisture meters. Asymmetric quality testing limits arbitrage. — [Krishi Center](https://krishicenter.com/2026/11/06/e-nam-how-farmers-register-and-sell-beyond-the-local-mandi/); [IMPRI](https://www.impriindia.com/centres/center-for-the-study-for-finance-and-economics/e-nam-vs-mandis-why-asymmetric-quality-testing-limits-price-arbitrage-for-farmers/)
- Reviews recommend dispute-resolution mechanisms at APMC level for assaying, weighment, and e-payment, and online, time-bound mechanisms for quality and payment disputes. — [ResearchGate e-NAM review](https://www.researchgate.net/publication/374975907_Electronic_National_Agriculture_Market_e-NAM_A_Review_of_the_game_changing_Marketing_Platform); [All Research Journal 2026](https://allresearchjournal.com/archives/?ArticleId=14248&issue=10&part=D&vol=12&year=2026)
- Farmer guidance: obtain the assaying result before bidding closes and retain the Lot ID. — [Krishi Center](https://krishicenter.com/2026/11/06/e-nam-how-farmers-register-and-sell-beyond-the-local-mandi/)

### Inferences
- **Recommendation: clear liability split in the T&Cs and UI.**
  - SaathGaadi or the transporter is responsible for loss or visible damage between pickup OTP and delivery OTP, evidenced by photos and bag counts.
  - The platform is not responsible for mandi price, grade, or the buyer's weighment. Natural moisture shrinkage within a tolerance (e.g., 1–2%, to be calibrated) is not the transporter's fault.
  - Beyond tolerance, the case is flagged for FPO or agent review.
- **Dispute workflow (hackathon-feasible):** "Report a problem" via SMS keyword or missed call creates a ticket. The ticket shows the evidence (pickup photo, origin weight, mandi weight, timestamps). The FPO coordinator is first-level arbiter, with platform ops as escalation. The transporter's balance payout is held only for the disputed shipper's share, and only for a capped time window (e.g., 48 h), so one dispute does not freeze the whole trip's pay.
- In pooled loads, keep each farmer's produce separately tagged (bag tags or colour codes linked to booking ID). Otherwise mixing creates attribution disputes. This is an inference.

### Gaps
- No quantitative data on how often weight cheating at the kanta occurs.
- No documented policy from any Indian agri-logistics aggregator (e.g., DeHaat, Ninjacart, BigHaat, Kisan Rath) on spoilage or shrinkage liability in transit was found.

---

## 6. Unit economics of freight marketplaces in India: take rates, CAC, supply acquisition, seasonality, and fairness perception of pooled pricing

### Takeaway
The best audited Indian data point is BlackBuck: revenue of about INR 427 crore in FY25 and about INR 641 crore in FY26, roughly 98% from truck-operator services (payments, telematics, loads) rather than freight commission. It turned profitable in Q4 FY25. Porter's take rate is reported at 15–30% (unverified). Agri freight demand is strongly seasonal: wheat peaks in Mar–Apr, rice in Oct–Nov, and rates rise around harvests. Fairness research suggests proportional splits and transparency make pooled prices feel fair, but no India-specific perception study was found.

### Cited Findings
- **BlackBuck (Zinka Logistics):** FY25 revenue from operations about INR 426.7 crore (+44%). Truck operator services were about 98% of operating revenue. Q4 FY25 PBT was INR 41 crore vs a loss a year earlier. — [Entrackr](https://entrackr.com/news/blackbuck-posts-rs-41-cr-pbt-in-q4-fy25-revenue-grows-31-9311660); [BSE filing May 2025](https://www.bseindia.com/xml-data/corpfiling/AttachHis/c993f8fc-38f2-4c83-bfb7-6a7180715660.pdf)
- BlackBuck FY26 (annual report filed Aug 2026): revenue from operations INR 6,409.77 million vs INR 4,219.39 million in FY25. The search summary also cited tolling GTV of about INR 25,904 crore. These figures came via the search summary and were not verified line-by-line in the PDF. — [BlackBuck FY26 Annual Report (NSE)](https://nsearchives.nseindia.com/annual_reports/AR_30631_BLACKBUCK_2025_2026_A_7729011_25082026224214.pdf)
- Q1 profit and 55% YoY revenue growth reported by Inc42. — [Inc42](https://inc42.com/buzz/blackbuck-cuts-q1-loss-to-inr-28-6-cr-revenue-soars-55-yoy/)
- **Porter:** up to 30% of billed amount (Wikipedia) vs 15–20% (a driver review). **[unverified]** — [Wikipedia](https://en.wikipedia.org/wiki/Porter_(company))
- **Vahak:** one user alleges about 24% commission. **[anecdote]** — [Play Store](https://play.google.com/store/apps/details?id=search.find.lorries.invite.transporter.add.lorries.deliveries.codenicely.search.vahak&hl=en_IN)
- **Seasonality:** The April 2026 freight index showed general rates softening after fiscal year-end, but agricultural products stayed resilient on seasonal demand. — [Autocar Pro](https://www.autocarpro.in/news/indian-freight-rates-soften-in-april-as-industrial-activity-moderates-132553)
- IFTRT attributed a freight-rate surge to summer-harvest cargo volumes, with truck rentals up 5.5–6% on key routes. The article's "farmers lose 5–10% of returns" figure comes from one anonymous economist. — [Rural Voice](https://eng.ruralvoice.in/india-summer-harvest-feeds-freight-boom-but-farmers-pay-the-price)
- Wheat harvest in Punjab and Haryana peaks Mar–Apr and rice Oct–Nov. Peak-season corridor rates can run 20–40% above off-peak. **[commercial blog, unverified]** — [ABC Transport blog](https://abctransport.co.in/blog/wp-json/wp/v2/posts/17466)
- Crisil's CRISFrex is a monthly Indian freight rate index, a suitable benchmark for "usual per-km rate". — [Crisil CRISFrex](https://crisil.com/content/crisilcom/en/home/our-analysis/reports/2025/01/crisfrex-a-review-of-the-indian-freight-industry.html)
- Truckers historically load agri produce during early rabi harvest to offset falling industrial dispatches. — [Business Standard (2018)](https://business-standard.com/article/economy-policy/truckers-cushion-fuel-impact-courtesy-demand-uptick-transport-body-differs-118092000988_1.html)
- **Fairness of cost splitting:** Ride-sharing cost-sharing theory compares proportional-to-standalone-cost splits with equal-savings splits, and shows how the rule affects group stability. — [arXiv 2107.01161](https://www.arxiv.org/pdf/2107.01161). Shapley-value splits are fair within a group but not across groups. — [arXiv 2007.08045](https://arxiv.org/pdf/2007.08045v3)
- Behavioural evidence: people judge pricing rules fairer when the basis is transparent. Surge pricing was rated fairer when riders were shown average peak rates. — [UCLA Anderson Review](https://anderson-review.ucla.edu/fairness)
- Pooling savings of 40–45% for smallholders appear only in hackathon or GitHub projects with no field data. They should not be cited as evidence. — e.g., [SIH-26033 SajhaLot](https://github.com/NM-Santhosh/SIH-26033)

### Inferences
- SaathGaadi's 5% platform fee is far below reported Porter or Vahak take rates (15–30%). This strongly supports affordability messaging, but probably cannot fund ops (agents, disputes, guarantees) on its own. BlackBuck's model suggests long-run revenue comes from transporter services (payments, fuel, FASTag, credit, insurance) rather than freight commission.
- **Fairness UX recommendation:** Show each farmer "Solo trip would cost INR A; your share INR B (you save C%)", plus a plain-language breakdown (your kg × your km). The cap at 95% of solo guarantees everyone saves at least 5%. Research suggests transparency plus a common basis (kg·km) is perceived as fair. Show transporters "usual rate INR X/km → you get +10% for both legs" with the CRISFrex or local rate as the anchor.
- **Seasonality:** Harvest peaks are when farmers most need trucks and when trucks are scarcest. Rates rise, and the +10% premium over a usual rate may not attract supply in peak weeks. Consider a dynamic "usual rate" pegged to current local rates, pre-booking windows before harvest, and FPO-level forward commitments.
- Supply acquisition: return-leg backhaul (input dealer goods) is the strongest supply-side pitch. Porter also advertises return-trip benefits to drivers.

### Gaps
- No verified take rates for Porter, Vahak, or BlackBuck freight specifically.
- No CAC data for any Indian freight marketplace (shipper or transporter side).
- No India-specific study on how farmers perceive pooled or shared freight pricing fairness.
- No measured pooling-savings evidence from real farmer pilots.

---

## 7. Gender and inclusion: women farmers and SHGs as shippers; design implications

### Takeaway
Women in India, especially rural women, have much lower phone and smartphone ownership than men. Women's participation in agri digital services can be tiny (2% of active users in one GSMA India mAgri service). SaathGaadi's SMS-first design helps, but bookings should also be possible through SHG or FPO leaders and voice channels. Women should be able to be the named shipper and payee.

### Cited Findings
- Secondary citation of GSMA 2025: 36% of women in India own a smartphone vs 58% of men. The GSMA report itself was not retrieved. — [GSMA Mobile Gender Gap Report 2025 (PTA mirror)](https://www.pta.gov.pk/assets/media/2025-05-20-The-Mobile-Gender-Gap-Report-2025.pdf); [GXD Hub, June 2026](https://gxdhub.org/wp-content/uploads/2026/07/Accelerating-Meaningful-Digital-Connectivity-for-Women-in-India_June-2026.pdf)
- Rural India (citing GSMA 2024 and MoSPI): 51.6% of rural women aged 15+ do not own a mobile phone, vs 80.7% of rural men who own one. This measures a different thing from the smartphone figure above; do not compare them directly. — [GXD Hub](https://gxdhub.org/wp-content/uploads/2026/07/Accelerating-Meaningful-Digital-Connectivity-for-Women-in-India_June-2026.pdf)
- Globally, women in low and middle-income countries are 7% less likely to own a mobile phone and 16% less likely to use mobile internet than men. — [GSMA Mobile Gender Gap Report 2025](https://www.pta.gov.pk/assets/media/2025-05-20-The-Mobile-Gender-Gap-Report-2025.pdf)
- In the GSMA-supported IFFCO Kisan Sanchar mAgri service in India, only 13% of users and 2% of active users were women. — [GSMA blog](https://www.gsma.com/solutions-and-impact/connectivity-for-good/mobile-for-development/blog/bridging-the-gender-gap-in-agriculture-can-agricultural-vas-address-the-issue/)
- Device access is a prerequisite for digital agri participation, and GSMA calls for gender-disaggregated data in agri last-mile digitisation. Across GSMA agri-fintech pilots, 38% of women with digital profiles accessed loans vs 54% of men. — [GSMA gender-disaggregated data](https://www.gsma.com/solutions-and-impact/connectivity-for-good/mobile-for-development/programme/agritech/gender-disaggregated-data-in-digitisation-of-the-agricultural-last-mile/)
- SHG digital payment use: about 28% of SHG members engage with digital payments or e-learning (source and year unconfirmed). Among SHG members trained under a digital literacy mission, wallet use rose 63% and digital payment use reached 91% in 2024. That is a self-selected trained group. — [South Asian Journal of Agricultural Sciences 2025](https://www.agrijournal.org/article/197/5-2-23-716.pdf); [IJFMR 2025](https://www.ijfmr.com/papers/2025/4/53817.pdf)
- CGIAR case studies on digitalising payments in agri-food value chains are relevant background; their content was not retrieved. — [CGSpace](https://cgspace.cgiar.org/server/api/core/bitstreams/9c80182c-e980-45b4-ad47-c86d8b8cce2b/content)

### Inferences
- **Recommendation: let a booking be made "on behalf of" a shipper.** An SHG leader or FPO coordinator books for several members, each with their own share and payee details. This still works when the woman farmer has no phone, using a shared or household number with her name on the record.
- **Payee choice:** Allow the payout or refund account to be the woman shipper's own (bank, UPI, or SHG account), not the default household male's number.
- **Channel mix:** SMS and voice (IVR or missed-call confirmation) in local languages, with a feature-phone OTP flow. Avoid app-only features for shippers.
- **Safety:** Women shippers may not accompany loads. Allow a nominated receiver at the mandi (commission agent or FPO staff) with their own delivery OTP. Show driver identity and verification badge in the SMS. This is an inference; no direct evidence was found.
- **Measure:** Record shipper gender (optional) to produce gender-disaggregated usage data, as GSMA recommends.

### Gaps
- No study found on women or SHGs as freight shippers specifically, or on safety concerns of women farmers using shared transport to mandis.
- GSMA 2025 India figures are cited via secondary sources only; verify against the report.
- No MicroSave, CGAP, or Dvara research on women farmers' digital payment behaviour was retrieved.
