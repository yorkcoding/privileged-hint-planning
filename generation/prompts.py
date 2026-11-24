"""Build the prompt for each privileged-information condition."""
import math
import re

CONDITIONS = ["none", "first_action", "first_30", "full"]
_FIRST_PCT = re.compile(r"first_([1-9][0-9]?)")  # first_<N>, N = integer percent 1..99


def first_pct(condition):
    """N for a "first_<N>" condition (1 <= N <= 99), else None."""
    m = _FIRST_PCT.fullmatch(condition)
    return int(m.group(1)) if m else None


def is_valid_condition(condition):
    return condition in ("none", "first_action", "full") or first_pct(condition) is not None


def is_partial(condition):
    """Hint is a plan prefix; model writes the rest."""
    return condition == "first_action" or first_pct(condition) is not None


def as_action_list(gold_plan):
    """gold_plan may be a list of actions or one string with an action per line."""
    if isinstance(gold_plan, str):
        return [line.strip() for line in gold_plan.splitlines() if line.strip()]
    return list(gold_plan)


def hint_actions(gold_plan, condition):
    """The gold actions revealed to the model under this condition ([] for "none")."""
    if condition == "none":
        return []
    steps = as_action_list(gold_plan)
    if condition == "first_action":
        return steps[:1]
    if condition == "full":
        return steps
    pct = first_pct(condition)
    if pct is not None:
        return steps[: max(1, math.ceil(pct / 100 * len(steps)))]
    raise ValueError(f"unknown condition: {condition}")


def make_hint(gold_plan, condition):
    steps = hint_actions(gold_plan, condition)
    if condition == "none":
        return None
    if is_partial(condition):
        k = len(steps)
        what = "action" if k == 1 else f"{k} actions"
        return f"These are the first {what} of a correct plan:\n" + "\n".join(steps)
    return "A correct plan is:\n" + "\n".join(steps)


def build_prompt(description, gold_plan=None, condition="none", allow_reasoning=True):
    parts = [
        description.strip(),
        "Available actions: (pick-up x), (put-down x), (stack x y), (unstack x y).",
    ]
    hint = make_hint(gold_plan, condition) if condition != "none" else None
    if hint:
        parts.append("Hint. " + hint)
    if is_partial(condition):
        # Partial hint: ask only for the continuation after the given prefix.
        k = len(hint_actions(gold_plan, condition))
        given = "this action" if k == 1 else f"these {k} actions"
        prefix = "Think briefly about the steps. Then write" if allow_reasoning else "Write"
        tail = "Write nothing after the plan." if allow_reasoning else "Write nothing else."
        parts.append(
            f"{prefix} PLAN: on its own line, followed by the remaining actions needed to reach "
            f"the goal after {given}, one action per line in the form (action arg1 arg2). {tail}"
        )
    elif allow_reasoning:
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
