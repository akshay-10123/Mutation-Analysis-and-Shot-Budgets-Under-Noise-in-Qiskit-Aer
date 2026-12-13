# Technical Report: Reproducible Mutation Analysis, Coverage Testing, Shot Budgets, and ML-Assisted Noise Filtering for Quantum Programs in Qiskit Aer

**Authoring Environment:** Python 3.11.9 | Qiskit 2.6.3 | Qiskit Aer 0.18.4 | Historical Isolated Env: Qiskit 0.45.3 (Aer 0.13.3) | Windows 10 (x86_64)  
**Seed Policy:** Deterministic seed derivation (`base_seed=42`) via SHA-256 (`reproducibility/random_seed_manager.py`)

---

## Abstract

Testing quantum programs requires statistical reasoning over stochastic bitstring measurements, finite measurement shot budgets, and hardware noise channels. This technical report presents an integrated, benchmark-driven quantum software testing framework built on Qiskit Aer (`2.6.3` / `0.18.4`). We evaluate (1) six quantum mutation operators including non-self-inverse gate inversion (`S<->Sdg`, `T<->Tdg`, `RX/RY/RZ/P(theta)->(-theta)`), (2) 20 real-world defect pairs from `Z-928/Bugs4Q` executed across modern and isolated historical (`qiskit==0.45.3`) environments alongside 10 independent quantum algorithm programs, (3) empirical comparison against `Simula-COMPLEX/muskit` and `Simula-COMPLEX/quito` coverage criteria (`IC`, `OC`, `IOC`), (4) multiple-testing statistical correction (Bonferroni, Holm-Bonferroni, Benjamini-Hochberg) and dual-threshold shot optimization ($\text{Detection Rate} \ge 90\%$ and $\text{FPR} \le 5\%$) across `[100..20000]` shots, and (5) leakage-free ML noise classification (`LogisticRegression`, `RandomForest`, `GradientBoosting`). All findings reported here come directly from executed Qiskit Aer runs and subprocess reproductions.

---

## 1. Introduction & Research Questions

Unlike classical programs, quantum circuits output samples from $|\psi\rangle$ under Born's rule. Consequently, testing faces both **sampling variance** (scaling as $1/\sqrt{N}$ with shot budget $N$) and **hardware decoherence/readout errors** (depolarizing, $T_1$ amplitude damping, $T_2$ phase damping, and SPAM readout bit-flips). This work investigates five concrete research questions:

1. **RQ1 (Mutation Operators & Equivalence):** Which mutation operators are most effective, how should self-inverse gates be handled under `gate_inversion`, and how does unseparated equivalence distort mutation scores (e.g., in Muskit)?
2. **RQ2 (Real-World Defect Reproduction):** How reliably do historical Qiskit defects in `Bugs4Q` reproduce across modern (`2.6.3`) and isolated historical (`0.45.3`) environments?
3. **RQ3 (Coverage vs. Cost):** Do Quito-style `IC`, `OC`, and `IOC` criteria improve mutation detection over single-input testing, and at what shot cost?
4. **RQ4 (Shot Budgets & Dual Reliability Bounds):** What is the minimum shot budget satisfying both $\text{Detection Rate} \ge 90\%$ and $\text{FPR} \le 5\%$ across circuits of varying complexity, and when do strict 95% confidence bounds hold?
5. **RQ5 (Noise & ML Filtering):** How do four physical Qiskit Aer noise channels affect detection and false alarms, and can ML classifiers trained without data leakage distinguish noise from real faults better than a statistical oracle?

---

## 2. System Architecture & Reproducibility Infrastructure

The platform enforces strict separation across nine layers (`docs/system_architecture.md`):
- **Circuit & Benchmark Layer (`circuits/`, `benchmarks/`):** 3 canonical entangled/dynamic circuits (`bell_state`, `ghz_state`, `quantum_teleportation` with `if_test`), 20 curated `Z-928/Bugs4Q` buggy/fixed pairs, and 10 independently testable student algorithms (`qrng`, `bell_measurement`, `ghz_generation`, `quantum_teleportation`, `deutsch_jozsa`, `bernstein_vazirani`, `grover_search`, `qft`, `swap_test`, `variational_circuit`).
- **Mutation & Comparison Layer (`mutation_testing/`):** Six structurally validated operators (`gate_deletion`, `gate_replacement`, `gate_insertion`, meaningful `gate_inversion`, `parameter_mutation`, `cnot_mutation`), `Statevector`/high-shot equivalence verification, and `MuskitAdapter` comparing Muskit's 3-operator model (`Add`, `Remove`, `Replace`).
- **Oracle & Coverage Layer (`test_generation/`):** Distinct `goodness_of_fit` (`evaluate_against_expected`) and `two_sample` (`compare_executions`) pipelines with Cochran's rule checking, sparse Monte Carlo TVD fallback ($B=2000$), Bonferroni/Holm-Bonferroni/Benjamini-Hochberg adjustments, and native Python/SciPy Quito-style `IC`, `OC`, `IOC`, `WOO`, and `OPO`.
- **Simulation & ML Layer (`simulation/`, `ml_noise_filter/`):** Cached `AerSimulator` execution, four physical error channels, and 18-feature group-split ML classifiers (`LogisticRegression`, `RandomForest`, `GradientBoosting`).
- **Reproducibility, Persistence & UI (`reproducibility/`, `database/`, `dashboard/`):** Isolated historical `qiskit==0.45.3` virtual environment management, SHA-256 seed derivation, JSON experiment manifests, SQLite deduplicated storage, and an 11-page Streamlit research workbench.

---

## 3. Experimental Findings

### 3.1 Mutation Testing, Gate Inversion Fix, and Muskit Comparison (RQ1)

In our initial implementation, `gate_inversion` fell back to self-inverse gates (`H`, `CX`) on Clifford circuits and `MutantGenerator` bypassed unchanged-circuit rejection, causing `gate_inversion` to emit identical circuits (`h -> h`, `cx -> cx`) and display `0.00%`. After restricting `gate_inversion` strictly to non-self-inverse gates (`S<->Sdg`, `T<->Tdg`, `RX/RY/RZ/P(theta)->(-theta)`), rejecting unchanged circuits, testing teleportation in phase-sensitive `X`-basis, and updating reporting/plotting (`results/figures/mutation_score_by_operator.png`) to display `N/A` when no eligible mutants exist:

- **Across 36 mutants (12 per circuit, `shots=1000`, `seed=42`)**:
  - `bell_state`: 12 valid, 8 killed, 4 equivalent (`100.00%` score; `gate_inversion` reports `N/A` when run alone on Bell/GHZ because all gates are Hermitian).
  - `ghz_state`: 12 valid, 9 killed, 3 equivalent (`100.00%` score).
  - `quantum_teleportation` (`X`-basis): 12 valid, 11 killed, 1 equivalent (`100.00%` score), with `gate_inversion` achieving `100.0%` (`1/1` killed, inverting `rz`/`ry`/`p`).
  - **Per-operator breakdown across the 3-circuit suite**: `gate_deletion` (7/7 killed, `100.0%`), `gate_replacement` (10/10 non-equiv killed, 1 equiv, `100.0%`), `gate_insertion` (5/5 non-equiv killed, 6 equiv, `100.0%`), `gate_inversion` (1/1 killed, `100.0%`), `parameter_mutation` (2/2 killed, `100.0%`), `cnot_mutation` (3/3 non-equiv killed, 1 equiv, `100.0%`).

**Muskit Compatibility & Comparison:** Legacy `Simula-COMPLEX/muskit` pins Python `3.8.10`, `qiskit==0.26.2`, `qiskit-aqua==0.9.1`, and `qiskit-ignis==0.6.0`, making native execution impossible under Qiskit `2.6.3`. Through `MuskitAdapter` (12 mutants/circuit, `shots=1000`), Muskit's raw legacy scoring without equivalence separation systematically understated true test effectiveness (`83.33%` on `bell_state` with 2 hidden equivalents; `91.67%` on `ghz_state` and `quantum_teleportation` with 1 hidden equivalent each), whereas equivalence-adjusted scoring reached `100.0%` on all three. Moreover, Muskit lacks `parameter_mutation`, `gate_inversion`, and `cnot_mutation`.

### 3.2 Real-Bug Benchmark (Bugs4Q) & 10 Student Programs (RQ2)

Executing verbatim `buggy.py` / `fixed.py` pairs across `.venv` (`qiskit==2.6.3`) and our provisioned isolated `qiskit_0_45` (`qiskit==0.45.3`, `qiskit-aer==0.13.3`) environment (`results/bugs4q_results.csv`):
- **13 / 20 (`65%`) REPRODUCED:** `B4Q_01_14635`, `B4Q_02_14645`, `B4Q_03_12801`, `B4Q_10_6892`, `B4Q_12_6540` in `modern`; and `B4Q_04_11950`, `B4Q_06_9514`, `B4Q_07_8918`, `B4Q_11_6571`, `B4Q_15_AER1`, `B4Q_18_SO6_2`, `B4Q_19_SE_9`, `B4Q_20_SE2_1` in `qiskit_0_45`.
- **4 / 20 (`20%`) COMPATIBILITY_ERROR (explicitly recorded):** `B4Q_09_7445` (raw Bugs4Q snippet omits `qiskit` imports), `B4Q_14_5580` (`ImportError` on legacy `qiskit.visualization` / `matplotlib` backend mismatch), `B4Q_16_AER7` (`qiskit_aer` / `Aer` API boundary in `0.45.3` script), and `B4Q_17_SO6_1` (`qiskit.tools.visualization` removed).
- **3 / 20 (`15%`) NOT_REPRODUCED:** `B4Q_05_10283`, `B4Q_08_7631`, and `B4Q_13_6255` exited `0` identically between buggy and fixed in the tested environment (historical `0.17–0.24` behaviors already patched by `0.45.3` / `2.6.3` or missing `qiskit.opflow` behavior differences in printed stdout).

All **10 student programs** (`qrng`, `bell_measurement`, `ghz_generation`, `quantum_teleportation`, `deutsch_jozsa`, `bernstein_vazirani`, `grover_search`, `qft`, `swap_test`, `variational_circuit`) passed ideal `QuantumTestOracle` verification (`10/10`) and yielded baseline mutation scores ranging from `60.0%` (`deutsch_jozsa`) and `66.67%` (`bernstein_vazirani`) up to `100.0%` across 7 algorithms (`results/student_programs_results.csv`).

### 3.3 Quito-Style Coverage vs. Cost (RQ3)

Evaluated across all 10 student programs (`6` mutants/input, `400` shots/input, `results/coverage_results.csv`):

| Strategy | Mean Shot Cost | Mean IC | Mean OC | Mean IOC | Mean Mutation Score (%) |
|---|---:|---:|---:|---:|---:|
| `Baseline_Single` | 1,000.0 | 0.2450 | 0.5167 | 0.2367 | 94.51% |
| `Quito_OC` | 2,300.0 | 0.5700 | 1.0000 | 0.5783 | 95.45% |
| `Quito_IC` | 4,100.0 | 1.0000 | 1.0000 | 1.0000 | 100.00% |
| `Quito_IOC` | 4,100.0 | 1.0000 | 1.0000 | 1.0000 | 100.00% |

**Finding:** `Quito_IC` and `Quito_IOC` raised average mutation detection from `94.51%` to **`100.00%`**, at a `4.1x` shot cost (`4,100` vs. `1,000` shots). `Quito_OC` offered an intermediate cost point (`2,300` shots, `95.45%` score) by greedily selecting only inputs needed to cover distinct valid output states.

### 3.4 Extended 9-Budget Dual-Threshold Shot Analysis (RQ4)

Sweeping `[100, 250, 500, 1000, 2000, 5000, 10000, 15000, 20000]` shots across `5` repeated trials (`results/shot_results.csv`) under $\text{Detection Rate} \ge 90\%$ and $\text{FPR} \le 5\%$:
- **Point-estimate minimum shot budgets:**
  - `bell_state`: **250 shots** (`Detection = 1.0000` [95% CI `0.9124, 1.0000`], `FPR = 0.0400` [95% CI `0.0071, 0.1954`], `0.0044s`).
  - `ghz_state`: **250 shots** (`Detection = 1.0000` [95% CI `0.9213, 1.0000`], `FPR = 0.0500` [95% CI `0.0089, 0.2361`], `0.0042s`).
  - `quantum_teleportation`: **10,000 shots** (`Detection = 1.0000` [95% CI `0.9213, 1.0000`], `FPR = 0.0000` [95% CI `0.0000, 0.1611`], `0.1553s`). Below 10,000 shots, `quantum_teleportation` suffered `Detection = 0.6444` (100 shots), `0.8667` (2,000 shots), and `0.8889` (5,000 shots) due to small-angle parameter/phase faults.
- **Strict 95% CI-bound mode (`require_ci_bounds=True`):** **No tested shot budget satisfied BOTH lower detection CI $\ge 90\%$ and upper FPR CI $\le 5\%$** across 5 trials, because with $20\text{–}25$ negative-control evaluations per budget, even `0/20` false positives yields a Wilson 95% upper bound of `0.1611 > 0.05`. Satisfying `fpr_ci_high <= 0.05` statistically requires $\ge 72$ zero-FP control evaluations (e.g. `full` mode with more trials/controls).

### 3.5 Noise Sensitivity & ML-Assisted Noise Filtering (RQ5)

- **Noise Channels (`results/noise_results.csv`):** Under `depolarizing` noise ($p: 0.001 \to 0.100$), mean detection accuracy dropped from `0.9573` to `0.8291`, mutation score fell from `93.83%` to `90.12%`, FNR rose from `0.0617` to `0.0988`, and FPR rose from `0.0000` to `0.2667` (because equivalent mutants with extra gates accumulate physical gate noise). Under `readout_error` ($p: 0.001 \to 0.100$), accuracy fell from `0.9487` to `0.9060` and FNR rose from `0.0741` to `0.1003`. Under `phase_damping`, $Z$-basis outcomes remained stable (`92.59%` score, `0.9402` accuracy).
- **ML Noise Filter vs. Statistical Oracle (`results/ml_filter_results.csv`, held-out group split `n=177` test samples, `150` noisy):**

| Method (All Test / Noisy Only) | Accuracy | Detection Rate | FPR | Precision | F1 Score | Noise Acc | Inference Time (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `Statistical_Oracle_Baseline` | 0.7119 / 0.6933 | 0.7685 / 0.7778 | 0.3768 / 0.4333 | 0.7615 / 0.7292 | 0.7650 / 0.7527 | N/A | 0.0001 |
| `ML_logistic_regression` | **0.8757 / 0.8733** | **0.7963 / 0.7889** | **0.0000 / 0.0000** | **1.0000 / 1.0000** | **0.8866 / 0.8820** | **0.8362 / 0.9600** | 0.0031 |
| `ML_random_forest` | 0.8362 / 0.8267 | 0.7407 / 0.7111 | 0.0145 / 0.0000 | 0.9877 / 1.0000 | 0.8466 / 0.8312 | 0.8362 / 0.9400 | 0.0723 |
| `ML_gradient_boosting` | 0.8362 / 0.8200 | 0.7407 / 0.7111 | 0.0145 / 0.0167 | 0.9877 / 0.9846 | 0.8466 / 0.8258 | 0.8588 / 0.9400 | 0.0251 |

**Honest Evaluation & Negative Results:** Against an ideal reference, the classical statistical oracle suffered `37.68%` (`43.33%` noisy) false alarms because hardware noise shifts counts away from ideal predictions. `LogisticRegression` reduced test-set FPR to `0.0000` while slightly improving recall (`0.7963`). However, **`RandomForest` and `GradientBoosting` showed lower recall (`0.7407` overall; `0.7111` noisy) than the statistical oracle (`0.7685` / `0.7778`)** and added 250x–720x higher inference latency (`0.025s–0.072s` vs `0.0001s`). Hence, ML must operate strictly as a transparent triage assistant (`LIKELY_NOISE_REVIEW`) rather than silently discarding oracle alerts.

---

## 4. Limitations & Threats to Validity

1. **Historical Environment Coverage:** Provisioning `qiskit==0.45.3` reproduced 8 additional legacy Bugs4Q issues, but bugs from Qiskit `0.5–0.19` requiring Python `3.7–3.8` or deleted cloud/opflow modules still exhibit environment-level incompatibilities.
2. **Legacy Tool Adaptation:** Neither `muskit` nor `quito` can execute unmodified in Python `3.11` / Qiskit `2.6.3` without R/`rpy2`; comparisons rely on faithful Python/Qiskit `2.x` adapters.
3. **Sample Size for Strict FPR Confidence Bounds:** Under 5 repeated trials, Wilson upper 95% confidence bounds on FPR remain above `0.05` even at `0` observed false alarms; validating strict upper-CI bounds requires larger control sample counts.
4. **Classical Simulation Scope:** Experiments target 2–3 qubit circuits suitable for laptop Aer simulation; scaling to deeper circuits ($>10$ qubits) increases statevector/density-matrix simulation cost exponentially.

---

## 5. References

See [docs/literature_review.md](literature_review.md) for full verified citations, DOIs, and peer-reviewed vs. preprint distinctions.
