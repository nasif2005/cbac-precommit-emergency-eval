\## 6.3 Emergency Context-Aware Data Minimization Evaluation



This experiment evaluates the effectiveness of the proposed emergency

context-aware data minimization mechanism in reducing unnecessary

disclosure of patient records during break-the-glass scenarios.



\### Datasets

\- `synthetic\_records\_R\*.json`: Synthetic longitudinal patient records

\- `relevance\_model.json`: Attribute relevance weights

\- `emergency\_cases.json`: Emergency condition definitions



\### Methodology

For each emergency case, the evaluator:

1\. Loads the full patient record R

2\. Applies the relevance model under the emergency condition

3\. Derives the minimal disclosure set D

4\. Computes the minimization ratio |D| / |R|



\### Execution

```bash

python minimization\_ratio\_eval.py \\

&nbsp; --records datasets/synthetic\_records\_R1000.json \\

&nbsp; --emergencies datasets/emergency\_cases.json \\

&nbsp; --relevance datasets/relevance\_model.json \\

&nbsp; --output results/



