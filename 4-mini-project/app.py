import difflib
import json
import os
import re
from pathlib import Path
import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

st.set_page_config(page_title="AI-42 Bug Deduplicator & Prioritizer", layout="wide")

MODELS = ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"]
MODEL_NAME = MODELS[0]

REQUIRED_COLUMNS = [
    "bug_id",
    "module",
    "reported_on",
    "title",
    "steps",
    "reporter_severity",
]
SEVERITY_RANK = {"Critical": 4, "High": 3, "Medium": 2, "Low": 1}


def call_groq_with_fallback(
    client: Groq, messages: list[dict], temperature: float, max_tokens: int
) -> str:
    """Call Groq and switch to backup models automatically if a daily rate limit (429) occurs."""
    last_err = None
    for model_id in MODELS:
        try:
            response = client.chat.completions.create(
                model=model_id,
                messages=messages,
                temperature=temperature,
                reasoning_effort="low",
                max_tokens=max_tokens,
            )
            return response.choices[0].message.content or ""
        except Exception as e:
            last_err = e
            if "429" in str(e) or "rate_limit_exceeded" in str(e):
                continue
            raise
    raise last_err


def get_groq_client() -> tuple[Groq | None, str | None]:
    """Read GROQ_API_KEY from st.secrets or .env without hardcoding."""
    api_key = None
    try:
        if "GROQ_API_KEY" in st.secrets:
            api_key = st.secrets["GROQ_API_KEY"]
    except Exception:
        pass

    if not api_key:
        api_key = os.getenv("GROQ_API_KEY")

    if not api_key or api_key == "your_groq_api_key_here":
        return None, "GROQ_API_KEY is missing. Add it to your local .env file or Streamlit Secrets."

    return Groq(api_key=api_key), None


def load_prompt(filename: str) -> str:
    """Load prompt text from the prompts/ folder."""
    path = Path("prompts") / filename
    if not path.exists():
        raise FileNotFoundError(f"Prompt file not found: {path}")
    return path.read_text(encoding="utf-8")


def extract_json(raw_text: str) -> dict:
    """Safely extract a JSON object from LLM text output."""
    if not raw_text:
        raise ValueError("Empty response from model.")
    cleaned = raw_text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE).strip()
    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if not match:
        raise ValueError("No JSON object found in model output.")
    return json.loads(match.group(0))


def validate_csv(uploaded_file) -> tuple[pd.DataFrame | None, str | None]:
    """Read uploaded CSV and validate schema and non-empty rows."""
    try:
        df = pd.read_csv(uploaded_file)
    except pd.errors.EmptyDataError:
        return None, "The uploaded CSV file is completely empty."
    except Exception as e:
        return None, f"Could not read CSV file: {e}"

    if df.empty:
        return None, "The CSV file contains headers but 0 rows of bug data."

    missing_cols = [col for col in REQUIRED_COLUMNS if col not in df.columns]
    if missing_cols:
        return None, f"Missing required columns: {', '.join(missing_cols)}"

    df["bug_id"] = df["bug_id"].astype(str).str.strip()
    df["module"] = df["module"].astype(str).str.strip()
    df["title"] = df["title"].astype(str).str.strip()
    df["reporter_severity"] = df["reporter_severity"].astype(str).str.strip()
    df["steps"] = df["steps"].fillna("No reproduction steps provided.").astype(str).str.strip()
    df.loc[df["steps"] == "", "steps"] = "No reproduction steps provided."

    return df, None


def find_candidate_pairs(df: pd.DataFrame, threshold: float = 0.55) -> list[dict]:
    """
    CRITICAL AI RULE (Pre-AI Enforcement):
    Group strictly by 'module' first so bugs from different modules
    are NEVER paired as candidate duplicates.
    """
    candidates = []
    for module_name, group in df.groupby("module"):
        records = group.to_dict("records")
        n = len(records)
        for i in range(n):
            for j in range(i + 1, n):
                bug_a, bug_b = records[i], records[j]
                if bug_a["module"] != bug_b["module"]:
                    continue

                ratio = difflib.SequenceMatcher(
                    None, bug_a["title"].lower(), bug_b["title"].lower()
                ).ratio()

                if ratio >= threshold:
                    candidates.append({
                        "pair_id": f"{bug_a['bug_id']}__{bug_b['bug_id']}",
                        "module": module_name,
                        "bug_a_id": bug_a["bug_id"],
                        "bug_a_title": bug_a["title"],
                        "bug_a_steps": bug_a["steps"],
                        "bug_b_id": bug_b["bug_id"],
                        "bug_b_title": bug_b["title"],
                        "bug_b_steps": bug_b["steps"],
                        "similarity": round(ratio, 2),
                    })
    return candidates


def verify_duplicates_with_ai(
    client: Groq, candidates: list[dict], dedup_prompt: str, batch_size: int = 15
) -> list[dict]:
    """Verify same-module candidate pairs in fast batches and enforce post-AI module check."""
    confirmed = []
    if not candidates:
        return confirmed

    pair_lookup = {c["pair_id"]: c for c in candidates}
    total_batches = (len(candidates) + batch_size - 1) // batch_size
    progress = st.progress(0, text="Verifying candidate duplicates with Groq...")

    batch_instruction = (
        f"{dedup_prompt}\n\n"
        "You will receive a JSON array of candidate pairs. Evaluate each pair independently "
        "and return ONLY valid JSON in this exact format:\n"
        '{"results": [{"pair_id": "BUG-1001__BUG-1013", "is_duplicate": true, "reason": "Short reason."}]}'
    )

    for b_idx in range(total_batches):
        batch = candidates[b_idx * batch_size : (b_idx + 1) * batch_size]
        minimal_batch = [
            {
                "pair_id": p["pair_id"],
                "module": p["module"],
                "bug_a": {
                    "bug_id": p["bug_a_id"],
                    "title": p["bug_a_title"],
                    "steps": p["bug_a_steps"],
                },
                "bug_b": {
                    "bug_id": p["bug_b_id"],
                    "title": p["bug_b_title"],
                    "steps": p["bug_b_steps"],
                },
            }
            for p in batch
        ]

        try:
            raw_text = call_groq_with_fallback(
                client,
                messages=[
                    {"role": "system", "content": batch_instruction},
                    {"role": "user", "content": json.dumps(minimal_batch)},
                ],
                temperature=0.1,
                max_tokens=1500,
            )
            parsed = extract_json(raw_text)

            for item in parsed.get("results", []):
                pid = str(item.get("pair_id", "")).strip()
                if pid in pair_lookup and bool(item.get("is_duplicate", False)):
                    orig = pair_lookup[pid]
                    if orig["bug_a_id"] != orig["bug_b_id"]:
                        confirmed.append({
                            **orig,
                            "is_duplicate": True,
                            "reason": str(item.get("reason", "Confirmed duplicate defect.")),
                        })
        except (json.JSONDecodeError, ValueError):
            st.warning(f"Batch {b_idx + 1}: Could not parse JSON response; skipped batch.")
        except Exception as e:
            st.error(f"Groq API error during deduplication: {e}")
            break

        progress.progress((b_idx + 1) / total_batches)

    progress.empty()
    return confirmed


def prioritize_unique_bugs(
    client: Groq, unique_df: pd.DataFrame, prioritize_prompt: str, batch_size: int = 12
) -> pd.DataFrame:
    """Assign AI severity, justification, and developer summary to unique bugs in small batches."""
    ai_lookup = {}
    records = unique_df[["bug_id", "module", "title", "steps", "reporter_severity"]].to_dict("records")
    total_batches = (len(records) + batch_size - 1) // batch_size
    progress = st.progress(0, text="Prioritizing unique bugs and writing developer summaries...")

    for b_idx in range(total_batches):
        batch = records[b_idx * batch_size : (b_idx + 1) * batch_size]
        try:
            raw_text = call_groq_with_fallback(
                client,
                messages=[
                    {"role": "system", "content": prioritize_prompt},
                    {"role": "user", "content": json.dumps(batch)},
                ],
                temperature=0.2,
                max_tokens=1800,
            )
            parsed = extract_json(raw_text)

            for item in parsed.get("results", []):
                bid = str(item.get("bug_id", "")).strip()
                sev = str(item.get("ai_severity", "Medium")).strip().title()
                if sev not in SEVERITY_RANK:
                    sev = "Medium"
                ai_lookup[bid] = {
                    "ai_severity": sev,
                    "severity_justification": str(item.get("severity_justification", "")),
                    "dev_summary": str(item.get("dev_summary", "")),
                }
        except (json.JSONDecodeError, ValueError):
            st.warning(f"Batch {b_idx + 1}: Could not parse JSON; using fallback values.")
        except Exception as e:
            st.error(f"Groq API error during prioritization: {e}")
            break

        progress.progress((b_idx + 1) / total_batches)

    progress.empty()

    result_df = unique_df.copy()
    result_df["ai_severity"] = result_df["bug_id"].map(
        lambda x: ai_lookup.get(x, {}).get("ai_severity", "Medium")
    )
    result_df["severity_justification"] = result_df["bug_id"].map(
        lambda x: ai_lookup.get(x, {}).get("severity_justification", "Standard triage severity assigned.")
    )
    result_df["dev_summary"] = result_df["bug_id"].map(
        lambda x: ai_lookup.get(x, {}).get(
            "dev_summary", result_df.loc[result_df["bug_id"] == x, "title"].values[0]
        )
    )

    # Pure pandas ranking by AI severity
    result_df["_rank"] = result_df["ai_severity"].map(lambda s: SEVERITY_RANK.get(s, 0))
    result_df = result_df.sort_values(by=["_rank", "bug_id"], ascending=[False, True]).drop(columns=["_rank"])
    return result_df


# --- UI Layout ---
st.title("🐞 Bug Report Deduplicator & Prioritizer")
st.caption(f"Primary Model: `{MODEL_NAME}` | Same-module deduplication + side-by-side severity triage")

uploaded_file = st.file_uploader("Upload bug_reports.csv", type=["csv"])

if uploaded_file is not None:
    df, error_msg = validate_csv(uploaded_file)
    if error_msg:
        st.error(error_msg)
        st.stop()

    candidates = find_candidate_pairs(df, threshold=0.55)

    # Pure pandas KPI counts
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Bug Reports", int(len(df)))
    col2.metric("Modules Affected", int(df["module"].nunique()))
    col3.metric("High / Critical (Reporter)", int(df["reporter_severity"].isin(["Critical", "High"]).sum()))
    col4.metric("Same-Module Candidate Pairs", len(candidates))

    if st.button("🚀 Run AI Deduplication & Prioritization", type="primary"):
        client, key_err = get_groq_client()
        if key_err:
            st.error(key_err)
            st.stop()

        try:
            dedup_prompt = load_prompt("dedup_prompt.txt")
            prioritize_prompt = load_prompt("prioritize_prompt.txt")
        except FileNotFoundError as e:
            st.error(str(e))
            st.stop()

        confirmed_dups = verify_duplicates_with_ai(client, candidates, dedup_prompt)

        # CRITICAL AI RULE (Post-AI Enforcement)
        module_map = dict(zip(df["bug_id"], df["module"]))
        confirmed_dups = [
            d for d in confirmed_dups
            if module_map.get(d["bug_a_id"]) == module_map.get(d["bug_b_id"])
        ]

        duplicate_ids = {d["bug_b_id"] for d in confirmed_dups}
        unique_df = df[~df["bug_id"].isin(duplicate_ids)].copy()
        prioritized_df = prioritize_unique_bugs(client, unique_df, prioritize_prompt)

        st.session_state["prioritized_df"] = prioritized_df
        st.session_state["confirmed_dups"] = confirmed_dups
        st.session_state["total_uploaded"] = len(df)

    if "prioritized_df" in st.session_state:
        prioritized_df = st.session_state["prioritized_df"]
        confirmed_dups = st.session_state["confirmed_dups"]
        total_uploaded = st.session_state["total_uploaded"]

        st.success(
            f"Triage Complete: {total_uploaded} total reports → "
            f"{len(prioritized_df)} unique bugs & {len(confirmed_dups)} confirmed duplicate links."
        )

        tab1, tab2 = st.tabs(["📋 Prioritised Unique Bugs", "🔗 Duplicate Groups"])

        with tab1:
            f_col1, f_col2 = st.columns(2)
            selected_modules = f_col1.multiselect(
                "Filter by Module",
                options=sorted(prioritized_df["module"].unique()),
                default=sorted(prioritized_df["module"].unique()),
            )
            selected_severities = f_col2.multiselect(
                "Filter by AI Severity",
                options=["Critical", "High", "Medium", "Low"],
                default=["Critical", "High", "Medium", "Low"],
            )

            filtered_df = prioritized_df[
                prioritized_df["module"].isin(selected_modules)
                & prioritized_df["ai_severity"].isin(selected_severities)
            ]

            display_cols = [
                "bug_id",
                "module",
                "reported_on",
                "title",
                "reporter_severity",
                "ai_severity",
                "severity_justification",
                "dev_summary",
            ]
            st.dataframe(filtered_df[display_cols], use_container_width=True, hide_index=True)

            csv_bytes = filtered_df[display_cols].to_csv(index=False).encode("utf-8")
            st.download_button(
                label="⬇️ Download Cleaned & Prioritised Bug List (CSV)",
                data=csv_bytes,
                file_name="prioritised_unique_bugs.csv",
                mime="text/csv",
            )

        with tab2:
            if not confirmed_dups:
                st.info("No true duplicates were confirmed within the same module.")
            else:
                dups_df = pd.DataFrame(confirmed_dups)
                for (mod, primary_id, primary_title), grp in dups_df.groupby(
                    ["module", "bug_a_id", "bug_a_title"]
                ):
                    with st.expander(f"[{mod}] {primary_id}: {primary_title} ({len(grp)} duplicate(s))"):
                        for _, row in grp.iterrows():
                            st.markdown(
                                f"- **Duplicate:** `{row['bug_b_id']}` — *{row['bug_b_title']}* "
                                f"(Title similarity: `{row['similarity']}`)\n"
                                f"  - **AI Reason:** {row['reason']}"
                            )
else:
    st.info("Upload `data/bug_reports.csv` to begin.")