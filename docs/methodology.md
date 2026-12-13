# Research Methodology

## 1. Research Problem

Classical software testing evaluates deterministic outputs, whereas quantum programs produce probabilistic measurement bitstrings sampled from quantum states. In practice, quantum program testing faces two simultaneous sources of uncertainty:

1. **Finite-shot sampling variance**: With finite measurement shots $N$, empirical bitstring frequencies deviate from ideal probabilities at a rate proportional to $1/\sqrt{N}$.
2. **Hardware quantum noise**: Gate infidelity, energy relaxation ($T_1$), pure dephasing ($T_2$), and readout misclassification distort output distributions even for fault-free circuits.

**Central Research Question:**
> *How do measurement shot budgets and realistic noise conditions influence the effectiveness and reliability of mutation-based testing of quantum programs?*

Secondary research questions investigated in this framework:
1. Which mutation operators are easiest versus hardest to detect?
2. Which mutations survive the test suite, and which are genuinely equivalent under the defined observable?
3. How does hardware noise affect false positive and false negative detection rates?
4. What is the minimum shot budget required to achieve a target detection reliability?
5. Does the optimal shot budget shift across noise models and noise probabilities?
6. How does circuit complexity (qubit count, depth, dynamic feed-forward) influence mutation detection?

## 2. Research Objectives

- Build an automated quantum mutation testing pipeline across representative entangled and dynamic quantum circuits.
- Design a statistically rigorous test oracle capable of handling sparse expected frequencies and two-sample noisy comparisons.
- Quantify detection accuracy, precision, recall, F1, false positive rate (FPR), false negative rate (FNR), and confidence intervals across shot budgets $[100, 500, 1000, 2000, 5000, 10000]$.
- Measure sensitivity across four Qiskit Aer noise models (depolarizing, amplitude damping, phase damping, readout error) at probabilities $[0.001, 0.01, 0.05, 0.10]$.

## 3. Quantum Circuit Selection

Three benchmark circuits span complementary structural features:
- **Bell State (`bell_state`, 2 qubits, depth 2 unitary)**: Tests basic superposition (`H`) and two-qubit entanglement (`CX`) with sparse support ($\{00, 11\}$ at 50% each).
- **GHZ State (`ghz_state`, 3 qubits, depth 3 unitary)**: Extends multipartite entanglement across 3 qubits ($\{000, 111\}$ at 50% each; 6 zero-probability bitstrings).
- **Quantum Teleportation (`quantum_teleportation`, 3 qubits, dynamic `if_test`)**: Combines continuous state-preparation rotations (`ry`, `rz`, `p`), Bell pair generation, mid-circuit Bell measurement, and dynamic classical feed-forward corrections (`if_test` applying `x` and `z`). Tests parameterized rotations and control-flow-dependent outcomes.

## 4. Mutation Operator Design

Six operators mutate unitary gates while protecting `measure`, `barrier`, and `if_else` blocks:
1. **Gate Deletion (`gate_deletion`)**: Removes one non-measurement unitary gate.
2. **Gate Replacement (`gate_replacement`)**: Substitutes a gate with an arity-compatible alternative (e.g., `H -> X/Z/Y/S`, `CX -> CZ/CY/SWAP`, `Ry -> Rx/Rz/P`).
3. **Gate Insertion (`gate_insertion`)**: Injects a single- or two-qubit gate before measurement.
4. **Gate Inversion (`gate_inversion`)**: Replaces a gate with `op.inverse()` (prefers non-Hermitian gates when present; produces self-inverse candidates when only Hermitian gates exist).
5. **Parameter Mutation (`parameter_mutation`)**: Perturbs rotation angles by $\pm \delta \in \{\pi/8, \pi/4, \pi/2\}$.
6. **CNOT Mutation (`cnot_mutation`)**: Flips `(control, target)` or reassigns control/target to another valid distinct qubit.

Mutants are deduplicated by structural fingerprint and validated to preserve qubit count, classical bit count, measurement count, and valid qubit indices.

## 5. Test Case Generation

`test_generator.py` generates circuit-specific `QuantumTestCase` objects paired with exact analytical distributions derived in Qiskit's little-endian bitstring order (`c_{n-1}...c_0`). For teleportation, configurations span computational (`Z`), phase-sensitive (`X`, `Y`), and uncomputation (`INVERSE`) measurement bases.

## 6. Test Oracle Methodology

`QuantumTestOracle` supports two evaluation modes at significance level $\alpha = 0.05$:
- **One-sample goodness-of-fit (`evaluate_against_expected`)**: Any shot observed in a strictly zero-probability theoretical outcome triggers immediate rejection (`forbidden_outcome_check`, $p=0$). On positive-probability support, Pearson's $\chi^2$ test is used when Cochran's rule holds (all $E_i \ge 1$ and $\ge 80\%$ of bins have $E_i \ge 5$). For sparse expected counts, an exact Monte Carlo multinomial TVD test ($B = 2000$ draws) computes $p = (1 + \sum \mathbb{I}(T_b \ge T_{\text{obs}})) / (B + 1)$.
- **Two-sample comparison (`compare_executions`)**: When comparing two finite-shot executions (essential under hardware noise so reference sampling variance is respected), a $2 \times k$ contingency $\chi^2$ test is applied when Cochran's rule holds, falling back to a pooled-multinomial Monte Carlo permutation test when sparse.

## 7. Simulation Methodology

Circuits are transpiled with `optimization_level=0` (preserving structural gates while ensuring simulator basis compatibility) and executed on `qiskit_aer.AerSimulator` with deterministic `seed_simulator` and `seed_transpiler` values.

## 8. Noise Model Methodology

Four physical error channels are built in `simulation/noise_models.py` with strictly disjoint single-qubit and two-qubit gate lists to prevent double-counting noise:
1. **Depolarizing**: Isotropic Pauli error channel per gate with probability $p$.
2. **Amplitude Damping**: $T_1$ relaxation ($|1\rangle \to |0\rangle$) with damping parameter $\gamma = p$ (tensored for 2Q gates).
3. **Phase Damping**: Pure $T_2$ dephasing with parameter $\lambda = p$ (tensored for 2Q gates).
4. **Readout Error**: Symmetric classical bit-flip confusion matrix $[[1-p, p], [p, 1-p]]$ on measurement.

## 9. Shot Budget Methodology

For each shot budget $N$, repeated independent trials ($T$ seeds) evaluate both:
- **True Faulty Mutants** (verified non-equivalent under ideal noiseless evaluation), yielding True Positives (killed) and False Negatives (survived).
- **Negative Controls** (independent unmutated executions plus any confirmed equivalent mutants), yielding True Negatives (passed) and False Positives (falsely rejected).

`optimize_shot_budget` selects the minimum tested shot count achieving the configured `reliability_target` (default 90%).

## 10. Statistical Evaluation

- **Total Variation Distance**: $\text{TV}(P, Q) = \frac{1}{2} \sum_x |P(x) - Q(x)|$ with bootstrap 95% CI.
- **Mutation Score**: $\frac{\text{Killed}}{\text{Valid} - \text{Confirmed Equivalent}} \times 100$.
- **Classification Metrics**: Accuracy, Precision, Recall, F1, FPR, and FNR with Wilson 95% score intervals for proportions and Student-$t$ 95% intervals for continuous means.
- **Equivalence Distinction**: Surviving mutants are never auto-classified as equivalent. Exact `Statevector` probability comparison (for unitary-before-measure circuits) or high-shot ($20{,}000$ shots) noiseless checks separate genuine `EQUIVALENT` mutants from finite-shot `SURVIVED` mutants.

## 11. Experimental Setup

- **Quick Mode** (interactive/laptop): 12 mutants/circuit, shot budgets $[100, 500, 1000, 2000]$, 5 repeated trials, noise sweeps over $[500, 1000, 2000]$ shots.
- **Full Research Mode**: 30 mutants/circuit, shot budgets $[100, 500, 1000, 2000, 5000, 10000]$, 20 repeated trials, full noise probability and shot matrix.

## 12. Limitations

- Equivalence checking for dynamic `if_test` circuits relies on high-shot noiseless sampling rather than symbolic density-matrix equivalence.
- Symmetric single-qubit noise parameters simplify hardware calibration where gate errors vary per physical qubit and coupling pair.
- All experiments run on classical Aer statevector/density-matrix simulation, restricting practical interactive exploration to small-to-medium qubit counts (2–5 qubits).

---

## 13. Upgraded Modules & Research Extensions

### 13.1 Real-Bug & Student Program Benchmarks (`benchmarks/`)
- **Bugs4Q Real-Bug Suite**: 20 real Qiskit bugs from `Z-928/Bugs4Q` preserved verbatim (`buggy.py` / `fixed.py`) with issue IDs, defect categories, and original Qiskit versions (`0.1.1` through `2.1.0`). Executed via `reproducibility/environment_manager.py` across both modern (`qiskit==2.6.3`) and isolated historical (`qiskit==0.45.3`, `qiskit-aer==0.13.3`) environments. Compatibility errors (`ImportError`, missing historical snippets) are recorded explicitly rather than skipped.
- **10 Independent Student Programs**: `qrng`, `bell_measurement`, `ghz_generation`, `quantum_teleportation`, `deutsch_jozsa`, `bernstein_vazirani`, `grover_search`, `qft`, `swap_test`, and `variational_circuit`, each with explicit input domains, qubit mappings, and exact analytical/`Statevector` output specifications.

### 13.2 Muskit Adapter & Quito-Style Coverage (`mutation_testing/`, `test_generation/coverage/`)
- **Muskit Comparison**: `MuskitAdapter` replicates Muskit's 3 gate operators (`Add`, `Remove`, `Replace`) and selection rules on Qiskit `2.x` circuits after assessing legacy Python `3.8.10` / `qiskit==0.26.2` incompatibilities. Evaluated head-to-head against our 6-operator `MutationEngine` (`gate_deletion`, `gate_replacement`, `gate_insertion`, meaningful `gate_inversion`, `parameter_mutation`, `cnot_mutation`).
- **Quito Coverage Criteria**: Implements Input Coverage (`IC`), Output Coverage (`OC`), Input-Output Coverage (`IOC`), Wrong Output Oracle (`WOO`), and Output Probability Oracle (`OPO`) natively in Python/SciPy without requiring R/`rpy2`.

### 13.3 Multiple-Testing Correction & Dual-Threshold Shot Optimizer
- `QuantumTestOracle` distinguishes `goodness_of_fit` from `two_sample` tests and applies Bonferroni, Holm-Bonferroni, or Benjamini-Hochberg p-value adjustments (`apply_batch_correction`).
- Extended shot sweeps evaluate `[100, 250, 500, 1000, 2000, 5000, 10000, 15000, 20000]` shots and `optimize_shot_budget` enforces BOTH $\text{Detection Rate} \ge 90\%$ and $\text{False Alarm Rate (FPR)} \le 5\%$ (with optional strict Wilson 95% CI-bound verification).

### 13.4 ML-Assisted Noise Classification (`ml_noise_filter/`)
- Extracts 18 leakage-free observable distribution/circuit features (`TVD`, `L2`, Jensen-Shannon divergence, cosine similarity, entropy delta, support fraction, unexpected mass, $\log_{10}(\text{shots})$, raw statistical $p$-value, structural gate/depth diffs).
- Generates balanced 4-regime datasets (`clean`, `noisy_clean`, `faulty_ideal`, `faulty_noisy`) with independent `is_faulty` and `is_noisy` labels and strict `GroupShuffleSplit` separation at `group_id` (circuit + mutant/control) level.
- Benchmarks Logistic Regression, Random Forest, and Gradient Boosting against the statistical oracle without suppressing suspicious anomalies (`suppressed_without_review = False`).
