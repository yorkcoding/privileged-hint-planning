"""Build per-condition SFT datasets from model generations.

Usage:
    python eval/build_dataset.py --generations PATH --problems PATH --out-dir PATH [--model M0]
        [--conditions none first_50 ...]

For each condition (--conditions, default: the list in configs/config.yaml), writes out-dir/train_<condition>.jsonl
with {"prompt", "completion"} rows. Prompts never contain a hint: every
condition uses the problem's "none" prompt. Only problems with split "train"
in the problems file are used; generation rows for other problems are skipped.
Only problems with a valid plan in every condition are kept, so all conditions
train on the same problems.
"""

import argparse
import json
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = REPO_ROOT / "configs" / "config.yaml"
NO_HINT_CONDITION = "none"
TRAIN_SPLIT = "train"


def load_jsonl(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise ValueError(f"{path}:{line_no}: invalid JSON ({e})") from e
    return rows


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def load_conditions(config_path=CONFIG_PATH):
    with open(config_path, encoding="utf-8") as f:
        config = yaml.safe_load(f)
    conditions = config.get("conditions")
    if not conditions:
        raise ValueError(f"No 'conditions' list in {config_path}")
    return list(conditions)


def rows_for_model(rows, model):
    return [r for r in rows if r.get("model") == model]


def split_train_rows(rows, problems):
    """Keep rows whose problem is in the train split.

    Returns (kept_rows, skipped_counts) where skipped_counts has keys
    "not_train" (problem has another split) and "unknown" (not in problems file).
    """
    splits = {p["problem_id"]: p.get("split") for p in problems}
    kept = []
    skipped = {"not_train": 0, "unknown": 0}
    for row in rows:
        pid = row["problem_id"]
        if pid not in splits:
            skipped["unknown"] += 1
        elif splits[pid] != TRAIN_SPLIT:
            skipped["not_train"] += 1
        else:
            kept.append(row)
    return kept, skipped


def valid_rows(rows):
    return [r for r in rows if r.get("valid") is True]


def first_valid_per_key(valid_rows):
    """Map (condition, problem_id) -> the valid row with the lowest sample number."""
    best = {}
    for row in valid_rows:
        key = (row["condition"], row["problem_id"])
        if key not in best or int(row["sample"]) < int(best[key]["sample"]):
            best[key] = row
    return best


def problems_by_condition(best, conditions):
    by_cond = {c: set() for c in conditions}
    for condition, problem_id in best:
        if condition in by_cond:
            by_cond[condition].add(problem_id)
    return by_cond


def equalize(by_cond):
    """Problem ids that have a valid plan in every condition."""
    sets = list(by_cond.values())
    return set.intersection(*sets) if sets else set()


def none_prompts(rows):
    """Map problem_id -> the hint-free prompt from its 'none' row (lowest sample)."""
    prompts = {}
    samples = {}
    for row in rows:
        if row.get("condition") != NO_HINT_CONDITION:
            continue
        pid, sample = row["problem_id"], int(row["sample"])
        if pid not in samples or sample < samples[pid]:
            prompts[pid], samples[pid] = row["prompt"], sample
    return prompts


def build_examples(best, condition, keep_ids, prompts):
    missing = sorted(pid for pid in keep_ids if pid not in prompts)
    if missing:
        raise ValueError(
            f"No '{NO_HINT_CONDITION}' prompt found for problem ids {missing}; "
            "cannot build hint-free training prompts."
        )
    return [
        {
            "prompt": prompts[pid],
            "completion": "\n".join(best[(condition, pid)]["parsed_plan"]),
        }
        for pid in sorted(keep_ids)
    ]


def print_summary(conditions, valid, by_cond, keep_ids, skipped):
    valid_counts = {c: 0 for c in conditions}
    for row in valid:
        if row["condition"] in valid_counts:
            valid_counts[row["condition"]] += 1
    print(f"{'condition':<15}{'valid samples':>15}{'valid problems':>16}{'kept':>8}")
    for c in conditions:
        print(f"{c:<15}{valid_counts[c]:>15}{len(by_cond[c]):>16}{len(keep_ids):>8}")
    print(
        f"Skipped {sum(skipped.values())} generation rows: "
        f"{skipped['not_train']} non-train split, "
        f"{skipped['unknown']} not in problems file"
    )


def parse_args():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--generations", required=True, type=Path)
    p.add_argument("--problems", required=True, type=Path)
    p.add_argument("--out-dir", required=True, type=Path)
    p.add_argument("--model", default="M0")
    p.add_argument("--conditions", nargs="+", default=None,
                   help="conditions to equalize and write (default: configs/config.yaml)")
    return p.parse_args()


def main():
    args = parse_args()
    conditions = args.conditions or load_conditions()
    generations = load_jsonl(args.generations)
    problems = load_jsonl(args.problems)

    train_rows, skipped = split_train_rows(
        rows_for_model(generations, args.model), problems
    )
    valid = valid_rows(train_rows)
    best = first_valid_per_key(valid)
    by_cond = problems_by_condition(best, conditions)
    keep_ids = equalize(by_cond)
    prompts = none_prompts(train_rows)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    for condition in conditions:
        examples = build_examples(best, condition, keep_ids, prompts)
        write_jsonl(args.out_dir / f"train_{condition}.jsonl", examples)

    print(f"model={args.model}  conditions={conditions}")
    print_summary(conditions, valid, by_cond, keep_ids, skipped)
    print(f"Wrote {len(conditions)} files to {args.out_dir}")


if __name__ == "__main__":
    main()
