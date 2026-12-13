# Presentation Slides: Testing Quantum Programs Under Shot Budgets and Noise

---

## Slide 1: Title & Research Objective
**Testing Quantum Programs: Mutation Analysis, Coverage Criteria, Shot Budgets, and ML Noise Filtering in Qiskit Aer**
- **Problem:** Quantum programs yield stochastic outputs affected by finite shot variance ($1/\sqrt{N}$) and hardware noise (depolarizing, $T_1$, $T_2$, readout).
- **Platform:** End-to-end Python `3.11.9` + Qiskit `2.6.3` + Qiskit Aer `0.18.4` + SQLite + 11-page Streamlit workbench.
- **Reproducibility:** Seeded SHA-256 RNG derivation, isolated historical `qiskit==0.45.3` venv, and JSON experiment manifests.

---

## Slide 2: System Architecture
- **Circuits & Benchmarks:** 3 core circuits + **20 real Bugs4Q bugs** + **10 student quantum algorithms**.
- **Mutation Engine:** 6 gate/parameter/CNOT operators + `MuskitAdapter` (`Add`, `Remove`, `Replace`) + `Statevector`/20k-shot equivalence checking.
- **Test & Coverage:** Quito-style `IC`, `OC`, `IOC` + WOO/OPO + Pearson $\chi^2$, Monte Carlo TVD fallback, and Bonferroni/Holm/BH corrections.
- **Shot & Noise Analytics:** 9 shot budgets `[100..20000]`, 4 physical noise channels, dual-threshold CI optimizer, and 3 scikit-learn noise classifiers.

---

## Slide 3: Real-Bug Benchmark (`Bugs4Q`) & Student Algorithms
- **Bugs4Q (`n=20` real Qiskit issues) across `qiskit==2.6.3` & isolated `qiskit==0.45.3`:**
  - **13 / 20 Reproduced** (5 in modern `2.6.3`, 8 in historical `0.45.3`).
  - **4 / 20 Compatibility Errors** explicitly logged (missing snippet imports, removed `qiskit.tools` / `Aer` mismatches).
  - **3 / 20 Not Reproduced** (historical behavior already patched or silent exit `0`).
- **10 Student Programs:** All 10 passed ideal statistical oracle verification (`oracle_passed=True`); baseline mutation scores spanned `60.0%` (`deutsch_jozsa`) to `100.0%` (7 programs).

---

## Slide 4: Gate Inversion Fix & Muskit Comparison
- **Root Cause Fixed:** `gate_inversion` previously fell back to self-inverse `H`/`CX` gates and `MutantGenerator` bypassed unchanged-circuit checks, yielding `0%` bars; now supports `S<->Sdg`, `T<->Tdg`, `RX/RY/RZ/P(theta)->(-theta)`, rejects unchanged circuits, and labels non-eligible operators as `N/A`.
- **Empirical Result (`shots=1000`, `seed=42`):** `bell_state` (`100%`), `ghz_state` (`100%`), and `quantum_teleportation` (`X`-basis, `100%`, including `1/1` `gate_inversion` killed).
- **Muskit Comparison:** Legacy `Muskit` (Python `3.8.10` / `qiskit==0.26.2`) cannot run natively in `2.6.3`; via adapter, unseparated equivalent mutants deflated Muskit's raw scores (`83.33%` Bell, `91.67%` GHZ/Teleportation vs. `100.0%` equivalence-adjusted).

---

## Slide 5: Quito-Style Coverage Testing Across 10 Programs
- Adapted `Simula-COMPLEX/quito` (`IC`, `OC`, `IOC`, `WOO`, `OPO`) natively to Python/SciPy without R/`rpy2`.
- **Observed Trade-Off (`results/coverage_results.csv`, `n=10` programs):**
  - `Baseline_Single`: `1,000` mean shots $\to$ **`94.51%`** mutation score (`IC=0.245`, `OC=0.517`).
  - `Quito_OC`: `2,300` mean shots $\to$ **`95.45%`** mutation score (`OC=1.000`).
  - `Quito_IC` & `Quito_IOC`: `4,100` mean shots $\to$ **`100.00%`** mutation score (`IC=OC=IOC=1.000`).

---

## Slide 6: Extended Shot Budgets & Dual-Threshold Optimizer
- Evaluated **`[100, 250, 500, 1000, 2000, 5000, 10000, 15000, 20000]`** shots (`5` trials/circuit) enforcing **Detection $\ge 90\%$ AND FPR $\le 5\%$**:
  - `bell_state`: **250 shots** (`Detection=1.0000`, `FPR=0.0400`).
  - `ghz_state`: **250 shots** (`Detection=1.0000`, `FPR=0.0500`).
  - `quantum_teleportation`: **10,000 shots** (`Detection=1.0000`, `FPR=0.0000`; `<90%` detection at `<=5000` shots).
- **Honest CI-Bound Finding:** With `5` trials (`20–25` controls), Wilson 95% upper FPR CI (`0.133–0.195`) exceeds `5%`, so strict CI-bound satisfaction honestly reports `target_met=False` until larger control sample sizes are used.

---

## Slide 7: Quantum Noise Sensitivity (Qiskit Aer)
- **Depolarizing ($0.001 \to 0.100$):** Detection accuracy dropped `0.9573` $\to$ `0.8291`; mutation score fell `93.83%` $\to$ `90.12%`; FPR climbed `0.0000` $\to$ `0.2667` (noise-induced divergence on equivalent extra-gate mutants).
- **Readout Error ($0.001 \to 0.100$):** Accuracy fell `0.9487` $\to$ `0.9060`; FNR rose `0.0741` $\to$ `0.1003`.
- **Amplitude Damping ($0.001 \to 0.100$):** Accuracy fell `0.9402` $\to$ `0.8718`; FPR rose `0.0278` $\to$ `0.1889`.
- **Phase Damping:** $Z$-basis observables remained invariant (`92.59%` score, `0.9402` accuracy).

---

## Slide 8: ML-Assisted Noise Filtering vs. Statistical Oracle
- Trained on 4 regimes (`clean`, `noisy_clean`, `faulty_ideal`, `faulty_noisy`) with strict `GroupShuffleSplit` (`0` mutant/control leakage; `n=177` test samples).
- **Results (`results/ml_filter_results.csv`):**
  - `Statistical_Oracle_Baseline`: `F1=0.7650`, `Detection=0.7685`, **`FPR=0.3768`** (`0.4333` noisy).
  - `LogisticRegression`: **`F1=0.8866`**, **`Detection=0.7963`**, **`FPR=0.0000`**, `Noise Acc=0.8362` (`0.9600` noisy).
  - **Negative Result (`RandomForest` & `GradientBoosting`):** Lower detection (`0.7407` overall, `0.7111` noisy) than the statistical oracle and 250x–720x higher inference overhead.
- **Safety Principle:** Oracle anomalies flagged as likely noise remain surfaced as `LIKELY_NOISE_REVIEW`—never silently discarded.

---

## Slide 9: Conclusions, Limitations & Future Work
- **Key Contributions:** Unified Qiskit `2.x` research workbench uniting real Bugs4Q defects, 10 student algorithms, 6 mutation operators, Muskit/Quito comparisons, multiple-testing corrections, dual-threshold shot optimization, noise experiments, and transparent ML noise triage.
- **Limitations:** Python `3.11` prevents running legacy `0.5–0.19` Qiskit bugs natively without older Python `3.8` containers; strict FPR upper-CI bounds need $\ge 72$ zero-FP controls.
- **Future Work:** Hardware-calibrated `FakeBackend` noise maps, QAOA/VQE benchmarks at 6–12 qubits, and symbolic ZX-calculus equivalence pruning.
