# Complete Project Explanation: Architecture, Internal Mechanics & End-to-End Workflows

**Project Title:** *Testing Quantum Programs: Mutation Analysis and Shot Budgets Under Noise in Qiskit Aer*

This document explains **what this project does**, **how every module works internally**, **how data flows from quantum circuits to SQLite and Streamlit**, and **what actually happens step-by-step** when you run experiments or use the dashboard.

---

## 1. Big Picture: What Problem Does This Project Solve?

Testing classical software is straightforward: given an input $x$, the program deterministically returns an output $y$, and you check `assert y == expected`.

Testing **quantum programs** is fundamentally harder for three reasons:
1. **Probabilistic Outputs:** A quantum circuit produces bitstrings sampled from $|\psi\rangle$ according to Born's rule $P(x) = |\langle x|\psi\rangle|^2$. Two runs of the *exact same* circuit can give slightly different bitstring counts.
2. **Finite Shot Budgets ($N$):** Running a circuit for $N = 100$ shots has much higher sampling noise than $N = 10{,}000$ shots. With too few shots, real bugs go undetected (False Negatives), or random fluctuations trigger false alarms (False Positives).
3. **Quantum Hardware Noise:** Real quantum devices suffer from depolarizing errors, $T_1$ amplitude damping, $T_2$ phase damping, and measurement readout errors. Noise blurs the difference between a valid circuit and a faulty mutant, changing both detection accuracy and the shot budget required for reliable testing.

This framework investigates how **mutation testing**, **measurement shot budgets**, and **Qiskit Aer noise models** interact inside one unified experimental platform.

---

## 2. Full System Architecture

The codebase is organized into 9 decoupled layers so that quantum simulation, mutation generation, statistical evaluation, persistence, and UI never mix business logic:

```text
+===========================================================================+
|                      1. PRESENTATION & CLI ENTRY                          |
|  - Streamlit Dashboard: dashboard/app.py + dashboard/pages/1..5_*.py      |
|  - Unified CLI Runner : main.py (--experiment all|mutation|shot|noise)    |
|  - Standalone Scripts : experiments/run_{mutation,shot,noise}_experiment  |
+===========================================================================+
                 |                          |                      |
                 v                          v                      v
+==============================+ +=====================+ +==================+
| 2. EXPERIMENT ORCHESTRATORS  | | 3. VISUALIZATION    | | 4. PERSISTENCE   |
| - mutation_testing/          | | - visualization/    | | - database/      |
|   mutation_engine.py         | |   mutation_plots.py | |   db_manager.py  |
| - shot_analysis/             | |   shot_plots.py     | |   (SQLite DB)    |
|   shot_experiment.py         | |   noise_plots.py    | | - results/*.csv  |
|   shot_optimizer.py          | |   (Plotly+Matplot)  | | - results/       |
|   accuracy_analyzer.py       | |                     | |   figures/*.png  |
+==============================+ +=====================+ +==================+
                 |                                                ^
                 v                                                |
+===========================================================================+
|                   5. STATISTICAL ORACLE & METRICS                         |
|  - test_generation/test_oracle.py     (Chi-square, Monte Carlo, TVD, CI) |
|  - test_generation/test_generator.py  (Test configurations)               |
|  - test_generation/expected_results.py (Bitstring normalization)          |
|  - analysis/metrics.py, statistical_tests.py, result_analyzer.py          |
+===========================================================================+
                 |                                  |
                 v                                  v
+====================================+ +====================================+
| 6. MUTATION GENERATION & CHECKING  | | 7. QISKIT AER SIMULATION ENGINE    |
|  - mutation_operators.py (6 ops)   | |  - simulation_runner.py (facade)   |
|  - mutant_generator.py (seeded)    | |  - ideal_simulator.py (cached)     |
|  - mutation_analyzer.py            | |  - noisy_simulator.py (cached)     |
|    (Statevector + High-Shot Equiv) | |  - noise_models.py (4 channels)    |
+====================================+ +====================================+
                 |                                  |
                 +----------------+-----------------+
                                  |
                                  v
+===========================================================================+
|                      8. QUANTUM CIRCUIT LIBRARY                           |
|  - circuits/bell_state.py            (2Q Bell state)                      |
|  - circuits/ghz_state.py             (3Q GHZ state)                       |
|  - circuits/quantum_teleportation.py (3Q dynamic if_test teleportation)   |
|  - circuits/circuit_loader.py        (Registry, metadata, diagrams)       |
+===========================================================================+
                                  ^
                                  |
+===========================================================================+
|                      9. CENTRALIZED CONFIGURATION                         |
|  - config.yaml + config_loader.py (load_config, resolve_path, get_logger) |
+===========================================================================+
```

---

## 3. Detailed Module-by-Module Explanation

### Layer 1: Configuration (`config.yaml` & `config_loader.py`)
- **`config.yaml`** stores all experimental hyperparameters: default circuit, quick vs. full mode settings, shot budgets (`[100, 500, 1000, 2000]` in quick mode; `[100, 500, 1000, 2000, 5000, 10000]` in full mode), trial counts (`5` vs `20`), oracle `significance_level` ($\alpha = 0.05$), mutation operators, noise models, noise probabilities (`[0.001, 0.01, 0.05, 0.10]`), random seed (`42`), and file paths.
- **`config_loader.py`** provides `load_config()`, `resolve_path()`, and `get_logger()` so every script resolves paths reliably relative to `quantum-testing-framework/`.

### Layer 2: Quantum Circuits (`circuits/`)
All circuits use Qiskit's **little-endian** classical bit ordering (`c_{n-1} ... c_1 c_0`, where `c[0]` is rightmost):
1. **`bell_state.py` (`build_bell_state`)**:
   - Applies `H(0)` then `CX(0, 1)`, followed by `measure([0, 1], [0, 1])`.
   - Ideal distribution: `00` = 50%, `11` = 50%, `01` = 0%, `10` = 0%.
2. **`ghz_state.py` (`build_ghz_state`)**:
   - Applies `H(0)`, `CX(0, 1)`, `CX(0, 2)`, followed by `measure([0, 1, 2], [0, 1, 2])`.
   - Ideal distribution: `000` = 50%, `111` = 50%, all other 6 bitstrings = 0%.
3. **`quantum_teleportation.py` (`build_quantum_teleportation`)**:
   - **Qubit 0**: Prepared in $|\psi\rangle = P(\lambda) R_z(\phi) R_y(\theta)|0\rangle$ (default $\theta = \pi/3, \phi = 0.5, \lambda = 0.25$).
   - **Qubits 1 & 2**: Entangled into a Bell pair via `H(1)` and `CX(1, 2)`.
   - **Bell measurement**: `CX(0, 1)` then `H(0)`, measuring `q[0] -> c[0]` and `q[1] -> c[1]`.
   - **Classical feed-forward**: Uses non-deprecated Qiskit dynamic control flow (`with qc.if_test((cr[1], 1)): qc.x(qr[2])` and `with qc.if_test((cr[0], 1)): qc.z(qr[2])`).
   - **Measurement basis (`Z`, `X`, `Y`, `INVERSE`)**: Default `Z` measures Bob's `q[2] -> c[2]`, where `c[2]` is the leftmost bit (`c2 c1 c0`), yielding $P(c_2=0) = \cos^2(\theta/2) = 0.75$ and $P(c_2=1) = 0.25$, uniformly spread across Alice's 4 Bell outcomes (`00`, `01`, `10`, `11`).
4. **`circuit_loader.py`**:
   - Unified `load_circuit()`, `get_circuit_metadata()`, `get_expected_distribution()`, and `get_circuit_diagram()`.

### Layer 3: Qiskit Aer Simulation Engine (`simulation/`)
- **`noise_models.py` (`build_noise_model`)**:
  - Validates $0.0 \le p \le 1.0$.
  - Uses strictly disjoint gate lists (`SINGLE_QUBIT_GATES` vs `TWO_QUBIT_GATES`) so no operation ever gets double-counted noise.
  - Implements 4 realistic Qiskit Aer error channels:
    1. `depolarizing`: Isotropic 1Q and 2Q depolarizing errors with probability $p$.
    2. `amplitude_damping`: $T_1$ relaxation ($|1\rangle \to |0\rangle$) with parameter $p$ (tensored for 2Q gates).
    3. `phase_damping`: $T_2$ pure dephasing with parameter $p$ (tensored for 2Q gates).
    4. `readout_error`: Symmetric classical measurement confusion matrix $[[1-p, p], [p, 1-p]]$.
- **`ideal_simulator.py` & `noisy_simulator.py`**:
  - Validate that circuits have qubits, classical bits, measurements, and `shots > 0`.
  - Transpile with `optimization_level=0` (preserving structural gates for mutation testing while ensuring Aer compatibility) and cache compiled circuits and `AerSimulator` backends by structural hash/noise tuple for fast laptop CPU execution.
  - Execute with explicit `seed_simulator` and return `SimulationResult` (counts, normalized probabilities over all $2^n$ bitstrings, execution duration).
- **`simulation_runner.py`**:
  - Unified `run_simulation(circuit, shots, noise_model, noise_probability, seed)` dispatcher.

### Layer 4: Test Generation & Statistical Test Oracle (`test_generation/`)
- **`expected_results.py`**:
  - `normalize_counts()` and `align_counts()` expand Qiskit's sparse count dictionary (which omits zero-count bitstrings and may contain spaces across registers) into complete, sorted dictionaries over all $2^n$ bitstrings.
- **`test_generator.py`**:
  - `generate_test_configurations()` produces `QuantumTestCase` specs (including `Z`, `X`, and `INVERSE` verification configs for teleportation).
- **`test_oracle.py` (`QuantumTestOracle`)**:
  Never compares raw counts for exact equality. Instead, it computes Total Variation Distance:
  $$\text{TV}(P, Q) = \frac{1}{2} \sum_x |P(x) - Q(x)|$$
  plus a 400-draw bootstrap 95% confidence interval on TVD, and runs one of two statistical decision pipelines at $\alpha = 0.05$:
  1. **`evaluate_against_expected(observed_counts, expected_distribution)`** (One-sample goodness-of-fit):
     - **Step 1 (Forbidden outcomes):** If any shot lands in a bitstring with `expected_prob == 0`, it returns `FAIL` immediately (`forbidden_outcome_check`, $p = 0.0$).
     - **Step 2 (Cochran's rule check):** On positive-probability bins, if all expected counts $N p_i \ge 1$ and $\ge 80\%$ of bins have $N p_i \ge 5$, it runs Pearson's $\chi^2$ test (`scipy.stats.chisquare`).
     - **Step 3 (Sparse fallback):** Otherwise (e.g., low shot budgets like 100 shots on multi-qubit distributions), it simulates $B = 2000$ multinomial draws under $H_0$ and computes an exact finite-sample Monte Carlo TVD $p$-value.
  2. **`compare_executions(reference_counts, candidate_counts)`** (Two-sample test):
     - Used whenever comparing two finite-shot executions (especially under hardware noise, where the reference execution itself has sampling variance and noise distortion).
     - Runs a $2 \times k$ contingency $\chi^2$ test (`scipy.stats.chi2_contingency`) when Cochran's rule holds, or a pooled-multinomial Monte Carlo permutation test when sparse.

### Layer 5: Quantum Mutation Testing Engine (`mutation_testing/`)
- **`mutation_operators.py`**: Implements 6 operators while protecting `measure`, `barrier`, `reset`, `delay`, and `if_else` blocks:
  1. `gate_deletion`: Removes a mutable unitary gate.
  2. `gate_replacement`: Swaps a gate for a compatible same-arity gate (`H <-> X/Z/Y/S`, `CX <-> CZ/CY/SWAP`, `Ry <-> Rx/Rz/P`).
  3. `gate_insertion`: Inserts a 1Q or 2Q gate strictly before measurement.
  4. `gate_inversion`: Replaces a gate with `op.inverse()` (preferring non-Hermitian gates when present).
  5. `parameter_mutation`: Shifts a rotation parameter (`rx`, `ry`, `rz`, `p`, `u`) by $\pm \delta \in \{\pi/8, \pi/4, \pi/2\}$.
  6. `cnot_mutation`: Swaps `(control, target)` or reassigns control/target to another valid qubit.
- **`mutant_generator.py` (`MutantGenerator`)**:
  - Generates deterministic mutants from a seed, hashes each circuit's instruction sequence (`_circuit_fingerprint`) to avoid duplicates, validates structural integrity (`validate_mutated_circuit`), and assigns unique IDs (`M_<circuit>_<op>_<seq>_<hash>`).
- **`mutation_analyzer.py` (`analyze_mutants`)**:
  - Runs the original circuit and every valid mutant with identical shots, noise settings, and oracle.
  - **Equivalence verification (`verify_behavioral_equivalence`)**:
    - Surviving mutants are **never** blindly labeled `EQUIVALENT`.
    - For unitary-before-measure circuits (`bell_state`, `ghz_state`), measurements are stripped and exact `Statevector` distributions are compared ($\text{TVD} \le 10^{-9}$ proves mathematical equivalence).
    - For dynamic circuits with `if_test` (`quantum_teleportation`), high-precision noiseless simulation (`20,000` shots, $\text{TVD} \le 0.01$, $p \ge 0.10$) verifies behavioral equivalence under the chosen measurement observable.
    - Non-equivalent survivors stay `SURVIVED`.
  - Computes:
    $$\text{Mutation Score} = \frac{\text{Killed}}{\text{Valid} - \text{Confirmed Equivalent}} \times 100$$

### Layer 6: Shot Budget & Statistical Analysis (`shot_analysis/` & `analysis/`)
- **`shot_experiment.py` (`run_shot_budget_experiment`)**:
  - First establishes true ideal equivalence (`truth_map`) for every mutant.
  - Sweeps each shot budget (`[100, 500, 1000, 2000]` or `[100..10000]`) across $T$ independent seeded trials.
  - Evaluates both **faulty mutants** (yielding `TP` if killed, `FN` if survived) and **negative controls** (an independent unmutated execution of the original circuit + any equivalent mutants, yielding `TN` if passed, `FP` if falsely rejected).
  - Computes Accuracy, Precision, Recall, F1, FPR, FNR, Wilson 95% CIs, Student-$t$ runtime/TVD CIs, and Shot Efficiency (`accuracy / (shots / 1000)`).
- **`shot_optimizer.py` (`optimize_shot_budget`)**:
  - Scans tested shot budgets in ascending order and returns the **minimum** budget meeting `target_reliability` (default 90%, optionally requiring the lower 95% CI bound to exceed target).
- **`accuracy_analyzer.py`**:
  - Computes marginal accuracy gain per 1,000 shots (`analyze_diminishing_returns`) and per-operator recall across shots (`analyze_operator_reliability_by_shots`).
- **`metrics.py`, `statistical_tests.py`, `result_analyzer.py`, `report_generator.py`**:
  - Shared statistical calculators, assumption documentation, DataFrame aggregators, CSV exporters, and Markdown report builder.

### Layer 7: Visualization, Database, Experiments & Dashboard
- **`visualization/`**: Generates both interactive Plotly figures (for Streamlit) and static 150-DPI Matplotlib PNGs saved to `results/figures/` (10 required charts covering distributions, operators, killed/survived, shot reliability, runtime, noise curves, model comparison, accuracy-vs-shots-by-noise, and confusion matrix).
- **`database/db_manager.py`**: Persists experiment metadata and JSON statistical summaries in `results/experiments.db` (`experiments` table). Prevents duplicate submissions via primary-key checking (`DuplicateExperimentError` on `on_duplicate="raise"`, or idempotent skip on `on_duplicate="skip"`).
- **`dashboard/`**: 6-page Streamlit web app backed directly by `circuits/`, `mutation_testing/`, `shot_analysis/`, `simulation/`, and `database/` with zero hardcoded sample results.

---

## 4. End-to-End Workflows (What Happens When You Run It)

### Workflow A: Full Automated Pipeline (`python main.py --experiment all --mode quick`)
1. `main.py` loads `config.yaml` and parses CLI arguments (`--mode`, `--circuit`, `--seed`).
2. **Stage 1 (`run_mutation_experiment.py`)**:
   - Loads `bell_state`, `ghz_state`, and `quantum_teleportation`.
   - Generates 12 mutants per circuit across the 6 operators.
   - Simulates original + mutants at `shots=1000` under ideal Aer.
   - Oracle classifies `KILLED`, `SURVIVED`, `EQUIVALENT`, or `INVALID`.
   - Saves per-mutant rows to `results/mutation_results.csv` and `results/experiments.db`, and plots 3 mutation PNGs in `results/figures/`.
3. **Stage 2 (`run_shot_experiment.py`)**:
   - Sweeps `budgets = [100, 500, 1000, 2000]` across `5` trials per circuit.
   - Tracks `TP, TN, FP, FN` and runtime per shot budget, computes Wilson 95% CIs, and runs `optimize_shot_budget(target=0.90)`.
   - Saves `results/shot_results.csv`, inserts summary rows into SQLite, and plots `shots_vs_reliability.png`, `shots_vs_execution_time.png`, and `confusion_matrix.png`.
4. **Stage 3 (`run_noise_experiment.py`)**:
   - Loops over all 3 circuits $\times$ 4 noise models (`depolarizing`, `amplitude_damping`, `phase_damping`, `readout_error`) $\times$ 4 noise levels (`0.001, 0.01, 0.05, 0.10`) $\times$ 3 shot budgets (`500, 1000, 2000`).
   - Uses two-sample oracle comparisons (`compare_executions`) between noisy original and noisy mutant/control executions, computes equivalence-adjusted mutation score, accuracy, FPR, FNR, and mean TVD.
   - Saves `results/noise_results.csv`, inserts records into SQLite, and plots 4 noise PNGs in `results/figures/`.
5. **Stage 4 (`report_generator.py`)**:
   - Reads the generated DataFrames and writes the integrated summary to `docs/experiment_results.md`.

### Workflow B: Interactive Streamlit Dashboard (`streamlit run dashboard/app.py`)
1. **Overview (`app.py`)**: Queries `DatabaseManager.get_overview_stats()` and renders metric cards and recent SQLite records.
2. **Circuit Explorer (`1_Circuit_Explorer.py`)**: Builds the chosen circuit on demand, prints its ASCII diagram, and runs live ideal vs. noisy `AerSimulator` comparisons.
3. **Mutation Testing (`2_Mutation_Testing.py`)**: Runs `MutationEngine.run_campaign()`, displays side-by-side original vs. mutated ASCII circuits and bitstring distributions, saves to SQLite, and provides CSV download.
4. **Shot Analysis (`3_Shot_Analysis.py`)**: Runs `run_shot_budget_experiment()` with custom shot/trial settings, plots accuracy vs. shots with 95% CI, displays confusion matrices, and reports the minimum reliable shot budget.
5. **Noise Analysis (`4_Noise_Analysis.py`)**: Runs custom multi-noise sweeps with a live progress bar, displays physical channel explanations and sensitivity plots, and saves results.
6. **Reports (`5_Reports.py`)**: Filters and compares stored SQLite experiments, generates on-demand Markdown reports, and previews/downloads saved figures from `results/figures/`.

---

## 5. Observed Baseline Behavior (Quick Mode Summary)

From the executed `quick` pipeline (`seed=42`, stored in `results/` and `docs/experiment_results.md`):
- **Mutation Testing:** Out of 36 valid mutants (12 per circuit), 24 were killed, 1 survived (`gate_replacement` on `quantum_teleportation`), and 11 were confirmed equivalent (e.g., Z/phase insertions before Z-measurement or self-inverse gates), giving an overall equivalence-adjusted mutation score of **96.00%**.
- **Shot Budget Trade-Off:** `bell_state` (96.92%) and `ghz_state` (90.77%) achieved the 90% accuracy target at **100 shots**, whereas `quantum_teleportation` required larger budgets (reaching 89.23% at 2,000 shots with `FNR = 0.1333`) due to subtle continuous rotation faults and mid-circuit feed-forward.
- **Noise Sensitivity:** Increasing `depolarizing` error from `0.001` to `0.100` reduced mean detection accuracy from `0.9573` to `0.8291`, reduced mean mutation score from `93.83%` to `90.12%`, increased FNR from `0.0617` to `0.0988`, and raised FPR from `0.0000` to `0.2667` (because logically equivalent mutants containing extra gates accumulate extra physical noise).
