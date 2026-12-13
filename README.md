# Testing Quantum Programs: Mutation Analysis and Shot Budgets Under Noise in Qiskit Aer

## 1. Project Overview

This repository provides a complete, modular quantum software testing research platform built with Python, Qiskit, Qiskit Aer, SciPy, Pandas, Plotly, Matplotlib, SQLite, and Streamlit. It integrates automated quantum circuit mutation testing, statistical oracle evaluation, finite-shot reliability optimization, and hardware noise sensitivity experiments into a unified reproducible workflow.

## 2. Research Motivation

Classical software testing relies on deterministic assertions over discrete outputs. Quantum programs, by contrast, produce stochastic bitstring samples drawn from superposition and entangled states. In real quantum testing workflows, two uncertainties interact:
- **Shot budget uncertainty**: Small measurement shot budgets increase sampling variance and reduce statistical power to detect subtle faults.
- **Quantum noise uncertainty**: Gate depolarizing errors, $T_1$ amplitude damping, $T_2$ pure dephasing, and readout bit-flips distort observed measurement distributions even for fault-free programs.

## 3. Main Objectives

1. **Quantum Mutation Testing**: Generate structurally valid mutants across six quantum mutation operators, evaluate behavioral divergence against original circuits, distinguish confirmed equivalent mutants from finite-shot survivors, and compute mutation scores.
2. **Shot Budget Analysis**: Sweep measurement shot budgets across repeated independent trials, quantify detection accuracy, precision, recall, F1, FPR, FNR, and 95% confidence intervals, and identify the minimum shot budget meeting a reliability target.
3. **Noise Analysis Using Qiskit Aer**: Simulate circuits under ideal and noisy conditions (`depolarizing`, `amplitude_damping`, `phase_damping`, `readout_error`) and measure how noise affects mutation scores, false positive rates, and optimal shot budgets.

## 4. System Architecture

See [docs/system_architecture.md](docs/system_architecture.md) for the layered architecture diagram and module contracts, and [docs/methodology.md](docs/methodology.md) for the formal research design.

## 5. Folder Structure

```text
quantum-testing-framework/
├── main.py
├── config_loader.py
├── config.yaml
├── requirements.txt
├── README.md
├── .gitignore
├── circuits/
│   ├── __init__.py
│   ├── bell_state.py
│   ├── ghz_state.py
│   ├── quantum_teleportation.py
│   └── circuit_loader.py
├── test_generation/
│   ├── __init__.py
│   ├── test_generator.py
│   ├── test_oracle.py
│   └── expected_results.py
├── mutation_testing/
│   ├── __init__.py
│   ├── mutation_engine.py
│   ├── mutation_operators.py
│   ├── mutant_generator.py
│   └── mutation_analyzer.py
├── simulation/
│   ├── __init__.py
│   ├── ideal_simulator.py
│   ├── noisy_simulator.py
│   ├── noise_models.py
│   └── simulation_runner.py
├── shot_analysis/
│   ├── __init__.py
│   ├── shot_experiment.py
│   ├── accuracy_analyzer.py
│   └── shot_optimizer.py
├── analysis/
│   ├── __init__.py
│   ├── metrics.py
│   ├── statistical_tests.py
│   ├── result_analyzer.py
│   └── report_generator.py
├── visualization/
│   ├── __init__.py
│   ├── mutation_plots.py
│   ├── shot_plots.py
│   └── noise_plots.py
├── dashboard/
│   ├── app.py
│   ├── components/
│   │   └── charts.py
│   └── pages/
│       ├── 1_Circuit_Explorer.py
│       ├── 2_Mutation_Testing.py
│       ├── 3_Shot_Analysis.py
│       ├── 4_Noise_Analysis.py
│       └── 5_Reports.py
├── experiments/
│   ├── __init__.py
│   ├── run_mutation_experiment.py
│   ├── run_shot_experiment.py
│   └── run_noise_experiment.py
├── database/
│   ├── __init__.py
│   └── db_manager.py
├── results/
│   ├── mutation_results.csv
│   ├── shot_results.csv
│   ├── noise_results.csv
│   ├── experiments.db
│   └── figures/
├── tests/
│   ├── conftest.py
│   ├── test_circuits.py
│   ├── test_mutation.py
│   ├── test_simulation.py
│   └── test_metrics.py
└── docs/
    ├── system_architecture.md
    ├── methodology.md
    └── experiment_results.md
```

## 6. Technology Stack

- **Python**: 3.11.9
- **Quantum Computing**: `qiskit==2.6.3`, `qiskit-aer==0.18.4` (plus isolated `qiskit==0.45.3` env in `reproducibility/envs/` for historical Bugs4Q reproduction)
- **Data, ML & Statistics**: `numpy==2.4.6`, `pandas==3.1.2`, `scipy==1.17.1`, `scikit-learn==1.9.1`, `PyYAML==6.0.4`
- **Visualization & Dashboard**: `matplotlib==3.11.2`, `plotly==7.2.0`, `streamlit==1.68.0`
- **Storage**: SQLite (`sqlite3`) + CSV
- **Testing**: `pytest==9.2.0`

## 7. Virtual Environment Setup & Installation

### Windows (PowerShell)

```powershell
cd quantum-testing-framework
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Linux / macOS (bash)

```bash
cd quantum-testing-framework
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 8. How to Run Experiments

### Unified Entry Point

Run all three experimental suites (`mutation`, `shot`, `noise`) in quick laptop mode or full research mode:

```powershell
# Unified pipeline (quick mode or full research mode)
python main.py --experiment all --mode quick
python main.py --experiment research --mode quick

# Extended benchmark, coverage, Muskit, and ML experiments
python experiments/run_benchmark_experiment.py --mode quick
python experiments/run_coverage_experiment.py --mode full
python experiments/run_muskit_comparison.py --mode quick
python experiments/run_ml_experiment.py --mode quick
python experiments/run_full_research.py --mode quick
```

```bash
# Linux / macOS
python3 main.py --experiment all --mode quick
python3 main.py --experiment all --mode full
```

### Individual Experiment Scripts

```powershell
python experiments/run_mutation_experiment.py --mode quick
python experiments/run_shot_experiment.py --mode quick
python experiments/run_noise_experiment.py --mode quick
```

## 9. How to Launch the Streamlit Dashboard

```powershell
# Windows
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py
# Or via main.py:
.\.venv\Scripts\python.exe main.py --dashboard
```

```bash
# Linux / macOS
streamlit run dashboard/app.py
```

## 10. Example Experiment Workflow

1. **Circuit Verification**: Inspect Bell, GHZ, and Quantum Teleportation circuits in **Page 2: Circuit Explorer** and verify ideal vs. noisy distributions.
2. **Mutation Testing**: Execute `run_mutation_experiment.py` or use **Page 3: Mutation Testing** to generate mutants across all six operators and examine killed, survived, and confirmed equivalent mutants.
3. **Shot Budget Optimization**: Run `run_shot_experiment.py` or **Page 4: Shot Analysis** to sweep shot budgets `[100, 500, 1000, 2000, 5000, 10000]` across repeated trials and locate the minimum budget meeting your reliability target.
4. **Noise Sensitivity Study**: Run `run_noise_experiment.py` or **Page 5: Noise Analysis** to compare depolarizing, amplitude damping, phase damping, and readout errors across probabilities `[0.001, 0.01, 0.05, 0.10]`.
5. **Reporting**: View historical SQLite comparisons, download CSVs, and export PNG figures on **Page 6: Reports** or read [docs/experiment_results.md](docs/experiment_results.md).

## 11. Running Automated Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

## 12. Statistical Metrics

- **Mutation Score**: $\frac{\text{Killed}}{\text{Valid} - \text{Confirmed Equivalent}} \times 100$
- **Total Variation Distance**: $\text{TV}(P, Q) = \frac{1}{2} \sum_x |P(x) - Q(x)|$
- **Detection Accuracy, Precision, Recall, F1, FPR, FNR**: Evaluated against ground-truth behavioral equivalence with Wilson 95% score confidence intervals.
- **Shot Efficiency**: Detection accuracy per 1,000 measurement shots.

## 13. Expected Outputs

- CSV datasets: `results/mutation_results.csv`, `results/shot_results.csv`, `results/noise_results.csv`
- SQLite database: `results/experiments.db`
- Ten diagnostic PNG figures in `results/figures/`
- Integrated research summary: `docs/experiment_results.md`

## 14. Limitations

- Dynamic `if_test` circuits (teleportation) fall back to high-shot noiseless verification for equivalence checks rather than symbolic density-matrix equivalence.
- Noise models apply uniform per-gate/per-qubit probabilities rather than device-specific calibration maps.
- Classical Aer simulation scales exponentially with qubit count; interactive CPU workflows target small-to-medium circuits.

## 15. Future Enhancements

- Support device-calibrated `FakeBackend` noise models and QAOA/VQE variational ansatz circuits.
- Symbolic equivalence checking via ZX-calculus or Stim/Clifford tableau analysis where applicable.
- Automated multi-basis test suite generation for phase-sensitive fault amplification.
