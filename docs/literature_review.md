# Literature Review: Quantum Software Testing, Mutation Analysis, Shot Budgets, and Noise

This literature review surveys verified foundational and empirical publications on quantum software testing, real-bug benchmarks, coverage criteria, mutation analysis, and platform reliability. Peer-reviewed publications and preprints are explicitly distinguished below, and no unverified indexing, venue ranking, or acceptance claims are made.

---

## 1. Verified References Summary

| # | Authors & Year | Title | Venue / Publication Type | Identifier |
|---|---|---|---|---|
| 1 | X. Wang, P. Arcaini, T. Yue, S. Ali (2021) | *Assessing the Effectiveness of Input and Output Coverage Criteria for Testing Quantum Programs* | **Peer-reviewed Conference:** 14th IEEE Conference on Software Testing, Verification and Validation (ICST 2021) | DOI: `10.1109/ICST49551.2021.00014` |
| 2 | E. Mendiluze, S. Ali, P. Arcaini, T. Yue (2021) | *Muskit: A Mutation Analysis Tool for Quantum Software Testing* | **Peer-reviewed Conference:** 36th IEEE/ACM International Conference on Automated Software Engineering (ASE 2021) | DOI: `10.1109/ASE51524.2021.9678563` |
| 3 | P. Zhao, J. Zhao, et al. (2021 / 2023) | *Bugs4Q: A Benchmark of Real Bugs for Quantum Programs* / *Bugs4Q: A Benchmark of Existing Bugs to Enable Controlled Testing and Debugging Studies for Quantum Programs* | **Peer-reviewed Conference & Journal:** ASE 2021 & *Journal of Systems and Software* (2023) | DOI: `10.1109/ASE51524.2021.9678908` / `10.1016/j.jss.2023.111805` |
| 4 | D. Fortunato, J. Campos, R. Abreu (2022) | *Mutation Testing of Quantum Programs: A Case Study With Qiskit* | **Peer-reviewed Journal:** *IEEE Transactions on Quantum Engineering*, Vol. 3, pp. 1–17 | DOI: `10.1109/TQE.2022.3195061` |
| 5 | S. Ali, T. Yue, R. Abreu (2022) | *When Software Engineering Meets Quantum Computing* | **Peer-reviewed Magazine:** *Communications of the ACM* | DOI: `10.1145/3512340` |
| 6 | M. Paltenghi, M. Pradel (2022) | *Bugs in Quantum Computing Platforms: An Empirical Study* | **Peer-reviewed Conference/Journal:** *Proceedings of the ACM on Programming Languages (PACMPL / OOPSLA)* | DOI: `10.1145/3527330` |
| 7 | M. Paltenghi, M. Pradel (2023) | *MorphQ: Metamorphic Testing of the Qiskit Quantum Computing Platform* | **Peer-reviewed Conference:** 45th IEEE/ACM International Conference on Software Engineering (ICSE 2023) | DOI: `10.1109/ICSE48619.2023.00202` |
| 8 | A. Miranskyy, J. Campos, A. Mjeda, L. Zhang, I. García Rodríguez de Guzmán (2025) | *On the Feasibility of Quantum Unit Testing* | **Preprint (Not peer-reviewed):** arXiv | `arXiv:2507.17235` |

---

## 2. Thematic Synthesis

### 2.1 Quantum Mutation Testing & Equivalence Challenges
Mendiluze et al. (ASE 2021) introduced **Muskit**, implementing gate-level mutation operators (`Add`, `Remove`, `Replace`) and selection criteria for Qiskit programs alongside Wrong Output Oracle (WOO) and Output Probability Oracle (OPO) statistical checks. Fortunato et al. (IEEE TQE 2022) extended classical mutation tooling into **QMutPy**, evaluating 24 Qiskit programs and demonstrating that weak assertions leave faults undetected. Both studies highlight two core gaps addressed in our framework:
1. Legacy gate-level generators can insert no-op/self-inverse operations or leave equivalent mutants unseparated in mutation score denominators.
2. As Qiskit evolved from `0.x` (`execute()`, `Aer`, `qiskit-aqua`, `qiskit-ignis`) to `2.x`, legacy mutation tools lost out-of-the-box compatibility without modern circuit adapters.

### 2.2 Coverage-Guided Quantum Testing (Quito)
Wang et al. (ICST 2021) formalized **Input Coverage (IC)**, **Output Coverage (OC)**, and **Input-Output Coverage (IOC)** in **Quito**, demonstrating how systematically exercising the input-output specification improves fault detection over ad-hoc test suites. However, the original `Simula-COMPLEX/quito` implementation relies on R via `rpy2` and Qiskit `0.x` APIs. Our framework adapts IC, OC, IOC, WOO, and OPO cleanly to modern Python/SciPy/Qiskit Aer `2.6.3` and quantifies the shot-cost vs. mutation-kill trade-off across 10 independent quantum algorithms.

### 2.3 Real-World Quantum Bugs & Ecosystem Drift
Zhao et al. (ASE 2021; JSS 2023) curated **Bugs4Q**, cataloging real-world Qiskit GitHub issues, StackOverflow defects, and StackExchange mistakes across crash exceptions, wrong outputs, transpiler passes, and measurement order bugs. Complementarily, Paltenghi and Pradel (OOPSLA 2022; ICSE 2023) studied bug taxonomies in quantum platforms and introduced **MorphQ** for metamorphic testing of Qiskit. A critical empirical challenge documented across quantum defect benchmarks is **version sensitivity**: historical bug scripts break when executed directly under newer Qiskit releases, motivating our `reproducibility/` isolated environment manager (`qiskit==0.45.3` alongside `qiskit==2.6.3`) and explicit compatibility logging.

### 2.4 Statistical Testing, Shot Cost, and Noise
Ali et al. (CACM 2022) and Miranskyy et al. (arXiv:2507.17235, **preprint**) emphasize that quantum software engineering requires probabilistic oracles, controlled Type I/II error rates, and careful cost accounting over measurement shots. When many mutants or test configurations are evaluated simultaneously, uncorrected hypothesis tests inflate family-wise false alarms—motivating our integration of Bonferroni, Holm-Bonferroni, and Benjamini-Hochberg adjustments, dual-constraint shot optimization ($\text{Detection} \ge 90\%, \text{FPR} \le 5\%$), and empirical evaluation of ML-assisted noise triage.
