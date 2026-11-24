"""Have the model write plans and save them as generations.jsonl.

Run from the repo root, on a GPU node:
    python generation/generate.py --n 5
    python generation/generate.py --n 5 --conditions none full --samples 4 --temperature 0.7
    python generation/generate.py --adapter path/to/lora --model-label M1
"""
import argparse
import json
import os
import re
import sys

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

sys.path.insert(0, os.path.dirname(__file__))
from parser import parse_plan
from prompts import build_prompt, hint_actions, is_valid_condition


def _norm(action):
    """Lowercase, collapse whitespace, so '( Unstack  b1 b2 )' == '(unstack b1 b2)'."""
    a = re.sub(r"\s+", " ", action.strip().lower())
    return a.replace("( ", "(").replace(" )", ")")


def combine_plan(hint, model_plan):
    """Hinted gold actions + the model's continuation. Any hint actions the model
    repeats at the start of its output are dropped before appending."""
    k = 0
    while k < min(len(hint), len(model_plan)) and _norm(hint[k]) == _norm(model_plan[k]):
        k += 1
    return list(hint) + model_plan[k:]


def load_model(cfg, adapter):
    if adapter:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sft"))
        from check_adapter import load_adapter

        model, tok = load_adapter(adapter, cfg)
        return model, tok
    # GPU (Colab/ARC) uses half precision; a Mac or CPU uses full precision.
    dtype = torch.bfloat16 if torch.cuda.is_available() else torch.float32
    tok = AutoTokenizer.from_pretrained(cfg["model_name"])
    try:
        model = AutoModelForCausalLM.from_pretrained(cfg["model_name"], dtype=dtype, device_map="auto")
    except TypeError:  # older transformers versions use the old argument name
        model = AutoModelForCausalLM.from_pretrained(cfg["model_name"], torch_dtype=dtype, device_map="auto")
    return model, tok


def condition_arg(value):
    if not is_valid_condition(value):
        raise argparse.ArgumentTypeError(
            f"invalid condition {value!r}: use none, first_action, full, or first_<N> with 1<=N<=99"
        )
    return value


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--problems", default="problems.jsonl")
    ap.add_argument("--config", default="configs/config.json")
    ap.add_argument("--out", default="generations.jsonl")
    ap.add_argument("--n", type=int, default=5, help="how many problems to run")
    ap.add_argument("--conditions", nargs="+", default=["none"], type=condition_arg)
    ap.add_argument("--model-label", default="M0", help='written to each row as "model"')
    ap.add_argument("--samples", type=int, default=1, help="samples per problem/condition")
    ap.add_argument("--temperature", type=float, default=0.0, help="0 = greedy")
    ap.add_argument("--adapter", default=None, help="path to a LoRA adapter to load on the base model")
    args = ap.parse_args()
    if args.samples < 1:
        ap.error("--samples must be >= 1")
    if args.temperature < 0:
        ap.error("--temperature must be >= 0")
    if args.temperature == 0 and args.samples > 1:
        ap.error("greedy decoding (--temperature 0) gives identical samples; use --temperature > 0 with --samples > 1")

    with open(args.config) as f:
        cfg = json.load(f)
    with open(args.problems) as f:
        problems = [json.loads(line) for line in f if line.strip()][: args.n]

    model, tok = load_model(cfg, args.adapter)
    print("Model loaded on", model.device, f"(adapter: {args.adapter})" if args.adapter else "")

    gen_kwargs = {"max_new_tokens": cfg.get("max_new_tokens", 512), "num_return_sequences": args.samples}
    if args.temperature > 0:
        gen_kwargs.update(do_sample=True, temperature=args.temperature)
    else:
        gen_kwargs.update(do_sample=False)

    with open(args.out, "w") as out:
        for p in problems:
            for cond in args.conditions:
                hint = hint_actions(p.get("gold_plan"), cond)
                prompt = build_prompt(
                    p["description"], p.get("gold_plan"), cond, cfg.get("allow_reasoning", True)
                )
                inputs = tok.apply_chat_template(
                    [{"role": "user", "content": prompt}],
                    add_generation_prompt=True,
                    return_tensors="pt",
                    return_dict=True,
                ).to(model.device)
                with torch.no_grad():
                    gen = model.generate(**inputs, **gen_kwargs)
                n_prompt = inputs["input_ids"].shape[1]
                for s in range(args.samples):
                    raw = tok.decode(gen[s, n_prompt:], skip_special_tokens=True)
                    plan = combine_plan(hint, parse_plan(raw))
                    row = {
                        "problem_id": p["problem_id"],
                        "model": args.model_label,
                        "condition": cond,
                        "hint_len": len(hint),
                        "sample": s,
                        "prompt": prompt,
                        "raw_output": raw,
                        "parsed_plan": plan,
                        "valid": None,  # filled in later by VAL
                    }
                    out.write(json.dumps(row) + "\n")
                    print(p["problem_id"], cond, f"s{s}", f"{len(plan)} actions (hint {len(hint)}):", plan)


if __name__ == "__main__":
    main()
