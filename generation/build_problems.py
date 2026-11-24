"""Make a small problems.jsonl from the AutoPlanBench folders in Data/.

Temporary stand-in until Quinn's real problems.jsonl exists. Same field names as the README.

Run from the repo root:
    python generation/build_problems.py --n 5
"""
import argparse
import glob
import json
import os
import re

RULES = (
    "You are planning in a blocks world. There is a table, a robot hand, and some blocks.\n"
    "Rules:\n"
    "- pick-up x: pick up block x from the table. x must be clear and on the table, and the hand must be empty.\n"
    "- put-down x: put the block you are holding onto the table.\n"
    "- unstack x y: take block x off block y. x must be on y and clear, and the hand must be empty.\n"
    "- stack x y: put the block x you are holding onto block y. y must be clear.\n"
    "The hand can hold only one block. A block is clear when nothing is on top of it."
)


def tokenize(text):
    text = re.sub(r";[^\n]*", "", text)  # drop PDDL comments
    return re.findall(r"\(|\)|[^\s()]+", text.lower())


def read_sexpr(tokens, i=0):
    """Parse one nested (...) expression starting at tokens[i]."""
    assert tokens[i] == "("
    out, i = [], i + 1
    while tokens[i] != ")":
        if tokens[i] == "(":
            sub, i = read_sexpr(tokens, i)
            out.append(sub)
        else:
            out.append(tokens[i])
            i += 1
    return out, i + 1


def section(tree, name):
    for item in tree:
        if isinstance(item, list) and item and item[0] == name:
            return item[1:]
    return []


def facts(items):
    """Flatten (and ...) and return a list of [predicate, args...]."""
    out = []
    for it in items:
        if isinstance(it, list) and it:
            if it[0] == "and":
                out.extend(facts(it[1:]))
            else:
                out.append(it)
    return out


def say(fact):
    pred, args = fact[0].replace("_", "-"), fact[1:]
    if pred == "on" and len(args) == 2:
        return f"{args[0]} is on top of {args[1]}"
    if pred in ("ontable", "on-table") and len(args) == 1:
        return f"{args[0]} is on the table"
    if pred == "clear" and len(args) == 1:
        return f"{args[0]} is clear"
    if pred in ("handempty", "hand-empty", "arm-empty", "armempty"):
        return "the hand is empty"
    if pred == "holding" and len(args) == 1:
        return f"the hand is holding {args[0]}"
    return "(" + " ".join(fact) + ")"  # unknown predicate: keep it as PDDL


def read_gold_plan(path):
    with open(path) as f:
        return [ln.strip().lower() for ln in f if ln.strip().startswith("(")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="Data/blocksworld")
    ap.add_argument("--out", default="problems.jsonl")
    ap.add_argument("--n", type=int, default=5, help="max problems (0 = all)")
    args = ap.parse_args()

    splits = {}
    splits_path = os.path.join(args.data, "splits.json")
    if os.path.exists(splits_path):
        with open(splits_path) as f:
            splits = json.load(f)
            

    files = glob.glob(os.path.join(args.data, "adapted_instances", "*.pddl"))
    files.sort(key=lambda p: int(re.findall(r"\d+", os.path.basename(p))[-1]))
    if not files:
        raise SystemExit(f"No .pddl files found in {args.data}/adapted_instances")

    rows = []
    for path in files:
        name = os.path.basename(path)[: -len(".pddl")]
        plan_path = os.path.join(args.data, "adapted_gold_plans", f"{name}_gold_plan.txt")
        if not os.path.exists(plan_path):
            continue
        with open(path) as f:
            tree, _ = read_sexpr(tokenize(f.read()))
        objects = [o for o in section(tree, ":objects") if isinstance(o, str)]
        if "-" in objects:  # typed objects: "a b - block"
            objects = [o for i, o in enumerate(objects) if o != "-" and objects[i - 1] != "-"]
        init = facts(section(tree, ":init"))
        goal = facts(section(tree, ":goal"))
        plan = read_gold_plan(plan_path)
        if not (init and goal and plan):
            print("skipping", name, "(could not read init/goal/plan)")
            continue
        description = (
            f"{RULES}\n\n"
            f"Blocks: {', '.join(objects)}.\n\n"
            "Initial state: " + "; ".join(say(x) for x in init) + ".\n\n"
            "Goal: " + "; ".join(say(x) for x in goal) + "."
        )
        rows.append({
            "problem_id": f"{os.path.basename(args.data)}/{name}",
            "split": splits.get(name, "train"),
            "description": description,
            "gold_plan": plan,
            "pddl_file": path,
            "num_blocks": len(objects),
            "plan_length": len(plan),
        })
        if len(rows) == args.n:
            break

    with open(args.out, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(f"Wrote {len(rows)} problems to {args.out}\n")
    if rows:
        print("First problem looks like this:\n")
        print(rows[0]["description"])
        print("\nGold plan:", rows[0]["gold_plan"])


if __name__ == "__main__":
    main()
