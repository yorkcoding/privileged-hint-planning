"""Check that a generations JSONL file matches the pipeline's row format.

Usage:
    python eval/check_generations.py FILE [--problems PROBLEMS_FILE] [--require-valid]

Every row must have:
  model        non-empty str
  problem_id   str
  condition    str, one of the conditions in configs/config.yaml
  sample       int >= 0
  hint_len     int >= 0, and 0 when condition is "none"
  prompt       str
  raw_output   str
  parsed_plan  list of str
  valid        bool (null is also accepted unless --require-valid is given)

With --problems, every problem_id must exist in the problems file, hint_len must
not exceed the gold plan length, and every row with hint_len > 0 must have a
parsed_plan that starts with the first hint_len actions of the gold plan. This
applies whatever "valid" says: parsed_plan is always the hinted actions plus
the model's continuation.

Prints each problem with its line number, then a summary. Exits with code 1 if
any problem was found.
"""

import argparse
import json
import sys
from pathlib import Path

from build_dataset import load_conditions, load_jsonl

NO_HINT_CONDITION = "none"


def is_int(value):
    # bool is a subclass of int; true/false is not a valid count.
    return isinstance(value, int) and not isinstance(value, bool)


def is_str_list(value):
    return isinstance(value, list) and all(isinstance(x, str) for x in value)


def field_errors(row, conditions, require_valid):
    """Messages for missing or mistyped fields in one row."""
    checks = {
        "model": (lambda v: isinstance(v, str) and v != "", "a non-empty string"),
        "problem_id": (lambda v: isinstance(v, str), "a string"),
        "condition": (lambda v: isinstance(v, str), "a string"),
        "sample": (lambda v: is_int(v) and v >= 0, "an int >= 0"),
        "hint_len": (lambda v: is_int(v) and v >= 0, "an int >= 0"),
        "prompt": (lambda v: isinstance(v, str), "a string"),
        "raw_output": (lambda v: isinstance(v, str), "a string"),
        "parsed_plan": (is_str_list, "a list of strings"),
        "valid": (
            (lambda v: isinstance(v, bool), "true or false (--require-valid)")
            if require_valid
            else (lambda v: v is None or isinstance(v, bool), "true, false or null")
        ),
    }
    errors = []
    for field, (ok, expected) in checks.items():
        if field not in row:
            errors.append(f"missing field '{field}'")
        elif not ok(row[field]):
            errors.append(f"'{field}' must be {expected}, got {json.dumps(row[field])}")

    if isinstance(row.get("condition"), str) and row["condition"] not in conditions:
        errors.append(f"unknown condition {json.dumps(row['condition'])} (expected one of {conditions})")
    if row.get("condition") == NO_HINT_CONDITION and is_int(row.get("hint_len")) and row["hint_len"] != 0:
        errors.append(f"hint_len must be 0 for condition '{NO_HINT_CONDITION}', got {row['hint_len']}")
    return errors


def gold_errors(row, gold):
    """Messages from checking one row against the problems file."""
    pid = row.get("problem_id")
    if not isinstance(pid, str):
        return []  # already reported by field_errors
    if pid not in gold:
        return [f"problem_id {json.dumps(pid)} is not in the problems file"]

    plan, hint_len = gold[pid], row.get("hint_len")
    if not is_int(hint_len) or hint_len <= 0:
        return []
    if hint_len > len(plan):
        return [f"hint_len {hint_len} is longer than the gold plan for {pid} ({len(plan)} actions)"]
    parsed = row.get("parsed_plan")
    if is_str_list(parsed) and parsed[:hint_len] != plan[:hint_len]:
        return [
            f"plan does not start with the {hint_len}-action hint: "
            f"expected {plan[:hint_len]}, got {parsed[:hint_len]}"
        ]
    return []


def check_file(path, conditions, gold=None, require_valid=False):
    """Return (messages, n_rows, n_empty_plans); each message starts with its line number."""
    messages = []
    n_rows = n_empty = 0
    with open(path, encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            if not line.strip():
                continue
            n_rows += 1
            try:
                row = json.loads(line)
            except json.JSONDecodeError as e:
                messages.append(f"line {line_no}: invalid JSON ({e})")
                continue
            if not isinstance(row, dict):
                messages.append(f"line {line_no}: expected a JSON object, got {type(row).__name__}")
                continue

            errors = field_errors(row, conditions, require_valid)
            if gold is not None:
                errors += gold_errors(row, gold)
            messages += [f"line {line_no}: {e}" for e in errors]
            if row.get("parsed_plan") == []:
                n_empty += 1

    if n_rows == 0:
        messages.append(f"{path} has no rows")
    return messages, n_rows, n_empty


def parse_args():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("file", type=Path, help="generations JSONL file")
    p.add_argument("--problems", type=Path,
                   help="problems JSONL file; checks problem ids and hint prefixes against gold plans")
    p.add_argument("--require-valid", action="store_true",
                   help="reject rows whose 'valid' is null (use after VAL has run)")
    return p.parse_args()


def main():
    args = parse_args()
    conditions = load_conditions()
    gold = None
    if args.problems:
        gold = {p["problem_id"]: p["gold_plan"] for p in load_jsonl(args.problems)}

    messages, n_rows, n_empty = check_file(args.file, conditions, gold, args.require_valid)
    for message in messages:
        print(message)
    print(f"Rows checked: {n_rows}  Errors: {len(messages)}  Rows with empty parsed_plan: {n_empty}")
    if messages:
        sys.exit(1)
    print("OK")


if __name__ == "__main__":
    main()
