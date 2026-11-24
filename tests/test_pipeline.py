"""End-to-end checks for the eval/ scripts on eval/fixtures."""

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
CHECK = REPO_ROOT / "eval" / "check_generations.py"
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


def run_raw(script, *args):
    return subprocess.run(
        [sys.executable, str(script), *map(str, args)],
        capture_output=True, text=True, cwd=REPO_ROOT,
    )


def run_script(script, *args):
    result = run_raw(script, *args)
    assert result.returncode == 0, f"{script.name} failed:\n{result.stdout}\n{result.stderr}"
    return result.stdout


def run_build(generations, problems, out_dir):
    run_script(BUILD, "--generations", generations, "--problems", problems, "--out-dir", out_dir,
               "--conditions", *CONDITIONS)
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


def copy_fixtures(tmp_path, splits=None, extra_problems=()):
    """Temp copy of the fixtures; `splits` maps problem_id -> new split."""
    problems = read_jsonl(PROBLEMS)
    for p in problems:
        p["split"] = (splits or {}).get(p["problem_id"], p["split"])
    gens, probs = tmp_path / "generations.jsonl", tmp_path / "problems.jsonl"
    write_jsonl(gens, read_jsonl(GENERATIONS))
    write_jsonl(probs, problems + list(extra_problems))
    return gens, probs


@pytest.fixture
def p3_test_fixtures(tmp_path):
    """Temp copy of the fixtures with p3 marked as split 'test'."""
    return copy_fixtures(tmp_path, {"p3": "test"})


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


def test_training_prompts_are_none_prompts_without_hint(train_files):
    # Real prompts write "Hint." and the fixtures write "Hint:", so match on the
    # exact "none" prompt and on "hint" in any capitalization, not on one spelling.
    none_prompts = set(prompt_to_problem())
    for condition, rows in train_files.items():
        for r in rows:
            assert r["prompt"] in none_prompts, (condition, r["prompt"])
            assert "hint" not in r["prompt"].lower(), (condition, r["prompt"])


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


def test_evaluate_accepts_any_split_name(tmp_path):
    gens, probs = copy_fixtures(tmp_path, {"p3": "test_hard"})
    rows = read_jsonl(gens)

    stdout, results = run_evaluate(gens, probs, tmp_path / "results.json", "--split", "test_hard")
    assert "Split filter: test_hard" in stdout
    for condition in CONDITIONS:
        p3_rows = [r for r in rows if r["condition"] == condition and r["problem_id"] == "p3"]
        assert results[condition]["n_samples"] == len(p3_rows), condition


def test_evaluate_unknown_split_errors_with_existing_splits(tmp_path):
    gens, probs = copy_fixtures(tmp_path, {"p3": "test"})
    result = run_raw(EVALUATE, "--generations", gens, "--problems", probs,
                     "--json-out", tmp_path / "results.json", "--split", "test_hard")
    assert result.returncode != 0
    assert "test_hard" in result.stderr
    assert "Splits that exist: test, train" in result.stderr
    assert not (tmp_path / "results.json").exists()


def test_evaluate_split_with_no_generation_rows(tmp_path):
    # The split exists in the problems file, but no generation row belongs to it.
    p4 = {**read_jsonl(PROBLEMS)[0], "problem_id": "p4", "split": "test"}
    gens, probs = copy_fixtures(tmp_path, extra_problems=[p4])
    stdout, results = run_evaluate(gens, probs, tmp_path / "results.json", "--split", "test")
    assert results == {}
    assert "No generation rows to score." in stdout


# ---------- check_generations ----------

def write_mutated(tmp_path, line_no, mutate):
    """Copy of the generations fixture with mutate(row) applied to the given 1-based line."""
    rows = read_jsonl(GENERATIONS)
    mutate(rows[line_no - 1])
    path = tmp_path / "generations.jsonl"
    write_jsonl(path, rows)
    return path


def set_field(field, value):
    return lambda row: row.__setitem__(field, value)


def test_check_accepts_fixture():
    for extra in [(), ("--problems", PROBLEMS), ("--problems", PROBLEMS, "--require-valid")]:
        result = run_raw(CHECK, GENERATIONS, *extra)
        assert result.returncode == 0, (extra, result.stdout, result.stderr)
        assert "Rows checked: 13  Errors: 0" in result.stdout
        assert result.stdout.rstrip().endswith("OK")


def test_check_counts_empty_plans(tmp_path):
    path = write_mutated(tmp_path, 3, set_field("parsed_plan", []))  # p2 none, valid false
    result = run_raw(CHECK, path, "--problems", PROBLEMS)
    assert result.returncode == 0, result.stdout
    assert "Rows with empty parsed_plan: 1" in result.stdout


@pytest.mark.parametrize("field", [
    "model", "problem_id", "condition", "sample", "hint_len",
    "prompt", "raw_output", "parsed_plan", "valid",
])
def test_check_rejects_missing_field(tmp_path, field):
    path = write_mutated(tmp_path, 2, lambda row: row.pop(field))
    result = run_raw(CHECK, path)
    assert result.returncode == 1
    assert f"line 2: missing field '{field}'" in result.stdout
    assert "OK" not in result.stdout


@pytest.mark.parametrize("field,value", [
    ("model", ""),
    ("model", 0),
    ("problem_id", 1),
    ("condition", "hint_only"),
    ("sample", "0"),
    ("sample", -1),
    ("sample", 0.0),
    ("hint_len", True),
    ("prompt", None),
    ("raw_output", ["(pick-up a)"]),
    ("parsed_plan", "(pick-up a)"),
    ("parsed_plan", ["(pick-up a)", 3]),
    ("valid", "true"),
    ("valid", 1),
])
def test_check_rejects_wrong_type(tmp_path, field, value):
    path = write_mutated(tmp_path, 5, set_field(field, value))
    result = run_raw(CHECK, path)
    assert result.returncode == 1, result.stdout
    assert f"line 5: '{field}'" in result.stdout or f"line 5: unknown {field}" in result.stdout


def test_check_null_valid_needs_require_valid(tmp_path):
    path = write_mutated(tmp_path, 5, set_field("valid", None))
    assert run_raw(CHECK, path).returncode == 0
    result = run_raw(CHECK, path, "--require-valid")
    assert result.returncode == 1
    assert "line 5: 'valid' must be true or false" in result.stdout


def test_check_rejects_nonzero_hint_len_on_none(tmp_path):
    path = write_mutated(tmp_path, 1, set_field("hint_len", 2))
    result = run_raw(CHECK, path)
    assert result.returncode == 1
    assert "line 1: hint_len must be 0 for condition 'none', got 2" in result.stdout


def test_check_rejects_missing_hint_prefix(tmp_path):
    # Line 8 is p1 / first_30 (hint_len 2, valid); drop the second hint action.
    def drop_second_action(row):
        assert row["condition"] == "first_30" and row["hint_len"] == 2 and row["valid"] is True
        del row["parsed_plan"][1]

    path = write_mutated(tmp_path, 8, drop_second_action)
    assert run_raw(CHECK, path).returncode == 0  # only checked against gold plans
    result = run_raw(CHECK, path, "--problems", PROBLEMS)
    assert result.returncode == 1
    assert "line 8: plan does not start with the 2-action hint" in result.stdout


@pytest.mark.parametrize("valid", [None, False])
def test_check_rejects_missing_hint_prefix_on_unvalidated_plan(tmp_path, valid):
    # Line 5 is p1 / first_action (hint_len 1). The prefix check doesn't depend on "valid".
    def replace_hint_action(row):
        assert row["condition"] == "first_action" and row["hint_len"] == 1
        row["valid"] = valid
        row["parsed_plan"][0] = "(pick-up b)"

    path = write_mutated(tmp_path, 5, replace_hint_action)
    result = run_raw(CHECK, path, "--problems", PROBLEMS)
    assert result.returncode == 1, result.stdout
    assert "line 5: plan does not start with the 1-action hint" in result.stdout
    assert "Errors: 1" in result.stdout


def test_check_rejects_unknown_problem_id(tmp_path):
    path = write_mutated(tmp_path, 4, set_field("problem_id", "p99"))
    result = run_raw(CHECK, path, "--problems", PROBLEMS)
    assert result.returncode == 1
    assert 'line 4: problem_id "p99" is not in the problems file' in result.stdout


def test_check_reports_every_error(tmp_path):
    rows = read_jsonl(GENERATIONS)
    del rows[0]["model"]
    rows[2]["sample"] = "x"
    path = tmp_path / "generations.jsonl"
    write_jsonl(path, rows)
    with open(path, "a", encoding="utf-8") as f:
        f.write("{not json\n")

    result = run_raw(CHECK, path)
    assert result.returncode == 1
    assert "line 1: missing field 'model'" in result.stdout
    assert "line 3: 'sample'" in result.stdout
    assert "line 14: invalid JSON" in result.stdout
    assert "Rows checked: 14  Errors: 3" in result.stdout
