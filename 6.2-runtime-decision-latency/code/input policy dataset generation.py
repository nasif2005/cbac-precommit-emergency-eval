# input policy dataset generation.py
# Baseline-friendly synthetic policy generator with controlled anomalies.
#
# Key changes to align Injected anomaly (%) with Observed rejection (%):
# 1) Generate CLEAN policies conflict-free by construction (no accidental overlaps).
# 2) Do NOT shuffle the final list. We emit [clean, conflict, redundant, invalid]
#    so injected anomalies are evaluated AFTER their base policies, avoiding
#    "clean rejected because conflict partner came first" amplification.

import csv
import random
from dataclasses import dataclass
from typing import List, Optional, Tuple, Dict

DAY_MINUTES = 24 * 60  # 1440


@dataclass(frozen=True)
class Policy:
    policy_id: int
    grantee: str
    target: str
    effect: str
    start_min: int
    end_min: int
    label: str
    related_policy_id: Optional[int] = None


class IdGen:
    def __init__(self, start: int = 1):
        self.cur = start

    def next(self) -> int:
        v = self.cur
        self.cur += 1
        return v


def make_grantees_targets(num_grantees: int, num_targets: int) -> Tuple[List[str], List[str]]:
    grantees = [f"HP{idx:02d}" for idx in range(1, num_grantees + 1)]
    targets = [f"T{idx:04d}" for idx in range(1, num_targets + 1)]
    return grantees, targets


def random_window(rng: random.Random, min_len: int, max_len: int) -> Tuple[int, int]:
    length = rng.randint(min_len, max_len)
    start = rng.randint(0, DAY_MINUTES - length)
    end = start + length
    return start, end


def generate_clean_policy_fixed_bucket(
    rng: random.Random,
    idgen: IdGen,
    grantee: str,
    target: str,
    p_permit: float,
    min_len: int,
    max_len: int
) -> Policy:
    pid = idgen.next()
    effect = "Permit" if rng.random() < p_permit else "Deny"
    s, e = random_window(rng, min_len, max_len)
    return Policy(pid, grantee, target, effect, s, e, "clean")


def generate_conflict_partner(rng: random.Random, idgen: IdGen, base: Policy) -> Policy:
    pid = idgen.next()
    # opposite effect, same bucket, overlapping window (use exact same window)
    eff = "Deny" if base.effect == "Permit" else "Permit"
    return Policy(pid, base.grantee, base.target, eff, base.start_min, base.end_min, "conflict", related_policy_id=base.policy_id)


def generate_redundant_duplicate(idgen: IdGen, base: Policy) -> Policy:
    pid = idgen.next()
    return Policy(pid, base.grantee, base.target, base.effect, base.start_min, base.end_min, "redundant", related_policy_id=base.policy_id)


def generate_invalid_policy(rng: random.Random, idgen: IdGen, grantees: List[str], targets: List[str]) -> Policy:
    pid = idgen.next()
    g = rng.choice(grantees)
    t = rng.choice(targets)
    eff = rng.choice(["Permit", "Deny"])
    # force invalid time: end < start
    s = rng.randint(1, 1000)
    e = rng.randint(0, s - 1)
    return Policy(pid, g, t, eff, s, e, "invalid")


def generate_dataset(
    N: int,
    p_conflict: float,
    p_redundant: float,
    p_invalid: float,
    seed: int,
    num_grantees: int,
    num_targets: int,
    min_len: int = 30,
    max_len: int = 6 * 60,
    p_permit: float = 0.5,
) -> List[Policy]:
    rng = random.Random(seed)
    idgen = IdGen(start=1)

    grantees, targets = make_grantees_targets(num_grantees, num_targets)

    n_conf = int(round(N * p_conflict))
    n_red = int(round(N * p_redundant))
    n_inv = int(round(N * p_invalid))
    n_clean = N - (n_conf + n_red + n_inv)
    if n_clean < 0:
        raise ValueError("p_conflict + p_redundant + p_invalid must be <= 1.0")

    # --- 1) Generate CLEAN pool conflict-free by construction ---
    # Strategy:
    # - Prefer unique (grantee, target) buckets without replacement (prevents accidental conflicts).
    # - If n_clean exceeds bucket capacity, we fall back to a per-bucket schedule that avoids conflicts:
    #   * Fix effect per bucket
    #   * Generate non-overlapping windows per bucket
    bucket_pairs = [(g, t) for g in grantees for t in targets]
    rng.shuffle(bucket_pairs)

    clean: List[Policy] = []
    per_bucket_next_start: Dict[Tuple[str, str], int] = {}
    per_bucket_effect: Dict[Tuple[str, str], str] = {}

    bucket_capacity = len(bucket_pairs)
    if n_clean <= bucket_capacity:
        # Perfect: one clean policy per bucket (no chance of clean-clean conflicts)
        for i in range(n_clean):
            g, t = bucket_pairs[i]
            clean.append(generate_clean_policy_fixed_bucket(rng, idgen, g, t, p_permit, min_len, max_len))
    else:
        # Larger-N mode (still conflict-free among CLEAN policies):
        # We allow multiple per bucket, but:
        # - same effect per bucket
        # - non-overlapping windows per bucket (sequential packing)
        # This prevents modality/time conflicts among clean policies in the same bucket.
        for i in range(n_clean):
            g, t = bucket_pairs[i % bucket_capacity]
            key = (g, t)
            if key not in per_bucket_effect:
                per_bucket_effect[key] = "Permit" if rng.random() < p_permit else "Deny"
                per_bucket_next_start[key] = 0

            pid = idgen.next()
            eff = per_bucket_effect[key]

            # create a non-overlapping window starting at the next available slot
            length = rng.randint(min_len, max_len)
            start = per_bucket_next_start[key]
            end = start + length
            if end > DAY_MINUTES:
                # wrap/reset packing if full day used; start again (still no overlap if we reset deterministically)
                start = 0
                end = length
                per_bucket_next_start[key] = end + 1
            else:
                per_bucket_next_start[key] = end + 1

            clean.append(Policy(pid, g, t, eff, start, end, "clean"))

    # --- 2) Inject conflicts (pairwise, no reuse of bases) ---
    conflict_bases = rng.sample(clean, k=min(n_conf, len(clean)))
    conflicts = [generate_conflict_partner(rng, idgen, b) for b in conflict_bases]

    # --- 3) Inject redundancies (duplicates, no reuse of bases, avoid overlap with conflict bases) ---
    conflict_base_ids = {b.policy_id for b in conflict_bases}
    remaining_for_dup = [p for p in clean if p.policy_id not in conflict_base_ids]
    dup_bases = rng.sample(remaining_for_dup, k=min(n_red, len(remaining_for_dup)))
    redundants = [generate_redundant_duplicate(idgen, b) for b in dup_bases]

    # --- 4) Inject invalids (optional) ---
    invalids = [generate_invalid_policy(rng, idgen, grantees, targets) for _ in range(n_inv)]

    # CRITICAL: Do NOT shuffle the full list.
    # We emit clean first, then anomalies, so the validator admits base policies before seeing their conflict/dup.
    policies = clean + conflicts + redundants + invalids
    return policies[:N]


def write_csv(policies: List[Policy], path: str) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["policy_id", "grantee", "target", "effect", "start_min", "end_min", "label", "related_policy_id"])
        for p in policies:
            w.writerow([p.policy_id, p.grantee, p.target, p.effect, p.start_min, p.end_min, p.label, p.related_policy_id])


def write_stats(policies: List[Policy], path: str) -> None:
    counts = {"clean": 0, "conflict": 0, "redundant": 0, "invalid": 0}
    for p in policies:
        counts[p.label] = counts.get(p.label, 0) + 1
    total = len(policies)
    injected = total - counts.get("clean", 0)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["label", "count"])
        for k in ["clean", "conflict", "redundant", "invalid"]:
            w.writerow([k, counts.get(k, 0)])
        w.writerow(["Injected anomaly rate", f"{injected}/{total} = {injected/total:.4f}"])


def assert_unique_ids(policies: List[Policy]) -> None:
    ids = [p.policy_id for p in policies]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate policy_id detected")


if __name__ == "__main__":
    # Example: 50k with 20% injected anomalies
    N = 50000
    p_conflict = 0.12
    p_redundant = 0.08
    p_invalid = 0.00
    seed = 42

    num_grantees = 100
    num_targets = 100

    policies = generate_dataset(
        N, p_conflict, p_redundant, p_invalid,
        seed=seed,
        num_grantees=num_grantees,
        num_targets=num_targets,
        min_len=30,
        max_len=6 * 60,
        p_permit=0.5
    )

    assert_unique_ids(policies)

    out = r"C:\Users\nasif\OneDrive - INRS\new consent\doc set\synthetic_policies_dataset.csv"
    stats_out = r"C:\Users\nasif\OneDrive - INRS\new consent\doc set\synthetic_policies_dataset_stats.csv"

    write_csv(policies, out)
    write_stats(policies, stats_out)

    print(f"Wrote {out} with {len(policies)} unique policies.")
    print(f"Wrote stats: {stats_out}")
