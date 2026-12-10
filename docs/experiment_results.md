# Quantum Mutation Testing & Noise Analysis Report
Generated: 2026-12-10 16:33:57 UTC

## 1. Mutation Testing Summary
- Total mutants evaluated: 36
- Valid: 36 | Killed: 24 | Survived: 1 | Equivalent: 11 | Invalid: 0
- Overall Mutation Score: 96.00%

| Operator | Total | Killed | Survived | Equivalent | Score (%) |
|---|---:|---:|---:|---:|---:|
| cnot_mutation | 3 | 3 | 0 | 0 | 100.00 |
| gate_deletion | 7 | 7 | 0 | 0 | 100.00 |
| gate_insertion | 10 | 5 | 0 | 5 | 100.00 |
| gate_inversion | 3 | 0 | 0 | 3 | 0.00 |
| gate_replacement | 11 | 8 | 1 | 2 | 88.89 |
| parameter_mutation | 2 | 1 | 0 | 1 | 100.00 |

## 2. Shot Budget Analysis Summary
| Shots | Accuracy | 95% CI | FPR | FNR | Mean Time (s) |
|---:|---:|---:|---:|---:|---:|
| 100 | 0.9692 | [0.895, 0.992] | 0.0800 | 0.0000 | 0.0065 |
| 100 | 0.9077 | [0.813, 0.957] | 0.0400 | 0.1250 | 0.0031 |
| 100 | 0.7385 | [0.620, 0.830] | 0.0500 | 0.3556 | 0.0088 |
| 500 | 1.0000 | [0.944, 1.000] | 0.0000 | 0.0000 | 0.0097 |
| 500 | 0.8615 | [0.757, 0.925] | 0.0000 | 0.2000 | 0.0192 |
| 500 | 0.9846 | [0.918, 0.997] | 0.0400 | 0.0000 | 0.0101 |
| 1000 | 0.9692 | [0.895, 0.992] | 0.0800 | 0.0000 | 0.0096 |
| 1000 | 1.0000 | [0.944, 1.000] | 0.0000 | 0.0000 | 0.0074 |
| 1000 | 0.8308 | [0.722, 0.903] | 0.0500 | 0.2222 | 0.0284 |
| 2000 | 0.9538 | [0.873, 0.984] | 0.1200 | 0.0000 | 0.0136 |
| 2000 | 0.9846 | [0.918, 0.997] | 0.0400 | 0.0000 | 0.0171 |
| 2000 | 0.8923 | [0.794, 0.947] | 0.0500 | 0.1333 | 0.0482 |

## 3. Noise Analysis Summary
| circuit_name | noise_model | noise_probability | shots | mutation_score | detection_accuracy | false_positive_rate | false_negative_rate |
|---|---|---|---|---|---|---|---|
| bell_state | depolarizing | 0.0010 | 500 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | depolarizing | 0.0010 | 1000 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | depolarizing | 0.0010 | 2000 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | depolarizing | 0.0100 | 500 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | depolarizing | 0.0100 | 1000 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | depolarizing | 0.0100 | 2000 | 100.0000 | 0.9231 | 0.2000 | 0.0000 |
| bell_state | depolarizing | 0.0500 | 500 | 100.0000 | 0.9231 | 0.2000 | 0.0000 |
| bell_state | depolarizing | 0.0500 | 1000 | 100.0000 | 0.8462 | 0.4000 | 0.0000 |
| bell_state | depolarizing | 0.0500 | 2000 | 100.0000 | 0.7692 | 0.6000 | 0.0000 |
| bell_state | depolarizing | 0.1000 | 500 | 100.0000 | 0.9231 | 0.2000 | 0.0000 |
| bell_state | depolarizing | 0.1000 | 1000 | 100.0000 | 0.8462 | 0.4000 | 0.0000 |
| bell_state | depolarizing | 0.1000 | 2000 | 100.0000 | 0.8462 | 0.4000 | 0.0000 |
| bell_state | amplitude_damping | 0.0010 | 500 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | amplitude_damping | 0.0010 | 1000 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | amplitude_damping | 0.0010 | 2000 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | amplitude_damping | 0.0100 | 500 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | amplitude_damping | 0.0100 | 1000 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | amplitude_damping | 0.0100 | 2000 | 100.0000 | 0.9231 | 0.2000 | 0.0000 |
| bell_state | amplitude_damping | 0.0500 | 500 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | amplitude_damping | 0.0500 | 1000 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | amplitude_damping | 0.0500 | 2000 | 100.0000 | 0.9231 | 0.2000 | 0.0000 |
| bell_state | amplitude_damping | 0.1000 | 500 | 100.0000 | 0.9231 | 0.2000 | 0.0000 |
| bell_state | amplitude_damping | 0.1000 | 1000 | 100.0000 | 0.9231 | 0.2000 | 0.0000 |
| bell_state | amplitude_damping | 0.1000 | 2000 | 100.0000 | 0.9231 | 0.2000 | 0.0000 |
| bell_state | phase_damping | 0.0010 | 500 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | phase_damping | 0.0010 | 1000 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | phase_damping | 0.0010 | 2000 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | phase_damping | 0.0100 | 500 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | phase_damping | 0.0100 | 1000 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | phase_damping | 0.0100 | 2000 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | phase_damping | 0.0500 | 500 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | phase_damping | 0.0500 | 1000 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | phase_damping | 0.0500 | 2000 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | phase_damping | 0.1000 | 500 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | phase_damping | 0.1000 | 1000 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | phase_damping | 0.1000 | 2000 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | readout_error | 0.0010 | 500 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | readout_error | 0.0010 | 1000 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | readout_error | 0.0010 | 2000 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | readout_error | 0.0100 | 500 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | readout_error | 0.0100 | 1000 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | readout_error | 0.0100 | 2000 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | readout_error | 0.0500 | 500 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | readout_error | 0.0500 | 1000 | 100.0000 | 0.9231 | 0.2000 | 0.0000 |
| bell_state | readout_error | 0.0500 | 2000 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | readout_error | 0.1000 | 500 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| bell_state | readout_error | 0.1000 | 1000 | 100.0000 | 0.9231 | 0.2000 | 0.0000 |
| bell_state | readout_error | 0.1000 | 2000 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| ghz_state | depolarizing | 0.0010 | 500 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |
| ghz_state | depolarizing | 0.0010 | 1000 | 100.0000 | 1.0000 | 0.0000 | 0.0000 |

## 4. Observed Research Findings (Quick Mode Run, Seed=42)

Based strictly on the executed Qiskit Aer experiments recorded above:

1. **Mutation Operator Sensitivity**:
   - Across 36 generated mutants (12 per circuit), all 36 were structurally valid (0 invalid), 24 were killed, 1 survived (`gate_replacement` on `quantum_teleportation`), and 11 were confirmed behaviorally equivalent (`gate_insertion` Z/phase gates that commute with Z-basis measurement, Hermitian `gate_inversion`, and `rz`/`p` Z-basis equivalents), yielding an overall equivalence-adjusted mutation score of **96.00%** (`bell_state`: 100.00%, `ghz_state`: 100.00%, `quantum_teleportation`: 88.89%).
   - `gate_deletion` (7/7 killed, 100.00%) and `cnot_mutation` (3/3 killed, 100.00%) were consistently detected across all circuits.

2. **Circuit Complexity vs. Minimum Shot Budget**:
   - At a 90.0% detection reliability target under ideal simulation, `bell_state` reached 96.92% accuracy at **100 shots** and `ghz_state` reached 90.77% accuracy at **100 shots**.
   - By contrast, `quantum_teleportation` achieved 73.85% at 100 shots (FNR=0.3556), 86.15% at 500 shots, and 89.23% at 2000 shots (FNR=0.1333), demonstrating that deeper dynamic circuits with continuous rotation gates require substantially larger shot budgets than simple Clifford entangled states.

3. **Noise Impact on False Positives, False Negatives, and Optimal Shot Budget**:
   - Under `depolarizing` noise, increasing error probability from `0.001` to `0.100` reduced mean detection accuracy across circuits from **0.9573** to **0.8291**, reduced mean mutation score from **93.83%** to **90.12%**, compressed mean TVD from **0.2687** to **0.2349**, raised FNR from **0.0617** to **0.0988**, and raised FPR from **0.0000** to **0.2667** (because logically equivalent mutants containing extra gates accumulate additional physical gate noise).
   - Under `amplitude_damping` (`0.001` -> `0.100`), mean detection accuracy dropped from **0.9402** to **0.8718** and FPR rose from **0.0278** to **0.1889**.
   - Under `readout_error` (`0.001` -> `0.100`), mean detection accuracy fell from **0.9487** to **0.9060**, mutation score dropped from **92.59%** to **89.97%**, and FNR rose from **0.0741** to **0.1003**.
   - Under `phase_damping`, computational Z-basis distributions remained largely invariant (`mutation_score` 92.59%, `detection_accuracy` 0.9402 across all tested probabilities).
