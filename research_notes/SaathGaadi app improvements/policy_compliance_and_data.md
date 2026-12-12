# Indian Policy, Legal Compliance and Government Data Infrastructure for SaathGaadi

Research date: 29 Nov 2026. Scope: SMS/DLT, WhatsApp, DPDP, motor vehicle law, GST/e-way bill/bilty, public data and APIs, and government schemes. Items marked "(unverified)" come from background knowledge and were not confirmed in this session. Treat them as leads to check, not facts.

## 1. SMS in India: TRAI TCCCPR / DLT rules and what they mean for SaathGaadi

### Takeaway
Every SMS that SaathGaadi sends to an Indian number from an alphanumeric header must have a DLT-registered entity (PE-ID), header and content template. Since 2024 every URL, APK link or callback number inside an SMS must also be whitelisted, and every message must be traceable through a declared chain of telemarketers. Booking confirmations sent within 30 minutes of a caller's request fit the "transactional" (-T) category. Trip offers to transporters and pooling updates are "service" (-S) messages. Anything with a promo element becomes promotional (-P). Twilio works for India, but only after DLT registration is done on an operator portal first.

### Cited Findings
- TRAI's traceability directive of 20 Aug 2024 made traceability mandatory for all commercial messages from 1 Nov 2024. Under it, the chain of entities (Principal Entity, then telemarketers, then the operator) must be declared and bound so that every message can be traced end to end. — [TRAI PR 92 of 2024](https://cms.trai.gov.in/sites/default/files/2024-12/PR_No.92of2024.pdf); [TRAI Direction 28 Oct 2024](https://trai.gov.in/sites/default/files/Direction_28102024.pdf)
- TRAI told registered senders to upload whitelisted URLs, APKs and OTT links to their access provider's DLT portal. Messages carrying non-whitelisted links are blocked. — [TRAI PR 67 of 2024](https://trai.gov.in/sites/default/files/PR_No.67of2024.pdf)
- Vendor guidance gives the deadlines as 1 Oct 2024 for URL whitelisting and 31 Oct 2024 for callback-number whitelisting. Vendors disagree on when CTA whitelisting started (some say 1 Sep 2024). — [Zoho help](https://help.zoho.com/portal/de/community/topic/important-update-new-trai-guidelines-for-sms-campaigns-24-9-2024); [WebEngage docs](https://docs.webengage.com/docs/sms-cta-whitelisting-guidelines-trai-mandate)
- Vendor guidance also says a shortened URL must identify the sending business, each sender ID needs its own whitelisted CTA, and the new URL format adds about 15 characters, which can push a message into an extra SMS part. — [WebEngage docs](https://docs.webengage.com/docs/sms-cta-whitelisting-guidelines-trai-mandate)
- About 2.75 lakh URLs were whitelisted by more than 10,000 entities after TRAI's guidance (2024). — [ThePrint](https://theprint.in/economy/over-2-75-lakh-urls-whitelisted-by-10000-entities-after-trai-guidance/2314731); [Inc42](https://inc42.com/buzz/over-10k-entities-whitelist-2-75-lakh-urls-after-trai-directives)
- The TCCCPR (Second Amendment) Regulations, 12 Feb 2025, redefined promotional, service and transactional messages:
  - A transactional message is tied to a customer-initiated transaction and must be sent within 30 minutes of it.
  - A message mixing promotional content with service or transactional content counts as promotional.

  — [LegitQuest text](https://www.legitquest.com/act/telecom-commercial-communications-customer-preference-second-amendment-regulations-2025/10A6C); [Mondaq](https://www.mondaq.com/india/broadcasting-film-tv-radio/1609048/telecom-commercial-communications-customer-preference-second-amendment-regulations-2025)
- Headers now carry category suffixes: -P (promotional), -S (service), -T (transactional), -G (government). COAI reports that all operators have implemented them. — [DD India](https://ddindia.co.in/2025/02/trai-strengthens-consumer-protection-with-amendments-to-telecom-commercial-communications-regulations/); [Chronicle India](https://www.chronicleindia.in/current-affairs/13444-amendments-to-tcccpr-2018); [tele.net](https://tele.net.in/?p=190383)
- For voice, promotional calls must use the 140 series and service/transactional calls the 1600 series. — [FoneArena](https://www.fonearena.com/blog/446114/trai-tcccpr-2025-tougher-rules-spam-calls-sms.html)
- Consent under the 2025 amendment (secondary sources do not fully agree):
  - FoneArena says consent for an ongoing transaction is valid for 7 days, and inferred consent for service messages lasts only for the contract.
  - DD India says explicit consent is needed after the contract ends.

  — [FoneArena](https://www.fonearena.com/blog/446114/trai-tcccpr-2025-tougher-rules-spam-calls-sms.html); [DD India](https://ddindia.co.in/2025/02/trai-strengthens-consumer-protection-with-amendments-to-telecom-commercial-communications-regulations/)
- **New (Sep 2026):** TRAI issued the TCCCPR (Third Amendment) Regulations, 2026, dated 18 Sep 2026.
  - TRAI may now classify senders into categories and apply differentiated enforcement measures.
  - A transactional message that contains service information is treated as a service message.
  - The PDFs are scanned images, so the full text could not be read in this session.

  — [TRAI PR 119 of 2026](https://www.trai.gov.in/sites/default/files/2026-09/PR_No119of2026.pdf); [TRAI Regulation 18 Sep 2026](https://www.trai.gov.in/sites/default/files/2026-09/Regulation_18092026.pdf)
- What Twilio requires for India:
  - Entity ID and Template ID must be supplied with every SMS.
  - Carriers accept only templates approved on the DLT portal and whitelisted.
  - Company and sender-ID registration on an operator DLT portal must be finished before applying to Twilio.
  - Twilio supports only DLT-registered alphanumeric sender IDs.
  - Operators add a two-letter prefix, so a sender ID arrives as, for example, "VM-SAATHG".

  — [Twilio support](https://support.twilio.com/hc/en-us/articles/21162166457755-Documents-Required-and-Instructions-to-Register-Your-Alphanumeric-Sender-ID-in-India); [Twilio India guidelines](https://twilio.com/guidelines/in/sms)
- Entity and Template IDs from different operator DLT portals are interchangeable. A mismatch between the registered template and the content sent leads to carrier rejection. — [AWS SMS docs](https://docs.aws.amazon.com/sms-voice/latest/userguide/registrations-sms-senderid-india-specify-ids.html); [AWS blog](https://aws.amazon.com/blogs/messaging-and-targeting/send-sms-at-scale-to-indian-recipients-using-amazon-pinpoint)
- The DLT registration process is documented by Plivo as well. Third-party sites quote 7–10 business days (unverified). — [Plivo DLT docs](https://plivo.com/docs/messaging/concepts/dlt-registration-process); [sent.dm](https://sent.dm/fr/resources/sms-compliance/in-sms-guidance)
- DLT/CTA rules do not apply to CTAs inside RCS and WhatsApp messages (vendor claim). — [WebEngage docs](https://docs.webengage.com/docs/sms-cta-whitelisting-guidelines-trai-mandate)

### Inferences
- **Registration needs a legal entity.** DLT registration requires a registered business (company, LLP, proprietorship with GST/PAN) and its documents. A hackathon team without an entity cannot legally send templated A2P SMS to Indian numbers at scale. For the demo, use a trial account, send to verified test numbers, or use WhatsApp's sandbox, and say so honestly.
- **Design messages as fixed templates with variable slots.** Each message type needs one DLT template per language and per category. Bulk SMS gateways require Hindi, Punjabi and Kannada Unicode templates to be registered separately; Unicode SMS has 70 characters per part, versus 160 for GSM. Keep templates short, for example `{#var#} trip {#var#}: {#var#} kg to {#var#} mandi, fare Rs {#var#}. Reply 1 YES 2 NO -SaathGaadi`.
- **Category mapping:**
  - Farmer booking confirmation sent within 30 minutes of their call or SMS: transactional (-T).
  - Trip offer to a transporter, pickup reminders, fare-split notices: service (-S). Consent is inferred from the onboarding relationship. Keep a consent log.
  - "Cheap fertiliser available on return leg" pitched to farmers: promotional (-P). It needs explicit consent and is blocked for DND users.
- **Links:** Avoid URLs in SMS if possible. If one is needed (a payment or tracking link), whitelist the full domain or short-link pattern on DLT first. Don't use generic bit.ly links.
- **Inbound SMS:** Two-way SMS (transporters replying "1"/"YES") needs a long code or virtual mobile number from an Indian provider. Twilio does not offer Indian long codes for two-way A2P (unverified), so check before relying on it. Indian CPaaS providers (MSG91, Gupshup, Exotel, Kaleyra, Route Mobile, Fast2SMS) generally offer DLT-integrated two-way numbers and missed-call services at a fraction of Twilio's India price (unverified, compare current price lists).
- **Voice:** Outbound IVR calls offering trips should come from a 1600-series number once commercial. That requires an Indian telecom provider (Exotel, Knowlarity, Plivo India). It is not possible from a foreign Twilio number (inference from the 1600-series rule).
- **2026 risk:** The Third Amendment's sender classification means a new or low-reputation sender may face tighter enforcement. Keep complaint rates low with clear opt-out ("Reply STOP") and no promotional content in -S/-T templates.

### Gaps
- Full text of the Sep 2026 Third Amendment: effective date, sender categories, any new penalties. The TRAI PDF is a scanned image that could not be parsed.
- Current DLT entity registration fees per operator. Jio's is commonly cited at about ₹5,900 one-time (unverified).
- Current Twilio per-SMS price for India versus Indian aggregators. Not retrieved.

## 2. WhatsApp Business Platform in India: pricing, rules, and fit for farmers and truckers

### Takeaway
Since 1 Jul 2025 WhatsApp bills per delivered template message:
- Marketing costs most, with India marketing rates raised on 1 Jan 2026.
- Utility and authentication are cheap.
- Replies to a user inside the 24-hour customer-service window are non-template "service" messages, with 1,000 free per number per month.

From 1 Oct 2026, utility templates inside an open window and service messages beyond the free tier are charged. India accounts must move to INR billing by 31 Dec 2026 or messages stop on 1 Jan 2027.

WhatsApp is a strong secondary channel because it supports native voice notes, rich buttons and location, and is free of DLT rules. But it requires a smartphone with data, and only about half of rural households have one. SMS and IVR remain the universal fallback.

### Cited Findings
- **Billing model.** Per-message billing has applied since 1 Jul 2025: Meta charges only for delivered business-to-user messages, and user-to-business messages are free. Templates come in three categories: marketing, utility (transactional/informational) and authentication. Non-template "service" messages can be sent only within the 24-hour customer-service window (CSW), which opens or resets whenever the user messages or calls the business. — [Meta pricing docs](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing.md)
- **Pricing changes and free tiers:**
  - Utility templates sent inside an open CSW were free from 1 Jul 2025 to 30 Sep 2026, and are charged at published rates from 1 Oct 2026.
  - Each business number gets 1,000 free service messages per month, and charges start from the 1,001st.
  - Free entry point: replies to a Click-to-WhatsApp ad open a free window of up to 7 days.
  - Government and non-profit organisations keep free service messages beyond the free tier until 31 Dec 2027.

  — [Meta pricing docs](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing.md)
- **India-specific:**
  - India is a standalone market.
  - Marketing rates rose 1 Jan 2026.
  - INR billing localisation launched 1 Jan 2026. Eligible India accounts must move to INR by 31 Dec 2026, or Meta stops delivering their messages from 1 Jan 2027.
  - Meta Business Agent (AI replies) has been billed per token since 1 Jul 2026, at $2 per million tokens.

  — [Meta pricing docs](https://developers.facebook.com/documentation/business-messaging/whatsapp/pricing.md)
- **Indicative mid-2025 India rates** (sources conflict, so check the live rate card):
  - One source: marketing about ₹0.86, utility/authentication about ₹0.13.
  - Another: marketing ₹0.78, utility ₹0.11, with utility volume tiers down to ₹0.08 above 300M messages a month.
  - ITPro reported India marketing rates rising about 8%.

  — [MyOperator](https://support.myoperator.com/portal/en/kb/articles/whatsapp-has-shifted-to-per-message-pricing-effective-july-1-2025-based-on-message-categories-and-your-recipient-s-country-in-india-there-are-three-paid-categories); [Communications Today](https://www.communicationstoday.co.in/whatsapp-business-per-message-pricing-to-raise-marketing-costs-in-india/); [ITPro](https://www.itpro.com/business/marketing-and-comms/whatsapp-business-prices-are-set-to-change-heres-what-you-need-to-know)
- **Rural device reach:**
  - Mobile phone ownership among people aged 15 and over is 70.2% (NSS Comprehensive Modular Survey: Telecom, released May 2025).
  - About 53% of rural households have a smartphone, versus about 70% of urban households.
  - 98.1% of rural internet users access the internet through mobile data.

  — [Rural India Online library: CMS Telecom 2025](https://ruralindiaonline.org/gu/library/resource/comprehensive-modular-survey-telecom-2025/)
- **Internet use and WhatsApp among farmers:**
  - GSMA 2025: 49% of India's population uses mobile internet, and 95% of them use it daily.
  - One farmer social-media study found 51.7% of surveyed farmers used WhatsApp mainly to share farm information (year and sample not confirmed).

  — [GSMA SOMIC 2025](https://www.gsma.com/somic/wp-content/uploads/2025/09/The-State-of-Mobile-Internet-Connectivity-2025-Understanding-Mobile-Internet-Use-in-LMICs.pdf); [AGRIS record](https://agris.fao.org/search/en/records/6851787c53e52c13fc76ff31)
- WhatsApp CTAs are not subject to TRAI DLT URL whitelisting. — [WebEngage docs](https://docs.webengage.com/docs/sms-cta-whitelisting-guidelines-trai-mandate)

### Inferences
- **Channel strategy:**
  - Keep voice call (IVR) and SMS as the universal baseline: feature-phone users, older farmers, and drivers who don't use data on the road.
  - Add WhatsApp as the preferred channel for smartphone users, especially FPO staff, input dealers and fleet-owning transporters.
  - Store a per-user `channel_preference` alongside the existing language preference.
- **Voice notes on WhatsApp fit the voice-first design.** Inbound audio messages are free (user-initiated) and open a 24-hour window in which SaathGaadi can reply with free-form service messages, including a confirmation voice note, at no template cost within the 1,000-a-month free tier. This is cheaper and richer than SMS for the booking flow.
- **Trip offers to transporters are business-initiated**, so outside a window they must be approved utility templates. Put "Accept/Reject" quick-reply buttons in the template: a tap opens a CSW, and subsequent coordination messages become service messages.
- **Keep return-leg input offers out of utility templates.** Dealer offers on the return leg ("fertiliser offer") are marketing-category and the most expensive. Meta reclassifies mis-categorised utility templates as marketing (a known Meta policy, unverified in this session).
- **Budget after Oct 2026.** Model costs per message rather than relying on the "free utility in window" trick, which ended on 30 Sep 2026.
- **Billing setup.** If SaathGaadi registers as an India business, set up INR billing before 31 Dec 2026.

### Gaps
- Current (Oct 2026) official India per-message rates for utility, marketing and authentication. The Meta rate card CSV was not retrieved.
- No recent farmer- or trucker-specific WhatsApp adoption survey was found (for example, a share of truck drivers using WhatsApp).
- Meta policy specifics on voice-note handling and template rules (variable limits, language packs for pa/kn/hi) were not retrieved in this session.

## 3. DPDP Act 2023 and DPDP Rules 2025: obligations for a small startup storing phone numbers and voice recordings

### Takeaway
The DPDP Rules were notified on 13–14 Nov 2025 with an 18-month phase-in. The core obligations take effect around 13 May 2027:
- notice (Rule 3)
- security safeguards
- breach notification
- retention and erasure
- data principal rights

Consent-manager registration starts about 12 months after notification (around Nov 2026). Sources disagree on this date.

For SaathGaadi this means:
- give an itemised, plain-language consent notice, in the caller's language, at first contact (spoken on IVR, sent as an SMS link or text)
- collect only what pooling needs (phone, village, crop, quantity, date)
- set a retention schedule for voice recordings
- keep a breach response plan that reports to the Data Protection Board within 72 hours

### Cited Findings
- **Notification and phase-in.** The DPDP Rules 2025 were notified in Nov 2025. Rules 1, 2 and 17–21 took effect immediately. Rule 4 (consent-manager registration) applies about one year after publication, though some sources say 18 months. Rules 3, 5–16, 22 and 23 apply 18 months after publication, around 13 May 2027. — [PIB explainer PDF](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/nov/doc20251117695301.pdf); [YourStory](https://yourstory.com/2025/11/digital-personal-data-protection-dpdp-rules-2025-rollout-over-18-months); [AZB & Partners](https://www.azbpartners.com/?p=87811); [Mondaq phased-rollout](https://webiis08.mondaq.com/india/data-protection/1706878/indias-digital-personal-data-protection-act-phased-rollout-and-key-compliance-milestones)
- **Consent managers.** A consent manager is a Board-registered entity offering a single, transparent, interoperable platform through which a data principal can give, manage, review or withdraw consent. — [SCC Online](https://www.scconline.com/blog/post/2025/12/26/digital-personal-data-protection-rules-2025-key-highlights/); [BDO](https://www.bdo.in/en-gb/news/2025/digital-personal-data-protection-rules-2025-%E2%80%94-check-provisions,-implementation-plan,-penalties)
- **Rule 3 (notice).** The notice must be independently understandable, in clear and plain language, and must itemise the personal data and the specific purposes and goods or services enabled. Commentators note that translations into any of the 22 Eighth Schedule languages can be provided on request. — [EY](https://www.ey.com/en_in/insights/cybersecurity/transforming-data-privacy-digital-personal-data-protection-rules-2025); [Mondaq highlights](https://www.mondaq.com/india/data-protection/1709066/key-highlights-of-the-digital-personal-data-protection-rules-2025)
- **Breach.** Affected data principals must be told without delay, and a detailed report must reach the Data Protection Board within 72 hours, covering the nature, extent, timing, location and likely impact. Sources differ on whether the 72 hours also applies to notifying users. — [The Leaflet](https://theleaflet.in/amp/story/explainer/indias-new-digital-personal-data-protection-rules-2025-a-detailed-reading); [Bar & Bench](https://www.barandbench.com/view-point/meity-notifies-final-digital-personal-data-protection-rules-2025)
- **Three-year erasure.** The mandatory three-year inactivity erasure applies only to specified large classes (e-commerce entities, online gaming intermediaries and social media intermediaries above user thresholds), with exceptions. — [Mondaq notified](https://www.mondaq.com/india/data-protection/1708164/digital-personal-data-protection-rules-2025-notified); [PwC](https://www.pwc.in/assets/pdfs/digital-personal-data-protection-rules-2025.pdf)
- **Draft vs final.** A 48-hour advance notice before deletion appeared in the Jan 2025 draft. Confirm whether it survives in the final rules. — [PwC](https://www.pwc.in/assets/pdfs/digital-personal-data-protection-rules-2025.pdf)
- Commentators flag data mapping and consent systems as the first practical steps. — [Outlook Business](https://www.outlookbusiness.com/deeptech/tech/govt-notifies-dpdp-rules-experts-flag-need-for-data-mapping-consent-systems)

### Inferences
- **Who is responsible.** SaathGaadi is a Data Fiduciary. Its processors are Twilio/SMS vendors, speech-to-text providers (Bhashini or others), and cloud hosts. Sign data processing agreements with them. Under the Act, the fiduciary stays responsible for its processors (Act s.8, unverified in this session).
- **Consent notice by channel.** Voice-first users can't click a checkbox, so build an audio consent notice in hi/pa/kn/en, played at first call, with "press 1 to agree". Log the timestamp, language, notice version and recording ID as evidence of consent. Over SMS or WhatsApp, send the notice text or link and treat a "YES" reply as affirmative action.
- **What to itemise.** List the data items explicitly:
  - phone number
  - name
  - village/pickup location
  - crop and quantity
  - voice recording
  - language preference
  - payment/UPI ID, if any

  List the purposes too: pooling, transporter matching, fare splitting, SMS notifications. Do not bundle "marketing input dealer offers" into the core consent. Make it a separate opt-in. This also lines up with TRAI's promotional-consent rules.
- **Voice recordings are the riskiest asset.** They are personal data and may reveal identity, voice biometrics and location. Recommended handling:
  - Transcribe, then delete or truncate the audio after a short window (for example 30 days for dispute resolution).
  - Store only structured fields long-term.
  - Do not use recordings to train models without a separate consent.
- **Retention.** The three-year rule doesn't apply to SaathGaadi's class, but the purpose-limitation principle (erase once the purpose is served or consent is withdrawn) does. Publish a schedule. One option: bookings and fare records kept for the GST/accounting period (GST records generally 72 months, unverified); audio 30–90 days; inactive user profiles purged after a defined period.
- **Data principal rights.** Provide a grievance channel and an erase/withdraw mechanism by voice/IVR ("press 9 to delete my data") and SMS ("DELETE"). Also name a contact for grievances.
- **Children.** Child consent rules (verifiable parental consent for under-18s) are unlikely to matter, but don't knowingly onboard minors as account holders.
- **Pitch framing.** For the hackathon (Dec 2026) the core obligations are not yet in force until about May 2027. "DPDP-ready by design" is still a strong pitch point.
- **Penalties.** The Act's schedule allows penalties up to ₹250 crore for failing to take reasonable security safeguards and up to ₹200 crore for breach-notification failures (unverified in this session; check against the Act schedule).

### Gaps
- The exact final-rule text on the language of notices, whether translation is on request or mandatory, was not read from the primary gazette.
- Whether the consent-manager provisions start at 12 or 18 months: the sources conflict.
- Whether any "startup exemption" notification under s.17(3) of the Act has been issued. Not found.

## 4. Motor vehicle law: tractor-trolleys, goods permits, overloading

### Takeaway
Under the CMVR 1989 an agricultural tractor is a non-transport vehicle, and an agricultural trailer is defined as one predominantly used to carry agricultural materials. Hauling third-party goods for hire in a tractor-trolley registered as agricultural is treated as a violation. Courts have convicted drivers, ordered registrations cancelled and required commercial road tax. Some states (for example Punjab) have banned commercial use outright.

Carrying a farmer's own crop to the mandi is the accepted agricultural use. Carrying pooled loads of several farmers for a fare, or fertiliser for a dealer, is legally grey at best, and likely non-compliant without transport registration and a goods-carriage permit. Overloading carries heavy fines under s.194 of the MV Act.

### Cited Findings
- CMVR 1989 defines an agricultural tractor (designed for field work and/or hauling trailers that carry agricultural materials) as a non-transport vehicle. An agricultural trailer is defined as predominantly used to transport agricultural materials. — [CMVR 1989 text (CAG copy)](https://cag.gov.in/uploads/media/Cmvr1989-20200726065919.pdf); [SC Observer CMVR](https://www.scobserver.in/wp-content/uploads/2023/07/Central-Motor-Vehicles-Rules.pdf)
- A Gurugram court in 2023 convicted a driver for using a loaded farm tractor-trolley commercially. It noted that rules bar such tractors on motorways except for carrying crops to the grain market, summoned the owner, and directed cancellation of the agricultural registration, with re-registration allowed on payment of commercial road tax. — [SCC Online](https://www.scconline.com/blog/post/2023/11/16/loaded-farm-tractor-commercial-purpose-endangering-lives-gurugram-court-convicts-driver-summons-owner/)
- Punjab has banned commercial use of tractor-trailers, but enforcement is reported to be lax, and the use continues in Patiala. The Punjab & Haryana High Court has criticised the state's lax MV Act enforcement. — [Tribune (Patiala)](https://www.tribuneindia.com/news/patiala/use-of-tractor-trailers-as-commercial-vehicles-continues-unabated-in-patiala-493435); [Tribune (HC)](https://www.tribuneindia.com/news/punjab/punjab-and-haryana-high-court-raps-punjab-for-lax-approach-on-motor-vehicle-act-573540)
- Case law says a tractor-trolley can be operated as a transport vehicle if the owner holds the required registration or permit. In a state tax case the Supreme Court treated a tractor-trailer as a "goods carriage" based on actual use (Karnataka, 2005). — [Indian Kanoon](https://future.indiankanoon.org/doc/81936454/); [Rajasthan HC judgment](https://hcraj.nic.in/sci/2000/3-4631-2000_2005-09-01.pdf)
- Agricultural-registered tractors are widely used commercially to haul goods and gravel, and loading beyond capacity is prohibited. — [Tribune archive](https://www.tribuneindia.com/news/archive/chandigarh/news-detail-827542)
- **Overloading.** It is an offence under s.194 MV Act, read with ss.113–114 (weight limits and weighing powers). MoRTH has issued advisories on revised safe axle weights. A secondary source puts the penalty at ₹20,000 plus ₹2,000 per extra tonne (post-2019 amendment), so verify against the statute. — [MoRTH axle advisory](https://morth.gov.in/sites/default/files/circulars_document/Advisory_regarding_revision_of_safe_axle_1.pdf); [CMV360](https://www.cmv360.com/articles/truck-challans-and-fines-in-india)
- An insurance-related High Court decision held that attaching a trolley to a tractor does not by itself breach the policy. Commercial use outside the policy's permitted purpose remains an insurance-repudiation risk. — [Indian Kanoon](https://future.indiankanoon.org/doc/65443798/)

### Inferences
- **Vehicle tags in the optimiser.** Tag each vehicle `registration_class` = `transport` (yellow plate, goods permit) or `non_transport_agri` (tractor-trolley, private pickup). Enforce rules:
  - Agri tractor-trolleys: offer only for the owner's own produce, or for agricultural produce on short local hauls to the mandi, with a clear in-app warning. Do not assign return-leg fertiliser or dealer cargo for hire to agri-registered tractors.
  - Commercial pooling for fare: prefer yellow-plate tempos and pickups (light goods vehicles). Under the MV Act's national/state goods permits, LGVs under 3.5 t GVW are often permit-exempt in many states (unverified, check state rules).
- **Onboarding checks.** Capture the RC number, then validate the vehicle class, permit, fitness and insurance via the VAHAN API through ULIP (see section 6). Capture driver licence class via SARATHI.
- **Weight cap.** Have the optimiser enforce a payload cap per vehicle, from the RC's rated GVW and unladen weight, so it never builds an overloaded pooled trip. This is both a safety and a legal feature, and the platform could otherwise be blamed as an abettor.
- **Terms of service.** State that transporters are responsible for valid registration, permits and insurance, and keep evidence of that verification. The platform's exposure as an "aggregator" is unclear. MoRTH's Motor Vehicle Aggregator Guidelines 2020/2025 target passenger aggregators, and goods-aggregator licensing is unsettled (unverified).
- **Pitch framing.** Present tractor-trolleys as "farmer-owned, own-produce or neighbour-share to mandi" with a compliance toggle per state, not as a commercial fleet.

### Gaps
- No single national notification was found that lets agri tractor-trolleys carry third-party farm produce for hire. State rules vary and need state-by-state checks (Punjab, UP, Karnataka, Haryana).
- Current axle and GVW limits for tractor-trailer combinations were not confirmed.
- Whether MoRTH has issued goods-aggregator licensing rules covering logistics platforms by 2026 was not found.

## 5. Tax and documents: GST on GTA and platform commissions, e-way bills, consignment notes

### Takeaway
- **GTA rate.** From 22 Sep 2025 (56th GST Council), goods transport agency (GTA) services are taxed at 5% without ITC, under RCM or forward charge, or 18% with ITC.
- **Exemptions.** Transport of agricultural produce by a GTA is exempt (Notification 12/2017-CT(R), entry 21). So is road transport by a non-GTA transporter, meaning an individual truck or tempo owner who issues no consignment note (unverified in this session).
- **Fertiliser.** Return-leg fertiliser and seed are not "agricultural produce", so a GTA moving them is taxable.
- **E-way bills.** Not needed for GST-exempt goods (most raw farm produce), for non-motorised conveyance, or below the ₹50,000 consignment value. Fertiliser consignments above ₹50,000 do need one.
- **Platform commission.** Likely 18% GST on SaathGaadi's own commission (unverified).

### Cited Findings
- The 56th GST Council meeting (3 Sep 2025) moved GTA from 12% with ITC to a choice of 5% without ITC (RCM or forward charge) or 18% with ITC, effective 22 Sep 2025. One source (TaxGuru) shows a conflicting table. — [PIB factsheet](https://www.pib.gov.in/FactsheetDetails.aspx?Id=149265); [Alvarez & Marsal](https://www.alvarezandmarsal.com/node/86886); [LKS](https://www.lkslaw.com/insights/news/impact-of-gst-rate-changes-on-the-logistic-sector); [Moneylife FAQ](https://moneylife.in/article/gst-20-faqs/78175.html); [GST Council minutes 56th](https://www.gstcouncil.gov.in/sites/default/files/Minutes/minutes_56th_gstcm.pdf)
- Notification 12/2017-CT(Rate), Sr. No. 21, exempts GTA services for transport of agricultural produce, among other items. Notification 04/2022-CT(R) withdrew certain exemptions from 18 Jul 2022, so check the current text. — [GST Council GTA flyer](https://gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/Goods%20Transport%20Agency%20in%20GST_11%20September%202017.pdf); [WB Commercial Tax GTA FAQ](https://comtax.wb.gov.in/GST/GST_FAQ/GOODS_TRANSPORT_AGENCY_UNDER_GST.pdf)
- A Punjab advance ruling held that cotton seed ("banaula") is not "agricultural produce" under GST. This suggests seeds and inputs fall outside the exemption. — [GST Council AAR (Kaka Ram Hari Chand)](https://gstcouncil.gov.in/hi/node/2016)
- E-way bill exemptions sit in Rule 138(14) of the CGST/SGST rules: goods in the Annexure, goods exempt under Notification 2/2017-CT(R), goods carried by non-motorised conveyance (bullock cart, hand trolley), and movement within notified areas. An e-way bill is generally needed only where consignment value exceeds ₹50,000. — [WB Commercial Tax: no e-way bill instances](https://comtax.wb.gov.in/GST/GST_e-Waybill/no_waybill_required_instances.pdf); [ICMAI e-way bill book](https://icmai.in/TaxationPortal/Publication/Books/e-way-bill.pdf); [ClearTax](https://cleartax.in/s//eway-bill-gst-rules-compliance)
- Rule 138(7) aggregates multiple sub-₹50k consignments in one conveyance, but sources say it "will be notified from a later date". Check its current status. — [ICMAI e-way bill book](https://icmai.in/TaxationPortal/Publication/Books/e-way-bill.pdf)
- Notification 12/2017-CT(R), entry 18, exempts "services by way of transportation of goods by road except the services of a goods transportation agency or a courier agency". — [GST Council GTA flyer](https://gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/Goods%20Transport%20Agency%20in%20GST_11%20September%202017.pdf); [WB GTA FAQ](https://comtax.wb.gov.in/GST/GST_FAQ/GOODS_TRANSPORT_AGENCY_UNDER_GST.pdf)
- Clause 2(ze) defines a GTA as a person who provides road transport services and issues a consignment note, by whatever name called. Individual truck or tempo operators who issue no consignment note are not GTAs, and their services are exempt under entry 18. — [GST Council GTA flyer](https://gstcouncil.gov.in/sites/default/files/e-version-gst-flyers/Goods%20Transport%20Agency%20in%20GST_11%20September%202017.pdf); [WB GTA FAQ](https://comtax.wb.gov.in/GST/GST_FAQ/GOODS_TRANSPORT_AGENCY_UNDER_GST.pdf)
- "Consignment note" is not defined in the GST law, so practitioners use the Explanation to Rule 4B of the Service Tax Rules 1994: a document a GTA issues against receipt of goods for road transport. A mere transport bill is not a consignment note. A truck authorisation slip issued by the recipient was also held not to be one. — [ICAI KB](https://kb.icai.org/pdfs/PDFFile5b432dd7250f80.92508429.pdf); [CAclubindia](https://caclubindia.com/articles/understanding-the-meaning-and-scope-of-gta-for-tax-purpose-38059.asp)
- A WB advance ruling (Dec 2025) held that an applicant merely supplying vehicles and transporting goods for a principal GTA was not eligible for entry 18. The activity was taxable as rental of transport vehicles under Notification 11/2017, and only one consignment note is allowed per movement of goods. Advance rulings bind only the applicant. — [WB AAR 15/2025-26](https://comtax.wb.gov.in/GST/GST_Advance_Ruling/15WBAAR2025-26_20251209.pdf)

### Inferences
- **Who is the GTA?** A GTA is defined as anyone who issues a consignment note (bilty). If SaathGaadi issues a bilty or consignment note in its own name, it becomes a GTA. It then charges 5% (RCM, where the recipient is a registered business, FPO or dealer) or 18% with ITC, except for agricultural-produce legs, which are exempt.
- **Lighter structure: the "marketplace" model.**
  - SaathGaadi matches loads and the transporter is the service provider.
  - An individual tempo or tractor owner who issues no consignment note is outside GTA, and road transport by non-GTA is exempt (Notification 12/2017, entry 18, now sourced above).
  - Caution: per the WB AAR, sub-contracting vehicles to a GTA can be taxed as vehicle rental. Keep SaathGaadi's trip receipt clearly not a consignment note unless it intends to be the GTA.
  - SaathGaadi charges GST only on its own platform or service fee, likely 18% under SAC 9985/9983 (unverified).
  - The fare split is a pass-through.
  - Goods-transport services are not notified under s.9(5), so the platform is not deemed the supplier (unverified).
- **Return legs.** Fertiliser, seed and feed from input dealers are taxable goods, so a GTA carrying them is taxable. If an FPO or dealer is GST-registered and the transporter is a GTA, the dealer pays 5% under RCM. Store the dealer GSTIN and generate the right invoice.
- **E-way bill logic for the app:**
  - Unprocessed farm produce (vegetables, unbranded grains): usually exempt goods, no e-way bill.
  - Fertiliser at 5% GST: e-way bill needed if the consignment value exceeds ₹50,000. The supplier (dealer) generates it, but the transporter must carry it. Add an "e-way bill number" field to return-leg bookings above ₹50k, auto-prompted by declared value.
  - The e-way bill portal and GSP APIs (NIC) allow generation via API once registered (unverified).
- **Paperwork for pooled trips.** Even when tax-exempt, generate a simple digital trip sheet (bilty-like manifest) listing each consignor, goods, weight and drop point, in the user's language, sent by SMS or WhatsApp. It helps with police and RTO checks, mandi gate entry, dispute resolution and insurance claims, and should be described as a "trip receipt", not a GTA consignment note, unless SaathGaadi is the GTA.
- **Mandi fees.** APMC market fees and gate passes are state-level (unverified) and may need the farmer's details.

### Gaps
- The full Annexure to Rule 138(14) and the Notification 2/2017 goods list was not retrieved (the Tally page returned 403). Fertiliser is believed to be taxable at 5% and not exempt, but this needs confirming.
- GST classification and rate for an aggregator's matchmaking commission in goods transport was not confirmed from CBIC sources.
- Whether the Notification 12/2017 entry-21 agricultural-produce exemption survived the 2022 and 2025 changes intact was not confirmed from the current consolidated notification.

## 6. Public data and platforms to integrate

### Takeaway
The most useful integrations are:

| Platform | What it offers SaathGaadi |
|---|---|
| ULIP (about 125–129 APIs across 39–44 systems) | VAHAN (vehicle RC, permit, fitness, insurance), SARATHI (driver licence), FASTag (toll trace), e-way bill; logistics startups can register |
| Agmarknet / data.gov.in | Daily mandi price and arrival data. The official "current daily price" resource reports no live API, so expect to scrape or use a mirror |
| Bhashini | Free, government-hosted ASR/TTS/translation for hi/pa/kn |
| AgriStack Farmer ID (11 crore issued by Oct 2026) | Optional verified farmer identity and land-linked data |
| e-NAM logistics module and ONDC logistics | Distribution channels, not core APIs |

### Cited Findings
- **ULIP.**
  - Current scale: 44 government systems, 11 ministries, 129 APIs, more than 1,800 data fields, covering VAHAN, SARATHI, FASTag, FOIS, ICEGATE and port systems (Aug 2026 article). Another 2026-era source gives 39 systems and 125 APIs.
  - Growth: earlier counts were 33 systems and more than 106 APIs in 2023.
  - Usage: ULIP surpassed 100 crore API transactions.

  — [TCIL PDF](https://tcil.com/wp-content/uploads/2026/07/ULIP-Building-Indias-Digital-Backbone-for-Integrated-Logistics_1.pdf); [TaxTMI](https://www.taxtmi.com/news?id=28214); [Business Standard 2023](https://www.business-standard.com/india-news/33-systems-of-7-ministries-have-unified-logistics-interface-platform-123041800053_1.html); [Lokmat Times](https://www.lokmattimes.com/business/ulip-surpasses-100-crore-api-transactions-in-big-boost-to-logistics-sector/amp)
- **ULIP startups.** Startups such as Intugine (FASTag, Sarathi, Vahan, FOIS) and TreZix have integrated with ULIP. — [CXOToday](https://cxotoday.com/media-coverage/logistics-tech-platform-intugine-integrates-with-ulip-for-improved-multimodal-visibility-across-road-rail-ocean-and-air/); [fr8 blog](https://www.fr8.in/blog/unified-logistics-interface-platform-ulip-india/)
- **MoRTH data sharing.** MoRTH issued a VAHAN/SARATHI data-sharing policy on 20 Aug 2025, which governs access to vehicle and licence data. — [MoRTH Data Sharing Policy 2025](https://morth.nic.in/sites/default/files/circulars_document/Data-Sharing-policy-20082025-merged.pdf)
- **Agmarknet / data.gov.in.**
  - The resource "Current Daily Price of Various Commodities from Various Markets (Mandi)" lists "Variety-wise Daily Market Price" as its source but shows that an API does not exist, offering a "Request API" button instead.
  - A separate variety-wise dataset gives daily min, max and modal prices.
  - The ministry points users to the Agmarknet 2.0 dashboard and the UPAg portal for current prices and arrivals.
  - Agmarknet covers 344 commodities across more than 650 districts, with prices per quintal.

  — [data.gov.in current daily price](https://data.gov.in/resource/current-daily-price-various-commodities-various-markets-mandi); [data.gov.in variety-wise](https://www.data.gov.in/resource/variety-wise-daily-market-prices-data-commodity); [india.gov.in Agmarknet](https://www.india.gov.in/category/agriculture-rural-environment/subcategory/agricultural-produce/details/prices-arrival-reports-agmarknet); [Ashoka CEDA README](https://agmarknet.ceda.ashoka.edu.in/README.html)
- **Kisan Rath.** Launched 17 Apr 2020 by MoA&FW and developed by NIC, it helps farmers and traders find vehicles for primary and secondary transport of agri and horticulture produce. Within about a week it had 80,474 farmers and 70,581 traders registered. Reports cited about 5.7 lakh trucks from five aggregators and 20,000 tractors from 14,000 Custom Hiring Centres. It was later studied by MANAGE. Its current status in 2026 was not found. — [PIB 2020](https://pib.gov.in/PressReleasePage.aspx?PRID=1617919); [PIB backgrounder](https://pib.gov.in/PressReleasePage.aspx?PRID=1619207); [Deccan Herald](https://www.deccanherald.com/india/amid-coronavirus-lockdown-centre-unveils-truck-booking-app-for-farmers-826646.html); [ICAR KRISHI record](https://krishi.icar.gov.in/ohs-2.3.1/index.php/record/view/942800)
- **National Logistics Policy.** Approved 21 Sep 2022, its targets are: reduce logistics cost to global benchmarks by 2030; be among the top 25 on the LPI by 2030; and build a data-driven decision-support mechanism. ULIP and the Comprehensive Logistics Action Plan are its implementation pillars. Baseline cost estimates vary from about 13% to 14–18% of GDP, against an 8% aspiration. India was 44th on the LPI in 2018 and is reportedly 38th (2023). — [PIB PRID 1861133](https://pib.gov.in/PressReleasePage.aspx?PRID=1861133); [PIB PRID 1861135](https://pib.gov.in/PressReleasePage.aspx?PRID=1861135); [Business Standard](https://www.business-standard.com/article/opinion/a-leg-up-for-logistics-122110101621_1.html); [Vision IAS](https://visionias.in/current-affairs/news-today/2025-09-17/economy/3-years-of-national-logistics-policy-nlp-2022)
- Third-party REST wrappers over data.gov.in mandi prices exist, but their reliability is unknown. — [DEV.to](https://dev.to/shariqmirza/i-built-a-real-time-indian-mandi-price-api-heres-how-50k9)
- **e-NAM logistics.**
  - In Apr 2020 the logistics aggregator module linked more than 11.37 lakh trucks and 2.3 lakh transporters.
  - e-NAM's logistics-providers page currently lists provider networks (for example 38,000+ transporters and 3.5 lakh+ trucks under TruckSuvidha).
  - A Feb 2025 parliamentary reply said logistics remains a major hurdle, and e-NAM 2.0 is planned.

  — [LatestLY/PTI](https://www.latestly.com/agency-news/biz-lockdown-enam-over-11-37-lakh-trucks-2-3-lakh-transporters-linked-on-e-nam-agrimin-1698948.html); [e-NAM logistics providers](https://enam.gov.in/eNAM-Logistics-Providers); [UP Invest/Business Standard Feb 2025](https://invest.up.gov.in/wp-content/uploads/2025/02/2-Govt_080225.pdf)
- **ONDC logistics.** Logistics service providers on ONDC (75+ by ONDC's own count) include Ola, Uber, Shiprocket, Loadshare, Delhivery, Ekart and Mahindra Logistics. Participants take roles as buyer apps, seller apps or logistics providers. — [ONDC hyperlocal logistics](https://ondc.org/pages/hyperlocal-logistics.html); [ONDC blog Mahindra](https://ondc.org/blog/mahindra-logistics-launches-its-services-on-govt-backed-ondc-network/); [PIB ONDC doc](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/jan/doc202514480801.pdf)
- **AgriStack.**
  - The 11 crore Farmer ID target was achieved on 23 Oct 2026, ahead of the 31 Mar 2027 deadline, with more than 6 crore farmers already receiving benefits through Farmer-ID-based delivery.
  - Earlier counts: 8.48 crore in Feb 2026 and 10.31 crore in Aug 2026.
  - The Farmer ID (Kisan Pehchaan Patra) is an 11-digit ID linked to digitised land records. AgriStack's registries are the Farmer Registry, geo-referenced village maps and the Crop Sown Registry.
  - Some states and UTs (Arunachal, A&N, Mizoram, Meghalaya, Nagaland, Puducherry, Ladakh, Jharkhand) could not generate IDs for lack of digital land records (as of Feb 2026).

  — [Swarajya](https://swarajyamag.com/news-brief/digital-agriculture-mission-crosses-11-crore-farmer-ids-five-months-before-march-2027-deadline); [Elets eGov](https://egov.eletsonline.com/2026/10/farmer-id-11-crore-agristack-digital-agriculture-mission-target-ahead-of-schedule/); [BioVoice](https://biovoicenews.com/india-10-31-crore-farmer-ids-agristack/); [ThePrint](https://theprint.in/india/govt-using-tech-in-big-way-in-farm-sector-8-48-cr-farmers-given-digital-ids-so-far-chouhan/2847965); [IANS](https://ianslive.in/ai-booster-763-crore-farmer-ids-created-235-crore-crop-plots-surveyed--20260214111354); [PIB](https://pib.gov.in/PressReleasePage.aspx?PRID=2225978)
- **Bhashini.**
  - Speech models: Bhashini/IIT Madras SPRING Lab ASR models for Punjabi (about 400 hours of training data) and Kannada are listed on AIKosh.
  - Access: developers register on Bhashini to get a user ID and API key.
  - Cost: sources describe free API access for developers and startups (secondary, not confirmed on an official page).
  - Alternatives: AI4Bharat/Bodhan open models (TTS in 23 languages) and commercial Indic TTS (Gnani Vachana) exist.

  — [AIKosh Punjabi ASR](https://aikosh.indiaai.gov.in/home/models/details/spring_lab_punjabi_streaming.html); [Khalis API doc](https://dilrajs616.github.io/khalis/week1.html); [schemesinindia](https://schemesinindia.in/central/bhashini-digital-india-language-ai-platform); [Careers360](https://news.careers360.com/iit-madras-bodhan-ai-ai4bharat-launches-four-open-models-indian-languages-digital-public-goods-sovereign-ai-student-teacher-bot/amp); [Business Today](https://www.businesstoday.in/amp/technology/story/gnaniai-launches-zero-shot-voice-cloning-tts-model-for-12-indic-languages-516896-2026-02-19); [PIB MeitY 2026](https://pib.gov.in/PressReleasePage.aspx?PRID=2239132)

### Inferences
- **Mandi prices (Agmarknet / data.gov.in).**
  - Show the modal price at the destination mandi in the booking confirmation ("Ludhiana wheat today ₹X/qtl"). This adds value and helps the optimiser choose between mandis, since the net price minus fare-share decides which mandi is better.
  - Sourcing: register for a data.gov.in API key and try the datasets that do have APIs, or cache a daily scrape of Agmarknet 2.0. Build a fallback for missing data.
  - Arrivals data (tonnes arriving per mandi per day) can feed demand forecasting for pooling windows.
- **ULIP/VAHAN.**
  - Use these for transporter KYC: confirm the RC is valid, the vehicle class (transport or agri), insurance and fitness.
  - This directly mitigates the tractor-trolley risk in section 4.
  - ULIP access requires registering as a company and signing an NDA or terms (unverified). For the hackathon, mock the response schema.
- **Bhashini** is a credible, sovereign, low-cost option for hi/pa/kn ASR, TTS and translation. Good for judges, and lets the pitch point to India's government language AI platform. Keep a provider abstraction so you can swap to AI4Bharat models or commercial APIs if latency or quality falls short.
- **AgriStack.**
  - Use the Farmer ID as an optional field: farmers can say or type it to pre-fill village and land-linked crop data, and FPOs can map members.
  - Consent: under DPDP and AgriStack consent norms, don't pull farmer registry data without explicit consent. Programmatic AgriStack access for private apps is via state or central consent-based APIs and is limited (unverified).
- **e-NAM.** Treat it as a partnership channel: register as an e-NAM logistics service provider, or list on its logistics-providers page. It gives visibility to traders and FPOs trading on e-NAM, but it is not an API you can freely call.
- **ONDC logistics.** Joining as a logistics seller node would let ONDC buyer apps (including agri and FPO apps on ONDC) book SaathGaadi pooled trips. It is a post-hackathon roadmap item. Integration requires Beckn protocol compliance and ONDC registration.
- **Kisan Rath.** It is government prior art: an app-only, smartphone, search-a-vehicle model (sourced above). SaathGaadi should differentiate on voice/SMS access for feature phones, load pooling, return-leg backhaul and fair fare splitting. The fact that Kisan Rath's tractor supply came from Custom Hiring Centres suggests partnering with CHCs and FPOs for vehicle supply.
- **National Logistics Policy.** Its 2030 cost-to-GDP and LPI targets are a ready policy hook for the pitch. Backhaul pooling cuts empty running, and per-trip data could feed the NLP's "data-driven decision support" goal.

### Gaps
- Whether data.gov.in now offers a working live API for daily variety-wise mandi prices; the specific resource said "API does not exist".
- ULIP onboarding terms for startups (fees, eligibility, sandbox availability) were not retrieved.
- Official Bhashini 2026 free-tier limits and API endpoints (ULCA vs the newer Dhruva/inference endpoints) were not confirmed.
- FPO registries: SFAC/NABARD FPO lists and the national FPO portal were not researched. The API status of FPO data is unknown.
- Kisan Rath's current (2025–26) user counts and whether it is still active were not found; only 2020 figures are available. PM Kisan Sampada details were not researched.

## 7. Government schemes supporting FPO logistics, aggregation and rural transport

### Takeaway
The Agriculture Infrastructure Fund (AIF) gives 3% interest subvention and a credit guarantee on loans up to ₹2 crore. It is open to FPOs, agri-entrepreneurs and startups, and the scheme period runs to 2032-33. FPOs partnering with SaathGaadi could finance post-harvest aggregation infrastructure (collection centres, sorting and grading, possibly logistics assets). Operation Greens (TOP to TOTAL) gave a 50% freight subsidy on notified fruits and vegetables by rail (Kisan Rail) and air. It is not road-transport focused, and its status after 2023 is unclear.

### Cited Findings
- The AIF scheme was extended from 10 to 13 years (up to 2032-33). The financing window was extended from 4 to 6 years (up to 2025-26). — [AIF Guidelines 2023 / Cabinet modifications](https://forumias.com/blog/cabinet-approves-modifications-in-financing-facility-under-agriculture-infrastructure-fund/); [narendramodi.in](https://www.narendramodi.in/asm/cabinet-approves-modifications-in-central-sector-scheme-of-financing-facility-under-agriculture-infrastructure-fund)
- AIF gives 3% a year interest subvention on loans up to ₹2 crore for up to 7 years. Credit guarantee comes via CGTMSE (MSMEs) or via SFAC (FPOs under the FPO promotion scheme), and FPOs can get the guarantee fee reimbursed. Eligible borrowers include farmers, FPOs, PACS, agri-entrepreneurs, startups and SHGs. — [AIF Guidelines 2023 PDF](https://gobardhan.sbm.gov.in/whats-new/AIF%20Guidelines%202023.pdf); [SBI AIF](https://sbi.co.in/web/agri-rural/agriculture-banking/government-schemes/aif-scheme); [HDFC AIF](https://www.hdfc.bank.in/msme-banking/msme-government-schemes/agriculture-infrastructure-fund-aif)
- Under Operation Greens (TOP to TOTAL), Kisan Rail freight on notified fruits and vegetables was 50% subsidised by MoFPI from 14 Oct 2020. The subsidy was later extended to any train service and to air transport of 41 crops from the North-East and Himalayan states. Releases were about ₹115 crore from FY21 to FY24, about ₹78 crore of it for Kisan Rail. MoFPI also gives a 50% transport or storage subsidy for eligible crops. — [PIB MoFPI 2020](https://www.pib.gov.in/PressReleasePage.aspx?PRID=1664311); [PIB Railways](https://pib.gov.in/PressReleasePage.aspx?PRID=1664710); [PIB MoFPI 2024](https://pib.gov.in/PressReleasePage.aspx?PRID=2001939); [PIB 2021](https://pib.gov.in/PressReleasePage.aspx?PRID=1697118)
- AIF borrower data and progress are also covered in parliamentary answers. — [Lok Sabha AU654](https://eparlib.sansad.in/bitstream/123456789/3020127/1/AU654_9ahwhN.pdf)

### Inferences
- **Pitch to FPOs.** SaathGaadi raises utilisation of AIF-financed collection centres. Pickup points in the app can be the FPO's AIF-funded aggregation or primary processing centre. Whether AIF finances vehicles (for example reefer vans or logistics assets) depends on its eligible-project list, which includes "supply chain services" and "logistics facilities" (unverified).
- **Operation Greens / TOTAL.** First-mile pooled road transport to a railhead could pair with rail freight subsidies for notified horticulture crops. The road leg itself appears not to be subsidised. The scheme's current status needs checking.
- **FPO scheme.** The central "Formation and Promotion of 10,000 FPOs" scheme gives management cost support (unverified). SaathGaadi could be a cluster-based business organisation (CBBO) value-add or a paid tool for FPO CEOs.
- **PM Kisan Sampada Yojana (MoFPI).** Its Integrated Cold Chain and Agro-processing Cluster components fund infrastructure, including reefer vehicles, in some components (unverified). A future roadmap item for perishables.
- **Funding for the startup itself.** Agri-startup grants such as RKVY-RAFTAAR agribusiness incubation (up to ₹25 lakh seed, unverified) and the Agri Fund for Start-ups and Rural Enterprises (AgriSURE, NABARD, launched 2024, unverified) are possible routes.

### Gaps
- Whether the AIF financing window was extended beyond 2025-26 (now Nov 2026) was not confirmed. Check the latest Cabinet decision or the agriinfra.dac.gov.in portal.
- Operation Greens' status in FY2025-27, and any road-transport component, was not found.
- PM Kisan Sampada, the 10,000 FPO scheme, RKVY-RAFTAAR and AgriSURE details were not researched this session.
- No scheme was found that directly subsidises rural road freight pooling or first-mile truck hire for FPOs.
