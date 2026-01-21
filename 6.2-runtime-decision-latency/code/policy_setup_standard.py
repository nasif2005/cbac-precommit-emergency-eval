# policy_setup_standard.py
# Sets up a standard CPR policy dataset from an input CSV file.

# policy_setup_standard.py
# Sets up a standard CPR policy dataset from an input CSV file.
# Measures policy setup time (filtering + IO).

import csv
import time
from pathlib import Path

INPUT_FILE = r"C:\Users\nasif\OneDrive - INRS\new consent\doc set\synthetic_policies_dataset.csv"
OUTPUT_FILE = r"C:\Users\nasif\OneDrive - INRS\new consent\doc set\cpr_standard.csv"


def is_syntactically_valid(row: dict) -> bool:
    """
    Baseline syntax / well-formedness check.
    Standard XACML-style admission:
    - policy must have grantee, target, effect
    - start_min < end_min
    No semantic checks (conflict/redundancy).
    """
    try:
        if not row.get("policy_id"):
            return False
        if not row.get("grantee"):
            return False
        if not row.get("target"):
            return False
        if row.get("effect") not in ("Permit", "Deny"):
            return False

        start = int(row["start_min"])
        end = int(row["end_min"])
        if start >= end:
            return False

        return True
    except Exception:
        return False


def policy_setup_standard(input_path: str, output_path: str) -> None:
    t0 = time.perf_counter_ns()

    admitted = []
    rejected = 0

    # --- Read + filter ---
    t_read0 = time.perf_counter_ns()
    with open(input_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        if not fieldnames:
            raise ValueError("Input CSV has no header/fieldnames.")

        for row in reader:
            if is_syntactically_valid(row):
                admitted.append(row)
            else:
                rejected += 1
    t_read1 = time.perf_counter_ns()

    # --- Write CPR snapshot ---
    t_write0 = time.perf_counter_ns()
    if not admitted:
        raise ValueError("No admitted policies; cannot write CPR with empty admitted set.")

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(admitted)
    t_write1 = time.perf_counter_ns()

    t1 = time.perf_counter_ns()

    total_in = len(admitted) + rejected
    total_ms = (t1 - t0) / 1e6
    read_filter_ms = (t_read1 - t_read0) / 1e6
    write_ms = (t_write1 - t_write0) / 1e6

    # Amortized costs
    amort_per_input_us = ((t1 - t0) / 1e3) / max(total_in, 1)
    amort_per_admitted_us = ((t1 - t0) / 1e3) / max(len(admitted), 1)

    print("=== Standard Architecture Policy Setup ===")
    print(f"Input policies           : {total_in}")
    print(f"Admitted to CPR          : {len(admitted)}")
    print(f"Rejected (syntax only)   : {rejected}")
    print(f"Output CPR file          : {output_path}")
    print("--- Timing ---")
    print(f"Read+filter time (ms)    : {read_filter_ms:.3f}")
    print(f"Write time (ms)          : {write_ms:.3f}")
    print(f"Total setup time (ms)    : {total_ms:.3f}")
    print("--- Amortized ---")
    print(f"Per input policy (µs)    : {amort_per_input_us:.3f}")
    print(f"Per admitted policy (µs) : {amort_per_admitted_us:.3f}")


if __name__ == "__main__":
    if not Path(INPUT_FILE).exists():
        raise FileNotFoundError(f"{INPUT_FILE} not found")

    policy_setup_standard(INPUT_FILE, OUTPUT_FILE)
