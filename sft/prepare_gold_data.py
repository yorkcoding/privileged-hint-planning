
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Allow importing generation/prompts.py when run as a script
sys.path.insert(0, str(ROOT))

from generation.prompts import build_prompt, as_action_list


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--problems",
        default=str(ROOT / "problems.jsonl")
    )

    parser.add_argument(
        "--output",
        default=str(ROOT / "outputs" / "train_gold.jsonl")
    )

    args = parser.parse_args()

    examples = []

    with open(args.problems, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue

            problem = json.loads(line)

            # Only use training problems
            if problem.get("split") != "train":
                continue

            description = problem["description"]
            gold_plan = as_action_list(problem["gold_plan"])

            if not gold_plan:
                continue

            # Use the same no-hint prompt as generation
            prompt = build_prompt(
                description,
                condition="none",
                allow_reasoning=False
            )

            completion = "PLAN:\n" + "\n".join(gold_plan)

            examples.append({
                "prompt": prompt,
                "completion": completion
            })

    output_file = Path(args.output)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    with output_file.open("w", encoding="utf-8") as f:
        for example in examples:
            f.write(json.dumps(example) + "\n")

    print("Training examples created:", len(examples))
    print("Saved to:", output_file)

    if examples:
        print("\nExample prompt:")
        print(examples[0]["prompt"])

        print("\nExample completion:")
        print(examples[0]["completion"])


if __name__ == "__main__":
    main()
