""""

Randomly Generate valid Blocks World problems with shortest gold plans
(Use BFS to find shortest paths).

"""
import argparse
import glob
import json
import os
import random
import shutil
import sys
from collections import deque


REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)

from val_validate import validate_dataset  # noqa: E402

#State: (stacks, holding) <- Tuple
#   Stack   = Tuple of Stacks, each a tuple of block names, bottom to top
#   holding = the block in the hand, or None if the hand is empty (can only be holding one block at a time) 

def canon(stacks):
    """
    One fixed spelling per arrangement: tuples (hashable), sorted, no empty stacks

    Args:
        stacks (list[str]): A list containing stacks
    """
    return tuple(sorted(tuple(s) for s in stacks if s))

def successors(state):
    """Yield (action, next_state) for every legal move from this state."""
    stacks, holding = state
    if holding is None:                        
        for i, s in enumerate(stacks):
            top = s[-1]
            rest = stacks[:i] + stacks[i + 1:]  
            if len(s) == 1:                     
                yield f"(pick-up {top})", (canon(rest), top)
            else:                                
                yield f"(unstack {top} {s[-2]})", (canon(rest + (s[:-1],)), top)
    else:                                       
        yield f"(put-down {holding})", (canon(stacks + ((holding,),)), None)
        for i, s in enumerate(stacks):
            rest = stacks[:i] + stacks[i + 1:]
            yield f"(stack {holding} {s[-1]})", (canon(rest + (s + (holding,),)), None)
            
def satisfies(state, goal_on):
    """goal_on is a set of (x, y) pairs, meaning 'x is directly on y'."""
    stacks, _ = state
    on = {(s[k + 1], s[k]) for s in stacks for k in range(len(s) - 1)}
    return goal_on <= on                      # <= on sets means "is a subset of"


def bfs(start, goal_on):
    frontier = deque([start])                 # states to explore, oldest first
    parent = {start: None}                    # state -> (previous state, action taken)
    while frontier:
        state = frontier.popleft()
        if satisfies(state, goal_on):         # first goal found = shortest plan
            plan = []
            while parent[state] is not None:  # walk backwards to the start
                state, action = parent[state]
                plan.append(action)
            return plan[::-1]                 # reverse it into forward order
        for action, nxt in successors(state):
            if nxt not in parent:             # never revisit a state
                parent[nxt] = (state, action)
                frontier.append(nxt)
    return None

def on_facts(stacks):
    """The 'x is on y' facts for an arrangement, e.g. {('object_1', 'object_3')}."""
    return {(s[k + 1], s[k]) for s in stacks for k in range(len(s) - 1)}


def random_arrangement(blocks, rng):
    """Shuffle the blocks, then randomly cut the order into stacks."""
    order = blocks[:]
    rng.shuffle(order)
    stacks, current = [], [order[0]]
    for b in order[1:]:
        if rng.random() < 0.5:           # coin flip: start a new stack on the table
            stacks.append(tuple(current))
            current = [b]
        else:                            # or put b on top of the current stack
            current.append(b)
    stacks.append(tuple(current))
    return canon(stacks)


def make_problems(n, count, rng, seen):
    """Make up to `count` new problems with n blocks: (start_stacks, goal_on, plan)."""
    blocks = [f"object_{i}" for i in range(n)]
    out, attempts = [], 0
    while len(out) < count and attempts < count * 50:
        attempts += 1
        start = random_arrangement(blocks, rng)
        goal_on = on_facts(random_arrangement(blocks, rng))
        if not goal_on:                          # goal must ask for something
            continue
        if satisfies((start, None), goal_on):    # start must differ from goal
            continue
        key = (start, frozenset(goal_on))
        if key in seen:                          # no duplicates
            continue
        seen.add(key)
        out.append((start, goal_on, bfs((start, None), goal_on)))
    if len(out) < count:
        print(f"WARNING: only made {len(out)}/{count} unique {n}-block problems")
    return out

def problem_pddl(n, stacks, goal_on):
    """Turn a start arrangement + goal into a PDDL problem, same layout as Data/blocksworld."""
    objs = sorted(b for s in stacks for b in s)
    init = ["(handempty)"]
    for s in stacks:
        init.append(f"(ontable {s[0]})")                                  # bottom block
        init += [f"(on {s[k + 1]} {s[k]})" for k in range(len(s) - 1)]   # each block on the one below
        init.append(f"(clear {s[-1]})")                                   # top block
    goal = "\n".join(f"(on {x} {y})" for x, y in sorted(goal_on))
    return (f"(define (problem bw-rand-{n})\n(:domain blocksworld-4ops)\n"
            f"(:objects {' '.join(objs)} )\n(:init\n" + "\n".join(init) + "\n)\n"
            f"(:goal\n(and\n{goal})\n)\n)\n")


def write_problem(out_dir, name, n, stacks, goal_on, plan):
    with open(os.path.join(out_dir, "adapted_instances", name + ".pddl"), "w") as f:
        f.write(problem_pddl(n, stacks, goal_on))
    with open(os.path.join(out_dir, "adapted_gold_plans", name + "_gold_plan.txt"), "w") as f:
        f.write("\n".join(plan) + f"\n; cost = {len(plan)} (unit cost)\n")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--blocks", type=int, nargs="+", default=[4, 5, 6])
    p.add_argument("--per-count", type=int, default=85, help="problems per block count")
    p.add_argument("--hard-blocks", type=int, nargs="*", default=[7])
    p.add_argument("--hard-count", type=int, default=30)
    p.add_argument("--test-frac", type=float, default=0.2)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--out-dir", default=os.path.join(REPO, "Data", "blocksworld_generated"))
    p.add_argument("--template-dir", default=os.path.join(REPO, "Data", "blocksworld"))
    args = p.parse_args()

    rng = random.Random(args.seed)
    seen = set()

    # Fresh folder each run, so the same seed always gives the same folder
    if os.path.exists(args.out_dir):
        shutil.rmtree(args.out_dir)
    os.makedirs(os.path.join(args.out_dir, "adapted_instances"))
    os.makedirs(os.path.join(args.out_dir, "adapted_gold_plans"))
    # domain.pddl + description files (skip the mapping, it describes the OLD problems)
    for f in glob.glob(os.path.join(args.template_dir, "*")):
        if os.path.isfile(f) and not f.endswith("instance_object_mappings.json"):
            shutil.copy(f, args.out_dir)

    splits, idx = {}, 0

    def write_all(n, problems):
        nonlocal idx
        names = []
        for stacks, goal_on, plan in problems:
            name = f"instance-{idx}"
            idx += 1
            write_problem(args.out_dir, name, n, stacks, goal_on, plan)
            names.append(name)
        return names

    normal = []
    for n in args.blocks:
        normal += write_all(n, make_problems(n, args.per_count, rng, seen))
    rng.shuffle(normal)
    n_test = round(len(normal) * args.test_frac)
    for i, name in enumerate(normal):
        splits[name] = "test" if i < n_test else "train"

    for n in args.hard_blocks:
        for name in write_all(n, make_problems(n, args.hard_count, rng, seen)):
            splits[name] = "test_hard"

    with open(os.path.join(args.out_dir, "splits.json"), "w") as f:
        json.dump(splits, f, indent=1)
    print("splits:", {s: list(splits.values()).count(s) for s in ("train", "test", "test_hard")})

    r = validate_dataset(args.out_dir)
    for name, report in r["failed"]:
        print(f"VAL FAIL {name}\n{report}")
    print(f"VAL: {len(r['passed'])} passed, {len(r['failed'])} failed, {len(r['skipped'])} skipped")
    sys.exit(1 if r["failed"] else 0)


if __name__ == "__main__":
    main()