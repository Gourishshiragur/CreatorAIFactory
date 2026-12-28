# Creator AI Factory (CAIF) — Free Provider Matrix

**Last Researched:** 2026-12-27  
**Strict Budget Policy:** INR 0 — No paid APIs, no credit cards/billing accounts enabled, no paid fallbacks, no Terms-of-Service bypasses.

## Classification Legend
| Tag | Meaning |
| --- | --- |
| **LOCAL-OSS** | Runs locally on owner's Windows laptop; open-source software/weights; ₹0 ongoing cost (bounded by hardware & license). |
| **FREE** | Legitimate public/official free API with no billing required (subject to fair use, attribution, or commercial restrictions). |
| **LIMITED-FREE** | Official free tier with strict rate/daily/monthly caps or restricted functionality; no credit card required to start. |
| **APPROVAL-GATED** | Free to use, but requires manual application, OAuth verification, App Review, or developer approval before full access. |
| **PAID-ONLY / DISABLED** | Requires billing account, paid subscription, or prepaid credits. **Must remain DISABLED under CAIF's ₹0 policy.** |
| **UNOFFICIAL / AVOID** | Relies on undocumented/scraped consumer endpoints or violates provider ToS. **Do not rely on as a core dependency.** |

---

## 1. Trend Research & Evidence Sources

| Provider | Classification | Free Limits / Terms | Billing / Approval Required | Commercial / Usage Notes | Official Documentation |
| --- | --- | --- | --- | --- | --- |
| **YouTube Data API v3** (`videos.list?chart=mostPopular`, `search.list`) | LIMITED-FREE | Default project allocation: **10,000 units/day** for general endpoints (`videos.list` = 1 unit), plus dedicated bucket of **100 `search.list` calls/day** | No billing; requires Google Cloud project & API key/OAuth | High reliability for YouTube category trends; audit required only for quota extensions beyond default | `https://developers.google.com/youtube/v3` |
| **Wikimedia Pageviews API** | FREE | No API key; must send descriptive `User-Agent` header with contact info; unidentified requests throttled (~10 req/min), identified scripts stay safe well below soft limits (~200 req/min) | None | Great evidence signal for rising public interest topics & fact-checking baselines | Wikimedia REST API docs (`/metrics/pageviews/`) |
| **GDELT DOC 2.0 API** | FREE | No API key, no paid tier; unofficial pacing best practice ~**1 req / 5 sec**; max 250 records/request over rolling 3-month window | None | Excellent global news velocity/trend tracking; aggressively returns HTTP 429 if polled rapidly | `https://gdeltproject.org` |
| **Public RSS / Atom Feeds** (e.g., official newsrooms, blogs, Google Trends public RSS where available) | FREE | No key; respect publisher `robots.txt`, rate limits, and copyright | None | Zero-cost, resilient input; verify each feed's terms before automated use | Feed publisher terms |
| **Google Trends Official API** | APPROVAL-GATED | 5-year rolling window, consistently scaled data (alpha) | **Yes — manual application approval** (researchers, journalists, select devs); closed to general public | Cannot be depended on until approved; legacy `pytrends` is archived/broken | Google Search Central docs (Trends API Alpha) |
| **Reddit API** | APPROVAL-GATED / NON-COMMERCIAL | Free tier capped at **100 QPM** per OAuth client ID (10-min avg); non-OAuth heavily throttled (~10 req/min) | **Yes — approval via Reddit Developer Portal** (*Responsible Builder Policy*) | **Strictly non-commercial** on free tier; monetized/commercial use requires enterprise agreement | Reddit Developer Portal docs |
| **NewsAPI.org (Developer Plan)** | LIMITED-FREE (DEV ONLY) | **100 req/day**, **24-hour article delay**, 1-month search depth | No billing for dev | **Strictly prohibited for staging, production, or live apps** — local prototyping only | `https://newsapi.org` |

**CAIF Recommendation (Trend Research):** Start with **YouTube Data API v3 (`mostPopular` + cautious `search.list`) + Wikimedia Pageviews API + GDELT DOC 2.0 + curated RSS feeds**. Keep Reddit/Google Trends API disabled unless approved and license-compliant. Keep NewsAPI disabled for production publishing.

---

## 2. LLM Inference (Reasoning, Research Synthesis, Scripts, Storyboards)

| Provider | Classification | Free Limits / Terms | Billing / Approval Required | Privacy / Data / Notes | Official Documentation |
| --- | --- | --- | --- | --- | --- |
| **Ollama (Local CPU)** | LOCAL-OSS | Unlimited local runs (bounded by i5-8350U CPU & 16 GiB RAM) | None | 100% private & offline. Already installed (`0.40.22`) with `llama3.2:3b`, `qwen2.5:3b`, `phi3:latest`, `llama3:latest`, `mistral:latest`, `phi:latest`. **3B models recommended** to avoid RAM exhaustion. | `https://ollama.com` |
| **Google Gemini API (AI Studio Free Tier)** | LIMITED-FREE | Select Flash / Flash-Lite models free; strict **per-project** RPM/TPM/RPD (often ~5–15 RPM on free models; resets midnight PT; check live console) | No credit card required | **Privacy trade-off:** Free-tier inputs/outputs may be reviewed by humans and used to improve Google products (outside EEA/UK/CH). Do not send secrets/tokens. | `https://ai.google.dev` and `https://aistudio.google.com/rate-limit` |
| **Groq Cloud API (Free Plan)** | LIMITED-FREE | Org-level limits per model (typical free chat models: ~10–30 RPM, 100–1,000 RPD, **~8,000 TPM** ceiling — large prompts trigger HTTP 413/429) | No credit card required | Very fast inference; inspect live limits via `console.groq.com/settings/limits` and response headers `x-ratelimit-remaining-*`. | `https://console.groq.com` |
| **OpenRouter (`:free` models)** | LIMITED-FREE | **20 RPM**, **50 RPD** for unfunded accounts (`00:00 UTC` reset). Failed requests count toward quota. | No billing for 50 RPD. (**1,000 RPD requires historical $10 purchase — disallowed under ₹0 policy.**) | Paid add-ons (web search, PDF engines, moderation) fail with HTTP 402 without credit balance. Do not fund account. | `https://openrouter.ai` |
| **Cloudflare Workers AI** | LIMITED-FREE | **10,000 Neurons/day** shared across account (`00:00 UTC` reset); hard-fails when exhausted | No credit card required for free tier | Certain frontier models require Workers Paid plan or prepaid credits; stick strictly to free-tier-eligible models. | Cloudflare Workers AI docs |
| **Hugging Face Inference Providers** | PAID-ONLY / DISABLED | **Free accounts receive $0 monthly credits.** PRO ($9/mo) includes $2/mo credit. | **Yes — prepaid credits or PRO subscription required** (returns HTTP 402 otherwise) | **Disable** unless policy changes. (Note: Hugging Face Hub model *downloads* for local OSS remain free.) | `https://huggingface.co` (Inference Providers docs) |

**CAIF Recommendation (LLM Inference):** Primary cloud adapter chain with strict free-only guardrails: **Gemini API Free Tier** (long-context synthesis/scripts) + **Groq Free Plan** (fast structured tool calls within ~8k TPM) + **Ollama Local (`llama3.2:3b` / `qwen2.5:3b`)** (offline fallback & lightweight tasks). Optional secondary: Cloudflare Workers AI / OpenRouter `:free` (50 RPD). Explicitly disable Hugging Face Inference Providers and any paid model fallback.

---

## 3. Image Generation & Stock Visuals

| Provider | Classification | Free Limits / Terms | Billing / Approval Required | Commercial / Quality / Notes | Official Documentation |
| --- | --- | --- | --- | --- | --- |
| **Cloudflare Workers AI (`@cf/black-forest-labs/flux-1-schnell`)** | LIMITED-FREE | Shares **10,000 Neurons/day** free pool (`00:00 UTC` reset); ~40–60+ neurons per image depending on steps/resolution (dozens to ~100+ images/day max) | No credit card required | Zero data retention policy stated by Cloudflare for this model; shares daily neuron pool with any CF LLM usage. Verify BFL model license terms for target use. | Cloudflare Workers AI docs (`flux-1-schnell`) |
| **Pexels API** (Stock Photos & Videos) | FREE | **200 req/hr**, **20,000 req/mo**; no paid tier (limit-increase requests currently paused) | No billing; requires free API key & attribution compliance | High-quality legal stock visuals (photos + video clips); ideal non-AI primary source. | `https://www.pexels.com/api/documentation/` |
| **Pixabay API** (Stock Photos & Videos) | FREE | **5,000 req/hr** (check `X-RateLimit-*` headers); must cache responses ≥24 hrs; no paid tier | No billing; requires free API key | Free for commercial and non-commercial use. **Note:** Covers images & videos (not music via API). | `https://pixabay.com/api/docs/` |
| **Unsplash API** (Stock Photos) | FREE / APPROVAL-GATED | **50 req/hr** in Demo mode; **5,000 req/hr** in Production after app review | No billing; Production tier requires guideline compliance review | Requires proper photographer attribution & download tracking endpoint usage. | `https://unsplash.com/developers` |
| **Pollinations.ai** | LIMITED-FREE | Designated free models (`0` price) capped at **20 RPM**, **2,000 RPD** (rolling 24h); HTTP 429 `community_model_rate_limit` | Optional account; premium models use paid "Pollen" credits | Keep disabled for paid-model endpoints; treat free community models as best-effort (availability/terms can change). Needs further license verification for commercial output. | `https://pollinations.ai` |
| **Gemini API Image Gen (Nano Banana / Flash Image; legacy Imagen shut down)** | PAID-ONLY / DISABLED | **Not available on Free Tier** (returns 429/permission error without billing) | **Yes — linked billing account required** | **Must remain DISABLED under ₹0 policy.** | `https://ai.google.dev` (Pricing docs) |
| **Local SD / SDXL / FLUX** | LOCAL-OSS (INFEASIBLE HERE) | Unlimited theoretically | None | **Infeasible on Intel UHD Graphics 620 + 16 GiB shared RAM** (minutes per image or OOM crash). Do not install. | — |

**CAIF Recommendation (Visuals):** **Stock-first + limited AI stills**: Use **Pexels API + Pixabay API** as dependable high-resolution visuals (tracking photographer/source license metadata), and **Cloudflare Workers AI (`flux-1-schnell`)** for custom generated scenes/thumbnails within the 10k-neuron/day free pool. Keep Gemini image gen disabled.

---

## 4. Video Generation (Honest Zero-Budget Assessment)

> **Critical Honesty Notice (per `AGENTS.md` Section 3):** Genuine, reliable, automated, unlimited **free AI video generation does not currently exist** via official APIs, and **local AI video generation is impossible** on an Intel i5-8350U / Intel UHD 620 laptop. CAIF must NOT pretend free AI video generation is available.

| Provider | Classification | Free Limits / Terms | Billing / Approval Required | Reality Check | Official Documentation |
| --- | --- | --- | --- | --- | --- |
| **FFmpeg Assembly + Stock Clips (Pexels / Pixabay) + Ken Burns Motion** | LOCAL-OSS + FREE | Unlimited local rendering; stock clip limits per Section 3 | None | **Only reliable ₹0 production path.** Combines AI/stock stills with smooth zoom/pan, animated captions, waveform/overlays, transitions, and real stock video B-roll. | Local `ffmpeg 9.1` + Pexels/Pixabay API docs |
| **Gemini API Video Gen (Gemini Omni Flash; legacy Veo 3.1 Preview shut down)** | PAID-ONLY / DISABLED | **Not available on Free Tier** | **Yes — linked billing account required** | **Must remain DISABLED.** | `https://ai.google.dev` (Pricing docs) |
| **Runway Developer API** (`dev.runwayml.com`) | PAID-ONLY / DISABLED | Small one-time trial (e.g., ~100 credits); **no ongoing free tier**; $0.01/credit pay-as-you-go with min top-up (typically $10) | **Yes — paid credit top-up** | **Must remain DISABLED.** | `https://dev.runwayml.com` |
| **Luma Developer API** | PAID-ONLY / DISABLED | **No developer free tier** (prepaid/paid billing required) | **Yes — paid billing** | **Must remain DISABLED.** | Official Luma developer docs |
| **Kling Direct API** | PAID-ONLY / DISABLED | **No persistent free tier** (funded account / credit packs required) | **Yes — paid credits** | **Must remain DISABLED.** | Official Kling developer docs |
| **Local AI Video (Wan / CogVideoX / LTX-Video)** | LOCAL-OSS (INFEASIBLE HERE) | Requires high-VRAM NVIDIA GPU | None | **Hardware-impossible** on Intel UHD 620 + 16 GiB RAM. | — |
| **Public Hugging Face ZeroGPU Spaces** | UNOFFICIAL / AVOID | Unreliable queues, no SLA, strict anonymous GPU caps, Space UIs not stable production APIs | None | Do not wire into automated production pipeline; manual experimentation only if desired. | `https://huggingface.co` |

**CAIF Recommendation (Video):** Design the Media Generation and Video Editing pipeline around **programmatic video composition** (stock video clips from Pexels/Pixabay + AI/stock still images with FFmpeg Ken Burns motion, crossfades, animated `libass` subtitles, and crisp thumbnails). Keep a clean `VideoGenProvider` adapter stub marked `DISABLED (Paid-Only)` for future optional use if the budget policy ever changes.

---

## 5. Text-to-Speech (TTS / Narration)

| Provider | Classification | Free Limits / Terms | Billing / Approval Required | License / Quality / Risk Notes | Official Documentation |
| --- | --- | --- | --- | --- | --- |
| **Kokoro-82M (`kokoro-onnx`)** | LOCAL-OSS | Unlimited local CPU synthesis; ~82M params (~300 MB FP32, ~80 MB quantized) | None | **Apache-2.0 license** (commercial-safe!). Natural voices (~50+ across EN, HI, ZH, JA, EU langs). CPU-friendly (note: test FP32/FP16 vs INT8 speed on i5-8350U non-VNNI CPU). | `https://github.com/hexgrad/kokoro` |
| **Piper TTS (`OHF-Voice/piper1-gpl`)** | LOCAL-OSS | Unlimited local CPU synthesis; extremely fast on older CPUs | None | **License change:** Archived `rhasspy/piper` was MIT; active `OHF-Voice/piper1-gpl` (PyPI `piper-tts`) is **GPL-3.0-or-later**. Verify individual voice checkpoint licenses on `rhasspy/piper-voices`. | `https://github.com/OHF-Voice/piper1-gpl` |
| **Windows SAPI5 (`pyttsx3`)** | LOCAL-OSS | Unlimited offline | None | Built-in fallback only; robotic voice quality. | Windows Speech API |
| **Gemini API Flash TTS (select preview models)** | LIMITED-FREE | Some lightweight Flash TTS preview models list free-tier quota in AI Studio; **Pro TTS is paid-only** | No billing for free-tier models; check live rate limits | Subject to AI Studio free-tier data policy & tight RPM/RPD caps; verify exact active model name before Phase 5. | `https://ai.google.dev` (Pricing docs) |
| **`edge-tts`** (Microsoft Edge Read Aloud wrapper) | UNOFFICIAL / AVOID | No key; unofficial consumer endpoint | None | **ToS & Reliability Risk:** Not officially licensed/supported for third-party programmatic use; Microsoft can block/change headers anytime. Do not make primary dependency. | Unofficial Python package |
| **ElevenLabs Free Tier** | LIMITED-FREE (NON-COMMERCIAL) | Limited monthly chars; API available | Account required; **paid plan needed for commercial use** | **Non-commercial only on free tier**; **requires attribution** (`elevenlabs.io`); upgrading later does *not* retroactively license earlier free-tier outputs. Disable for monetized publishing. | Official ElevenLabs terms/docs |

**CAIF Recommendation (TTS):** Primary: **Kokoro-ONNX** (Apache-2.0, local, offline, great quality + Hindi/English support to verify). Secondary/Ultra-fast fallback: **Piper TTS** (noting GPL-3.0 subprocess isolation so CAIF code stays cleanly licensed). Optional cloud test adapter: **Gemini Flash TTS** (only while confirmed free-tier in console). Keep ElevenLabs disabled for commercial/monetized channels and avoid relying on `edge-tts`.

---

## 6. Music Generation & Background Music

| Provider | Classification | Free Limits / Terms | Billing / Approval Required | License / Commercial Notes | Official Documentation |
| --- | --- | --- | --- | --- | --- |
| **YouTube Audio Library (Manual Download)** | FREE (Manual) | Free catalog for creators inside YouTube Studio | Google/YouTube account; **no official public API** | Some tracks require attribution; respect license per track; record provenance in `MediaAssets` table. | YouTube Studio Audio Library |
| **Jamendo API (v3)** | LIMITED-FREE (NON-COMMERCIAL) | Free `client_id` for non-commercial apps: **35,000 req/month** | Developer registration | **Non-commercial API free tier**; individual tracks carry Creative Commons licenses (check NC/SA/BY per track). Monetized/commercial use requires separate licensing. | `https://developer.jamendo.com/` |
| **Local Procedural Ambient Synthesis (FFmpeg / Python)** | LOCAL-OSS | Unlimited | None | Simple ambient drones/beds/tones only — 100% original & zero copyright risk, though musically basic. | Local FFmpeg `lavfi` |
| **Meta MusicGen (AudioCraft)** | LOCAL-OSS (NON-COMMERCIAL / HEAVY) | Open weights | None | Base open weights carry **CC-BY-NC** / restricted terms; also very slow on CPU-only i5-8350U. Do not use for monetized content or local CPU batch jobs. | Meta AudioCraft model card |
| **Suno / Udio** | PAID-ONLY / NO OFFICIAL API | Consumer free tiers are **non-commercial only**; **no official public self-serve API** | Paid subscription needed for commercial rights; third-party wrapper APIs are paid | **Must remain DISABLED** under ₹0 policy and official-API rules. | Official Suno/Udio terms |

**CAIF Recommendation (Music):** Use **owner-curated local royalty-free / CC0 / YouTube Audio Library tracks** imported into `media/audio/` with mandatory license & attribution metadata recorded in SQLite. Keep Jamendo disabled for monetized videos unless commercial clearance is obtained. Never use copyrighted audio or unauthorized YouTube rips.

---

## 7. Sound Effects (SFX)

| Provider | Classification | Free Limits / Terms | Billing / Approval Required | License / Commercial Notes | Official Documentation |
| --- | --- | --- | --- | --- | --- |
| **Freesound API v2** | FREE (NON-COMMERCIAL API) | Free API key; fair-use throttling (~60 req/min client best practice); multi-key bypass prohibited | Free API registration; **commercial API use requires contacting Freesound for permission** | Individual audio files have CC0 / CC-BY / CC-BY-NC licenses — filter strictly to **CC0 / CC-BY** and store attribution! | `https://freesound.org/docs/api/` |
| **Local CC0 SFX Library** (imported manually) | LOCAL-OSS / FREE | Unlimited offline reuse | None | Best reliability and cleanest provenance for recurring whooshes, pops, clicks, risers. | User-supplied CC0 packs |
| **FFmpeg `lavfi` Procedural SFX** | LOCAL-OSS | Unlimited offline | None | Good for simple beeps, white/pink noise sweeps, fade chimes, transitions. | Local `ffmpeg 9.1` |
| **ElevenLabs SFX API** | PAID-ONLY / NON-COMMERCIAL | Same free-tier non-commercial & attribution limits as Section 5 | Paid plan for commercial | **Disabled** for commercial/₹0 publishing. | Official ElevenLabs docs |

**CAIF Recommendation (SFX):** Maintain a curated **local CC0 SFX pack** + **FFmpeg procedural SFX** as zero-risk defaults. Add a **Freesound API v2** adapter flagged as `non-commercial API tier` so the owner explicitly approves use per workspace.

---

## 8. YouTube Publishing & Analytics

| Provider | Classification | Free Limits / Terms | Billing / Approval Required | Important Restrictions | Official Documentation |
| --- | --- | --- | --- | --- | --- |
| **YouTube Data API v3 (`videos.insert`)** | FREE / QUOTA-LIMITED | Dedicated bucket: **1 unit/call, default 100 uploads/day**; separate `10,000 units/day` general bucket and `100 calls/day` `search.list` bucket | Google Cloud project + OAuth 2.0 (`youtube.upload` scope). No billing required for default quota. | **Major Google OAuth Gotchas:** (1) While Google removed the historical mandatory private lock for unverified apps uploading via `videos.insert`, CAIF still **enforces private/test uploads by default** per `AGENTS.md`. (2) If OAuth consent screen stays in **Testing** mode, **refresh tokens expire every 7 days** (for sensitive scopes like `youtube.upload`)! Switching consent screen to **In Production** removes the 7-day expiry (personal use shows an "Unverified app" warning, capped at 100 test users if unverified). Verify current bucket limits in owner's Google Cloud Console. | `https://developers.google.com/youtube/v3` & Google OAuth 2.0 docs (`https://console.cloud.google.com/`) |
| **YouTube Analytics API v2** | FREE / QUOTA-LIMITED | Official read API for channel performance metrics | Same OAuth flow (`yt-analytics.readonly` scope) | No billing required; verify exact quota limits in Cloud Console during Phase 7/8. | `https://developers.google.com/youtube/analytics` |

---

## 9. Instagram Publishing & Analytics

| Provider | Classification | Free Limits / Terms | Billing / Approval Required | Major Architectural Constraints | Official Documentation |
| --- | --- | --- | --- | --- | --- |
| **Instagram Graph API / Instagram API** (`/{ig-user-id}/media` + `/{ig-user-id}/media_publish`) | FREE / APPROVAL-GATED | **50 published posts per 24h rolling window**; **400 containers per 24h**; unpublished containers expire in **24 hours** | Meta Developer App + **Instagram Professional Account (Business or Creator — personal accounts cannot publish)**. App Review required to publish for external users (`instagram_basic`, `instagram_content_publish`). If using Facebook Login, linked Facebook Page needs `MANAGE`/`CREATE_CONTENT` tasks + 2FA / Page Publishing Authorization (PPA) if triggered. | **CRITICAL LOCAL-LAPTOP BLOCKER:** Meta servers fetch media via **publicly accessible HTTPS URLs** (US-ASCII recommended) — `localhost` or local file paths **will fail**! Large videos/Reels use resumable upload via `rupload.facebook.com`. Interactive Story stickers (polls, links, location) are **not** supported via API. *Note:* Legacy Instagram Basic Display API was deprecated (Dec 2024). | `https://developers.facebook.com/` (Instagram Platform Content Publishing docs) |

**Architectural Implication for Instagram Publishing on ₹0 Budget:**
In Phase 7 (Publishing), the owner will need **one** zero-cost legitimate way to make final exported media briefly reachable via public HTTPS (for example: testing `rupload.facebook.com` resumable upload where supported for Reels, **or** a temporary owner-approved free tunnel/object store with a free tier that requires no paid usage — to be evaluated explicitly before Phase 7). Until then, YouTube private uploads should be implemented first, and Instagram should support manual export + metadata staging as a zero-risk fallback.

---

## 10. Quick Summary — Ready vs Blocked Under INR 0 Policy

| Category | Use Now / Phase-Ready (₹0) | Conditional / Manual / Restricted | Explicitly Disabled (Paid / Risky) |
| --- | --- | --- | --- |
| **Trend Research** | YouTube Data API v3, Wikimedia Pageviews, GDELT DOC 2.0, RSS | Reddit API (non-commercial approval), Google Trends API (alpha approval) | NewsAPI (dev-only for live apps), paid SEO/trend APIs (vidIQ, etc.) |
| **LLM Inference** | Ollama local (`3B`), Gemini API Free Tier, Groq Free Plan | Cloudflare Workers AI, OpenRouter `:free` (50 RPD only) | Hugging Face Inference Providers ($0 free credit), paid OpenAI/Anthropic/Gemini paid tiers |
| **Images / Visuals** | Pexels API, Pixabay API, Cloudflare `flux-1-schnell` | Unsplash API (50/hr demo; review for 5k/hr), Pollinations free models | Gemini Nano Banana / Flash Image (paid-only), local SD/FLUX (hardware infeasible) |
| **Video** | FFmpeg assembly + stock video clips + Ken Burns stills | Manual public HF Spaces experiments (not automated) | Gemini Omni Flash / Veo, Runway, Luma, Kling, local AI video gen |
| **TTS / Narration** | Kokoro-ONNX (Apache-2.0), Piper TTS (GPL-3.0 subprocess), SAPI5 | Gemini Flash TTS (verify live free quota) | ElevenLabs (non-commercial free / paid), `edge-tts` (unofficial ToS risk) |
| **Music** | YouTube Audio Library (manual), local CC0 library, FFmpeg ambient | Jamendo API (non-commercial only) | MusicGen (NC + CPU-heavy), Suno / Udio (paid / no official API) |
| **SFX** | Local CC0 SFX pack, FFmpeg procedural SFX | Freesound API v2 (non-commercial API tier) | ElevenLabs SFX |
| **Publishing** | YouTube Data API v3 (private-first) + YouTube Analytics API v2 | Instagram Graph API (Professional acct + public HTTPS/resumable upload needed) | Third-party paid schedulers / unofficial automation bots |
