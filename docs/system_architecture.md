# System Architecture

## 1. Overview

The **Quantum Testing Framework** is a modular Python and Qiskit Aer research platform designed to evaluate quantum circuit mutation testing under finite-shot sampling budgets and realistic hardware noise models. The system strictly decouples circuit construction, mutation generation, statistical oracle evaluation, Aer simulation, persistence, and interactive visualization.

```
+-------------------------------------------------------------------+
|                   Streamlit Research Dashboard                    |
|  Overview | Explorer | Mutation | Shot Analysis | Noise | Reports |
+-------------------------------------------------------------------+
        |                  |                  |                |
        v                  v                  v                v
+---------------+  +---------------+  +---------------+  +----------+
|   Mutation    |  | Shot Budget   |  |  Statistical  |  |  SQLite  |
|    Engine     |  |  Experiments  |  |   Analysis    |  | Database |
+---------------+  +---------------+  +---------------+  +----------+
        |                  |                  |
        +------------------+------------------+
                           |
                           v
+-------------------------------------------------------------------+
|              Test Generation & Statistical Oracle                 |
|  Expected Distributions | Chi-Square GOF | Monte Carlo | Two-Samp |
+-------------------------------------------------------------------+
                           |
                           v
+-------------------------------------------------------------------+
|                 Qiskit Aer Simulation Engine                      |
|  IdealSimulator | NoisySimulator | Noise Models (Dep/Amp/Phs/RO)  |
+-------------------------------------------------------------------+
                           |
                           v
+-------------------------------------------------------------------+
|                   Quantum Circuit Library                         |
|     Bell State (2Q) | GHZ State (3Q) | Quantum Teleportation (3Q) |
+-------------------------------------------------------------------+
```

## 2. Module Responsibilities

- **`config_loader.py` & `config.yaml`**: Centralized configuration loading and structured logging. All experimental hyperparameters (shot budgets, significance levels, noise probabilities, seeds, quick/full modes) are externalized here.
- **`circuits/`**: Implements validated Qiskit circuits (`bell_state.py`, `ghz_state.py`, `quantum_teleportation.py`) and a unified loader (`circuit_loader.py`) using Qiskit's little-endian classical bit convention (`c_{n-1}...c_0`).
- **`test_generation/`**: Generates structured test configurations (`test_generator.py`), normalizes bitstring distributions (`expected_results.py`), and executes statistical hypothesis tests (`test_oracle.py`).
- **`mutation_testing/`**: Implements six structurally safe mutation operators (`mutation_operators.py`), deterministic deduplicated mutant generation (`mutant_generator.py`), behavioral equivalence verification and scoring (`mutation_analyzer.py`), and campaign orchestration (`mutation_engine.py`).
- **`simulation/`**: Wraps Qiskit Aer's `AerSimulator` for noiseless (`ideal_simulator.py`) and noisy (`noisy_simulator.py`) execution with four physical noise models (`noise_models.py`).
- **`shot_analysis/`**: Executes multi-trial shot sweeps (`shot_experiment.py`), tracks diminishing returns and per-operator trends (`accuracy_analyzer.py`), and identifies minimum reliable shot budgets (`shot_optimizer.py`).
- **`analysis/`**: Computes confusion-matrix metrics, Wilson and Student-t confidence intervals, TVD, shot efficiency (`metrics.py`), formal hypothesis tests (`statistical_tests.py`), DataFrame summaries (`result_analyzer.py`), and CSV/Markdown reports (`report_generator.py`).
- **`visualization/`**: Produces both static publication PNGs (Matplotlib) and interactive web plots (Plotly) for all ten required diagnostic views.
- **`database/`**: Manages SQLite persistence (`db_manager.py`) with unique `experiment_id` enforcement (`DuplicateExperimentError` / idempotent skip), querying, side-by-side comparison, and CSV history export.
- **`experiments/` & `main.py`**: Independently runnable CLI scripts and a unified pipeline runner supporting `quick` and `full` research modes.
- **`dashboard/`**: Multi-page Streamlit application backed directly by real Qiskit Aer executions and SQLite records.

## 3. Upgraded Research Subsystems

- **`benchmarks/`**: `bugs4q/` (20 curated `Z-928/Bugs4Q` pairs + reproduction runner), `student_programs/` (10 independent algorithms with full I/O specs), `compatibility_checker.py` (static legacy Qiskit AST/regex analyzer), `benchmark_loader.py`, and `benchmark_metadata.csv`.
- **`mutation_testing/muskit_adapter.py` & `muskit_comparison.py`**: Modern Qiskit `2.x` adapter for `Simula-COMPLEX/muskit` (`Add`, `Remove`, `Replace`) and compatibility assessment.
- **`test_generation/coverage/`**: Native Python/SciPy Quito-style `input_coverage.py`, `output_coverage.py`, `input_output_coverage.py`, and `coverage_analyzer.py`.
- **`ml_noise_filter/`**: `feature_extractor.py`, `dataset_generator.py`, `noise_classifier.py`, `model_trainer.py`, `noise_filter.py`, and `model_evaluator.py`.
- **`reproducibility/`**: `environment_manager.py` (including isolated historical `qiskit_0_45` venv management), `version_registry.yaml`, `experiment_manifest.py`, `random_seed_manager.py`, and `environment_report.py`.
- **Extended Dashboard (`dashboard/pages/6..10_*.py`)**: Real Bug Benchmark, Coverage Analysis, Muskit Comparison, ML Noise Filtering, and Reliability Threshold Analysis.
