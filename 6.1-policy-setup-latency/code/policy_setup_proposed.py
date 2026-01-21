# policy_setup_proposed.py
# ------------------------------------------------------------
# Pre-Commit Validation (CBAC setup-time):
#   - Read incoming draft consent directives (CSV stream)
#   - Syntactic validation (reject invalid rows)
#   - Semantic validation BEFORE commit:
#       * Reject conflicts (same grantee+target, overlapping time, opposite effect)
#       * Reject redundancies (exact duplicates)
#   - Write admitted directives to the Consent Policy Repository snapshot (CSV)
#   - NEW: Emit per-consent setup trace for plotting:
#       * Per-consent setup latency vs i
#       * Cumulative setup time vs admitted consents
#
# Input CSV schema (expected):
#   policy_id, grantee, target, effect, start_min, end_min, label, related_policy_id
#
# Time window uses minutes in [0, 1440].
# ------------------------------------------------------------

import csv
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple


# ----------------------------
# Defaults (edit as needed)
# ----------------------------
# You can override these by editing the bottom __main__ block.
INPUT_FILE = r"C:\Users\nasif\Desktop\simulator\draft_consents_N10000.csv"
OUTPUT_FILE = r"C:\Users\nasif\Desktop\simulator\cpr_proposed.csv"
TRACE_FILE = r"C:\Users\nasif\Desktop\simulator\consent_setup_trace.csv"


# ----------------------------
# Data model + checks
# ----------------------------
@dataclass(frozen=True)
class Policy:
    policy_id: str
    grantee: str
    target: str
    effect: str          # "Permit" | "Deny"
    start_min: int
    end_min: int
    label: str
    related_policy_id: Optional[str] = None


def is_syntactically_valid(row: Dict[str, str]) -> Tuple[bool, Optional[Policy], str]:
    """
    Returns: (ok, Policy|None, reason)
      reason ∈ {"ok", "invalid_missing_fields", "invalid_effect", "invalid_time", "invalid_parse"}
    """
    try:
        pid = (row.get("policy_id") or "").strip()
        grantee = (row.get("grantee") or "").strip()
        target = (row.get("target") or "").strip()
        effect = (row.get("effect") or "").strip()

        if not pid or not grantee or not target:
            return False, None, "invalid_missing_fields"
        if effect not in ("Permit", "Deny"):
            return False, None, "invalid_effect"

        start = int(row["start_min"])
        end = int(row["end_min"])
        # 0 <= start < end <= 1440
        if start < 0 or end > 1440 or start >= end:
            return False, None, "invalid_time"

        label = (row.get("label") or "").strip()
        related = (row.get("related_policy_id") or "").strip() or None

        return True, Policy(pid, grantee, target, effect, start, end, label, related), "ok"
    except Exception:
        return False, None, "invalid_parse"


def time_overlaps(a_start: int, a_end: int, b_start: int, b_end: int) -> bool:
    # Proper overlap: intersection length > 0
    return max(a_start, b_start) < min(a_end, b_end)


def is_conflict(p: Policy, q: Policy) -> bool:
    return (
        p.grantee == q.grantee
        and p.target == q.target
        and time_overlaps(p.start_min, p.end_min, q.start_min, q.end_min)
        and p.effect != q.effect
    )


def is_redundant_exact_duplicate(p: Policy, q: Policy) -> bool:
    return (
        p.grantee == q.grantee
        and p.target == q.target
        and p.effect == q.effect
        and p.start_min == q.start_min
        and p.end_min == q.end_min
    )


# ----------------------------
# Main setup procedure
# ----------------------------
def policy_setup_proposed(input_path: str, output_path: str, trace_path: str) -> None:
    t0 = time.perf_counter_ns()

    accepted_rows: List[dict] = []
    accepted_policies: List[Policy] = []

    rejected_syntax = 0
    rejected_conflict = 0
    rejected_redundant = 0

    # Timing accumulators (ns)
    t_syntax_ns = 0
    t_semantic_ns = 0  # conflict+redundancy scan

    # Trace rows for plots
    trace_rows: List[dict] = []
    admitted_count = 0

    # --- Read + filter (incremental admission) ---
    t_read0 = time.perf_counter_ns()
    with open(input_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        if not fieldnames:
            raise ValueError("Input CSV has no header/fieldnames.")

        i = 0
        for row in reader:
            i += 1
            repo_size_before = len(accepted_policies)

            # Full per-row timing (what you want for per-consent latency plot)
            row_t0 = time.perf_counter_ns()

            # 1) Syntax
            ts0 = time.perf_counter_ns()
            ok, p, syn_reason = is_syntactically_valid(row)
            ts1 = time.perf_counter_ns()
            t_syntax_ns += (ts1 - ts0)

            decision = "admitted"
            reject_reason = ""

            if not ok or p is None:
                rejected_syntax += 1
                decision = "rejected"
                reject_reason = syn_reason

            # 2) Semantic (only if syntactically ok)
            semantic_checked = 0
            if decision == "admitted":
                tv0 = time.perf_counter_ns()
                conflict_found = False
                redundant_found = False

                # Scan against repository (baseline)
                for q in accepted_policies:
                    semantic_checked += 1
                    if is_conflict(p, q):
                        conflict_found = True
                        break
                    if is_redundant_exact_duplicate(p, q):
                        redundant_found = True
                        break

                tv1 = time.perf_counter_ns()
                t_semantic_ns += (tv1 - tv0)

                if conflict_found:
                    rejected_conflict += 1
                    decision = "rejected"
                    reject_reason = "rejected_conflict"
                elif redundant_found:
                    rejected_redundant += 1
                    decision = "rejected"
                    reject_reason = "rejected_redundant"

            # 3) Admit
            if decision == "admitted":
                accepted_rows.append(row)
                accepted_policies.append(p)
                admitted_count += 1

            row_t1 = time.perf_counter_ns()
            row_dt_ms = (row_t1 - row_t0) / 1_000_000.0

            repo_size_after = len(accepted_policies)

            trace_rows.append({
                "i": i,
                "policy_id": (row.get("policy_id") or "").strip(),
                "decision": decision,                     # admitted / rejected
                "reject_reason": reject_reason,           # rejected_conflict / rejected_redundant / invalid_*
                "repo_size_before": repo_size_before,
                "repo_size_after": repo_size_after,
                "semantic_candidates_scanned": semantic_checked,
                "processing_time_ms": f"{row_dt_ms:.6f}",
                "admitted_count": admitted_count,
            })

    t_read1 = time.perf_counter_ns()
    read_filter_ns = t_read1 - t_read0

    # --- Write repository snapshot ---
    t_write0 = time.perf_counter_ns()
    out_fields = fieldnames  # keep same schema
    with open(output_path, "w", newline="", encoding="utf-8") as f_out:
        writer = csv.DictWriter(f_out, fieldnames=out_fields)
        writer.writeheader()
        writer.writerows(accepted_rows)
    t_write1 = time.perf_counter_ns()
    write_ns = t_write1 - t_write0

    # --- Write trace (for plots) ---
    t_trace0 = time.perf_counter_ns()
    trace_fields = [
        "i", "policy_id", "decision", "reject_reason",
        "repo_size_before", "repo_size_after",
        "semantic_candidates_scanned",
        "processing_time_ms", "admitted_count",
    ]
    with open(trace_path, "w", newline="", encoding="utf-8") as f_trace:
        w = csv.DictWriter(f_trace, fieldnames=trace_fields)
        w.writeheader()
        w.writerows(trace_rows)
    t_trace1 = time.perf_counter_ns()
    trace_ns = t_trace1 - t_trace0

    # --- Report ---
    t1 = time.perf_counter_ns()
    total_ns = t1 - t0

    total_in = len(trace_rows)
    total_admitted = len(accepted_rows)

    # ms
    read_filter_ms = read_filter_ns / 1_000_000
    syntax_ms = t_syntax_ns / 1_000_000
    semantic_ms = t_semantic_ns / 1_000_000
    write_ms = write_ns / 1_000_000
    trace_ms = trace_ns / 1_000_000
    total_ms = total_ns / 1_000_000

    # amortized (µs)
    amort_per_input_us = (total_ns / max(1, total_in)) / 1_000
    amort_per_admitted_us = (total_ns / max(1, total_admitted)) / 1_000

    print("\n=== Proposed Architecture Policy Setup (Pre-Commit Validation) ===")
    print(f"Input policies                  : {total_in}")
    print(f"Admitted to CPR                 : {total_admitted}")
    print(f"Rejected (syntax)               : {rejected_syntax}")
    print(f"Rejected (conflict)             : {rejected_conflict}")
    print(f"Rejected (redundant)            : {rejected_redundant}")
    print("--- Timing ---")
    print(f"Read+filter time (ms)           : {read_filter_ms:.3f}")
    print(f"  Syntax checks total (ms)      : {syntax_ms:.3f}")
    print(f"  Semantic checks total (ms)    : {semantic_ms:.3f}")
    print(f"Write repo snapshot (ms)        : {write_ms:.3f}")
    print(f"Write trace (ms)                : {trace_ms:.3f}")
    print(f"Total setup time (ms)           : {total_ms:.3f}")
    print("--- Amortized ---")
    print(f"Per input policy (µs)           : {amort_per_input_us:.3f}")
    print(f"Per admitted policy (µs)        : {amort_per_admitted_us:.3f}")
    print(f"Trace file                      : {trace_path}")
    print(f"Repo snapshot                   : {output_path}")


# ----------------------------
# Run
# ----------------------------
if __name__ == "__main__":
    in_path = INPUT_FILE
    out_path = OUTPUT_FILE
    tr_path = TRACE_FILE

    if not Path(in_path).exists():
        raise FileNotFoundError(f"INPUT_FILE not found: {in_path}")

    policy_setup_proposed(in_path, out_path, tr_path)
