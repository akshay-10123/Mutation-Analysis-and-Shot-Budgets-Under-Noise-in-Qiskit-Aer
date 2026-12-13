"""Reproducible labeled dataset generator for ML noise vs. program fault filtering."""

from __future__ import annotations

from typing import Any, Sequence

import pandas as pd

from circuits.circuit_loader import SUPPORTED_CIRCUITS, load_circuit
from ml_noise_filter.feature_extractor import extract_features
from mutation_testing.mutant_generator import MutantGenerator
from mutation_testing.mutation_analyzer import verify_behavioral_equivalence
from reproducibility.random_seed_manager import derive_seed
from simulation.simulation_runner import run_simulation
from test_generation.test_oracle import QuantumTestOracle


def generate_ml_dataset(
    circuits: Sequence[str] | None = None,
    shot_budgets: Sequence[int] | None = None,
    noise_configs: Sequence[tuple[str, float]] | None = None,
    mutants_per_circuit: int = 10,
    control_repeats: int = 6,
    seed: int = 42,
) -> pd.DataFrame:
    """Build a reproducible dataset spanning 4 regimes with independent fault/noise labels.

    Regimes:
      1. clean        (is_faulty=0, is_noisy=0): unmodified circuit vs ideal reference
      2. noisy_clean  (is_faulty=0, is_noisy=1): unmodified/equivalent circuit under noise vs ideal ref
      3. faulty_ideal (is_faulty=1, is_noisy=0): non-equivalent mutant under ideal sim vs ideal ref
      4. faulty_noisy (is_faulty=1, is_noisy=1): non-equivalent mutant under noise vs ideal ref

    Note: Comparing against an ideal (or clean baseline) reference reflects practical
    quantum testing where hardware/simulator noise distorts the candidate output relative to
    the ideal specification, allowing ML to distinguish noise signatures from bug faults.
    """
    target_circuits = list(circuits or SUPPORTED_CIRCUITS)
    budgets = list(shot_budgets or [250, 500, 1000, 2000])
    noises = list(
        noise_configs
        or [
            ("depolarizing", 0.01),
            ("depolarizing", 0.05),
            ("amplitude_damping", 0.05),
            ("phase_damping", 0.05),
            ("readout_error", 0.05),
        ]
    )

    oracle = QuantumTestOracle(alpha=0.05, seed=seed)
    generator = MutantGenerator(seed=seed)
    rows: list[dict[str, Any]] = []

    for c_idx, cname in enumerate(target_circuits):
        c_kwargs = {"measurement_basis": "X"} if cname == "quantum_teleportation" else {}
        orig_qc = load_circuit(cname, **c_kwargs)
        c_seed = derive_seed(seed, "ml_circuit", cname, c_idx)

        mutants = generator.generate_mutants(
            orig_qc, num_mutants=mutants_per_circuit, seed=c_seed
        )
        valid_mutants = [m for m in mutants if m.record.is_valid]
        non_equiv_mutants = []
        equiv_mutants = []
        for m_idx, m in enumerate(valid_mutants):
            is_eq, _ = verify_behavioral_equivalence(orig_qc, m.circuit, seed=c_seed + m_idx)
            if is_eq:
                equiv_mutants.append(m)
            else:
                non_equiv_mutants.append(m)

        for shots in budgets:
            ref_sim = run_simulation(
                orig_qc,
                shots=int(shots),
                noise_model="ideal",
                seed=derive_seed(c_seed, "ref", shots),
            )

            # Regime 1: Clean (unmodified circuit, independent seed)
            for rep in range(control_repeats):
                s_run = derive_seed(c_seed, "clean", shots, rep)
                cand_sim = run_simulation(orig_qc, shots=int(shots), noise_model="ideal", seed=s_run)
                feats = extract_features(ref_sim.counts, cand_sim.counts, orig_qc, orig_qc, oracle=oracle, seed=s_run)
                rows.append(
                    {
                        "circuit_name": cname,
                        "mutant_id": f"CTRL_CLEAN_{rep}",
                        "group_id": f"{cname}__CTRL_GROUP_{rep}",
                        "shots": int(shots),
                        "noise_model": "ideal",
                        "noise_probability": 0.0,
                        "is_faulty": 0,
                        "is_noisy": 0,
                        "regime": "clean",
                        "oracle_flagged": int(feats["stat_p_value"] < 0.05),
                        **feats,
                    }
                )

            # Regime 2: Noisy clean (unmodified controls + equivalent mutants under noise)
            for n_idx, (nm, np_prob) in enumerate(noises):
                for rep in range(max(2, control_repeats // 2)):
                    s_run = derive_seed(c_seed, "noisy_clean", nm, np_prob, shots, rep)
                    cand_sim = run_simulation(
                        orig_qc,
                        shots=int(shots),
                        noise_model=nm,
                        noise_probability=float(np_prob),
                        seed=s_run,
                    )
                    feats = extract_features(ref_sim.counts, cand_sim.counts, orig_qc, orig_qc, oracle=oracle, seed=s_run)
                    rows.append(
                        {
                            "circuit_name": cname,
                            "mutant_id": f"CTRL_NOISY_{rep}",
                            "group_id": f"{cname}__CTRL_GROUP_{rep}",
                            "shots": int(shots),
                            "noise_model": nm,
                            "noise_probability": float(np_prob),
                            "is_faulty": 0,
                            "is_noisy": 1,
                            "regime": "noisy_clean",
                            "oracle_flagged": int(feats["stat_p_value"] < 0.05),
                            **feats,
                        }
                    )

                for eq_m in equiv_mutants:
                    s_run = derive_seed(c_seed, "noisy_eq", eq_m.mutant_id, nm, np_prob, shots)
                    cand_sim = run_simulation(
                        eq_m.circuit,
                        shots=int(shots),
                        noise_model=nm,
                        noise_probability=float(np_prob),
                        seed=s_run,
                    )
                    feats = extract_features(ref_sim.counts, cand_sim.counts, orig_qc, eq_m.circuit, oracle=oracle, seed=s_run)
                    rows.append(
                        {
                            "circuit_name": cname,
                            "mutant_id": eq_m.mutant_id,
                            "group_id": f"{cname}__{eq_m.mutant_id}",
                            "shots": int(shots),
                            "noise_model": nm,
                            "noise_probability": float(np_prob),
                            "is_faulty": 0,
                            "is_noisy": 1,
                            "regime": "noisy_clean",
                            "oracle_flagged": int(feats["stat_p_value"] < 0.05),
                            **feats,
                        }
                    )

            # Regime 3: Faulty ideal (non-equivalent mutants, noiseless)
            for m in non_equiv_mutants:
                s_run = derive_seed(c_seed, "faulty_ideal", m.mutant_id, shots)
                cand_sim = run_simulation(m.circuit, shots=int(shots), noise_model="ideal", seed=s_run)
                feats = extract_features(ref_sim.counts, cand_sim.counts, orig_qc, m.circuit, oracle=oracle, seed=s_run)
                rows.append(
                    {
                        "circuit_name": cname,
                        "mutant_id": m.mutant_id,
                        "group_id": f"{cname}__{m.mutant_id}",
                        "shots": int(shots),
                        "noise_model": "ideal",
                        "noise_probability": 0.0,
                        "is_faulty": 1,
                        "is_noisy": 0,
                        "regime": "faulty_ideal",
                        "oracle_flagged": int(feats["stat_p_value"] < 0.05),
                        **feats,
                    }
                )

            # Regime 4: Faulty noisy (non-equivalent mutants under noise)
            for m in non_equiv_mutants:
                for nm, np_prob in noises:
                    s_run = derive_seed(c_seed, "faulty_noisy", m.mutant_id, nm, np_prob, shots)
                    cand_sim = run_simulation(
                        m.circuit,
                        shots=int(shots),
                        noise_model=nm,
                        noise_probability=float(np_prob),
                        seed=s_run,
                    )
                    feats = extract_features(ref_sim.counts, cand_sim.counts, orig_qc, m.circuit, oracle=oracle, seed=s_run)
                    rows.append(
                        {
                            "circuit_name": cname,
                            "mutant_id": m.mutant_id,
                            "group_id": f"{cname}__{m.mutant_id}",
                            "shots": int(shots),
                            "noise_model": nm,
                            "noise_probability": float(np_prob),
                            "is_faulty": 1,
                            "is_noisy": 1,
                            "regime": "faulty_noisy",
                            "oracle_flagged": int(feats["stat_p_value"] < 0.05),
                            **feats,
                        }
                    )

    return pd.DataFrame(rows)
