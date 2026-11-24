"""Run VAL on every parsed_plan in a generations file and write valid: true/false back.

    python generation/validate_generations.py --generations generations.jsonl --problems problems.jsonl
"""
import argparse
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
from val_validate import validate_plan_text  # noqa: E402


def load_jsonl(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def check_plan(problem, parsed_plan):
    """True if VAL accepts parsed_plan (a list of actions) for this problems.jsonl row."""
    if not parsed_plan:                       # parser found no actions -> invalid, skip VAL
        return False
    pddl = problem["pddl_file"]               # e.g. Data/blocksworld_generated/adapted_instances/instance-7.pddl
    if not os.path.isabs(pddl):               # relative paths are relative to the repo root
        pddl = os.path.join(REPO, pddl)
    dataset_dir = os.path.dirname(os.path.dirname(pddl))
    ok, _report = validate_plan_text(dataset_dir, os.path.basename(pddl), "\n".join(parsed_plan))
    return ok

def validate_generations(gen_path, problems_path, out_path):
    problems = {p["problem_id"]: p for p in load_jsonl(problems_path)}   # problem_id -> row
    rows = load_jsonl(gen_path)

    # Fail loudly if a generation points at a problem we don't know about
    missing = sorted({r["problem_id"] for r in rows} - problems.keys())
    if missing:
        raise SystemExit(f"{len(missing)} problem_ids not in {problems_path}, e.g. {missing[:3]}")

    for r in rows:
        r["valid"] = check_plan(problems[r["problem_id"]], r.get("parsed_plan"))

    # Write to a temp file, then swap it in, so a crash never leaves half a file
    tmp = out_path + ".tmp"
    with open(tmp, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    os.replace(tmp, out_path)

    # Summary per (model, condition)
    counts = {}
    for r in rows:
        key = (r.get("model", "?"), r.get("condition", "?"))
        n, v = counts.get(key, (0, 0))
        counts[key] = (n + 1, v + r["valid"])
    for (model, cond), (n, v) in sorted(counts.items()):
        print(f"{model:>8} {cond:>13}: {v}/{n} valid")
    print(f"wrote {len(rows)} rows to {out_path}")
    return rows


def self_check(problems_path):
    """Every gold plan must pass; a plan missing its first step and an empty plan must fail."""
    problems = load_jsonl(problems_path)
    gold_ok = all(check_plan(p, p["gold_plan"]) for p in problems)
    broken_ok = not check_plan(problems[0], problems[0]["gold_plan"][1:])
    empty_ok = not check_plan(problems[0], [])
    print(f"gold plans valid: {gold_ok} | broken plan rejected: {broken_ok} | empty plan rejected: {empty_ok}")
    return gold_ok and broken_ok and empty_ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--generations", help="generations .jsonl to check")
    ap.add_argument("--problems", default="problems.jsonl")
    ap.add_argument("--out", help="where to write the result (default: overwrite --generations)")
    ap.add_argument("--self-check", action="store_true")
    args = ap.parse_args()

    if args.self_check:
        sys.exit(0 if self_check(args.problems) else 1)
    if not args.generations:
        ap.error("--generations is required (or use --self-check)")
    validate_generations(args.generations, args.problems, args.out or args.generations)


if __name__ == "__main__":
    main()