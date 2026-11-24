"""Write <run>/train/train_gold.jsonl: human gold plans for the same problems and prompts as train_none.jsonl.
Usage: python eval/make_gold_set.py RUN_DIR"""
import json, sys
run = sys.argv[1]
gens = [json.loads(l) for l in open(f"{run}/gen_train_val.jsonl")]
none_prompt = {}
for r in gens:
    if r["condition"] == "none":
        none_prompt.setdefault(r["problem_id"], r["prompt"])
gold = {p["problem_id"]: p["gold_plan"] for p in map(json.loads, open("problems.jsonl"))}
kept = [json.loads(l)["prompt"] for l in open(f"{run}/train/train_none.jsonl")]
pid_of = {v: k for k, v in none_prompt.items()}
ids = [pid_of[p] for p in kept] if kept else sorted(none_prompt)  # pilot fallback if nothing was kept
with open(f"{run}/train/train_gold.jsonl", "w") as f:
    for pid in ids:
        f.write(json.dumps({"prompt": none_prompt[pid], "completion": "\n".join(gold[pid])}) + "\n")
print(len(ids), "gold examples")
