# export_policyset.py
# Export XACML PolicySet from CPR CSV file.
# CPR CSV columns:
# policy_id, grantee, target, effect, start_min, end_min, label
#
# UPDATE:
# - Export EVERYTHING that is present in the CPR CSV (no label-based filtering).
#   This makes the exported PolicySet match the "admitted to CPR" count.

import csv
from pathlib import Path
import xml.etree.ElementTree as ET

# =================================================
# XACML Namespace
# =================================================
XACML_NS = "urn:oasis:names:tc:xacml:3.0:core:schema:wd-17"
ET.register_namespace("", XACML_NS)

# =================================================
# Combining Algorithms (AuthzForce-compatible)
# =================================================
ALG_POLICY_DENY_OVERRIDES = (
    "urn:oasis:names:tc:xacml:3.0:policy-combining-algorithm:deny-overrides"
)

# IMPORTANT: AuthzForce expects the 1.0 URN here
ALG_RULE_FIRST_APPLICABLE = (
    "urn:oasis:names:tc:xacml:1.0:rule-combining-algorithm:first-applicable"
)

# =================================================
# XACML Function IDs
# =================================================
FN_STRING_EQUAL = "urn:oasis:names:tc:xacml:1.0:function:string-equal"
FN_INTEGER_GTE = "urn:oasis:names:tc:xacml:1.0:function:integer-greater-than-or-equal"
FN_INTEGER_LTE = "urn:oasis:names:tc:xacml:1.0:function:integer-less-than-or-equal"
FN_AND = "urn:oasis:names:tc:xacml:1.0:function:and"
FN_INT_ONE_AND_ONLY = "urn:oasis:names:tc:xacml:1.0:function:integer-one-and-only"

# =================================================
# XACML Categories
# =================================================
CAT_SUBJECT = "urn:oasis:names:tc:xacml:1.0:subject-category:access-subject"
CAT_RESOURCE = "urn:oasis:names:tc:xacml:3.0:attribute-category:resource"
CAT_ENV = "urn:oasis:names:tc:xacml:3.0:attribute-category:environment"

# =================================================
# Attribute IDs (must match request XML)
# =================================================
ATTR_SUBJECT_ID = "urn:oasis:names:tc:xacml:1.0:subject:subject-id"
ATTR_RESOURCE_ID = "urn:oasis:names:tc:xacml:1.0:resource:resource-id"
ATTR_TIME_MIN = "urn:example:env:time-minutes"

DT_STRING = "http://www.w3.org/2001/XMLSchema#string"
DT_INT = "http://www.w3.org/2001/XMLSchema#integer"

# =================================================
# XML Helpers
# =================================================
def _el(tag: str, **attrs) -> ET.Element:
    return ET.Element(f"{{{XACML_NS}}}{tag}", attrs)


def _subel(parent: ET.Element, tag: str, **attrs) -> ET.Element:
    child = _el(tag, **attrs)
    parent.append(child)
    return child

# =================================================
# Match helpers
# =================================================
def _match_string(attr_id: str, category: str, literal: str) -> ET.Element:
    m = _el("Match", MatchId=FN_STRING_EQUAL)
    av = _subel(m, "AttributeValue", DataType=DT_STRING)
    av.text = literal
    _subel(
        m,
        "AttributeDesignator",
        AttributeId=attr_id,
        Category=category,
        DataType=DT_STRING,
        MustBePresent="true",
    )
    return m


def _apply_int_one_and_only(attr_id: str, category: str) -> ET.Element:
    a = _el("Apply", FunctionId=FN_INT_ONE_AND_ONLY)
    _subel(
        a,
        "AttributeDesignator",
        AttributeId=attr_id,
        Category=category,
        DataType=DT_INT,
        MustBePresent="true",
    )
    return a


def _apply_now_gte(start_min: int) -> ET.Element:
    a = _el("Apply", FunctionId=FN_INTEGER_GTE)
    a.append(_apply_int_one_and_only(ATTR_TIME_MIN, CAT_ENV))
    av = _subel(a, "AttributeValue", DataType=DT_INT)
    av.text = str(start_min)
    return a


def _apply_now_lte(end_min: int) -> ET.Element:
    a = _el("Apply", FunctionId=FN_INTEGER_LTE)
    a.append(_apply_int_one_and_only(ATTR_TIME_MIN, CAT_ENV))
    av = _subel(a, "AttributeValue", DataType=DT_INT)
    av.text = str(end_min)
    return a


def _condition_time_window(start_min: int, end_min: int) -> ET.Element:
    cond = _el("Condition")
    a_and = _subel(cond, "Apply", FunctionId=FN_AND)
    a_and.append(_apply_now_gte(start_min))
    a_and.append(_apply_now_lte(end_min))
    return cond

# =================================================
# PolicySet Export
# =================================================
def export_policyset(cpr_csv: str, out_xml: str, policyset_id: str) -> None:
    cpr_csv_p = Path(cpr_csv)
    out_xml_p = Path(out_xml)
    out_xml_p.parent.mkdir(parents=True, exist_ok=True)

    ps = _el(
        "PolicySet",
        PolicySetId=policyset_id,
        Version="1.0",
        PolicyCombiningAlgId=ALG_POLICY_DENY_OVERRIDES,
    )

    _subel(ps, "Description").text = f"Exported from {cpr_csv_p.name}"
    _subel(ps, "Target")  # empty PolicySet target

    count_total_rows = 0
    count_exported = 0
    count_skipped = 0

    with cpr_csv_p.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            count_total_rows += 1

            # Export everything present in CPR.
            # If a row is malformed/missing required fields, skip it safely.
            try:
                pid = (row.get("policy_id") or "").strip()
                grantee = (row.get("grantee") or "").strip()
                target = (row.get("target") or "").strip()
                effect_raw = (row.get("effect") or "").strip()
                start_min_raw = row.get("start_min")
                end_min_raw = row.get("end_min")
            except Exception:
                count_skipped += 1
                continue

            if not pid or not grantee or not target or not effect_raw:
                count_skipped += 1
                continue

            try:
                start_min = int(start_min_raw)
                end_min = int(end_min_raw)
            except Exception:
                count_skipped += 1
                continue

            effect = effect_raw.capitalize()

            pol = _subel(
                ps,
                "Policy",
                PolicyId=f"policy:{pid}",
                Version="1.0",
                RuleCombiningAlgId=ALG_RULE_FIRST_APPLICABLE,
            )

            # Policy Target
            p_target = _subel(pol, "Target")
            anyof = _subel(p_target, "AnyOf")
            allof = _subel(anyof, "AllOf")
            allof.append(_match_string(ATTR_SUBJECT_ID, CAT_SUBJECT, grantee))
            allof.append(_match_string(ATTR_RESOURCE_ID, CAT_RESOURCE, target))

            rule = _subel(
                pol,
                "Rule",
                RuleId=f"rule:{pid}",
                Effect=("Permit" if effect == "Permit" else "Deny"),
            )

            _subel(rule, "Target")
            rule.append(_condition_time_window(start_min, end_min))

            count_exported += 1

    ET.ElementTree(ps).write(out_xml_p, encoding="utf-8", xml_declaration=True)

    print("=== Export PolicySet ===")
    print(f"Input CPR        : {cpr_csv_p}")
    print(f"Rows in CPR CSV  : {count_total_rows}")
    print(f"Policies exported: {count_exported}")
    if count_skipped:
        print(f"Rows skipped     : {count_skipped} (missing/invalid fields)")
    print(f"Output           : {out_xml_p}")

# =================================================
# Entrypoint
# =================================================
if __name__ == "__main__":
    export_policyset(
        cpr_csv=r"C:\Users\nasif\OneDrive - INRS\new consent\doc set\cpr_standard.csv",
        out_xml=r"C:\Users\nasif\OneDrive - INRS\new consent\doc set\policies_standard\root-policyset.xml",
        policyset_id="policyset:standard",
    )

    export_policyset(
        cpr_csv=r"C:\Users\nasif\OneDrive - INRS\new consent\doc set\cpr_proposed.csv",
        out_xml=r"C:\Users\nasif\OneDrive - INRS\new consent\doc set\policies_proposed\root-policyset.xml",
        policyset_id="policyset:proposed",
    )
