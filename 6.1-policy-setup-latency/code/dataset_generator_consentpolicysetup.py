# dataset_generator_consentpolicysetup.py
# ------------------------------------------------------------
# Fresh (overwrite) generator for Consent Policy Setup traces (CBAC pre-commit)
#
# ALWAYS regenerates (overwrites) BOTH datasets at the MAX scale (100k) on every run:
#   1) health_record_metadata_E100000.csv   (100k episodes / targets)
#   2) draft_consents_N100000.csv           (100k draft consent directives)
#
# IMPORTANT UPDATE:
#   - The 100k draft stream is deterministically SHUFFLED (fixed seed) so that
#     each prefix (25k/50k/75k/100k) has approximately the same anomaly density.
#     This removes the "clean-prefix then bad-tail" artifact and reduces plateau effects.
#
# Then produces prefix setup-traces (same 100k stream, sliced by prefix length):
#   - consent_setup_trace_25000.csv
#   - consent_setup_trace_50000.csv
#   - consent_setup_trace_75000.csv
#   - consent_setup_trace_100000.csv
#
# Folder: C:\Users\nasif\Desktop\simulator
# ------------------------------------------------------------

import csv
import random
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

DAY_MINUTES = 1440

# ----------------------------
# Configuration
# ----------------------------
BASE_DIR = Path(r"C:\Users\nasif\Desktop\simulator")

METADATA_CSV = BASE_DIR / "health_record_metadata_E100000.csv"
DRAFT_100K_CSV = BASE_DIR / "draft_consents_N100000.csv"

TRACE_25K = BASE_DIR / "consent_setup_trace_25000.csv"
TRACE_50K = BASE_DIR / "consent_setup_trace_50000.csv"
TRACE_75K = BASE_DIR / "consent_setup_trace_75000.csv"
TRACE_100K = BASE_DIR / "consent_setup_trace_100000.csv"

PREFIX_SIZES = [25_000, 50_000, 75_000, 100_000]

# Dataset parameters
E_EPISODES = 100_000
NUM_PATIENTS = 20_000
NUM_AUTHORS = 2_000

N_DRAFT = 100_000
NUM_GRANTEES = 2_000

SEED = 42
P_CONFLICT = 0.10
P_REDUNDANT = 0.10
P_INVALID = 0.00
P_PERMIT = 0.50


# ----------------------------
# Fresh metadata generator (100k)
# ----------------------------
def generate_health_record_metadata(
    out_csv: Path,
    num_episodes: int,
    num_patients: int,
    num_authors: int,
    seed: int,
) -> None:
    rng = random.Random(seed)
    out_csv.parent.mkdir(parents=True, exist_ok=True)

    patients = [f"P{idx:05d}" for idx in range(1, num_patients + 1)]
    authors = [f"HP{idx:04d}" for idx in range(1, num_authors + 1)]

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["episode_id", "patient_id", "author_id", "target"])
        w.writeheader()
        for i in range(1, num_episodes + 1):
            w.writerow({
                "episode_id": f"E{i:06d}",
                "patient_id": rng.choice(patients),
                "author_id": rng.choice(authors),
                "target": f"T{i:06d}",
            })

    print(f"[OK] Wrote fresh metadata: {out_csv} (episodes={num_episodes})")


def load_targets_from_metadata(metadata_csv: Path) -> List[str]:
    if not metadata_csv.exists():
        raise FileNotFoundError(f"Metadata CSV not found: {metadata_csv}")

    targets: List[str] = []
    with open(metadata_csv, newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        if not r.fieldnames or "target" not in r.fieldnames:
            raise ValueError(f"Metadata CSV must contain a 'target' column: {metadata_csv}")
        for row in r:
            t = (row.get("target") or "").strip()
            if t:
                targets.append(t)

    if not targets:
        raise ValueError(f"No targets found in metadata CSV: {metadata_csv}")
    return targets


# ----------------------------
# Fresh + SHUFFLED draft stream generator (100k)
# ----------------------------
def _random_window(rng: random.Random, min_len: int = 30, max_len: int = 360) -> Tuple[int, int]:
    length = rng.randint(min_len, max_len)
    start = rng.randint(0, DAY_MINUTES - length)
    return start, start + length


def generate_draft_consents_100k(
    metadata_csv: Path,
    out_csv: Path,
    N: int,
    seed: int,
    p_conflict: float,
    p_redundant: float,
    p_invalid: float,
    p_permit: float,
    num_grantees: int,
) -> None:
    rng = random.Random(seed)
    targets = load_targets_from_metadata(metadata_csv)
    grantees = [f"HP{idx:04d}" for idx in range(1, num_grantees + 1)]

    n_conf = int(round(N * p_conflict))
    n_red = int(round(N * p_redundant))
    n_inv = int(round(N * p_invalid))
    n_clean = N - (n_conf + n_red + n_inv)
    if n_clean < 0:
        raise ValueError("p_conflict + p_redundant + p_invalid must be <= 1.0")

    pid = 1

    # Clean policies
    clean = []
    for _ in range(n_clean):
        gr = rng.choice(grantees)
        tg = rng.choice(targets)
        eff = "Permit" if rng.random() < p_permit else "Deny"
        s, e = _random_window(rng)
        clean.append((pid, gr, tg, eff, s, e, "clean", ""))
        pid += 1

    # Conflicts (opposite effect; same grantee+target; same window)
    conflict_bases = rng.sample(clean, k=min(n_conf, len(clean)))
    conflicts = []
    for base in conflict_bases:
        base_pid, gr, tg, eff, s, e, _, _ = base
        opp = "Deny" if eff == "Permit" else "Permit"
        conflicts.append((pid, gr, tg, opp, s, e, "conflict", str(base_pid)))
        pid += 1

    # Redundancies (exact duplicates; avoid reusing conflict bases)
    conflict_base_ids = {b[0] for b in conflict_bases}
    remaining = [p for p in clean if p[0] not in conflict_base_ids]
    dup_bases = rng.sample(remaining, k=min(n_red, len(remaining)))
    redundants = []
    for base in dup_bases:
        base_pid, gr, tg, eff, s, e, _, _ = base
        redundants.append((pid, gr, tg, eff, s, e, "redundant", str(base_pid)))
        pid += 1

    # Invalids (end < start) – optional
    invalids = []
    for _ in range(n_inv):
        gr = rng.choice(grantees)
        tg = rng.choice(targets)
        eff = rng.choice(["Permit", "Deny"])
        s = rng.randint(1, 1000)
        e = rng.randint(0, s - 1)
        invalids.append((pid, gr, tg, eff, s, e, "invalid", ""))
        pid += 1

    # Combine then deterministically shuffle so prefixes have stable anomaly ratios
    rows = clean + conflicts + redundants + invalids
    rows = rows[:N]
    rng.shuffle(rows)

    # OPTIONAL but recommended: renumber policy_id after shuffle for neatness
    rows_renumbered = []
    for new_id, row in enumerate(rows, start=1):
        old_id, gr, tg, eff, s, e, label, rel = row
        rows_renumbered.append((new_id, gr, tg, eff, s, e, label, rel))
    rows = rows_renumbered

    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["policy_id", "grantee", "target", "effect", "start_min", "end_min", "label", "related_policy_id"])
        w.writerows(rows)

    print(f"[OK] Wrote fresh SHUFFLED draft stream: {out_csv} (N={len(rows)})")


# ----------------------------
# Proposed setup-time validator (instrumented)
# ----------------------------
@dataclass(frozen=True)
class Policy:
    policy_id: str
    grantee: str
    target: str
    effect: str
    start_min: int
    end_min: int


def syntactic_validate(row: Dict[str, str]) -> Tuple[bool, Optional[Policy], str]:
    try:
        pid = (row.get("policy_id") or "").strip()
        gr = (row.get("grantee") or "").strip()
        tg = (row.get("target") or "").strip()
        eff = (row.get("effect") or "").strip()
        if not pid or not gr or not tg:
            return False, None, "invalid_missing_fields"
        if eff not in ("Permit", "Deny"):
            return False, None, "invalid_effect"
        s = int(row.get("start_min"))
        e = int(row.get("end_min"))
        if s < 0 or e > DAY_MINUTES or s >= e:
            return False, None, "invalid_time"
        return True, Policy(pid, gr, tg, eff, s, e), "ok"
    except Exception:
        return False, None, "invalid_parse"


def overlaps(a_s: int, a_e: int, b_s: int, b_e: int) -> bool:
    return max(a_s, b_s) < min(a_e, b_e)


def is_conflict(p: Policy, q: Policy) -> bool:
    return (
        p.grantee == q.grantee
        and p.target == q.target
        and overlaps(p.start_min, p.end_min, q.start_min, q.end_min)
        and p.effect != q.effect
    )


def is_redundant(p: Policy, q: Policy) -> bool:
    return (
        p.grantee == q.grantee
        and p.target == q.target
        and p.effect == q.effect
        and p.start_min == q.start_min
        and p.end_min == q.end_min
    )


def run_setup_prefix_trace(draft_csv: Path, max_rows: int, trace_out: Path) -> None:
    accepted: List[Policy] = []
    trace_rows: List[dict] = []
    admitted_count = 0

    rej_syntax = rej_conf = rej_red = 0

    with open(draft_csv, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)

        i = 0
        for row in reader:
            i += 1
            if i > max_rows:
                break

            repo_before = len(accepted)
            row_t0 = time.perf_counter_ns()

            ok, p, reason = syntactic_validate(row)
            decision = "admitted"
            reject_reason = ""
            scanned = 0

            if not ok or p is None:
                decision = "rejected"
                reject_reason = reason
                rej_syntax += 1
            else:
                conflict_found = False
                redundant_found = False
                for q in accepted:
                    scanned += 1
                    if is_conflict(p, q):
                        conflict_found = True
                        break
                    if is_redundant(p, q):
                        redundant_found = True
                        break

                if conflict_found:
                    decision = "rejected"
                    reject_reason = "rejected_conflict"
                    rej_conf += 1
                elif redundant_found:
                    decision = "rejected"
                    reject_reason = "rejected_redundant"
                    rej_red += 1
                else:
                    accepted.append(p)
                    admitted_count += 1

            row_t1 = time.perf_counter_ns()
            dt_ms = (row_t1 - row_t0) / 1_000_000.0

            trace_rows.append({
                "i": i,
                "policy_id": (row.get("policy_id") or "").strip(),
                "decision": decision,
                "reject_reason": reject_reason,
                "repo_size_before": repo_before,
                "repo_size_after": len(accepted),
                "semantic_candidates_scanned": scanned,
                "processing_time_ms": f"{dt_ms:.6f}",
                "admitted_count": admitted_count,
            })

    trace_out.parent.mkdir(parents=True, exist_ok=True)
    with open(trace_out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "i", "policy_id", "decision", "reject_reason",
                "repo_size_before", "repo_size_after",
                "semantic_candidates_scanned",
                "processing_time_ms", "admitted_count",
            ],
        )
        w.writeheader()
        w.writerows(trace_rows)

    mean_ms = sum(float(r["processing_time_ms"]) for r in trace_rows) / max(1, len(trace_rows))
    sum_ms = sum(float(r["processing_time_ms"]) for r in trace_rows)

    print(f"\n=== Trace written (prefix={max_rows}) ===")
    print(f"Input processed         : {len(trace_rows)}")
    print(f"Admitted                : {admitted_count}")
    print(f"Rejected conflict       : {rej_conf}")
    print(f"Rejected redundant      : {rej_red}")
    print(f"Rejected syntax         : {rej_syntax}")
    print(f"Mean per-consent (ms)   : {mean_ms:.6f}")
    print(f"Sum per-consent (ms)    : {sum_ms:.3f}")
    print(f"Trace file              : {trace_out}")


# ----------------------------
# Main
# ----------------------------
if __name__ == "__main__":
    print(f"[INFO] BASE_DIR: {BASE_DIR}")

    # 1) ALWAYS regenerate metadata (100k episodes)
    print("[INFO] Generating fresh health record metadata (E=100000)...")
    generate_health_record_metadata(
        out_csv=METADATA_CSV,
        num_episodes=E_EPISODES,
        num_patients=NUM_PATIENTS,
        num_authors=NUM_AUTHORS,
        seed=SEED,
    )

    # 2) ALWAYS regenerate 100k draft consent stream (SHUFFLED)
    print("[INFO] Generating fresh SHUFFLED draft consent stream (N=100000)...")
    generate_draft_consents_100k(
        metadata_csv=METADATA_CSV,
        out_csv=DRAFT_100K_CSV,
        N=N_DRAFT,
        seed=SEED,
        p_conflict=P_CONFLICT,
        p_redundant=P_REDUNDANT,
        p_invalid=P_INVALID,
        p_permit=P_PERMIT,
        num_grantees=NUM_GRANTEES,
    )

    # 3) Generate traces for prefixes
    out_map = {
        25_000: TRACE_25K,
        50_000: TRACE_50K,
        75_000: TRACE_75K,
        100_000: TRACE_100K,
    }

    for k in PREFIX_SIZES:
        run_setup_prefix_trace(
            draft_csv=DRAFT_100K_CSV,
            max_rows=k,
            trace_out=out_map[k],
        )

    print("\n[DONE] All consent setup trace datasets generated.")
