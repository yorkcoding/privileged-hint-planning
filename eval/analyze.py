"""Figures and tables for the final run.

Run from the repo root:
    python eval/analyze.py [--results results/full] [--problems problems.jsonl] [--out results/figures]

(1) Test solve rate per model (seeds pooled by stripping the trailing _s<seed>):
    mean and sample std across seeds of valid / number of test problems.
(2) Yield curve on the problem_ids in gen_yield_val.jsonl, per hint condition:
    share of problems with at least one valid sample, and share of valid
    samples whose plan is identical to the gold plan.
Writes test_solve_rate.png, yield_curve.png and summary.md to --out.
"""
import argparse
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from build_dataset import load_jsonl

MODEL_ORDER = ["M0", "sft_first_75", "sft_full", "sft_full_all"]
YIELD_SOURCES = [  # (condition, file)
    ("none", "gen_yield_val.jsonl"),
    ("first_action", "gen_yield_val.jsonl"),
    ("first_30", "gen_yield_val.jsonl"),
    ("first_50", "gen_yield_val.jsonl"),
    ("first_75", "gen_train_val.jsonl"),
    ("full", "gen_train_val.jsonl"),
]


def norm(action):
    a = re.sub(r"\s+", " ", action.strip().lower())
    return a.replace("( ", "(").replace(" )", ")")


def same_plan(a, b):
    return [norm(x) for x in a] == [norm(x) for x in b]


def base_label(model):
    return re.sub(r"_s\d+$", "", model)


def md_table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(lines)


def test_solve_rate(results_dir, out_dir):
    rows = load_jsonl(results_dir / "test_all_val.jsonl") + load_jsonl(results_dir / "test_fullall_val.jsonl")
    n_problems = len({r["problem_id"] for r in rows})
    valid = Counter()
    seen = set()
    for r in rows:
        seen.add(r["model"])
        valid[r["model"]] += bool(r["valid"])
    by_label = defaultdict(list)
    for model in sorted(seen):
        by_label[base_label(model)].append(valid[model] / n_problems)
    labels = [m for m in MODEL_ORDER if m in by_label] + sorted(set(by_label) - set(MODEL_ORDER))

    table, means, stds = [], [], []
    for label in labels:
        rates = by_label[label]
        mean = statistics.mean(rates)
        std = statistics.stdev(rates) if len(rates) > 1 else 0.0
        means.append(mean)
        stds.append(std)
        per_seed = ", ".join(f"{round(x * n_problems)}" for x in rates)
        table.append([label, len(rates), per_seed, f"{100 * mean:.1f}%",
                      f"{100 * std:.1f}%" if len(rates) > 1 else "n/a"])

    fig, ax = plt.subplots(figsize=(6, 4))
    ax.bar(labels, [100 * m for m in means], yerr=[100 * s for s in stds], capsize=6, color="#4c72b0")
    ax.set_ylabel(f"Test solve rate (% of {n_problems})")
    ax.set_title("Test solve rate (mean ± std across seeds)")
    ax.set_ylim(0, max(100 * (m + s) for m, s in zip(means, stds)) * 1.25 + 1)
    for i, m in enumerate(means):
        ax.text(i, 100 * (m + stds[i]) + 0.5, f"{100 * m:.1f}%", ha="center", va="bottom", fontsize=9)
    fig.tight_layout()
    fig.savefig(out_dir / "test_solve_rate.png", dpi=150)
    plt.close(fig)

    header = ["model", "seeds", f"valid per seed (/{n_problems})", "mean", "std"]
    return md_table(header, table), n_problems


def yield_curve(results_dir, problems, out_dir):
    gold = {p["problem_id"]: p["gold_plan"] for p in problems}
    files = {f: load_jsonl(results_dir / f) for f in {f for _, f in YIELD_SOURCES}}
    ids = {r["problem_id"] for r in files["gen_yield_val.jsonl"]}

    table, yields, identical = [], [], []
    for condition, f in YIELD_SOURCES:
        rows = [r for r in files[f] if r["condition"] == condition and r["problem_id"] in ids and r["model"] == "M0"]
        samples = Counter(r["problem_id"] for r in rows)
        solved = {r["problem_id"] for r in rows if r["valid"]}
        valid_rows = [r for r in rows if r["valid"]]
        same = sum(same_plan(r["parsed_plan"], gold[r["problem_id"]]) for r in valid_rows)
        y = len(solved) / len(ids)
        g = same / len(valid_rows) if valid_rows else float("nan")
        yields.append(y)
        identical.append(g)
        k = sorted(set(samples.values()))
        table.append([condition, f, len(samples), "/".join(map(str, k)), f"{len(solved)}/{len(ids)} ({100 * y:.0f}%)",
                      f"{same}/{len(valid_rows)} ({100 * g:.0f}%)" if valid_rows else "n/a"])

    conds = [c for c, _ in YIELD_SOURCES]
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(conds, [100 * y for y in yields], marker="o", label="problems with ≥1 valid sample")
    ax.plot(conds, [100 * g for g in identical], marker="s", label="valid plans identical to gold")
    ax.set_xlabel("Hint condition")
    ax.set_ylabel("%")
    ax.set_ylim(0, 105)
    ax.set_title(f"Yield vs hint size (M0, {len(ids)} problems)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_dir / "yield_curve.png", dpi=150)
    plt.close(fig)

    header = ["condition", "source", "problems", "samples/problem", "≥1 valid", "valid = gold"]
    blocks = Counter(p["num_blocks"] for p in problems if p["problem_id"] in ids)
    mix = md_table(["blocks", "problems"], [[b, n] for b, n in sorted(blocks.items())])
    return md_table(header, table), mix, len(ids)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results", type=Path, default=Path("results/full"))
    ap.add_argument("--problems", type=Path, default=Path("problems.jsonl"))
    ap.add_argument("--out", type=Path, default=Path("results/figures"))
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    solve, n_test = test_solve_rate(args.results, args.out)
    yld, mix, n_yield = yield_curve(args.results, load_jsonl(args.problems), args.out)

    summary = "\n\n".join([
        "# Final run summary",
        f"## Test solve rate ({n_test} test problems, std = sample std across seeds)",
        solve,
        "![test solve rate](test_solve_rate.png)",
        f"## Yield curve (M0, {n_yield} problems from gen_yield_val.jsonl)",
        yld,
        "\"valid = gold\" counts valid samples (not problems). For hinted conditions the plan "
        "includes the hint prefix, so `full` is gold by construction.",
        "![yield curve](yield_curve.png)",
        f"## Block-count mix of the {n_yield} yield problems",
        mix,
    ]) + "\n"
    (args.out / "summary.md").write_text(summary, encoding="utf-8")
    print(summary)
    print(f"Wrote {args.out}/test_solve_rate.png, yield_curve.png, summary.md")


if __name__ == "__main__":
    main()
