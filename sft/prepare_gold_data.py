import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DATA_DIR = ROOT / "Data" / "blocksworld"
PROBLEM_DIR = DATA_DIR / "adapted_instances"
PLAN_DIR = DATA_DIR / "adapted_gold_plans"

OUTPUT_DIR = ROOT / "outputs"
OUTPUT_FILE = OUTPUT_DIR / "train_gold.jsonl"


def describe_state(state):
    descriptions = []

    for predicate, arguments in re.findall(
        r"\((\w+)([^()]*)\)", state
    ):
        objects = arguments.strip().split()

        if predicate == "handempty":
            descriptions.append("The hand is empty.")

        elif predicate == "ontable":
            descriptions.append(
                f"{objects[0]} is on the table."
            )

        elif predicate == "on":
            descriptions.append(
                f"{objects[0]} is on top of {objects[1]}."
            )

        elif predicate == "clear":
            descriptions.append(
                f"{objects[0]} is clear."
            )

        elif predicate == "holding":
            descriptions.append(
                f"The hand is holding {objects[0]}."
            )

    return "\n".join(descriptions)


def build_prompt(problem):
    initial_state = problem.split("(:init", 1)[1]
    initial_state = initial_state.split("(:goal", 1)[0]

    goal_state = problem.split("(:goal", 1)[1]

    prompt = (
        "Solve the following Blocks World planning problem.\n\n"
        "Initial state:\n"
        f"{describe_state(initial_state)}\n\n"
        "Goal state:\n"
        f"{describe_state(goal_state)}\n\n"
        "Available actions:\n"
        "(pick-up object)\n"
        "(put-down object)\n"
        "(stack object object)\n"
        "(unstack object object)\n\n"
        "Return only the plan, one action per line."
    )

    return prompt


def clean_plan(plan):
    actions = []

    for line in plan.splitlines():
        line = line.split(";")[0].strip()

        if line.startswith("("):
            actions.append(line)

    return "\n".join(actions)


def main():
    OUTPUT_DIR.mkdir(exist_ok=True)

    examples = []

    for problem_file in sorted(PROBLEM_DIR.glob("*.pddl")):

        problem_id = problem_file.stem
        plan_file = PLAN_DIR / f"{problem_id}_gold_plan.txt"

        if not plan_file.exists():
            print(f"Skipping {problem_id}: no gold plan")
            continue

        problem = problem_file.read_text(encoding="utf-8")
        plan = plan_file.read_text(encoding="utf-8")

        prompt = build_prompt(problem)
        completion = clean_plan(plan)

        if not completion:
            continue

        examples.append({
            "prompt": prompt,
            "completion": completion
        })

    with OUTPUT_FILE.open("w", encoding="utf-8") as f:
        for example in examples:
            f.write(json.dumps(example) + "\n")

    print(f"Training examples created: {len(examples)}")
    print(f"Saved to: {OUTPUT_FILE}")

    if examples:
        print("\nExample prompt:")
        print(examples[0]["prompt"])

        print("\nExample completion:")
        print(examples[0]["completion"])


if __name__ == "__main__":
    main()