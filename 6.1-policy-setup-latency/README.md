\# Section 6.1 — Consent Policy Setup Latency Evaluation



This directory contains the experimental artifacts used to evaluate \*\*consent policy setup latency\*\* under repository growth and controlled policy anomaly injection, as reported in \*\*Section 6.1\*\* of the paper.



The objective of this evaluation is to quantify the cost of enforcing semantic correctness at consent setup time and to compare:

\- a \*\*standard baseline architecture\*\*, in which all syntactically valid consent directives are admitted (lazy evaluation), and

\- the \*\*proposed CBAC architecture\*\*, in which consent directives are validated and filtered at setup time using pre-commit semantic checks.



---



\## Experimental Overview



Synthetic consent policy datasets are generated with controlled proportions of anomalous directives, including:

\- modality conflicts, and

\- redundant consent directives.



For each repository size, the setup phase processes all draft consent directives and produces:

\- an admitted consent repository, and

\- a trace of per-policy setup processing times.



The evaluation measures \*\*mean setup latency per consent directive\*\* as the repository size grows.





