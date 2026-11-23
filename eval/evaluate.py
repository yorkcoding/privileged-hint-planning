"""Score generations per (model, condition).

Usage:
    python eval/evaluate.py --generations PATH --problems PATH [--split NAME] [--json-out PATH]

With --split, only rows whose problem has that split in the problems file are scored.
Any split name is accepted (e.g. train, test, test_hard); if no problem has that
split, the script exits with an error listing the splits that exist.

Metrics per group:
  n_samples, n_valid, yield              valid samples / samples
  solve_rate                             problems with >=1 valid sample / problems attempted
  exact_copy                             share of valid samples whose plan equals the gold plan
  overlap_beyond_hint                    pooled over valid samples: matches at positions
                                         hint_len..len(gold)-1 / number of such positions
Metrics with an empty denominator are reported as n/a (null in JSON).
"""

import argparse
import json
import sys
from pathlib import Path

from build_dataset import load_conditions, load_jsonl

METRIC_COLUMNS = ["n_samples", "n_valid", "yield", "solve_rate", "exact_copy", "overlap_beyond_hint"]


def gold_plans(problems):
    return {p["problem_id"]: p["gold_plan"] for p in problems}


def drop_unknown_problems(rows, gold):
    kept = [r for r in rows if r["problem_id"] in gold]
    return kept, len(rows) - len(kept)


def filter_split(rows, problems, split):
    """Keep rows whose problem has the given split; return (kept, n_excluded)."""
    ids = {p["problem_id"] for p in problems if p.get("split") == split}
    kept = [r for r in rows if r["problem_id"] in ids]
    return kept, len(rows) - len(kept)


def available_splits(problems):
    return sorted({p["split"] for p in problems if p.get("split") is not None})


def group_rows(rows):
    groups = {}
    for row in rows:
        groups.setdefault((row["model"], row["condition"]), []).append(row)
    return groups


def ordered_keys(groups, conditions):
    """Models sorted; conditions in config order, then any extra conditions sorted."""
    rank = {c: i for i, c in enumerate(conditions)}
    return sorted(groups, key=lambda k: (k[0], rank.get(k[1], len(rank)), k[1]))


def ratio(num, den):
    return num / den if den else None


def hint_len(row):
    if "hint_len" not in row:
        raise ValueError(
            f"Row for problem {row['problem_id']} / condition {row['condition']} "
            f"/ sample {row.get('sample')} has no hint_len"
        )
    return int(row["hint_len"])


def overlap_counts(plan, gold, start):
    """(matches, positions) for gold positions start..len(gold)-1."""
    positions = range(start, len(gold))
    matches = sum(1 for i in positions if i < len(plan) and plan[i] == gold[i])
    return matches, len(positions)


def score_group(rows, gold):
    valid = [r for r in rows if r.get("valid") is True]
    attempted = {r["problem_id"] for r in rows}
    solved = {r["problem_id"] for r in valid}
    exact = sum(1 for r in valid if r["parsed_plan"] == gold[r["problem_id"]])

    matches = positions = 0
    for r in valid:
        m, p = overlap_counts(r["parsed_plan"], gold[r["problem_id"]], hint_len(r))
        matches += m
        positions += p

    return {
        "n_samples": len(rows),
        "n_valid": len(valid),
        "yield": ratio(len(valid), len(rows)),
        "solve_rate": ratio(len(solved), len(attempted)),
        "exact_copy": ratio(exact, len(valid)),
        "overlap_beyond_hint": ratio(matches, positions),
    }


def evaluate(rows, gold, conditions):
    groups = group_rows(rows)
    return [
        {"model": model, "condition": cond, **score_group(groups[(model, cond)], gold)}
        for model, cond in ordered_keys(groups, conditions)
    ]


def fmt(value):
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


def print_table(results):
    if not results:
        print("No generation rows to score.")
        return
    headers = ["model", "condition"] + METRIC_COLUMNS
    cells = [[fmt(r[h]) for h in headers] for r in results]
    widths = [max([len(h)] + [len(row[i]) for row in cells]) for i, h in enumerate(headers)]
    print("  ".join(h.ljust(w) if i < 2 else h.rjust(w) for i, (h, w) in enumerate(zip(headers, widths))))
    for row in cells:
        print("  ".join(c.ljust(w) if i < 2 else c.rjust(w) for i, (c, w) in enumerate(zip(row, widths))))


def write_json(path, results):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(results, f, indent=2)
        f.write("\n")


def parse_args():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--generations", required=True, type=Path)
    p.add_argument("--problems", required=True, type=Path)
    p.add_argument("--split", metavar="NAME",
                   help="only score problems with this split, e.g. train, test, test_hard (default: all)")
    p.add_argument("--json-out", type=Path)
    return p.parse_args()


def main():
    args = parse_args()
    conditions = load_conditions()
    problems = load_jsonl(args.problems)
    if args.split:
        splits = available_splits(problems)
        if args.split not in splits:
            sys.exit(
                f"error: no problems in {args.problems} have split '{args.split}'. "
                f"Splits that exist: {', '.join(splits) if splits else '(none)'}"
            )
    gold = gold_plans(problems)
    rows, skipped = drop_unknown_problems(load_jsonl(args.generations), gold)

    if args.split:
        rows, excluded = filter_split(rows, problems, args.split)
        print(f"Split filter: {args.split} only ({excluded} rows from other splits excluded)")
    else:
        print("Split filter: none (scoring all splits)")

    results = evaluate(rows, gold, conditions)
    print_table(results)
    if skipped:
        print(f"Skipped {skipped} generation rows whose problem_id is not in the problems file")
    if args.json_out:
        write_json(args.json_out, results)
        print(f"Wrote {args.json_out}")


if __name__ == "__main__":
    main()
