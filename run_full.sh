#!/usr/bin/env bash
# Full run: training data -> SFT (3 seeds) -> test -> yield curve. Stops at the first error.
set -euo pipefail
R=results/full
mkdir -p "$R/train" outputs

echo "== 1/4 training data =="
python generation/generate.py --problems results/problems_train.jsonl --n 1000 \
  --conditions first_75 --model-label M0 --samples 8 --temperature 0.7 --out "$R/gen_train_hint.jsonl"
python generation/generate.py --problems results/problems_train.jsonl --n 1000 \
  --conditions none full --model-label M0 --samples 1 --temperature 0 --out "$R/gen_train_base.jsonl"
cat "$R/gen_train_hint.jsonl" "$R/gen_train_base.jsonl" > "$R/gen_train.jsonl"
python eval/trim_full.py "$R/gen_train.jsonl"
python generation/validate_generations.py --generations "$R/gen_train.jsonl" --problems problems.jsonl --out "$R/gen_train_val.jsonl"
python eval/check_generations.py "$R/gen_train_val.jsonl" --problems problems.jsonl --require-valid
python eval/evaluate.py --generations "$R/gen_train_val.jsonl" --problems problems.jsonl --json-out "$R/metrics_train.json"
python eval/build_dataset.py --generations "$R/gen_train_val.jsonl" --problems problems.jsonl \
  --out-dir "$R/train" --model M0 --conditions first_75 full

echo "== 2/4 training =="
for s in 1 2 3; do for c in first_75 full; do
  python sft/train.py --data "$R/train/train_$c.jsonl" --output "outputs/full_${c}_s$s" --seed "$s"
done; done

echo "== 3/4 test =="
python generation/generate.py --problems results/problems_test.jsonl --n 1000 --conditions none \
  --model-label M0 --samples 1 --temperature 0 --out "$R/test_M0.jsonl"
for s in 1 2 3; do for c in first_75 full; do
  python generation/generate.py --problems results/problems_test.jsonl --n 1000 --conditions none \
    --model-label "sft_${c}_s$s" --samples 1 --temperature 0 --adapter "outputs/full_${c}_s$s" \
    --out "$R/test_${c}_s$s.jsonl"
done; done
cat "$R"/test_M0.jsonl "$R"/test_first_75_s*.jsonl "$R"/test_full_s*.jsonl > "$R/test_all.jsonl"
python generation/validate_generations.py --generations "$R/test_all.jsonl" --problems problems.jsonl --out "$R/test_all_val.jsonl"
python eval/check_generations.py "$R/test_all_val.jsonl" --problems problems.jsonl --require-valid
python eval/evaluate.py --generations "$R/test_all_val.jsonl" --problems problems.jsonl --split test --json-out "$R/metrics_test.json"

echo "== 4/4 yield curve (optional: Ctrl+C is fine if you need to leave) =="
python generation/generate.py --problems results/problems_train.jsonl --n 50 \
  --conditions none first_action first_30 first_50 --model-label M0 --samples 8 --temperature 0.7 \
  --out "$R/gen_yield.jsonl"
python generation/validate_generations.py --generations "$R/gen_yield.jsonl" --problems problems.jsonl --out "$R/gen_yield_val.jsonl"
echo "== DONE =="
