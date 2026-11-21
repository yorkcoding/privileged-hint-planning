"""Turn raw model text into a list of PDDL actions like "(unstack b1 b2)"."""
import re

# Blocks World actions and how many arguments each takes.
# Check these against the domain file / gold plans in data/ and edit if they differ.
ACTIONS = {"pick-up": 1, "put-down": 1, "stack": 2, "unstack": 2}

_ACTION_RE = re.compile(r"\(\s*([a-z][\w-]*)((?:\s+[\w-]+)*)\s*\)")


def parse_plan(raw_output, actions=ACTIONS):
    """Return the actions found after the last 'PLAN:' marker (or in the whole
    text if there is no marker). Unknown actions or wrong argument counts are dropped."""
    text = raw_output.lower()
    body = text.rsplit("plan:", 1)[-1]
    plan = []
    for name, args in _ACTION_RE.findall(body):
        name = name.replace("_", "-")
        if name == "pickup":
            name = "pick-up"
        if name == "putdown":
            name = "put-down"
        args = args.split()
        if name in actions and len(args) == actions[name]:
            plan.append(f"({name} {' '.join(args)})")
    return plan


if __name__ == "__main__":
    fake = """The red block is on blue, so I must unstack it first.
PLAN:
1. (unstack b1 b2)
2. (put-down b1)
(Pick-Up b2)
(stack b2 b1)
(fly b1)
Done!"""
    out = parse_plan(fake)
    print(out)
    assert out == ["(unstack b1 b2)", "(put-down b1)", "(pick-up b2)", "(stack b2 b1)"]
    print("parser OK")
