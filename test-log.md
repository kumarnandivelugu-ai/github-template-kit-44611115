# Test Log — AI-42 Bug Report Deduplicator & Prioritizer

**Tester:** Kumar  
**Model Used:** `openai/gpt-oss-120b` (with fallback to `qwen/qwen3.8-27b`)  
**Dataset:** `data/bug_reports.csv` (105 synthetic bug reports)

## 1. Functional & Edge-Case Tests (10 Cases)

| Test ID | Test Scenario / Input | Expected Behavior | Actual Result | Status |
| :--- | :--- | :--- | :--- | :--- |
| **TC-01** | Upload valid `data/bug_reports.csv` (105 rows) | KPI cards show 105 reports, 5 modules, and candidate pairs without errors. | *(Record your output)* | PASS / FAIL |
| **TC-02** | Upload a completely empty `.csv` file (0 bytes) | App displays clear error (`"The uploaded CSV file is completely empty."`) and stops safely. | *(Test & record)* | PASS / FAIL |
| **TC-03** | Upload a `.csv` missing required column `steps` | App displays `"Missing required columns: steps"` instead of crashing. | *(Test & record)* | PASS / FAIL |
| **TC-04** | **Edge Case 1:** Identical title in different modules (`"Submit button becomes unresponsive on slow 3G network"` in `Login` vs `Payments`) | Never paired as candidates and never merged in **Duplicate Groups**. | *(Check Tab 2 & record)* | PASS / FAIL |
| **TC-05** | **Edge Case 2:** Bug with empty/missing `steps` (`BUG-1023`, `BUG-1024`, `BUG-1025`) | Handled cleanly without crash; AI assigns severity and writes dev summary noting missing steps. | *(Search BUG-1023 in Tab 1 & record)* | PASS / FAIL |
| **TC-06** | Side-by-side severity check (`reporter_severity` vs `ai_severity`) | Both columns appear side by side in Tab 1; original `reporter_severity` is untouched. | *(Check Tab 1 & record)* | PASS / FAIL |
| **TC-07** | Priority ranking order in Tab 1 | Unique bugs sorted strictly `Critical` → `High` → `Medium` → `Low`. | *(Check top rows in Tab 1)* | PASS / FAIL |
| **TC-08** | Filter by Module (`Payments`) and Severity (`Critical`) | Table updates dynamically via `pandas` and shows only matching rows. | *(Test filters & record)* | PASS / FAIL |
| **TC-09** | Download cleaned CSV (`prioritised_unique_bugs.csv`) | Downloads valid CSV matching filtered rows and columns. | *(Click Download & check)* | PASS / FAIL |
| **TC-10** | Missing/invalid `GROQ_API_KEY` handling | Clear error message in UI without exposing stack trace or secrets. | *(Verified during setup)* | PASS |

## 2. Manual Verification of 10 Duplicate Decisions (Responsible AI)

| # | Module | Primary Bug (`bug_a_id`) | Duplicate Bug (`bug_b_id`) | AI Decision | Human Verdict (Agree / Disagree) | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | | | | Duplicate | | |
| 2 | | | | Duplicate | | |
| 3 | | | | Duplicate | | |
| 4 | | | | Duplicate | | |
| 5 | | | | Duplicate | | |
| 6 | | | | Duplicate | | |
| 7 | | | | Duplicate | | |
| 8 | | | | Duplicate | | |
| 9 | | | | Duplicate | | |
| 10 | | | | Duplicate | | |

## 3. Prompt Improvement & Re-Test Experiment

- **Baseline Result (Before Prompt Change):** `105` total reports → `25` unique bugs & `277` confirmed duplicate links.
- **Prompt Changed:** `prompts/dedup_prompt.txt`
- **What Changed & Why:** Added an explicit rule instructing the model NOT to merge reports that occur on clearly different platforms/environments (e.g., Android 14 vs. iOS Safari) unless the core logic defect is identical, reducing over-grouping.
- **Re-Test Result (After Prompt Change):** *(Paste your new unique bug count & duplicate link count here)*
- **Honest Evaluation:** *(Did precision improve or did it miss valid duplicates? Write 2 honest sentences.)*