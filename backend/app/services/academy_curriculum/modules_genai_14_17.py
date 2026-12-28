"""Deep Lessons A–G for Generative AI Modules 14–17."""

from __future__ import annotations

from .schema import build_lesson

LESSONS_GENAI_14_17: list[dict] = [
    # MODULE 14: AI FUNDAMENTALS
    build_lesson(
        module_number=14, lesson_number=1,
        slug="m14-l01-ai-ml-dl-training-inference",
        title="AI, Machine Learning, Deep Learning, Training vs Inference & Evaluation",
        difficulty="foundation", estimated_minutes=30,
        a_simple=(
            "Think of Russian nesting dolls: **AI** is the broad goal (smart behavior). **Machine Learning (ML)** learns patterns from data instead of hand-written `if/else` rules. "
            "**Deep Learning (DL)** stacks neural network layers to learn images, audio, and text. **LLMs** are giant deep-learning models predicting the next token."
        ),
        a_definition=(
            "Supervised learning maps labeled `(X → y)` (classification/regression). Unsupervised discovers hidden structure (clustering). "
            "Reinforcement learning optimizes reward via actions (RLHF). **Training** updates billions of weights on GPUs once; **Inference** runs frozen weights to answer users cheaply and fast."
        ),
        a_why=(
            "Picking an expensive LLM to classify a simple numeric fraud rule wastes 100x latency and cost when classic rules or XGBoost score 99% accuracy in 2 milliseconds!"
        ),
        a_analogy=(
            "Training is studying 10,000 textbooks before the exam (expensive, done rarely). Inference is sitting in the exam hall answering questions using what you learned (fast, repeated millions of times)."
        ),
        a_where_used=["Fraud scoring (ML), defect image inspection (CV), summarization/chat/agents (LLMs)"],
        a_prerequisites=["Basic Python and data concepts (Module 1)."],
        b_architecture="Data Collection → Feature/Dataset Split (Train / Val / Test — NEVER leak Test!) → Training Loop (Forward → Loss → Backprop) → Eval Metrics → Frozen Model Serving (Inference).",
        b_components=["Train/Val/Test Split", "Precision / Recall / F1 (class imbalance!)", "Overfitting vs Underfitting", "Training vs Inference Compute"],
        b_internal_execution="Accuracy lies on imbalanced data! If only 1% of card txns are fraud, a dumb model guessing 'NOT FRAUD' always scores 99% accuracy while catching 0% of fraud. Always measure **Precision** and **Recall**!",
        b_data_flow="Labeled Data → Split → Train → Eval (Precision/Recall/F1) → Deploy Inference API → Monitor Drift.",
        b_lifecycle=["1. Define metric matching business cost (false positive vs false negative).", "2. Try simple baseline/rules first.", "3. Scale to ML/DL/LLM only when justified.", "4. Track real-world drift."],
        b_diagram=(
            "[AI (broad)] > [ML (learns from data)] > [DL (neural nets)] > [LLMs / GenAI]\n\n"
            "  Training (once, heavy GPU)  --->  [Weights]  --->  Inference (fast, per request)"
        ),
        c_objective="Compute Accuracy, Precision, Recall & F1 on an imbalanced fraud dataset in Python 3.12 — proving why Accuracy alone misleads!",
        c_scenario="100 transactions: 95 legit, 5 fraud. A model flags 3 fraud correctly, misses 2 fraud, and falsely flags 1 legit txn.",
        c_input_data="Confusion matrix counts (`tp=3, fp=1, fn=2, tn=94`).",
        c_steps=["Compute Accuracy, Precision, Recall, and F1.", "Compare against a useless model predicting zero fraud (95% accuracy, 0% recall!)."],
        c_language="python", c_lab_runner="python",
        c_starter_code="tp, fp, fn, tn = 3, 1, 2, 94\nresult = {'tp': tp}",
        c_code=(
            "tp, fp, fn, tn = 3, 1, 2, 94\n"
            "acc = (tp + tn) / (tp + fp + fn + tn)\n"
            "prec = tp / (tp + fp)\n"
            "rec = tp / (tp + fn)\n"
            "f1 = 2 * prec * rec / (prec + rec)\n"
            "dumb_acc = (0 + 95) / 100\n"
            "result = {\n"
            "    'model': {'accuracy': round(acc, 3), 'precision': round(prec, 3), 'recall': round(rec, 3), 'f1': round(f1, 3)},\n"
            "    'dumb_always_legit': {'accuracy': dumb_acc, 'recall': 0.0},\n"
            "}\n"
            "print(result)"
        ),
        c_line_by_line=[
            ("prec = tp / (tp + fp)", "Of alerts flagged as fraud, how many were truly fraud? (Measures false-alarm annoyance.)"),
            ("rec = tp / (tp + fn)", "Of ALL real frauds, how many did we catch? (Measures missed-money risk!)"),
            ("f1 = 2*prec*rec/(prec+rec)", "Harmonic mean balancing Precision and Recall cleanly."),
        ],
        c_expected_output="Real model: `accuracy=0.97, precision=0.75, recall=0.6, f1=0.667` vs useless model: `accuracy=0.95, recall=0.0`.",
        c_validation="Always check Recall on rare-event fraud/medical problems, never Accuracy alone.",
        c_solution_explanation="Metrics must reflect real business error costs — missing fraud (FN) costs far more than reviewing a false alarm (FP).",
        d_scenarios=["Bank fraud triage, retail demand forecasting, document OCR + LLM extraction."],
        d_prod_arch="Data Lakehouse → Feature Store / Golden Eval Set → Model Registry → Inference Endpoint + Drift Monitor.",
        d_scalability="Quantization & batching multiply inference throughput without retraining.",
        d_reliability="Keep a deterministic rule fallback when ML/LLM endpoints timeout.",
        d_security="Watch training-data leakage & PII memorization inside fine-tuned weights.",
        d_governance="Record dataset version, hyperparameters, and eval scorecard in Model Registry.",
        d_monitoring="Alert on input data drift & output distribution shifts.",
        d_cost="Use deterministic rules/small models first; reserve frontier LLMs for genuinely ambiguous language/reasoning.",
        e_failures=[
            {"error": "Data leakage inflated test score to 99.8%", "symptom": "Prod accuracy plunged to 62%.", "root_cause": "Randomly split time-series rows so future rows leaked into training!", "investigation": "Check split key & target-derived features.", "recovery": "Use strict chronological time-based split.", "prevention": "Automated leakage checks in training pipeline."},
        ],
        f_alternatives=[
            {"option": "Rules / Heuristics", "pros": "100% explainable, 0ms, ₹0.", "cons": "Brittle for messy language/vision."},
            {"option": "Classic ML (XGBoost)", "pros": "Fast, excels on tabular SQL data.", "cons": "Needs labeled data & feature eng."},
            {"option": "LLM / GenAI", "pros": "Strong zero-shot language/code/reasoning.", "cons": "Slower, probabilistic, hallucination risk."},
        ],
        f_tech_selection="Tabular prediction → XGBoost/LightGBM. Unstructured text/reasoning → LLM + RAG. Simple invariants → Python/SQL rules!",
        f_capacity="Local laptops (Intel UHD 620, 16 GB RAM) run classic ML & tiny quantized LLMs — heavy training needs GPUs.",
        f_perf_tradeoffs="False Positives vs False Negatives is a business threshold choice, not purely a math constant.",
        f_adr_note="CAIF combines deterministic Python gates (`ZeroCostPolicy`, `qa_service.py`) with LLMs only where creativity helps!",
        g_mcqs=[
            {"question": "Why is Accuracy misleading on a dataset with 99% normal and 1% fraud transactions?", "options": ["Accuracy cannot be computed", "Predicting 'normal' always gives 99% accuracy while catching 0% of fraud!", "Fraud has no labels", "Precision is always 100%"], "answer_index": 1, "explanation": "Use Precision, Recall, F1, and PR-AUC for imbalanced classes."},
            {"question": "What is the difference between training and inference?", "options": ["Same thing", "Training learns weights from data (expensive); inference runs frozen weights to make predictions (repeated)", "Inference modifies weights every second", "Training uses no data"], "answer_index": 1, "explanation": "Separating training from inference optimizes cost and predictability."},
        ],
        g_coding_task="Re-run with `tp=5, fp=20, fn=0, tn=75` (high-recall aggressive filter) and compare Precision vs Recall.",
        g_debugging_challenge="Explain why shuffling a stock-price dataset before 80/20 train/test split creates catastrophic look-ahead leakage.",
        g_scenario_question="Should you use an LLM to validate whether an email contains `@` and a number is > 0? Defend your answer.",
        g_interviews=[
            {"q": "Overfitting vs underfitting?", "a": "Overfitting memorizes training noise (high train score, low test score). Underfitting is too simple to capture real patterns (both scores low)."},
            {"q": "When would you choose Precision over Recall, and vice versa?", "a": "Spam filter favors Precision (don't hide real boss emails). Cancer screening / fraud alert favors Recall (don't miss true cases)."},
        ],
        g_design_challenge="Pick Rules vs ML vs LLM for 5 tasks in an e-commerce support center and justify each.",
        caif_source_refs=[
            {"path": "backend/app/services/qa_service.py", "why": "Deterministic rules beat probabilistic LLM guesswork for hard duration/codec checks."},
        ],
        references=[
            {"title": "Google ML Crash Course", "url": "https://developers.google.com/machine-learning/crash-course", "version": "current", "verified": "2026-12-28"},
        ],
    ),

    # MODULE 15: LLM AND GENERATIVE AI ENGINEERING
    build_lesson(
        module_number=15, lesson_number=1,
        slug="m15-l01-tokens-transformers-structured-quantization",
        title="Transformers, Tokens, Attention, Structured Outputs, Quantization & Local Inference",
        difficulty="intermediate", estimated_minutes=40,
        a_simple=(
            "LLMs don't read words or understand facts like humans — they break text into numbered chunks called **tokens** "
            "(roughly ¾ of an English word, often MORE tokens for Hindi!), use **Self-Attention** to weigh which earlier tokens matter most, "
            "and predict the probability of the next token one step at a time."
        ),
        a_definition=(
            "Transformer decoder blocks combine Token + Positional Embeddings → Multi-Head Self-Attention (`Q, K, V` dot products) → Feed-Forward MLP → Softmax probabilities. "
            "**Temperature** controls sampling randomness (0 = deterministic/JSON, 0.8 = creative). "
            "**Quantization** (`FP16 → INT4/Q4_K_M`) shrinks RAM 4x so open models run locally on laptops via Ollama/llama.cpp. "
            "**LoRA/QLoRA** fine-tunes tiny low-rank adapter matrices instead of all billions of weights."
        ),
        a_why=(
            "Understanding tokens explains Hindi cost/latency (Devanagari often uses 2–3x more tokens than English!), why context windows overflow silently, "
            "and why `temperature=0` + Pydantic structured output validation is mandatory before feeding LLM output to code!"
        ),
        a_analogy=(
            "Self-Attention is reading a long sentence and mentally highlighting relevant pronouns ('The bank closed *it* because *the vault* jammed' — attention links *it* strongly back to *vault*). "
            "Quantization is saving a sharp PNG photo as a clean high-quality JPG so it fits on your laptop!"
        ),
        a_where_used=["Structured JSON extraction, Ollama local inference (`Q4_K_M`), tool calling, code/story generation"],
        a_prerequisites=["Module 14 Lesson 1."],
        b_architecture="Prompt → Tokenizer → Embedding Vectors → N × [Self-Attention + MLP] → Logits → Temperature/Top-P Sampling → Token → Append → Repeat (KV Cache speeds generation!).",
        b_components=["Tokenizer (BPE — watch Hindi token inflation!)", "Context Window & KV Cache", "Temperature / Top-P", "Structured JSON + Pydantic Validation", "Quantization (FP16 / INT8 / Q4_K_M) & LoRA/QLoRA"],
        b_internal_execution="Notice **prompt processing** runs in parallel across GPUs/CPUs, while **generation** is sequential (1 token per forward pass). KV Cache stores past `K, V` matrices so token #500 doesn't recompute tokens #1–499 — costing RAM proportional to context length!",
        b_data_flow="Text → Token IDs → Transformer Layers (with KV Cache) → Next Token Probabilities → Decode → Pydantic Validator.",
        b_lifecycle=["1. Budget tokens (system + context + output < window!).", "2. Pin `temperature=0` for extraction/JSON.", "3. Validate JSON strictly via Pydantic.", "4. Retry with schema error OR fall back gracefully."],
        b_diagram=(
            "[Text] -> [Tokenizer] -> [Token IDs]\n"
            "              |\n"
            "     [N x (Self-Attention + MLP) + KV Cache]\n"
            "              |\n"
            "    [Next-Token Probabilities] -> [Sample] -> [Pydantic JSON Check]"
        ),
        c_objective="Estimate LLM RAM footprint (FP16 vs INT8 vs Q4_K_M!) in Python 3.12 to see which open models realistically fit on a 16 GB laptop.",
        c_scenario="Check whether a 3B, 7B, 8B, or 70B parameter model fits inside CAIF's 16 GB laptop (~5.5 GB free RAM).",
        c_input_data="Parameter counts & precision byte-widths inside snippet.",
        c_steps=["Compute weight RAM (`params * bytes_per_param`) + ~1.5 GB KV/runtime overhead.", "Flag `FITS_LOCAL` vs `NEEDS_CLOUD_GPU`."],
        c_language="python", c_lab_runner="python",
        c_starter_code="models_b = [3, 7, 8, 70]\nresult = models_b",
        c_code=(
            "free_ram_gb = 5.5  # CAIF laptop measured free RAM\n"
            "models_b = [3, 7, 8, 70]\n"
            "rows = []\n"
            "for b in models_b:\n"
            "    fp16 = round(b * 2.0 + 1.5, 1)\n"
            "    q4 = round(b * 0.55 + 1.2, 1)  # ~4.4 bits/param + KV overhead\n"
            "    rows.append({'model': f'{b}B', 'fp16_gb': fp16, 'q4_gb': q4, 'fits_laptop_q4': q4 <= free_ram_gb})\n"
            "result = rows\n"
            "for r in rows: print(r)"
        ),
        c_line_by_line=[
            ("fp16 = b * 2.0 + 1.5", "16-bit floats consume 2 bytes per parameter plus KV cache/runtime overhead."),
            ("q4 = b * 0.55 + 1.2", "4-bit quantization (`Q4_K_M`) shrinks weights ~3.6x with minor quality loss."),
            ("fits_laptop_q4", "Honest hardware gating: only 3B–7B Q4 models fit inside ~5.5 GB free RAM without swapping!"),
        ],
        c_expected_output="3B Q4=`2.9 GB` (`True`), 7B Q4=`5.0 GB` (`True` tight!), 8B Q4=`5.6 GB` (`False`), 70B Q4=`39.7 GB` (`False`).",
        c_validation="Always budget KV cache + OS headroom — never size purely on file download size!",
        c_solution_explanation="Quantization sizing explains immediately why CAIF pairs small local Ollama models with free cloud APIs for larger reasoning.",
        d_scenarios=["Multilingual Hindi/English structured JSON extraction with Pydantic retry guardrails."],
        d_prod_arch="Provider-neutral adapter (`ollama_local` / free cloud APIs) + strict JSON schema validator + timeout + token budget.",
        d_scalability="Use prompt caching & smaller task-specific models (routing) instead of sending everything to a giant model.",
        d_reliability="Never trust raw LLM text to be valid JSON — strip markdown fences and validate with Pydantic!",
        d_security="Defend against prompt injection: never concatenate untrusted user input into privileged system instructions.",
        d_governance="Log model version, prompt hash, token counts, and latency per call.",
        d_monitoring="Watch malformed-JSON rate, timeout rate, and output truncation (`finish_reason == 'length'`).",
        d_cost="A 4x smaller model router cuts free quota burn and latency drastically.",
        e_failures=[
            {"error": "JSONDecodeError on LLM response (`Here is your JSON: ```json ...``` `)", "symptom": "Parser crashes.", "root_cause": "LLM wrapped JSON in prose/markdown.", "investigation": "Log raw response safely.", "recovery": "Use native JSON-mode / structured outputs + regex fence extract + Pydantic retry.", "prevention": "Strict schema validation + unit tests."},
        ],
        f_alternatives=[
            {"option": "Prompt Engineering", "pros": "Fastest, ₹0, zero training.", "cons": "Limited by context & instruction drift."},
            {"option": "RAG", "pros": "Fresh cited facts without retraining.", "cons": "Depends on retrieval quality."},
            {"option": "Fine-Tuning (LoRA/QLoRA)", "pros": "Locks style/format/domain tone.", "cons": "Terrible for fast-changing facts; needs clean labeled data."},
        ],
        f_tech_selection="Follow the ladder: Prompt → RAG (for knowledge) → Fine-tune (only for consistent style/behavior after eval proves need!).",
        f_capacity="Remember: Hindi/Devanagari can tokenize 2x–3x longer than English — shrink context accordingly.",
        f_perf_tradeoffs="Streaming tokens (`SSE`) cuts perceived time-to-first-token even when full generation takes 10s.",
        f_adr_note="CAIF implements provider-neutral LLM fallback in `backend/app/providers/registry.py` with strict ₹0 gating.",
        g_mcqs=[
            {"question": "Why does 4-bit quantization (`Q4_K_M`) matter on a 16 GB laptop?", "options": ["It makes internet faster", "It shrinks model RAM footprint ~3.6x so 3B–7B models fit locally without crashing", "It prevents all hallucinations", "It doubles parameter count"], "answer_index": 1, "explanation": "Lower bit-width cuts memory bandwidth and RAM requirements drastically."},
            {"question": "Which setting gives the most deterministic output for JSON data extraction?", "options": ["temperature = 1.5", "temperature = 0.0 + structured schema validation", "Random seed off", "Longer system prompt"], "answer_index": 1, "explanation": "Temperature 0 picks greedy highest-probability tokens; Pydantic guarantees schema safety."},
        ],
        g_coding_task="Check how much RAM a 14B Q4 model needs in the Python calculator (`14 * 0.55 + 1.2`).",
        g_debugging_challenge="Your prompt asks for JSON, and the LLM truncates mid-brace (`{'title': 'He`). Which `finish_reason` caused this?",
        g_scenario_question="Should you fine-tune an LLM every night on new company policy PDFs, or use RAG? Defend your decision.",
        g_interviews=[
            {"q": "What is the KV cache in Transformer inference?", "a": "Cached Key/Value tensors from previously processed tokens so decoding each new token doesn't recompute attention over the whole prompt. Trades RAM for huge speedup."},
            {"q": "Compare Prompting vs RAG vs LoRA fine-tuning.", "a": "Prompting steers reasoning. RAG injects fresh, cited external facts. LoRA adapts style/task format via small trainable rank matrices without updating frozen base weights."},
        ],
        g_design_challenge="Design a provider-neutral Python LLM adapter supporting fallback, token limits, Pydantic validation, and ₹0 cost enforcement.",
        caif_source_refs=[
            {"path": "backend/app/providers/registry.py", "why": "Real multi-provider fallback adapter inside CAIF."},
            {"path": "backend/app/services/hybrid_animation_router.py", "why": "Real laptop RAM/hardware capability probing."},
        ],
        references=[
            {"title": "Hugging Face LLM Course", "url": "https://huggingface.co/learn", "version": "current", "verified": "2026-12-28"},
        ],
    ),

    # MODULE 16: RAG AND ENTERPRISE KNOWLEDGE SYSTEMS
    build_lesson(
        module_number=16, lesson_number=1,
        slug="m16-l01-rag-15-stage-hybrid-eval",
        title="Enterprise RAG: Chunking, Hybrid Search (BM25 + Vector), Reranking, Grounding & Evaluation",
        difficulty="advanced", estimated_minutes=45,
        a_simple=(
            "LLMs hallucinate when asked about private company docs they never saw during training. "
            "**RAG (Retrieval-Augmented Generation)** acts like an open-book exam: first **search** your trusted documents for the exact relevant paragraphs, "
            "attach them as context with citations, and instruct the LLM to answer **strictly from those excerpts**."
        ),
        a_definition=(
            "Production RAG pipeline: Load → Parse (preserve tables/headers!) → Structure-Aware Chunk + Overlap → Attach Metadata (`is_active`, `year`, `acl_role`) "
            "→ Embed + BM25 Index → **Hybrid Retrieval** (dense cosine + sparse keyword) → **Rerank** top-20 → top-5 → Grounded Prompt with Citations → Automated Eval (Recall@K, Faithfulness)."
        ),
        a_why=(
            "90% of 'LLM hallucination' complaints in enterprise RAG are actually **retrieval bugs**: fixed chunking chopped a table in half, "
            "dense embeddings missed exact error code `ERR-4092`, or missing metadata let superseded 2023 policies outrank 2026 policies!"
        ),
        a_analogy=(
            "Dense vector search = understanding meaning ('car broken' matches 'engine stall'). "
            "BM25 keyword search = exact serial-number lookup ('ERR-4092' finds 'ERR-4092' precisely). "
            "Hybrid search + Reranker = a smart librarian combining both and handing you the top 5 sharpest pages!"
        ),
        a_where_used=["Internal HR/IT/Policy copilots, CAIF's lesson-grounded AI Tutor, legal/medical cited search"],
        a_prerequisites=["Module 15 (Tokens/Context/LLMs) and Module 4 (Incremental Data Pipelines)."],
        b_architecture="Ingestion (Incremental + Versioned!) → [Vector DB + BM25 Inverted Index] ← Query → Pre-filter (`is_active=true`, user ACL!) → Hybrid RRF Fusion → Cross-Encoder Rerank → LLM + Inline Citations → Faithfulness Guard.",
        b_components=["Structure-Aware Chunking + Overlap", "Metadata Filters (`is_active`, `tenant_id`, `role`)", "Hybrid RRF (Reciprocal Rank Fusion)", "Cross-Encoder Reranker", "Golden Eval Dataset (50–200 Q/A pairs)"],
        b_internal_execution="Reciprocal Rank Fusion (RRF) merges ranked lists cleanly without needing comparable raw scores: `score(doc) = Σ 1 / (k + rank)` (`k=60`). Even if dense vector ranks `ERR-4092` at #18, BM25 ranking it #1 pushes it straight into top-3!",
        b_data_flow="User Query → ACL + Active Filter → [BM25 Top-20 + Dense Top-20] → RRF Merge → Rerank Top-5 → Cited LLM Answer.",
        b_lifecycle=["1. Build Golden Eval set FIRST (50 real queries).", "2. Parse & chunk preserving headings/tables.", "3. Enforce ACL & active-version filters.", "4. Run Hybrid + Rerank.", "5. Gate deploys on Recall@5 + Faithfulness."],
        b_diagram=(
            "[Query + User ACL] --> [Filter: is_active=true & role ALLOWED]\n"
            "                           /                      \\\n"
            "                 [Dense Vector Top-20]     [BM25 Exact Top-20]\n"
            "                           \\                      /\n"
            "                            [RRF Hybrid Fusion] -> [Reranker Top-5] -> [Cited Answer]"
        ),
        c_objective="Implement real **Reciprocal Rank Fusion (RRF)** merging BM25 exact-code results and dense semantic results in Python 3.12!",
        c_scenario="User searches `'ERR-4092 timeout reset'`. Dense search misses it at rank 5, while BM25 ranks it #1. Watch RRF fuse both lists cleanly!",
        c_input_data="Two ranked doc-ID lists (`dense_ranks`, `bm25_ranks`) inside snippet.",
        c_steps=["Compute `1 / (60 + rank)` for each doc across both lists.", "Sort fused score descending.", "Verify exact-match doc (`policy_2026_err4092`) jumps to top-2!"],
        c_language="python", c_lab_runner="python",
        c_starter_code="dense = ['overview', 'net_faq', 'timeout_tip']\nbm25 = ['err4092_table', 'timeout_tip']\nresult = dense",
        c_code=(
            "dense_rank = ['net_overview', 'vpn_faq', 'timeout_tips', 'old_2023_policy', 'err4092_table']\n"
            "bm25_rank  = ['err4092_table', 'timeout_tips', 'err4011_table', 'net_overview']\n"
            "\n"
            "def rrf_merge(lists, k=60):\n"
            "    scores = {}\n"
            "    for lst in lists:\n"
            "        for rank, doc in enumerate(lst, start=1):\n"
            "            scores[doc] = scores.get(doc, 0.0) + 1.0 / (k + rank)\n"
            "    return sorted(scores.items(), key=lambda kv: kv[1], reverse=True)\n"
            "\n"
            "fused = rrf_merge([dense_rank, bm25_rank])\n"
            "result = [{'doc': d, 'rrf': round(s, 5)} for d, s in fused[:4]]\n"
            "for r in result: print(r)"
        ),
        c_line_by_line=[
            ("enumerate(lst, start=1)", "Uses 1-indexed rank position instead of incompatible cosine vs BM25 raw scores."),
            ("1.0 / (k + rank)", "RRF smoothly rewards documents ranked well by BOTH retrievers while keeping exact #1 matches strong."),
            ("sorted(..., reverse=True)", "Produces unified top-K candidates ready for cross-encoder reranking."),
        ],
        c_expected_output="`err4092_table` (`0.03178`) and `timeout_tips` (`0.03200`) lead the fused top-2 — beating `old_2023_policy` completely!",
        c_validation="Always apply `is_active` & user **ACL** filters *before* scoring — never leak confidential chunks to the LLM prompt!",
        c_solution_explanation="Hybrid RRF fusion cures exact-code/acronym blind spots of pure vector embeddings with 6 lines of transparent math.",
        d_scenarios=["Enterprise banking policy assistant with per-department ACL security and versioned PDFs."],
        d_prod_arch="Incremental Document CDC (hash diff!) → Structure-aware Chunker → Postgres `pgvector`/Qdrant + BM25 → Reranker → Cited FastAPI service.",
        d_scalability="Use metadata pre-filtering & HNSW indexes to keep retrieval under 50ms at millions of chunks.",
        d_reliability="If top retrieval similarity falls below threshold, answer `'Not found in verified sources'` instead of hallucinating!",
        d_security="Enforce per-user **ACL filters inside the retrieval query** — NEVER rely on system prompts like 'don't reveal HR salaries'!",
        d_governance="Version every doc with `effective_date`, `is_active`, and delete superseded/GDPR vectors immediately.",
        d_monitoring="Track Retrieval Recall@5, Citation Accuracy, Faithfulness, and 'No-Answer' rate.",
        d_cost="Sending 5 sharp reranked chunks beats dumping 20 noisy chunks (cuts LLM tokens 4x & raises accuracy!).",
        e_failures=[
            {"error": "Outdated 2023 policy cited over 2026 policy", "symptom": "Wrong compliance answers.", "root_cause": "Missing `is_active=true` lifecycle metadata & incremental deletion.", "investigation": "Inspect vector metadata for duplicate titles.", "recovery": "Quarantine old vectors & re-index active only.", "prevention": "Treat vector index like a versioned Gold table!"},
        ],
        f_alternatives=[
            {"option": "Dense-Only Vector Search", "pros": "Simple semantic match.", "cons": "Misses exact codes, SKUs, acronyms, names."},
            {"option": "Hybrid (BM25 + Dense) + Rerank", "pros": "Best enterprise precision & recall.", "cons": "Slightly higher latency (~100ms)."},
        ],
        f_tech_selection="Default to Hybrid search whenever docs contain part numbers, error codes, SQL names, or regulatory clauses.",
        f_capacity="Typical chunk = 300–600 tokens with 10–15% overlap preserving heading breadcrumb inside each chunk.",
        f_perf_tradeoffs="Retrieve top-20 fast → rerank top-5 accurately.",
        f_adr_note="Practice this exact incident in **Incident Simulator → Enterprise RAG Assistant**!",
        g_mcqs=[
            {"question": "Why does Hybrid Search (BM25 + Vector) beat dense-only search in enterprise docs?", "options": ["Vector DBs cost more", "BM25 catches exact error codes, IDs, and acronyms that dense embeddings blur", "BM25 replaces the LLM", "It removes chunking"], "answer_index": 1, "explanation": "Combining semantic similarity with exact lexical matching covers both natural and technical queries."},
            {"question": "Where MUST document ACL security (who can read CEO memos) be enforced in RAG?", "options": ["In the system prompt ('please don't tell')", "Inside the retrieval query metadata pre-filter BEFORE chunks ever enter the LLM context!", "In CSS", "Post-processing only"], "answer_index": 1, "explanation": "Prompts can be jailbroken; unauthorized chunks must never enter the prompt at all."},
        ],
        g_coding_task="Give BM25 double weight (`2.0 / (k + rank)`) for error-code queries and watch `err4092_table` take #1!",
        g_debugging_challenge="Explain why fixed 1000-character chunking with `overlap=0` breaks markdown/PDF tables.",
        g_scenario_question="Design the automated incremental sync removing deleted SharePoint PDFs from your RAG vector DB within 10 minutes.",
        g_interviews=[
            {"q": "How do you separate retrieval failure from generation hallucination when debugging RAG?", "a": "Evaluate Context Recall/Precision (did the right chunk get retrieved?) separately from Faithfulness/Groundedness (did the LLM stick strictly to retrieved chunks?)."},
            {"q": "What is RRF (Reciprocal Rank Fusion)?", "a": "Score-free fusion summing `1/(k + rank)` across dense and sparse ranked lists so both semantic and exact-match signals combine cleanly."},
        ],
        g_design_challenge="Complete the **Enterprise RAG Knowledge Platform** challenge inside Academy **Design Challenges**.",
        caif_source_refs=[
            {"path": "backend/app/services/academy_service.py", "why": "Hosts `sim_rag_wrong_policy` incident simulator & `rag` lesson-grounded AI Tutor."},
        ],
        references=[
            {"title": "OWASP LLM Top 10 (RAG & Injection)", "url": "https://owasp.org/www-project-top-10-for-large-language-model-applications/", "version": "current", "verified": "2026-12-28"},
        ],
    ),

    # MODULE 17: AI APPLICATION ENGINEERING
    build_lesson(
        module_number=17, lesson_number=1,
        slug="m17-l01-fastapi-async-streaming-abstraction",
        title="Shipping Production AI Apps: FastAPI, Async, Provider Abstraction, Persistence & Security",
        difficulty="intermediate", estimated_minutes=35,
        a_simple=(
            "A cool Jupyter notebook isn't a product! Production AI engineering wraps models inside clean **FastAPI** REST/SSE services, "
            "decouples vendors via **Provider Adapters**, saves every job/message in a real **database**, enforces timeouts/auth, and logs every error structurally."
        ),
        a_definition=(
            "Clean AI backend architecture separates HTTP routes (`routes.py`) → Pydantic schemas (input/output validation) → Service/Orchestrator layer → "
            "Provider-neutral Adapters (swap Ollama ↔ Groq ↔ Gemini without rewriting routes!) → Persistent DB (SQLAlchemy) + Background Worker queue."
        ),
        a_why=(
            "Blocking an async FastAPI event loop with a 60-second FFmpeg/Blender render freezes every other user request on the entire server! "
            "Offloading heavy work to background threads/queues keeps `/api/health` responding in 5ms."
        ),
        a_analogy=(
            "A good restaurant cashier (FastAPI route) takes your order, hands a ticket to the kitchen queue (background worker), "
            "and keeps taking new orders immediately instead of standing at the stove for 30 minutes cooking one dish!"
        ),
        a_where_used=["CAIF itself! React+Vite → FastAPI → SQLite WAL Queue → LangGraph/Ollama/Blender/FFmpeg"],
        a_prerequisites=["Module 3 (Python) and Module 15 (LLMs)."],
        b_architecture="React UI → FastAPI Router (Pydantic validation, global structured 500 handler!) → DB Persistence + Job Queue → Background Worker (`asyncio.to_thread` / Celery) → Provider Adapter.",
        b_components=["Pydantic Input Validation (catch bad `duration`, `max_length`!)", "Global Exception Handler (log traceback, return clean JSON)", "Provider Adapter Interface", "Background Queue + Recovery on Restart", "Auth + CORS + Secret Isolation"],
        b_internal_execution="See CAIF's own real bug fix: raising `Render3DIn.prompt` `max_length` (`500 → 16000`) stopped HTTP 422s on long Hindi screenplays, and adding `import uuid` + global JSON 500 handler stopped opaque plain-text crashes!",
        b_data_flow="UI Request → FastAPI Pydantic → Enqueue DB Job (202/200) → Worker Runs Async → UI Polls/Streams Status.",
        b_lifecycle=["1. Validate request strictly.", "2. Persist state before running heavy work.", "3. Call provider via neutral adapter + timeout.", "4. Return honest errors (never fake 200!)."],
        b_diagram=(
            "[React UI] --HTTP/JSON--> [FastAPI + Pydantic]\n"
            "                               |\n"
            "                  +------------+------------+\n"
            "                  v                         v\n"
            "            [SQLite/PG DB]           [Background Worker]\n"
            "                                     (Ollama / Blender / FFmpeg)"
        ),
        c_objective="Trace CAIF's own live FastAPI global exception handler + Pydantic validation pattern in Python 3.12.",
        c_scenario="Simulate validating an incoming AI generation request with clean typed error rejection instead of crashing inside the worker.",
        c_input_data="Mock request dicts (valid vs missing topic vs excessive negative duration).",
        c_steps=["Validate required non-empty prompt, allowed language (`hi`/`en`/`kn`), and positive duration bounds.", "Return structured `{ok, status_code, error}`."],
        c_language="python", c_lab_runner="python",
        c_starter_code="req = {'prompt': '', 'duration_sec': 120}\nresult = req",
        c_code=(
            "def validate_job_request(req):\n"
            "    prompt = str(req.get('prompt') or '').strip()\n"
            "    if not prompt:\n"
            "        return {'ok': False, 'status': 422, 'error': 'prompt cannot be empty'}\n"
            "    lang = req.get('language', 'hi')\n"
            "    if lang not in ('hi', 'en', 'kn'):\n"
            "        return {'ok': False, 'status': 400, 'error': f'unsupported language: {lang}'}\n"
            "    dur = int(req.get('duration_sec') or 0)\n"
            "    if req.get('category') == 'horror' and dur < 120:\n"
            "        return {'ok': False, 'status': 400, 'error': 'horror final film requires >= 120s'}\n"
            "    return {'ok': True, 'status': 200, 'normalized': {'language': lang, 'duration_sec': dur}}\n"
            "\n"
            "tests = [\n"
            "    validate_job_request({'prompt': '', 'language': 'hi', 'duration_sec': 120}),\n"
            "    validate_job_request({'prompt': 'Platform 0', 'category': 'horror', 'duration_sec': 16}),\n"
            "    validate_job_request({'prompt': 'Platform 0', 'category': 'horror', 'language': 'hi', 'duration_sec': 140}),\n"
            "]\n"
            "result = tests\n"
            "for t in tests: print(t)"
        ),
        c_line_by_line=[
            ("if not prompt: return 422", "Rejects bad inputs at the API edge before creating orphan DB rows or wasting GPU time!"),
            ("if req.get('category') == 'horror' and dur < 120:", "Encodes domain invariants directly in backend validation (never trust frontend-only checks!)."),
            ("return {'ok': True, 'normalized': ...}", "Produces canonical normalized input for downstream agents."),
        ],
        c_expected_output="First returns `422`, second returns `400` (`>= 120s`), third returns `200 OK`.",
        c_validation="Ensure invalid inputs never return HTTP `200 OK` silently.",
        c_solution_explanation="Strict API-edge validation keeps downstream queues clean and gives UI users crystal-clear actionable errors.",
        d_scenarios=["Multi-provider AI studio APIs, real-time streaming chat backends."],
        d_prod_arch="FastAPI behind HTTPS reverse proxy + Postgres + Redis/DB Queue + structured JSON logging + OpenTelemetry traces.",
        d_scalability="Stateless API containers scale horizontally once jobs/sessions live in Postgres/object storage.",
        d_reliability="Recover interrupted `running` jobs cleanly on server restart (`recover_interrupted_jobs`).",
        d_security="Strict CORS allow-list, rate limiting, auth tokens, zero keys in frontend bundle.",
        d_governance="Audit logs recording who approved destructive/publishing operations.",
        d_monitoring="Track p95 latency, 4xx/5xx ratios, queue depth, and provider error rates.",
        d_cost="Background worker concurrency=1 protects 16 GB laptop RAM from thrashing.",
        e_failures=[
            {"error": "CAIF Live Case: `NameError: name 'uuid' is not defined` (HTTP 500)", "symptom": "Opaque 500 crash in router.", "root_cause": "Missing module-level `import uuid`.", "investigation": "Inspect backend traceback.", "recovery": "Add `import uuid` + global structured JSON 500 handler.", "prevention": "Smoke-test routes via FastAPI `TestClient` in CI."},
        ],
        f_alternatives=[
            {"option": "Synchronous Request Execution", "pros": "Simple for <2s calls.", "cons": "Browser timeouts & blocked workers on long AI/video jobs."},
            {"option": "Async Job Queue + Status Polling/SSE", "pros": "Survives reloads/restarts, responsive UI.", "cons": "Needs job status tracking table."},
        ],
        f_tech_selection="FastAPI excels for Python AI services (native async, Pydantic, auto OpenAPI `/docs`).",
        f_capacity="Match worker concurrency directly to available RAM/GPU VRAM.",
        f_perf_tradeoffs="Use `asyncio.to_thread` for blocking CPU/subprocess calls so the async event loop stays responsive.",
        f_adr_note="Inspect CAIF's actual `backend/app/main.py` and `backend/app/services/scheduler.py` in Source Explorer!",
        g_mcqs=[
            {"question": "Why must long video renders or LLM jobs run in a background worker instead of directly blocking a FastAPI route?", "options": ["FastAPI forbids subprocesses", "Blocking stops browsers with timeouts and freezes concurrent requests/health checks", "SQLite forbids it", "No reason"], "answer_index": 1, "explanation": "Enqueueing persistent jobs keeps APIs responsive and survives server restarts."},
            {"question": "Should domain rules (like ₹0 policy or >=120s horror minimum) live only in React UI validation?", "options": ["Yes, React is enough", "No — always enforce invariants on the backend API because UI checks can be bypassed by retries, scripts, or stale clients", "Only in CSS", "Never validate"], "answer_index": 1, "explanation": "Backend enforcement guarantees integrity across every caller."},
        ],
        g_coding_task="Add a `max_length` guard (>16000 chars → HTTP 413/422) to `validate_job_request`.",
        g_debugging_challenge="Explain why an `async def` FastAPI endpoint calling `time.sleep(30)` blocks ALL other users while `def` runs safely in a threadpool.",
        g_scenario_question="Describe how CAIF recovers jobs left in `status='running'` when a Windows laptop reboots unexpectedly.",
        g_interviews=[
            {"q": "Why use a provider-neutral adapter layer for AI apps?", "a": "Decouples business logic from one vendor SDK so swapping models, enforcing ₹0/budget limits, adding fallback, and mocking in tests happen in one place."},
            {"q": "What should a global HTTP 500 exception handler log vs return to the user?", "a": "Log full traceback + request ID server-side; return safe structured JSON (`error_type`, `request_id`, generic message) without leaking stack secrets/paths."},
        ],
        g_design_challenge="Trace the full lifecycle of a FastAPI AI job from `POST /api/projects` through DB persistence, worker claim, execution, and restart recovery.",
        caif_source_refs=[
            {"path": "backend/app/main.py", "why": "Real FastAPI app, startup scheduler recovery, and global structured 500 handler."},
            {"path": "backend/app/services/scheduler.py", "why": "Real SQLite-backed single-worker background queue (`concurrency=1`)."},
            {"path": "backend/app/api/routes.py", "why": "Actual REST endpoints connecting React UI to CAIF backend."},
        ],
        references=[
            {"title": "FastAPI Official Tutorial", "url": "https://fastapi.tiangolo.com/", "version": "current", "verified": "2026-12-28"},
        ],
    ),
]
