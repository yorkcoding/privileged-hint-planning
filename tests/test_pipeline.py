"""End-to-end checks for eval/build_dataset.py and eval/evaluate.py on eval/fixtures."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPO_ROOT / "eval" / "fixtures"
GENERATIONS = FIXTURES / "generations.jsonl"
PROBLEMS = FIXTURES / "problems.jsonl"
BUILD = REPO_ROOT / "eval" / "build_dataset.py"
EVALUATE = REPO_ROOT / "eval" / "evaluate.py"
CONDITIONS = ["none", "first_action", "first_30", "full"]

EXPECTED_METRICS = {
    # condition: (yield, solve_rate, exact_copy, overlap_beyond_hint)
    "none": (0.75, 0.67, 0.33, 0.56),
    "first_action": (1.00, 1.00, 0.67, 0.80),
    "first_30": (0.67, 0.67, 1.00, 1.00),
    "full": (1.00, 1.00, 1.00, None),
}


# ---------- helpers ----------

def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")


def run_script(script, *args):
    result = subprocess.run(
        [sys.executable, str(script), *map(str, args)],
        capture_output=True, text=True, cwd=REPO_ROOT,
    )
    assert result.returncode == 0, f"{script.name} failed:\n{result.stdout}\n{result.stderr}"
    return result.stdout


def run_build(generations, problems, out_dir):
    run_script(BUILD, "--generations", generations, "--problems", problems, "--out-dir", out_dir)
    return {c: read_jsonl(out_dir / f"train_{c}.jsonl") for c in CONDITIONS}


def run_evaluate(generations, problems, json_out, *extra):
    stdout = run_script(
        EVALUATE, "--generations", generations, "--problems", problems,
        "--json-out", json_out, *extra,
    )
    with open(json_out, encoding="utf-8") as f:
        results = json.load(f)
    return stdout, {r["condition"]: r for r in results if r["model"] == "M0"}


def prompt_to_problem():
    """Map each hint-free prompt in the fixture back to its problem_id."""
    return {r["prompt"]: r["problem_id"] for r in read_jsonl(GENERATIONS) if r["condition"] == "none"}


def fixture_row(problem_id, condition, sample):
    return next(
        r for r in read_jsonl(GENERATIONS)
        if r["model"] == "M0" and r["problem_id"] == problem_id
        and r["condition"] == condition and r["sample"] == sample
    )


@pytest.fixture(scope="module")
def train_files(tmp_path_factory):
    return run_build(GENERATIONS, PROBLEMS, tmp_path_factory.mktemp("train"))


@pytest.fixture
def p3_test_fixtures(tmp_path):
    """Temp copy of the fixtures with p3 marked as split 'test'."""
    problems = read_jsonl(PROBLEMS)
    for p in problems:
        if p["problem_id"] == "p3":
            p["split"] = "test"
    gens, probs = tmp_path / "generations.jsonl", tmp_path / "problems.jsonl"
    write_jsonl(gens, read_jsonl(GENERATIONS))
    write_jsonl(probs, problems)
    return gens, probs


# ---------- evaluate ----------

@pytest.mark.parametrize("condition", CONDITIONS)
def test_evaluate_metrics(tmp_path, condition):
    _, results = run_evaluate(GENERATIONS, PROBLEMS, tmp_path / "results.json")
    got = results[condition]
    exp_yield, exp_solve, exp_exact, exp_overlap = EXPECTED_METRICS[condition]

    assert got["yield"] == pytest.approx(exp_yield, abs=0.01)
    assert got["solve_rate"] == pytest.approx(exp_solve, abs=0.01)
    assert got["exact_copy"] == pytest.approx(exp_exact, abs=0.01)
    if exp_overlap is None:
        assert got["overlap_beyond_hint"] is None
    else:
        assert got["overlap_beyond_hint"] == pytest.approx(exp_overlap, abs=0.01)


def test_evaluate_table_columns_are_separated(tmp_path):
    stdout, results = run_evaluate(GENERATIONS, PROBLEMS, tmp_path / "results.json")
    lines = stdout.splitlines()
    header_idx = next(i for i, line in enumerate(lines) if line.startswith("model"))
    table = lines[header_idx: header_idx + 1 + len(results)]

    assert len(table) == 1 + len(CONDITIONS)
    for line in table:
        assert len(line.split()) == 8, repr(line)


# ---------- build_dataset ----------

def test_build_writes_four_files_with_p1_and_p3(train_files):
    to_pid = prompt_to_problem()
    assert set(train_files) == set(CONDITIONS)
    for condition, rows in train_files.items():
        assert len(rows) == 2, condition
        assert [to_pid[r["prompt"]] for r in rows] == ["p1", "p3"], condition
        assert all(set(r) == {"prompt", "completion"} for r in rows), condition


def test_train_none_uses_first_valid_sample(train_files):
    sample0 = "\n".join(fixture_row("p1", "none", 0)["parsed_plan"])
    sample1 = "\n".join(fixture_row("p1", "none", 1)["parsed_plan"])
    assert sample0 != sample1  # otherwise this test proves nothing
    assert train_files["none"][0]["completion"] == sample0


def test_no_training_prompt_has_hint(train_files):
    for condition, rows in train_files.items():
        for r in rows:
            assert "Hint:" not in r["prompt"], condition


# ---------- split filtering (p3 marked test) ----------

def test_build_excludes_test_split_problem(p3_test_fixtures, tmp_path):
    gens, probs = p3_test_fixtures
    files = run_build(gens, probs, tmp_path / "train")
    to_pid = prompt_to_problem()
    for condition, rows in files.items():
        pids = [to_pid[r["prompt"]] for r in rows]
        assert "p3" not in pids, condition
        assert not any("problem p3" in r["prompt"] for r in rows), condition


def test_evaluate_split_train_excludes_test_problem(p3_test_fixtures, tmp_path):
    gens, probs = p3_test_fixtures
    rows = read_jsonl(gens)

    stdout, results = run_evaluate(gens, probs, tmp_path / "results.json", "--split", "train")
    assert "Split filter: train" in stdout
    for condition in CONDITIONS:
        non_p3 = [r for r in rows if r["condition"] == condition and r["problem_id"] != "p3"]
        all_rows = [r for r in rows if r["condition"] == condition]
        assert results[condition]["n_samples"] == len(non_p3) < len(all_rows), condition

    # --split test scores only p3.
    _, test_only = run_evaluate(gens, probs, tmp_path / "test.json", "--split", "test")
    for condition in CONDITIONS:
        p3_rows = [r for r in rows if r["condition"] == condition and r["problem_id"] == "p3"]
        assert test_only[condition]["n_samples"] == len(p3_rows), condition

    # Sanity: without --split, p3's rows are still scored.
    _, unfiltered = run_evaluate(gens, probs, tmp_path / "all.json")
    for condition in CONDITIONS:
        all_rows = [r for r in rows if r["condition"] == condition]
        assert unfiltered[condition]["n_samples"] == len(all_rows), condition


def test_evaluate_split_with_no_matching_rows(tmp_path):
    # Every fixture problem is train, so --split test leaves nothing to score.
    stdout, results = run_evaluate(GENERATIONS, PROBLEMS, tmp_path / "results.json", "--split", "test")
    assert results == {}
    assert "No generation rows to score." in stdout
