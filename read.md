# CBAC Evaluation Artifacts

This repository contains the evaluation artifacts supporting the Consent-Based Access Control (CBAC) framework. Each subdirectory corresponds directly to a subsection of Section 6 of the thesis.

---

## Section 6.1 — Policy Setup Latency

**Directory:** `6.1-policy-setup-latency/`

This evaluation measures the cost of enforcing semantic correctness during **consent-policy setup**.

It compares:

* a standard baseline architecture that admits all syntactically valid consent directives; and
* the proposed CBAC architecture, which performs pre-commit semantic validation before admitting a directive.

The artifacts include:

* synthetic consent-policy generation code;
* setup-phase processing scripts for both architectures;
* raw per-consent setup-latency traces; and
* aggregated mean setup-latency results.

This evaluation isolates **setup-phase processing cost** and does not measure runtime authorization.

---

## Section 6.2 — Runtime Decision Latency

**Directory:** `6.2-runtime-decision-latency/`

**Complete evaluation artifacts:** [Google Drive folder](https://drive.google.com/drive/folders/1YWKjlLo_hGvX46kZDDyUjXqbCPmo35QV?usp=sharing)

This evaluation measures **runtime authorization latency** at the Policy Decision Point (PDP) under varying policy-repository sizes and anomaly densities.

It compares:

* a standard XACML-style architecture that relies on lazy runtime evaluation; and
* the proposed CBAC architecture, in which semantic validation and anomaly pruning are performed during the setup phase.

The artifacts include:

* policy-dataset generation and setup scripts;
* policy-set export utilities;
* a Java-based batch PDP runner;
* fixed request workloads containing hit and near-miss requests;
* PDP configurations and generated policy sets; and
* raw per-request timing measurements.

The summary statistics reported in the thesis are computed offline from the supplied raw timing measurements.

Because some generated policy sets and raw timing files are too large for the repository, the complete Section 6.2 artifact package is provided through the linked Google Drive folder.

---

## Section 6.3 — Emergency Context-Aware Data Minimization

**Directory:** `6.3-emergency-data-minimization/`

This evaluation examines **data minimization during emergency access**.

It measures the extent to which emergency disclosure can be restricted to condition-relevant subsets of a patient’s longitudinal health record while preserving emergency-access liveness.

The artifacts include:

* synthetic longitudinal health-record datasets;
* emergency-case definitions;
* clinically motivated relevance mappings;
* data-minimization evaluation code; and
* raw and summarized minimization results.

This evaluation is independent of Sections 6.1 and 6.2 and focuses exclusively on emergency-disclosure behavior.

---

## Evaluation Scope

All datasets used in these evaluations are synthetic. Consequently, the reported results characterize the supplied experimental configurations and should not be interpreted as evidence of clinical performance or as proof that the observed results generalize to real-world healthcare repositories.
