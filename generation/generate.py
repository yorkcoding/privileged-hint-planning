"""Have the model write plans and save them as generations.jsonl.

Run from the repo root, on a GPU node:
    python generation/generate.py --n 5
"""
import argparse
import json
import os
import sys

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

sys.path.insert(0, os.path.dirname(__file__))
from parser import parse_plan
from prompts import CONDITIONS, build_prompt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--problems", default="problems.jsonl")
    ap.add_argument("--config", default="configs/config.json")
    ap.add_argument("--out", default="generations.jsonl")
    ap.add_argument("--n", type=int, default=5, help="how many problems to run")
    ap.add_argument("--conditions", nargs="+", default=["none"], choices=CONDITIONS)
    args = ap.parse_args()

    with open(args.config) as f:
        cfg = json.load(f)
    with open(args.problems) as f:
        problems = [json.loads(line) for line in f if line.strip()][: args.n]

    # GPU (Colab/ARC) uses half precision; a Mac or CPU uses full precision.
    dtype = torch.bfloat16 if torch.cuda.is_available() else torch.float32
    tok = AutoTokenizer.from_pretrained(cfg["model_name"])
    try:
        model = AutoModelForCausalLM.from_pretrained(cfg["model_name"], dtype=dtype, device_map="auto")
    except TypeError:  # older transformers versions use the old argument name
        model = AutoModelForCausalLM.from_pretrained(cfg["model_name"], torch_dtype=dtype, device_map="auto")
    print("Model loaded on", model.device)

    with open(args.out, "w") as out:
        for p in problems:
            for cond in args.conditions:
                prompt = build_prompt(
                    p["description"], p.get("gold_plan"), cond, cfg.get("allow_reasoning", True)
                )
                inputs = tok.apply_chat_template(
                    [{"role": "user", "content": prompt}],
                    add_generation_prompt=True,
                    return_tensors="pt",
                    return_dict=True,
                ).to(model.device)
                gen = model.generate(
                    **inputs, max_new_tokens=cfg.get("max_new_tokens", 512), do_sample=False
                )
                n_prompt = inputs["input_ids"].shape[1]
                raw = tok.decode(gen[0, n_prompt:], skip_special_tokens=True)
                plan = parse_plan(raw)
                row = {
                    "problem_id": p["problem_id"],
                    "condition": cond,
                    "sample": 0,
                    "prompt": prompt,
                    "raw_output": raw,
                    "parsed_plan": plan,
                    "valid": None,  # filled in later by VAL
                }
                out.write(json.dumps(row) + "\n")
                print(p["problem_id"], cond, f"{len(plan)} actions:", plan)


if __name__ == "__main__":
    main()
