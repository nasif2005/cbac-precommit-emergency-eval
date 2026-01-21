import json
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple


# ----------------------------
# Load helpers
# ----------------------------

def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


# ----------------------------
# EDCF core (scope + filtering)
# ----------------------------

def derive_scope_labels(
    active_emergency_states: List[str],
    relevance_model: Dict[str, Any],
) -> Set[str]:
    """
    Computes A*(So) = A_gamma(So) ∪ ⋃_{s∈So} Req(s)

    relevance_model.json format:
      - threshold_gamma
      - edges: { emergency_state, health_record_label, edge_weight }
      - required_labels: { state: [labels...] }
    """
    gamma = float(relevance_model["threshold_gamma"])
    So = set(active_emergency_states)

    # A_gamma(So): edges meeting threshold
    a_gamma: Set[str] = set()
    for e in relevance_model["edges"]:
        if e["emergency_state"] in So and float(e["edge_weight"]) >= gamma:
            a_gamma.add(e["health_record_label"])

    # Req union: Clinical Liveness Inclusion
    req_union: Set[str] = set()
    req_map = relevance_model.get("required_labels", {})
    for s in So:
        req_union.update(req_map.get(s, []))

    return a_gamma.union(req_union)


def disclose_records(records: List[Dict[str, Any]], derived_scope: Set[str]) -> List[Dict[str, Any]]:
    """
    D = { r ∈ R | label(r) ∩ A*(So) != ∅ }
    """
    disclosed = []
    for r in records:
        labels = set(r.get("health_record_labels", []))
        if labels.intersection(derived_scope):
            disclosed.append(r)
    return disclosed


# ----------------------------
# Minimization Ratio evaluation
# ----------------------------

def minimization_ratio_eval(
    record_dataset_path: Path,
    emergency_cases_path: Path,
    relevance_model_path: Path,
    output_dir: Path,
) -> None:
    record_dataset = load_json(record_dataset_path)
    emergency_cases = load_json(emergency_cases_path)
    relevance_model = load_json(relevance_model_path)

    records = record_dataset["records"]
    R_size = len(records)

    output_dir.mkdir(parents=True, exist_ok=True)

    # Results rows for CSV/paper table
    rows: List[Dict[str, Any]] = []

    # Detailed per-case JSONL output (includes scope + disclosed ids)
    jsonl_path = output_dir / "minimization_results_1000.jsonl"
    csv_path = output_dir / "minimization_results_1000.csv"

    with jsonl_path.open("w", encoding="utf-8") as jf:
        for case in emergency_cases:
            case_id = case["case_id"]
            So = case["active_emergency_states"]

            A_star = derive_scope_labels(So, relevance_model)
            disclosed = disclose_records(records, A_star)

            D_size = len(disclosed)
            disclosure_ratio = (D_size / R_size) if R_size else 0.0
            pruned_fraction = 1.0 - disclosure_ratio if R_size else 0.0

            # Standard BTG baseline: discloses everything
            btg_ratio = 1.0 if R_size else 0.0

            result = {
                "case_id": case_id,
                "active_emergency_states": So,
                "threshold_gamma": float(relevance_model["threshold_gamma"]),
                "R_size": R_size,
                "D_size": D_size,
                "disclosure_ratio": disclosure_ratio,
                "pruned_fraction": pruned_fraction,
                "btg_ratio": btg_ratio,
                "derived_scope_labels": sorted(list(A_star)),
                "disclosed_record_ids": [r["health_record_id"] for r in disclosed],
            }

            # write JSONL (one line per case)
            jf.write(json.dumps(result, ensure_ascii=False) + "\n")

            # row for CSV/paper table
            rows.append({
                "case_id": case_id,
                "active_emergency_states": "+".join(So),
                "|R|": R_size,
                "|D|": D_size,
                "DisclosureRatio(|D|/|R|)": round(disclosure_ratio, 4),
                "PrunedPercent": round(pruned_fraction * 100.0, 2),
                "BTG_Ratio": btg_ratio
            })

    # Write CSV
    # (manual CSV writing to avoid extra dependencies)
    headers = ["case_id", "active_emergency_states", "|R|", "|D|",
               "DisclosureRatio(|D|/|R|)", "PrunedPercent", "BTG_Ratio"]

    with csv_path.open("w", encoding="utf-8") as cf:
        cf.write(",".join(headers) + "\n")
        for r in rows:
            cf.write(",".join(str(r[h]) for h in headers) + "\n")

    # Print a nice console summary
    print("\n=== Minimization Ratio Results ===")
    print(f"Patient dataset: {record_dataset_path.name}   (|R|={R_size})")
    print(f"Relevance model: {relevance_model_path.name}  (gamma={relevance_model['threshold_gamma']})")
    print("")
    for r in rows:
        print(f"- {r['case_id']:>3}  states={r['active_emergency_states']:<28} "
              f"|D|={r['|D|']:<4} ratio={r['DisclosureRatio(|D|/|R|)']:<6} "
              f"pruned={r['PrunedPercent']}%  BTG=1.0")

    print("\nWrote:")
    print(f"- {csv_path}")
    print(f"- {jsonl_path}")


def main():
    # Assumes this script is in edcf/experiments/
    base = Path(__file__).resolve().parents[1]  # edcf/
    datasets_dir = base / "datasets"
    output_dir = base / "experiments" / "outputs"

    # Update these filenames if you store them differently
    record_dataset_path = datasets_dir / "synthetic_records_R1000.json"
    emergency_cases_path = datasets_dir / "emergency_cases.json"
    relevance_model_path = datasets_dir / "relevance_model.json"

    minimization_ratio_eval(
        record_dataset_path=record_dataset_path,
        emergency_cases_path=emergency_cases_path,
        relevance_model_path=relevance_model_path,
        output_dir=output_dir,
    )


if __name__ == "__main__":
    main()
