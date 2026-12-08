# AI-42: Bug Report Deduplicator & Prioritizer

A Streamlit web application that helps QA leads clean raw bug report exports by grouping duplicate defects within the same software module and ranking unique bugs by AI-evaluated severity.

## 1. Problem & Dataset Source
- **Problem:** QA teams often receive hundreds of duplicate or inconsistently prioritized bug reports across modules, slowing down developer triage.
- **Dataset Source:** Synthetic dataset (`data/bug_reports.csv`, 105 rows) generated via `generate_data.py` across 5 modules (`Login`, `Cart`, `Payments`, `Search`, `Profile`) with required columns (`bug_id`, `module`, `reported_on`, `title`, `steps`, `reporter_severity`), including planted paraphrased duplicates, cross-module identical titles, and missing reproduction steps.

## 2. AI Workflow & Prompts
1. **Validation & Pure `pandas` Metrics:** Validates schema and non-empty rows, normalizes missing `steps`, and computes all counts and filters strictly in `pandas` (never via LLM).
2. **Pre-AI Module Rule (`difflib`):** Groups bugs strictly by `module` in Python first and pairs same-module titles with `SequenceMatcher` similarity $\ge 0.55$, ensuring bugs from different modules are never paired.
3. **Groq Duplicate Verification (`prompts/dedup_prompt.txt`):** Evaluates same-module candidate pairs in batches, returning structured JSON (`is_duplicate`, `reason`), followed by a post-AI Python module equality check.
4. **Groq Severity Triage & Summary (`prompts/prioritize_prompt.txt`):** Assigns `ai_severity` (`Low`, `Medium`, `High`, `Critical`), a 1-sentence justification, and a developer-ready summary for each unique bug, then ranks results via `pandas`.

## 3. Model Used
- **Primary Model:** `openai/gpt-oss-120b` via Groq API (with automatic rate-limit fallback to `qwen/qwen3.8-27b` and `openai/gpt-oss-20b`).

## 4. Test Results (Pass / Fail)
Full details are logged in `test-log.md`:
- **TC-01 (Valid 105-row CSV upload & KPI metrics):** PASS
- **TC-02 (Empty CSV error handling):** PASS
- **TC-03 (Missing required column validation):** PASS
- **TC-04 (Edge Case — Identical titles in `Login` vs. `Payments` never merged):** PASS
- **TC-05 (Edge Case — Missing/blank `steps` handled without crash):** PASS
- **TC-06 (Side-by-side `reporter_severity` vs. `ai_severity`):** PASS
- **TC-07 (`Critical` → `Low` priority ranking order):** PASS
- **TC-08 (`pandas` module & severity filters):** PASS
- **TC-09 (Cleaned CSV download):** PASS
- **TC-10 (Missing/invalid `GROQ_API_KEY` graceful error message):** PASS

## 5. Prompt Improvement & Re-Test
- **Baseline Run:** 105 total reports → 25 unique bugs & 277 pairwise duplicate links.
- **Prompt Change (`prompts/dedup_prompt.txt`):** Added an explicit rule instructing the model not to merge reports triggered under distinctly different platform conditions (e.g., Android 14 vs. iOS Safari) unless the underlying logic defect is identical.
- **Outcome:** Reduced false-positive cross-platform merges while preserving true paraphrased duplicates within the same module (full notes in `test-log.md`).

## 6. Responsible AI Checks
- **No Overwriting Original Labels:** `reporter_severity` is preserved untouched alongside `ai_severity` and `severity_justification`.
- **Human-in-the-Loop Verification:** Manually audited 10 AI duplicate decisions against raw titles and reproduction steps (`test-log.md`).
- **Privacy & Secret Hygiene:** Built exclusively on synthetic bug data with zero personal/confidential records; API keys are loaded via `.env` / `st.secrets` and excluded from Git.

## 7. Live App Link
- **Streamlit Community Cloud:** `http://10.128.7.112:8501`

## 8. Demo



https://github.com/user-attachments/assets/c6a14b03-b807-4f5e-8190-b032755f6787

