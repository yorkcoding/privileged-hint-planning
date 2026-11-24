"""Trim 'full'-condition plans to the given plan (drop anything the model added after it).
Usage: python eval/trim_full.py GENERATIONS_FILE   (edits the file in place)"""
import json, sys
path = sys.argv[1]
rows = [json.loads(l) for l in open(path)]
n = 0
for r in rows:
    if r["condition"] == "full" and len(r["parsed_plan"]) > r["hint_len"]:
        r["parsed_plan"] = r["parsed_plan"][: r["hint_len"]]
        n += 1
with open(path, "w") as f:
    for r in rows:
        f.write(json.dumps(r) + "\n")
print(n, "full-condition rows trimmed to the given plan")
