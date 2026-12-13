"""Tests for Quito-style Input, Output, and Input-Output coverage criteria."""

from benchmarks.benchmark_loader import get_student_program
from test_generation.coverage.coverage_analyzer import compare_coverage_vs_baseline
from test_generation.coverage.input_coverage import (
    compute_input_coverage,
    generate_input_coverage_suite,
)
from test_generation.coverage.input_output_coverage import (
    compute_input_output_coverage,
    extract_valid_io_pairs,
    generate_ioc_suite,
)
from test_generation.coverage.output_coverage import (
    compute_output_coverage,
    extract_valid_output_domain,
    generate_output_coverage_suite,
)


def test_ic_oc_ioc_metrics_and_suites():
    prog = get_student_program("bernstein_vazirani")
    io_spec = prog.full_io_specification()

    ic_suite = generate_input_coverage_suite(prog.valid_inputs, seed=42)
    assert compute_input_coverage(ic_suite, prog.valid_inputs) == 1.0
    assert compute_input_coverage(ic_suite[:2], prog.valid_inputs) == 0.5

    out_dom = extract_valid_output_domain(io_spec)
    assert out_dom == {"00", "01", "10", "11"}
    oc_suite = generate_output_coverage_suite(io_spec)
    assert len(oc_suite) == 4
    assert compute_output_coverage(set(out_dom), out_dom) == 1.0

    io_pairs = extract_valid_io_pairs(io_spec)
    assert len(io_pairs) == 4
    ioc_suite = generate_ioc_suite(io_spec)
    assert compute_input_output_coverage(io_pairs, io_pairs) == 1.0
    assert len(ioc_suite) == 4


def test_coverage_comparison_runs_on_student_program():
    prog = get_student_program("deutsch_jozsa")
    df = compare_coverage_vs_baseline(prog, num_mutants=4, shots_per_input=250, seed=42)
    assert set(df["strategy"]) == {"Baseline_Single", "Quito_OC", "Quito_IC", "Quito_IOC"}
    assert all(0.0 <= s <= 100.0 for s in df["mutation_score"])
