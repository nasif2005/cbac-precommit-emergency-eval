\# Section 6.2 — Runtime Decision Latency Evaluation



This directory contains the experimental artifacts used to evaluate \*\*runtime authorization latency\*\* under varying repository sizes and policy anomaly densities, as reported in \*\*Section 6.2\*\* of the paper.



The objective of this evaluation is to compare:

\- a \*\*standard XACML-style architecture\*\* relying on lazy runtime evaluation, and

\- the \*\*proposed CBAC architecture\*\*, in which semantic validation is performed at consent setup time,



with respect to \*\*per-request decision latency at the Policy Decision Point (PDP)\*\*.



---



\## Experimental Overview



For each experiment, a fixed workload of access requests is evaluated against a consent repository constructed with:

\- repository size \\(N \\in \\{10k, 20k, 50k, 100k\\}\\), and

\- policy anomaly density \\(P \\in \\{5\\%, 10\\%, 15\\%, 20\\%, 25\\%\\}\\).



For each \\((N, P)\\) pair, runtime authorization latency is measured for:

\- the \*\*standard baseline architecture\*\*, and

\- the \*\*proposed CBAC architecture\*\*.



The same request workload and PDP configuration are used across both architectures to ensure comparability.







