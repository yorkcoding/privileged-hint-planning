"""Build the prompt for each privileged-information condition."""
import math

CONDITIONS = ["none", "first_action", "first_30", "full"]


def as_action_list(gold_plan):
    """gold_plan may be a list of actions or one string with an action per line."""
    if isinstance(gold_plan, str):
        return [line.strip() for line in gold_plan.splitlines() if line.strip()]
    return list(gold_plan)


def make_hint(gold_plan, condition):
    steps = as_action_list(gold_plan)
    if condition == "none":
        return None
    if condition == "first_action":
        return "The first action of a correct plan is:\n" + steps[0]
    if condition == "first_30":
        n = max(1, math.ceil(0.3 * len(steps)))
        return "A correct plan begins with these actions:\n" + "\n".join(steps[:n])
    if condition == "full":
        return "A correct plan is:\n" + "\n".join(steps)
    raise ValueError(f"unknown condition: {condition}")


def build_prompt(description, gold_plan=None, condition="none", allow_reasoning=True):
    parts = [
        description.strip(),
        "Available actions: (pick-up x), (put-down x), (stack x y), (unstack x y).",
    ]
    hint = make_hint(gold_plan, condition) if condition != "none" else None
    if hint:
        parts.append("Hint. " + hint)
    if allow_reasoning:
        parts.append(
            "Think briefly about the steps. Then write PLAN: on its own line, followed by "
            "one action per line in the form (action arg1 arg2). Write nothing after the plan."
        )
    else:
        parts.append(
            "Write PLAN: on its own line, followed by one action per line in the form "
            "(action arg1 arg2). Write nothing else."
        )
    return "\n\n".join(parts)
