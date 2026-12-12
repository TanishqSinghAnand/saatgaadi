# Indian-language speech AI and low-literacy channels (voice, IVR, missed call, WhatsApp) for SaathGaadi

Research date: 29 Nov 2026. Scope: ASR/TTS/slot-filling options for Hindi, Punjabi, Kannada (plus code-mixed) and proven farmer voice/IVR/missed-call/WhatsApp patterns. About 27 tool calls; several questions remain partly open (see Gaps in each section).

## 1. Current ASR options and published WER for Hindi, Punjabi, Kannada (and code-mixed)

### Takeaway
On the newest real-world benchmark (Voice of India, unscripted telephone speech, Interspeech 2026), Sarvam's models lead, followed by Gemini 3 Pro, ElevenLabs Scribe v2 and AI4Bharat IndicConformer. OpenAI's transcription model does very badly (Hindi WER 33.9%, Punjabi 70.1%). The best open-weight option is now Indic-Transcribe-core (Bodhan AI with AI4Bharat, 1.2B parameters, Sep 2026). Its model card claims it beats Saaras V3 on Hindi, Punjabi and Kannada. It needs a GPU to run comfortably, though, and the claim is self-reported. Whisper (what SaathGaadi uses now) was not scored on Voice of India, but OpenAI's poor result there is a warning sign.

### Cited Findings
**Voice of India benchmark (most relevant to SaathGaadi)**
- Voice of India is built from "unscripted telephonic conversations covering 15 major Indian languages across 139 regional clusters": 306,230 utterances, about 536 hours, 36,691 speakers. It was accepted at Interspeech 2026 (first submitted 21 Apr 2026, v4 3 Jul 2026), and the benchmark itself is closed — [arXiv 2604.19151](https://arxiv.org/abs/2604.19151)
- WER (%) from the paper's language table. Columns are Hindi / Punjabi / Kannada, and the 15-language average was computed by the fetch tool, not taken from the paper:
  - Sarvam Audio: 5.0 / 11.2 / 16.3, average about 13.9
  - Gemini 3 Pro: 6.0 / 14.4 / 19.9, average about 16.4
  - ElevenLabs Scribe v2: 7.7 / 15.6 / 19.2, average about 18.5
  - IndicConformer: 8.2 / 14.9 / 21.4, average about 19.0
  - Microsoft Speech-to-Text: Hindi 11.4, Punjabi and Kannada not reported
  - Deepgram Nova 3: Hindi 13.0, Kannada 53.7
  - GPT-4o Transcribe: 33.9 / 70.1 / 84.2, average about 65.0
  - Source: [Voice of India paper, HTML](https://arxiv.org/html/2604.19151). Caveat: the table labels Kannada as "ka", not the ISO code "kn".
- District-level WER ranges from about 4% (Nainital) to 44% (Mannarakkat). Error is higher in interior Karnataka, Kerala and North Bihar (Maithili and Bhojpuri influence), while Hindi-belt districts are below 10%. Lower audio quality (DNSMOS) raises WER: Gemini 3 Pro goes from 13.4% in the best-quality quartile to 23.4% in the worst, and Scribe from 15.3% to 25.2%. Utterances under 2 s degrade the most, and very slow or very fast speech is worst — [Voice of India paper](https://arxiv.org/html/2604.19151)
- Press coverage: OpenAI transcription models have over 55% WER on Indian speech; Gemini is competitive with Indian systems — [Analytics India Magazine](https://analyticsindiamag.com/ai-news/ai4bharat-josh-talks-benchmark-flags-55-error-rate-for-openai-in-indian-speech). In a Josh Talks report, ElevenLabs Scribe v2 supports 14 of the 15 languages, with OI-WER from 5.9% (Hindi) to 19.6% (Telugu) — [Josh Talks ElevenLabs report](https://elevenlabsreport.ai.joshtalks.com/); [Voice of India blog](https://voiceofindiablogs.ai.joshtalks.com/)

**Open-weight models**
- **Indic-Transcribe-core** (bodhan-ai on Hugging Face, part of a "5 Sep 2026 release")
  - Model: 1.2B parameters on the NVIDIA Canary architecture (base nvidia/canary-1b-v2); 4.6 GB checkpoint.
  - Languages: 25 (22 scheduled languages plus Indian English, Bhojpuri and Bhili).
  - Code-mixing: transcribes Hinglish "as it is actually spoken".
  - Output: native script only (no romanised output); spoken numbers stay as words.
  - Audio limits: 45 s whole-file limit; single speaker.
  - Language ID is "uneven", so the card recommends passing `lang`.
  - Speed: 77x realtime on a GPU (9.2 GiB memory at batch size 8). No CPU figures are given.
  - Source: [HF model card](https://huggingface.co/bodhan-ai/indic-transcribe-core)
- Indic-Transcribe-core's self-reported OI-WER on Voice of India (Hindi / Punjabi / Kannada):
  - Indic-Transcribe-core: 3.5 / 8.3 / 7.4, average 8.7
  - Saaras V3: 3.8 / 8.6 / 8.8, average 10.7
  - IndicConformer: 6.5 / 19.1 / 16.3, average 17.8
  - Gemini 3 Pro: 9.3 / 19.3 / 20.1, average 21.1
  - Source: [HF model card](https://huggingface.co/bodhan-ai/indic-transcribe-core). Caveat: these numbers do not match the paper's WER table (for example, IndicConformer Hindi is 8.2 in the paper and 6.5 here). The metric (OI-WER vs WER) or the data subset likely differs.
- Indic-Transcribe licence: "Indic Open Model License v1.0". It is "ready for commercial use" and royalty-free. Conditions: hosting it as an API for others needs Bodhan AI's written sign-off (nonprofit, government and academic users are exempt), and a separate licence is needed above 500M monthly active users or $250M revenue. The repo is gated (you must accept terms) — [HF model card](https://huggingface.co/bodhan-ai/indic-transcribe-core)
- Business Today (Aug 2026) described Indic-Transcribe as covering 26 languages and launching 5 Sep 2026. This conflicts with the card's count of 25 — [Business Today](https://www.businesstoday.in/technology/artificial-intelligence/story/from-hindi-to-regional-accents-this-new-ai-model-is-built-to-understand-26-indian-languages-549708-2026-08-18)
- **AI4Bharat IndicConformer-600M multilingual**
  - Covers 22 languages.
  - Licence: MIT, so commercial use is permitted under MIT terms.
  - Decoding: hybrid CTC and RNNT.
  - Runtime: ONNX variants, including quantised ones, are listed.
  - Accuracy: Hindi WER 13.2 on the IISc/ARTPARK Vaani Benchmark.
  - The card now recommends the newer Indic-Transcribe.
  - Source: [HF model card](https://huggingface.co/ai4bharat/indic-conformer-600m-multilingual)
- A third-party test of IndicConformer-600M on Kathbath (only 100 samples per language) found WER of about 7.65% for Hindi, 13.12% for Kannada and 9.36% for Punjabi — [GitHub benchmark](https://github.com/Mohanaspiringcoder/indicconformer-asr-benchmark)
- **Vistaar (AI4Bharat, Interspeech 2023)**: the IndicWhisper models had the lowest WER on 39 of 59 benchmarks, and the Hindi average was 13.6 WER. Google STT baselines on Kathbath were about 27.9 (Kannada) and 25.5 (Punjabi). Vistaar predates IndicConformer and Indic-Transcribe — [Vistaar arXiv](https://arxiv.org/pdf/2305.15386); [GitHub](https://github.com/AI4Bharat/vistaar)
- **Vaani Benchmark V1.0 (Hindi, IISc/ARTPARK)**
  - Data: spontaneous speech prompted by images, recorded in 102 districts under real acoustic conditions, with three independent transcriptions per segment.
  - Finding: "single-reference evaluation overstates errors".
  - Licence: CC BY 4.0.
  - Dates: arXiv June 2026, revised Sep 2026.
  - The abstract page gives no model WER table.
  - Source: [arXiv 2606.21408](https://arxiv.org/abs/2606.21408)

**Commercial APIs**
- **Sarvam speech-to-text pricing** (docs, current): ₹0.49/min pay-as-you-go (≈₹29.4/hour), ₹0.45 on Pro and ₹0.41 on Growth, billed per second. Diarization costs ₹0.59/min. Free credit is ₹100 per verified user and never expires. PAYG rate limit is 60 req/min REST and 20 concurrent WebSockets — [Sarvam pricing docs](https://docs.sarvam.ai/api/getting-started/pricing.md)
- **Sarvam Saaras V4** (Sep 2026) is reported to cover all 22 scheduled languages plus English, with the lowest average WER in Sarvam's own benchmarking. It is reportedly API-only. These details come from secondary coverage, because the MarkTechPost page returned 403 — [MarkTechPost listing](https://www.marktechpost.com/2026/09/26/sarvam-ai-releases-saaras-v4-a-speech-to-text-model-for-all-22-indian-languages-and-global-english/); [franklineh summary](https://franklineh.com/news/pB69auG9Q4qjTMJs4zSr)
- **Saarika v2.5** figures conflict. One aggregator gives 18.32% WER and 4.96% CER on Vistaar; another cites 11.81% Hindi WER from Sarvam docs. Both are secondary and unverified — [OneInfer](https://oneinfer.ai/models/sarvam/saarika%3Av2.5); [ContextWeaver](https://www.contextweaver.info/blog/voice-agent-tradeoffs/sources)
- **Bhashini (government ULCA)**: a third-party blog says Bhashini's docs limit API use to proof-of-concept work, with production use requiring contact for paid terms. bhashini.ai and bhashiniservices.com are unrelated private vendors. I could not verify this against Bhashini's own docs — [ecorpit blog](https://ecorpit.com/voicera-bhashini-multilingual-voice-agent-build-india-2026/); [PIB Mar 2026](https://pib.gov.in/PressReleasePage.aspx?PRID=2239132)

**Whisper and its Indic fine-tunes (closest to SaathGaadi's current stack)**
- Vividh-ASR (Adalat AI, HF blog 15 May 2026, Interspeech 2026) studied "studio bias": Whisper fine-tunes trained mostly on clean, read speech generalise well to clean audio but degrade sharply on spontaneous, crowdsourced or noisy speech, and more data alone does not fix this. Base Whisper zero-shot WER "routinely exceeds 100%" for Malayalam and "sometimes" for Hindi. On their spontaneous-plus-noisy Hindi evaluation (global WER): IndicWhisper 25.01, Vaani Large-v3 21.05, and their high-learning-rate Whisper-Medium fine-tune 15.73. They recommend evaluating per acoustic tier, not just on the average — [HF blog, Vividh-ASR](https://huggingface.co/blog/adalat-ai/vividh-benchmark)
- Vistaar (2023) Kathbath Hindi WER: IndicWhisper 10.3, Nvidia-large 12.7, Google STT 14.3. No Whisper-large-v3 entry — [Vistaar](https://ar5iv.labs.arxiv.org/html/2305.15386)
- The HEEP-Indic model card (Whisper V3 Turbo backbone) lists Kathbath WER of 8.5 Hindi, 23 Kannada and 15.8 Punjabi, and claims an 11.9% average Hindi WER vs 13.8% for IndicWhisper. It is a third-party card and unverified, and it does not say which model the per-language numbers belong to — [HF HEEP-Indic README](https://huggingface.co/bc7ec356/heep-indic/blob/main/README.md)

### Inferences
- Vividh-ASR suggests clean-benchmark WER is a poor predictor for SaathGaadi's use case, so real farmer clips must be the deciding test.
- SaathGaadi's current Whisper stack is probably the weakest of the realistic options for Punjabi and Kannada. Whisper large-v3-turbo is not in Voice of India, but OpenAI's own commercial model scored 70% WER on Punjabi and 84% on Kannada there. Whisper's Punjabi and Kannada training data is thin. The Hindi fine-tune (vasista22) is likely better than the base model, but it is still a 2023-era model.
- Best accuracy per rupee for the demo is the Sarvam STT API: about ₹0.49/min, so a 10 s voice note costs about ₹0.08. It ranked #1 or near #1 for Hindi, Punjabi and Kannada on telephone speech. The ₹100 free credit covers about 200 minutes, which is plenty for a hackathon.
- Best open, offline and commercially usable fallback: IndicConformer-600M (MIT, quantised ONNX, CTC mode). It is likely faster on CPU than Whisper large-v3-turbo, though that is unverified. On Voice of India it is still well ahead of OpenAI's numbers. Indic-Transcribe-core is more accurate but 1.2B parameters, GPU-oriented, gated, and needs sign-off before hosting it as an API for others. Use it only if a GPU is available.
- Suggested design: one cloud model (Sarvam), with offline IndicConformer used when the network or credits fail. Pass the language explicitly where it is known, for example from the user's phone profile or IVR menu choice, because automatic language ID is a known weak point.
- Short utterances (under 2 s) have the worst WER. Single-word answers like "haan" or "nahin" should therefore be handled by a small yes/no keyword matcher or a DTMF key, not by trusting free ASR.

### Gaps
- I found no published Whisper large-v3 or large-v3-turbo WER on Voice of India or IndicVoices for Punjabi or Kannada, and no Google Chirp 2/3 numbers for these languages.
- Sarvam's own WER page (sarvam.ai/blogs/asr) and the Saaras V4 numbers were not retrieved directly.
- I have no CPU latency figures for IndicConformer or Indic-Transcribe on a laptop.
- Bhashini's official production terms are unconfirmed.

## 2. Which handles noisy, rural, accented, code-mixed speech best; evaluations on farmer/agricultural speech

### Takeaway
No public benchmark targets farmer or mandi speech specifically. Voice of India (telephone speech, 1,200+ districts) and Vaani (spontaneous speech, 102 districts) are the closest proxies, and on Voice of India Sarvam and Gemini 3 Pro hold up best. Accuracy drops sharply with poor audio and in dialect regions such as interior Karnataka and Bihar. Code-mixing mostly appears as spelling variation that inflates WER rather than as true recognition failure.

### Cited Findings
- On Voice of India, lower audio quality raises WER by about 10 points for leading models. Interior Karnataka has elevated error. The paper does not break out code-mixing quantitatively but treats it as a source of spelling variation that single-reference WER penalises — [Voice of India paper](https://arxiv.org/html/2604.19151)
- Vaani Benchmark finds single-reference WER overstates errors on spontaneous Hindi, and uses three references — [arXiv 2606.21408](https://arxiv.org/abs/2606.21408)
- Gram Vaani holds "over 1000 hours of recordings of rural Hindi audio" from four regions. It worked with Mozilla on ASR from 150 hours, and notes that differences between Hindi dialects are a challenge — [GSMA Mobile Vaani case study](https://www.gsma.com/solutions-and-impact/connectivity-for-good/mobile-for-development/wp-content/uploads/2024/04/Language-and-Digital-Humanitarian-Action_CaseStudies_MobileVaani_R.pdf)
- Kisan e-Mitra (Ministry of Agriculture, built with Wadhwani AI) is a voice chatbot for PM-KISAN queries. It launched in Sep 2023 in 5 languages and later covered 11, including Punjabi and Kannada, using Bhashini models. It reports resolving over 3 million grievances for more than 290,000 farmers since the Feb 2024 upgrade. No ASR accuracy figures are published — [Wadhwani AI](https://www.wadhwaniai.org/empowering-millions-of-indian-farmers-with-instant-ai-chatbot-support/); [NewsOnAir](https://newsonair.gov.in/union-minister-kailash-choudhary-launches-pm-kisan-ai-chatbot-kisan-e-mitra-in-new-delhi); [Apolitical case study](https://apolitical.co/en/navigator/case-studies/kisan-e-mitra-indias-voice-enabled-ai-support-for-farmers)
- Indic-Transcribe-core claims to transcribe code-mixed speech as spoken, but outputs native script only — [HF card](https://huggingface.co/bodhan-ai/indic-transcribe-core)

### Inferences
- The parser must normalise English loanwords such as "truck", "quintal", "kal subah" and "tractor" whether they arrive in Devanagari, Gurmukhi, Kannada or Latin script. SaathGaadi's dual-script parser is the right idea. Add a transliteration-based fuzzy match (for example, both forms of "ट्रक/truck") for village names and goods.
- Village names are the hardest slot: they are rare proper nouns that WER benchmarks do not cover. Keep the vocabulary prompt (Whisper) or hotword/context biasing where the API supports it. Then fuzzy-match against the district gazetteer, for example with phonetic or edit distance on transliterated forms, and confirm the match by voice.
- Before the deadline, record 20 to 50 real clips per language: phone-quality audio, outdoors, with a tractor or market background. Score the candidate models on the four slots (goods, quantity, village, time) rather than on WER. This is the only way to get farmer-specific evidence.

### Gaps
- I found no published ASR evaluation on Gram Vaani farmer data or Kisan Call Centre audio.
- I found no Punjabi- or Kannada-specific rural or dialect evaluation beyond the Voice of India district results.

## 3. Indian-language TTS for read-backs (Punjabi, Kannada voices)

### Takeaway
Sarvam Bulbul v3 and the newer Bulbul v4 Flash both cover Hindi, Punjabi, Kannada and Indian English. Bulbul v4 Flash costs ₹2 per 1,000 characters, so a 150-character booking read-back costs about ₹0.30. It is the simplest credible choice. AI4Bharat Indic Parler-TTS (Apache 2.0) is the open offline alternative. It is good for Kannada and Hindi, but Punjabi is only unofficially supported.

### Cited Findings
- Bulbul v3 supports 11 languages, including kn-IN, pa-IN and en-IN, with 30+ voices. "Ishita" is the featured Kannada voice — [Sarvam Bulbul docs](https://docs.sarvam.ai/api/getting-started/models/bulbul); [Sarvam TTS page](https://www.sarvam.ai/text-to-speech)
- Bulbul v4 Flash is described as the latest model, with "200+ persona voices" and the same API contract as v3; v3 remains the API default. v4 Flash lacks Malayalam and Odia but has Punjabi and Kannada — [Sarvam API reference](https://docs.sarvam.ai/api-reference-docs/models/bulbul)
- Prices per 1,000 characters: Bulbul v4 Flash ₹2.00 PAYG, Bulbul v3 ₹3.00 PAYG. TTS rate limit is 60 req/min on PAYG — [Sarvam pricing docs](https://docs.sarvam.ai/api/getting-started/pricing.md)
- PxD's narrator-gender tests found male narrators got higher pick-up and listening in Ethiopia, but no significant difference in Gujarat. Separately, a Gujarat trial found farmers preferred tips voiced by peers, though in interviews they leaned towards scientists' voices — [PxD learnings](https://precisiondev.org/our-learning/draft-other-learnings-from-the-field/); [Patel dissertation, Stanford](https://cs.stanford.edu/~neilp/pubs/patel-dissertation.pdf)

- **AI4Bharat Indic Parler-TTS** (open alternative)
  - Model: 0.9B parameters, Apache 2.0 licence, gated on Hugging Face (you must share account info). Runs on CUDA or CPU.
  - Kannada is officially supported, with 4 speakers (recommended: Suresh, Anu); its Native Speaker Score is 88.17% fine-tuned. Hindi has 4 speakers (Rohit, Divya) with NSS 84.79%.
  - Punjabi is only "unofficially" supported, with 2 speakers (Divjot, Gurpreet) and no evaluation score.
  - The card recommends the newer "Indic-Speak", and its language counts are inconsistent (21, 18 or 16).
  - Source: [HF model card](https://huggingface.co/ai4bharat/indic-parler-tts)

### Inferences
- Offline fallback: Indic Parler-TTS for Hindi and Kannada. For Punjabi, prefer Sarvam Bulbul, or pre-recorded human clips for fixed phrases. A 0.9B-parameter autoregressive TTS on a laptop CPU will likely be slow (unverified), so pre-generate and cache the fixed prompts.
- Read-backs should be short and templated, with numbers spoken as words: "Ram ji, kal subah 6 baje, Rampura se mandi, 20 quintal gehun. Sahi hai to 1 dabaiye ya haan boliye". Cache the audio for fixed phrases and synthesise only the variable parts to cut latency and cost.

### Gaps
- I found no independent MOS or quality comparison of Punjabi or Kannada TTS (Sarvam vs Google, Azure, ElevenLabs vs AI4Bharat Indic Parler-TTS).
- I have no CPU latency figures for Indic Parler-TTS, and the newer "Indic-Speak" was not reviewed.

## 4. LLM slot filling vs rule-based parsing; Indic LLMs

### Takeaway
I found no published head-to-head of LLM vs rule-based slot filling for Hindi, Punjabi or Kannada booking utterances. A hybrid is the defensible design: rules first, then a cheap LLM called only when rules leave slots empty or ambiguous, with the output constrained to JSON and checked against the gazetteer. Sarvam's own LLMs are cheap enough that cost is negligible at hackathon scale.

### Cited Findings
- COMI-LINGUA (IIT Gandhinagar, 2025) is a 125K-instance Hindi-English code-mixed benchmark across five NLP tasks, not including slot filling. Its authors note that standard benchmarks for LLMs on Hinglish tasks remain limited — [arXiv 2503.21670](https://arxiv.org/html/2503.21670v2)
- Slot filling has traditionally been a cascade of ASR then NLU. Speech LLMs for zero-shot slot filling are being studied in call-centre settings, though not on Indic data — [arXiv 2510.15851](https://arxiv.org/html/2510.15851v1)
- Hierarchical-transformer (non-LLM) models report strong intent and slot results on Hindi code-mixed data — [arXiv 2204.12753](https://arxiv.org/pdf/2204.12753)
- Sarvam LLM pricing per 1M tokens: Sarvam 105B costs ₹10 input and ₹25 output (introductory pricing to end-2026); Gemma 4 31B costs ₹35 input and ₹90 output — [Sarvam pricing docs](https://docs.sarvam.ai/api/getting-started/pricing.md)

### Inferences
- Cost check: a slot-filling call is about 300 input and 80 output tokens. On Sarvam 105B that is roughly ₹0.003 + ₹0.002, about half a paisa per booking. Accuracy and latency matter, not cost.
- Suggested hybrid:
  1. The rule parser extracts slots.
  2. If any required slot is missing or low-confidence, call the LLM with the transcript, the language and a JSON schema, along with a short list of candidate villages and goods taken from the gazetteer.
  3. Validate the LLM output: quantity is numeric and within range, the village is in the gazetteer, and the time parses.
  4. Ask follow-up questions only for missing slots ("Kitne quintal?").
  5. Read the result back and get a yes.
- Keep rules as the primary path for offline operation and determinism. Never let the LLM invent a village that is not in the gazetteer.

### Gaps
- No accuracy numbers comparing LLM and rule-based parsing for Indic booking or slot tasks.
- No current information was gathered on Krutrim, Airavata, Sarvam-M or Llama-based Indic models' Punjabi and Kannada quality. Sarvam's pricing page now lists Sarvam 105B rather than Sarvam-M.

## 5. Voice/IVR/missed-call systems that worked for farmers; design lessons

### Takeaway
Long-running Indian deployments (Gram Vaani Mobile Vaani, Avaaj Otalo/Awaaz.De, PxD's Ama Krushi in Odisha, Kisan Call Centre) converge on a few lessons:
- Use missed-call-then-callback, so it costs the user nothing.
- Use very few keys (Mobile Vaani needs only three).
- Many low-literate users prefer number keys to free speech for control actions.
- Short, fewer messages raise pick-up.
- Ask users their preferred call time.
- Use human fallback (KCC-style) for failures.

### Cited Findings
- Mobile Vaani works on basic phones, is free for users because the system calls back after a missed call, and needs only three number keys. Women in Bihar needed training because their phone use was often limited to receiving calls. Only 23% of women surveyed in rural Bihar had heard of Mobile Vaani — [GSMA case study](https://www.gsma.com/solutions-and-impact/connectivity-for-good/mobile-for-development/wp-content/uploads/2024/04/Language-and-Digital-Humanitarian-Action_CaseStudies_MobileVaani_R.pdf); [BMJ Open evaluation](https://bmjopen.bmj.com/content/12/10/e052336.full)
- Avaaj Otalo, the Gujarat farmer voice forum and precursor of Awaaz.De, was easily learned. Users preferred numeric (DTMF) input over speech — [Patel et al. 2010](https://collablab.northwestern.edu/CollabolabDistro/nucmc/PatelEtAl-AvaajOtalo-VoiceForumForSmallFarmers-2010.pdf)
- FarmChat (Jharkhand, 34 farmers) compared audio-only and audio-plus-text. Literacy and digital literacy shaped which mode farmers preferred — [FarmChat, UW](https://ubicomplab.cs.washington.edu/publications/farmchat)
- PxD Ama Krushi (Odisha) RCT: fewer, re-framed messages raised pick-up by 4 percentage points over a 65% control mean. Listening rate fell 5 points, but listening time rose about 10 s. In Gujarat, asking farmers for their call-time preference in advance increased listening — [PxD learnings](https://precisiondev.org/our-learning/draft-other-learnings-from-the-field/); [PxD registry](https://registry.precisiondev.org/registry_entry/fewer-and-revised-recommendations/)
- In Ethiopia, women gave being at work, poor network and language as reasons for not completing IVR calls — [60 Decibels](https://60decibels.com/insights/female-farmers-in-ethiopia/)
- Kisan Call Centre: toll-free 1800-180-1551 from all networks, 6 am to 10 pm daily, answering in 22 languages (one older parliamentary answer says 21) — [mKisan KCC](https://mkisan.gov.in/Home/AboutKCC); [KCC features](https://mkisan.gov.in/Home/KCCFeature)

### Inferences
Design pattern for SaathGaadi:
1. **Entry**: missed call to a number, then the system calls back within about 30 s. Also offer a WhatsApp voice note.
2. **Language**: one DTMF menu or the remembered caller-ID profile. Do not rely on automatic language ID.
3. **Capture**: one open question ("Kya bhejna hai, kitna, kahan se, kab?"), then targeted follow-ups only for missing slots.
4. **Confirm**: read back with "1 dabaiye / haan boliye", and accept both DTMF and voice.
5. **Retries**: two retries per slot. Then fall back to a menu (for example, top 9 villages by phonetic match as keypad choices) or a human or volunteer callback.
6. **Closing**: an SMS or WhatsApp confirmation with a booking ID, plus a call-back reminder before pickup.

Keep calls short, and let farmers choose a callback time.

### Gaps
- I did not retrieve specific outcome data for Awaaz.De commercial deployments, Digital Green, IFFCO Kisan or CGNet Swara.
- I have no recent annual Kisan Call Centre call volumes (one unverified claim says more than 35,000 calls per day).

## 6. Feature phone vs smartphone and WhatsApp use among farmers and truck drivers

### Takeaway
Rural India is now largely a smartphone market at the household level: 85.5% of households nationally have at least one smartphone (NSO CMS-T, Jan to Mar 2025). Individual ownership is far from universal, especially for women: only 56.2% of women own any mobile. Voice/IVR remains essential for women, older farmers and anyone on a shared or feature phone. WhatsApp voice notes suit the smartphone majority.

### Cited Findings
- NSO Comprehensive Modular Survey: Telecom 2025 (fieldwork Jan to Mar 2025, released May 2025):
  - 85.5% of households had at least one smartphone; 86.3% had internet at home (rural 83.3%, urban 91.6%).
  - Mobile ownership among people aged 15+ was 70.2% (men 83.9%, women 56.2%).
  - Among rural mobile owners, 79.2% of men and 75.6% of women had a smartphone.
  - Sources: [PIB/NSO doc](https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/may/doc2025529560001.pdf); [Business Standard](https://www.business-standard.com/india-news/digital-india-divide-nso-rural-women-mobile-phone-ownership-gap-125052901804_1.html)
- IAMAI-Kantar Internet in India 2025: about 958 million active internet users; rural India is 57% (about 548 million); 44% have used AI features such as voice search — [YourStory](https://yourstory.com/2026/01/indias-internet-user-base-crosses-950-million-2025-iamai-report); [Business Today](https://www.businesstoday.in/technology/news/story/indias-internet-user-base-tops-950-million-as-rural-growth-ai-drive-adoption-513353-2026-01-29)
- IAMAI-Kantar 2024: 98% (870 million) of internet users accessed content in Indic languages, and 1 in 5 used voice commands — [Business Standard](https://www.business-standard.com/india-news/use-of-indian-languages-key-for-increasing-internet-access-in-india-report-124031000395_1.html); [IAMAI 2024 PDF](https://www.iamai.in/sites/default/files/research/Kantar_%20IAMAI%20report_2024_.pdf)
- GSMA Mobile Gender Gap 2025: globally in low- and middle-income countries, the gender gap is 7% for mobile ownership and 13% for smartphone ownership. Secondary coverage gives India women's mobile internet use at 39% — [GSMA report PDF](https://www.gsma.com/wp-content/uploads/2025/12/The-Mobile-Gender-Gap-Report-2025.pdf); [Dawn](https://www.dawn.com/news/1911146/8m-women-come-online-in-2024-as-digital-gender-divide-narrows)

### Inferences
- Treat WhatsApp voice notes and the app as the primary channel for the smartphone majority. Treat missed call plus IVR as the inclusion channel, because it reaches feature phones, shared phones, many women and older farmers. Both channels should feed the same ASR, parser and confirmation pipeline.

### Gaps
- I found no farmer-specific or truck-driver-specific phone or WhatsApp survey, and no study quantifying WhatsApp voice-note use in rural India. Search returned only purpose-built voice systems.
- I have no India rural/urban split from GSMA 2025 or 2026, and no TRAI subscriber breakdown of feature phones vs smartphones.

## 7. Telephony and messaging options and costs in India

### Takeaway
Exotel (an Indian cloud telephony company) sells prepaid bundles; one older source quotes about 60 paise per minute, billed per pulse (30 s or 60 s). For WhatsApp, Meta now charges per message: about ₹0.115 per utility message in India, with service replies free up to a monthly cap since Oct 2026. A voice-note booking via WhatsApp therefore costs paise, and a 2-minute IVR call costs on the order of ₹1 to ₹2 plus ASR and TTS.

### Cited Findings
- Exotel plans:
  - Plans are prepaid bundles; for example, "Dabbler" is ₹9,999 for 5 months with 3 agents, one virtual number and 5,000 credits, and includes multi-level IVR. Prices exclude 18% GST.
  - An older article cites voice at 60 paise per minute.
  - Calls are billed per pulse, and IVR time is billable.
  - Volume discounts typically start above 50,000 minutes per month.
  - Sources: [CloudTalk on Exotel pricing](https://www.cloudtalk.io/blog/exotel-pricing/); [Exotel pricing model docs](https://developer.exotel.com/docs/billing/pricing-model); [Exotel FAQ](https://developer.exotel.com/docs/faqs/pricing-plans)
- Exotel's 2026 guide covers voice API compliance in India — [Exotel blog](https://exotel.com/blog/voice-call-api-in-india/)
- WhatsApp Business Platform:
  - Per-message pricing since 1 Jul 2025 — [Meta docs](https://developers.facebook.com/docs/whatsapp/pricing)
  - India rates reportedly ₹0.115 per utility or authentication message and ₹0.8631 per marketing message — [Free Press Journal](https://www.freepressjournal.in/tech/how-much-does-india-have-to-pay-for-whatsapp-messages-from-october-1)
  - From 1 Oct 2026, utility templates inside the 24-hour window are charged, and service messages are free up to 1,000 per number per month — [AiSensy](https://m.aisensy.com/blog/whatsapp-service-message-pricing-update/)
  - Vendors quote ₹0.145 for utility messages, likely including their markup — [AiSensy](https://m.aisensy.com/blog/whatsapp-pricing-update-october-2026/)

- **Plivo India rules**:
  - Only India-registered businesses can rent Indian numbers or make domestic calls within India.
  - TRAI requires India call traffic to be anchored on servers in India.
  - Cold calling is prohibited, and consent older than 6 months is not valid under TRAI guidelines.
  - Sources: [Plivo India calling docs](https://plivo.com/docs/voice/concepts/india-calling); [Plivo India compliance](https://plivo.com/docs/voice/concepts/india-compliance)
- **Twilio India**: outbound calls to India can reportedly be made only from international (non-Indian) numbers. A vendor support page says no new India numbers can be purchased or imported as of 1 Aug 2024. Both claims come from third parties (one a competitor); Twilio's own page was only partly captured — [Twilio India voice guidelines](https://www.twilio.com/en-us/guidelines/in/voice); [caller.digital blog](https://caller.digital/blog/twilio-alternatives-india-2026); [Outreach support](https://support.outreach.io/hc/en-us/articles/16200555167515)

### Inferences
- Twilio is effectively unsuitable for an India-domestic farmer IVR. Use an Indian provider (Exotel, Knowlarity, or Plivo with an India-registered entity). Because the farmer initiates contact with a missed call, the callback fits consent rules better than outbound campaigns do. Log consent.
- For the hackathon demo, a WhatsApp Cloud API test number plus a webhook is the cheapest way to receive voice notes. Download the .ogg/opus file, then run ASR and send the confirmation. Exotel works for missed-call and IVR, but it needs KYC and number provisioning, so start that process early or demo the IVR on a softphone or simulator.

### Gaps
- No verified current per-minute rates for Exotel, Knowlarity or Plivo India were found. Twilio's restrictions are confirmed only through third parties.
- TRAI rules on commercial voice calls and missed-call services were not reviewed.
