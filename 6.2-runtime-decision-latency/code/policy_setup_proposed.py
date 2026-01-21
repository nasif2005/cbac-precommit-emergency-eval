# policy_setup_proposed.py
# Reads synthetic_policies_dataset.csv (incoming policies),
# applies Pre-Commit Validation (reject conflicts + reject redundancies),
# and writes the stored repository snapshot to cpr_proposed.csv.

# policy_setup_proposed.py
# Reads synthetic_policies_dataset.csv (incoming policies),
# applies Pre-Commit Validation (reject conflicts + reject redundancies),
# and writes the stored repository snapshot to cpr_proposed.csv.
# Measures policy setup time (filtering + IO).

import csv
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

INPUT_FILE = r"C:\Users\nasif\OneDrive - INRS\new consent\doc set\synthetic_policies_dataset.csv"
OUTPUT_FILE = r"C:\Users\nasif\OneDrive - INRS\new consent\doc set\cpr_proposed.csv"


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


def is_syntactically_valid(row: dict) -> Tuple[bool, Optional[Policy]]:
    try:
        pid = (row.get("policy_id") or "").strip()
        grantee = (row.get("grantee") or "").strip()
        target = (row.get("target") or "").strip()
        effect = (row.get("effect") or "").strip()

        if not pid or not grantee or not target:
            return False, None
        if effect not in ("Permit", "Deny"):
            return False, None

        start = int(row["start_min"])
        end = int(row["end_min"])
        if start < 0 or end > 1440 or start >= end:
            return False, None

        label = (row.get("label") or "").strip()
        related = (row.get("related_policy_id") or "").strip() or None

        return True, Policy(pid, grantee, target, effect, start, end, label, related)
    except Exception:
        return False, None


def time_overlaps(a_start: int, a_end: int, b_start: int, b_end: int) -> bool:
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


def policy_setup_proposed(input_path: str, output_path: str) -> None:
    t0 = time.perf_counter_ns()

    accepted_rows: List[dict] = []
    accepted_policies: List[Policy] = []

    rejected_syntax = 0
    rejected_conflict = 0
    rejected_redundant = 0

    # Timing accumulators (ns)
    t_syntax_ns = 0
    t_semantic_ns = 0  # conflict+redundancy scan

    # --- Read + filter ---
    t_read0 = time.perf_counter_ns()
    with open(input_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        if not fieldnames:
            raise ValueError("Input CSV has no header/fieldnames.")

        for row in reader:
            ts0 = time.perf_counter_ns()
            ok, p = is_syntactically_valid(row)
            ts1 = time.perf_counter_ns()
            t_syntax_ns += (ts1 - ts0)

            if not ok or p is None:
                rejected_syntax += 1
                continue

            # Pre-Commit Validation: conflict & redundancy checks
            tv0 = time.perf_counter_ns()
            conflict_found = False
            redundant_found = False

            for q in accepted_policies:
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
                continue
            if redundant_found:
                rejected_redundant += 1
                continue

            accepted_policies.append(p)
            accepted_rows.append(row)
    t_read1 = time.perf_counter_ns()

    # --- Write CPR snapshot ---
    t_write0 = time.perf_counter_ns()
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(accepted_rows)
    t_write1 = time.perf_counter_ns()

    t1 = time.perf_counter_ns()

    total_in = len(accepted_rows) + rejected_syntax + rejected_conflict + rejected_redundant

    total_ms = (t1 - t0) / 1e6
    read_filter_ms = (t_read1 - t_read0) / 1e6
    write_ms = (t_write1 - t_write0) / 1e6
    syntax_ms = t_syntax_ns / 1e6
    semantic_ms = t_semantic_ns / 1e6

    amort_per_input_us = ((t1 - t0) / 1e3) / max(total_in, 1)
    amort_per_admitted_us = ((t1 - t0) / 1e3) / max(len(accepted_rows), 1)

    print("=== Proposed Architecture Policy Setup (Pre-Commit Validation) ===")
    print(f"Input policies                 : {total_in}")
    print(f"Admitted to CPR (proposed)     : {len(accepted_rows)}")
    print(f"Rejected (syntax)              : {rejected_syntax}")
    print(f"Rejected (conflict)            : {rejected_conflict}")
    print(f"Rejected (redundant duplicate) : {rejected_redundant}")
    print(f"Output CPR file                : {output_path}")
    print("--- Timing ---")
    print(f"Read+filter time (ms)          : {read_filter_ms:.3f}")
    print(f"  Syntax checks total (ms)     : {syntax_ms:.3f}")
    print(f"  Semantic checks total (ms)   : {semantic_ms:.3f}")
    print(f"Write time (ms)                : {write_ms:.3f}")
    print(f"Total setup time (ms)          : {total_ms:.3f}")
    print("--- Amortized ---")
    print(f"Per input policy (µs)          : {amort_per_input_us:.3f}")
    print(f"Per admitted policy (µs)       : {amort_per_admitted_us:.3f}")


if __name__ == "__main__":
    if not Path(INPUT_FILE).exists():
        raise FileNotFoundError(f"{INPUT_FILE} not found")

    policy_setup_proposed(INPUT_FILE, OUTPUT_FILE)
