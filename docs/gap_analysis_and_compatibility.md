# Codebase Inventory, Gap Analysis & Dependency Compatibility Report

## 1. Current Module Inventory

| Module / Path | Purpose | Status |
|---|---|---|
| `config.yaml`, `config_loader.py` | Centralized YAML configuration & logging | Working |
| `main.py` | Unified CLI entry point (`all`, `mutation`, `shot`, `noise`, `--dashboard`) | Working |
| `circuits/` (`bell_state.py`, `ghz_state.py`, `quantum_teleportation.py`, `circuit_loader.py`) | 3 benchmark quantum circuits & registry | Working (minor X/Y `phi+lam` fix applied in Phase 1) |
| `test_generation/` (`expected_results.py`, `test_generator.py`, `test_oracle.py`) | Distribution normalization, test configs, Chi-square/TVD/Monte Carlo oracle | Working (needs multiple-testing correction & coverage suite) |
| `mutation_testing/` (`mutation_operators.py`, `mutant_generator.py`, `mutation_analyzer.py`, `mutation_engine.py`) | 6 operators, seeded generation, Statevector/high-shot equivalence check | Working (`gate_inversion` & `N/A` fix applied in Phase 1) |
| `simulation/` (`ideal_simulator.py`, `noisy_simulator.py`, `noise_models.py`, `simulation_runner.py`) | Cached `AerSimulator` + 4 noise channels | Working |
| `shot_analysis/` (`shot_experiment.py`, `accuracy_analyzer.py`, `shot_optimizer.py`) | Multi-trial shot sweep & single-metric optimizer | Working (needs 9 shot budgets + dual-threshold & CI-bound optimizer) |
| `analysis/` (`metrics.py`, `statistical_tests.py`, `result_analyzer.py`, `report_generator.py`) | Metrics, Wilson/Student-t CIs, CSV & Markdown export | Working |
| `visualization/` (`mutation_plots.py`, `shot_plots.py`, `noise_plots.py`) | 10 Matplotlib PNG + Plotly charts | Working (`N/A` operator chart update in Phase 1) |
| `database/db_manager.py` | SQLite persistence & deduplication | Working |
| `experiments/` (`run_mutation_experiment.py`, `run_shot_experiment.py`, `run_noise_experiment.py`) | CLI experiment runners | Working |
| `dashboard/` (`app.py`, `components/charts.py`, `pages/1..5_*.py`) | 6-page Streamlit app | Working (needs 5 new research pages) |
| `tests/` (`test_circuits.py`, `test_mutation.py`, `test_simulation.py`, `test_metrics.py`) | 20 Pytest tests | Passing |

---

## 2. Requirements Gap Analysis

1. **Gate Inversion Fix**: Prevent self-inverse fallback (`H`, `X`, `Y`, `Z`, `CX`), support `S<->Sdg`, `T<->Tdg`, `RX/RY/RZ/P(theta)->(-theta)`, reject unchanged circuits, display `N/A` when no eligible mutants exist.
2. **Bugs4Q Real-Bug Benchmark (`benchmarks/bugs4q/`)**: Select 20 real Qiskit bugs from `Z-928/Bugs4Q`, preserve original buggy/fixed files, record issue IDs and Qiskit versions, reproduce in current & isolated historical environments, and log compatibility failures rather than skipping silently.
3. **10 Student Quantum Programs (`benchmarks/student_programs/`)**: Implement 10 independent algorithms (QRNG, Bell measurement, GHZ generation, Quantum Teleportation, Deutsch-Jozsa, Bernstein-Vazirani, Grover search, QFT, SWAP test, VQE/Variational ansatz) with explicit input/output specs.
4. **Muskit Comparison (`mutation_testing/muskit_adapter.py` / comparison)**: Inspect `Simula-COMPLEX/muskit`, assess Qiskit 0.26.2 vs 2.6.3 compatibility, build an adapter implementing Muskit's `Add`/`Remove`/`Replace` operators and selection criteria on modern Qiskit, and compare against our custom 6-operator engine.
5. **Quito-Style Coverage Testing (`test_generation/coverage/`)**: Implement Input Coverage (`IC`), Output Coverage (`OC`), Input-Output Coverage (`IOC`), and `coverage_analyzer.py`, comparing coverage-guided vs existing test generation on mutation detection & cost.
6. **Multiple-Testing Correction in Statistical Oracles**: Add Bonferroni, Holm-Bonferroni, and Benjamini-Hochberg adjustments in `test_oracle.py` and `statistical_tests.py`, storing raw p-values, adjusted p-values, method, alpha, and final decision.
7. **Extended Shot Budget Analysis**: Expand budgets to `[100, 250, 500, 1000, 2000, 5000, 10000, 15000, 20000]` and enforce dual constraints (Detection rate >= 90% AND False alarm rate <= 5%) with optional CI-bound enforcement (lower CI >= 90% AND upper CI <= 5%), reporting honestly if unmet.
8. **ML-Based Noise Filter (`ml_noise_filter/`)**: Extract distribution/circuit/noise features, generate reproducible labeled dataset (clean, noisy, mutated, noisy mutated) with independent `is_faulty` and `is_noisy` labels, train Logistic Regression, Random Forest, and Gradient Boosting with strict circuit/mutant group splitting (zero leakage), and compare honestly against the statistical oracle.
9. **Reproducibility Management (`reproducibility/`)**: Capture Python/Qiskit/Aer/SciPy/NumPy/scikit-learn/OS versions, manifests, seed management, isolated historical Bugs4Q venv manager, and pinned dependencies.
10. **New Experiments & Dashboard Pages**: Add 5 experiment runners (`run_benchmark_experiment.py`, `run_coverage_experiment.py`, `run_muskit_comparison.py`, `run_ml_experiment.py`, `run_full_research.py`) and 5 Streamlit pages (Real Bug Benchmark, Coverage Analysis, Muskit Comparison, ML Noise Filtering, Reliability Threshold Analysis).
11. **Final Research Deliverables**: Literature review (>= 6 verified papers distinguishing peer-reviewed vs preprints), updated methodology & limitations, 4-6 page technical report, and 8-10 presentation slides.

---

## 3. Dependency Compatibility Report (Verified on Host)

- **Host OS & Python**: Windows 10 (`Windows-10-10.0.19045-SP0`), Python `3.11.9` (MSC v.1938 64-bit).
- **Current Environment (`.venv`)**: `qiskit==2.6.3`, `qiskit-aer==0.18.4`, `numpy==2.4.6`, `pandas==3.1.2`, `scipy==1.17.1`, `matplotlib==3.11.2`, `plotly==7.2.0`, `streamlit==1.68.0`, `pytest==9.2.0`, `PyYAML==6.0.4`.
- **`scikit-learn`**: Not initially installed; compatible with Python 3.11.9 / NumPy 2.4.6 / SciPy 1.17.1 (added and pinned).
- **Legacy `Simula-COMPLEX/muskit`**: Originally pinned to Python `3.8.10`, `qiskit==0.26.2` (`qiskit-terra==0.17.4`, `qiskit-aer==0.8.2`, `qiskit-aqua==0.9.1`, `qiskit-ignis==0.6.0`), `pysimplegui==4.43.0`. Cannot run natively under `qiskit==2.6.3` (`execute`, `Aer`, `qiskit-aqua`, `qiskit-ignis` removed in Qiskit 1.0+/2.0+). Handled via a compatibility-verified adapter + documented comparison.
- **Legacy `Simula-COMPLEX/quito`**: Requires Python `3.9`, Anaconda, an external R installation, `rpy2`, and Qiskit 0.x `execute`/`Aer`. Neither R nor `rpy2` is present on host; Quito coverage criteria (`IC`, `OC`, `IOC`) and statistical logic are implemented natively in Python/SciPy with legacy R/`rpy2` limitations explicitly documented.
- **Bugs4Q (`Z-928/Bugs4Q`)**: Mixes legacy Qiskit (`0.5.x–0.45.x`, using `execute`, `Aer`, `BasicAer`, `c_if`, `bind_parameters`, `opflow`, `FakeBelem`) and modern Qiskit (`1.0.2–2.1.0`). PyPI provides `qiskit==0.45.3` / `qiskit-terra==0.45.3` wheels for historical reproduction in an isolated venv, while bugs relying on removed cloud backends (`IBMQ`), `opflow`, or Qiskit `0.5–0.19` Python 3.8-only internals are explicitly probed and logged with exact compatibility errors.

---

## 4. Files Requiring Modification

- `config.yaml`, `requirements.txt`
- `circuits/quantum_teleportation.py` (exact `phi + lam` in X/Y expected distributions)
- `mutation_testing/mutation_operators.py`, `mutant_generator.py`, `mutation_analyzer.py` (meaningful `gate_inversion`, no unchanged mutants, `N/A` breakdown)
- `visualization/mutation_plots.py`, `visualization/__init__.py` (`N/A` bar rendering)
- `analysis/result_analyzer.py`, `analysis/report_generator.py`, `analysis/statistical_tests.py` (multiple-testing correction & `N/A` reporting)
- `test_generation/test_oracle.py`, `test_generation/__init__.py` (Bonferroni, Holm-Bonferroni, Benjamini-Hochberg batch correction)
- `shot_analysis/shot_experiment.py`, `shot_analysis/shot_optimizer.py` (extended 9 shot budgets, dual detection>=90% & FPR<=5% constraints, CI-bound mode)
- `experiments/run_mutation_experiment.py`, `experiments/run_shot_experiment.py`
- `dashboard/pages/2_Mutation_Testing.py`, `dashboard/pages/3_Shot_Analysis.py`
- `tests/test_circuits.py`, `tests/test_mutation.py`, `tests/test_metrics.py`, `tests/test_simulation.py`

---

## 5. New Files to Create

- `benchmarks/`: `__init__.py`, `benchmark_loader.py`, `compatibility_checker.py`, `benchmark_metadata.csv`, `bugs4q/` (20 curated Bugs4Q bug/fix pairs + runner), `student_programs/` (10 independent quantum algorithms + registry)
- `mutation_testing/muskit_adapter.py` & `mutation_testing/muskit_comparison.py`
- `test_generation/coverage/`: `__init__.py`, `input_coverage.py`, `output_coverage.py`, `input_output_coverage.py`, `coverage_analyzer.py`
- `ml_noise_filter/`: `__init__.py`, `feature_extractor.py`, `dataset_generator.py`, `noise_classifier.py`, `model_trainer.py`, `noise_filter.py`, `model_evaluator.py`
- `reproducibility/`: `__init__.py`, `environment_manager.py`, `version_registry.yaml`, `experiment_manifest.py`, `random_seed_manager.py`, `environment_report.py`
- `experiments/`: `run_benchmark_experiment.py`, `run_coverage_experiment.py`, `run_muskit_comparison.py`, `run_ml_experiment.py`, `run_full_research.py`
- `dashboard/pages/`: `6_Real_Bug_Benchmark.py`, `7_Coverage_Analysis.py`, `8_Muskit_Comparison.py`, `9_ML_Noise_Filtering.py`, `10_Reliability_Threshold_Analysis.py`
- `tests/`: `test_benchmarks.py`, `test_coverage.py`, `test_muskit.py`, `test_ml_filter.py`, `test_reproducibility.py`
- `docs/`: `literature_review.md`, `technical_report.md`, `presentation_slides.md` (and updated `methodology.md`, `experiment_results.md`)
