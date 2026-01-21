

Each subdirectory corresponds directly to a subsection of the evaluation.



---



\## Section 6.1 — Policy Setup Latency



\*\*Directory:\*\* `6.1-policy-setup-latency/`



This evaluation measures the cost of enforcing semantic correctness during \*\*consent setup\*\*.



It compares:

\- a standard baseline architecture that admits all syntactically valid consent directives, and

\- the proposed CBAC architecture that performs pre-commit semantic validation.



Artifacts include:

\- synthetic consent policy generation code,

\- setup-phase processing scripts for both architectures,

\- raw per-consent setup traces, and

\- aggregated mean setup latency results.



This section isolates \*\*setup-phase cost only\*\* and does not involve runtime authorization.



---



\## Section 6.2 — Runtime Decision Latency
https://drive.google.com/drive/folders/1YWKjlLo_hGvX46kZDDyUjXqbCPmo35QV?usp=sharing (complete files)


\*\*Directory:\*\* `6.2-runtime-decision-latency/`



This evaluation measures \*\*runtime authorization latency\*\* at the Policy Decision Point (PDP) under varying repository sizes and policy anomaly densities.



It compares:

\- a standard XACML-style architecture relying on lazy runtime evaluation, and

\- the proposed CBAC architecture, in which semantic validation is shifted to the setup phase.



Artifacts include:

\- policy dataset generation and setup scripts,

\- policy set export utilities,

\- Java-based batch PDP runner,

\- fixed request workloads (hit and near-miss requests),

\- PDP configurations and policy sets, and

\- raw per-request timing measurements.



Summary statistics reported in the paper are computed offline from the provided raw timing data.



---



\## Section 6.3 — Emergency Context-Aware Data Minimization



\*\*Directory:\*\* `6.3-emergency-data-minimization/`



This evaluation examines \*\*data minimization under emergency access\*\*.



It measures the extent to which emergency disclosures can be constrained to condition-relevant subsets of a patient’s longitudinal health record while preserving emergency access liveness.



Artifacts include:

\- synthetic longitudinal health record datasets,

\- emergency case definitions,

\- relevance models,

\- minimization evaluation code, and

\- raw and summarized minimization results.



This section is independent of Sections 6.1 and 6.2 and focuses exclusively on emergency disclosure behavior.



