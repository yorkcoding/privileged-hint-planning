# Final Sprint: Nov 23 – Dec 1 (updated Monday, Nov 23)

**Goal:** final results frozen by **Friday, Nov 27 at 6 PM**, presentation could be as early as **Tuesday, Dec 1**.

**All GPU runs happen on Nick's PC, which is only available until Tuesday night.** So the whole experiment runs on Tuesday, and every deadline below works backward from that. No work planned for Thanksgiving (Thu, Nov 26).

---

## Deadlines (absolute latest)

"Target" is when it should be done. After the "absolute latest" time, the "if missed" plan kicks in, so we stay on schedule without waiting.

| Who | Task | Target | Absolute latest | If missed |
| --- | --- | --- | --- | --- |
| Nick | WSL, GPU, and VAL working on his PC | Mon 6 PM | Mon 11 PM | someone else runs the pipeline instead |
| Quinn | `val_validate.py` bug fixes (lines 56, 70) + `validate_generations.py` | Mon 9 PM | Tue 9 AM | Nick finishes it |
| Shirley | `generate.py`: `model`, `hint_len`, full plan, `allow_reasoning: false`, `--samples`, `--temperature` | Mon 9 PM | Tue 9 AM | Nick finishes it |
| Will | `model.json` (1.5B, token limits), `--seed`, rename `test_adapter.py` | Mon 9 PM | Tue 9 AM | Nick finishes it |
| Nick | Test fix, `--split` accepts any name | Mon 9 PM | Tue 9 AM | — |
| Shirley | `generate.py --adapter` (run trained models) | Mon 9 PM | Tue 10 AM | Nick finishes it |
| Will | `prepare_gold_data.py`: train split only, same prompt as generation | Mon 9 PM | Tue 10 AM | Nick finishes it |
| Nick | **Pilot:** all 21 problems through the whole chain | Mon night | Tue 10 AM | Fix whatever broke before the full run |
| Quinn | **New problems** merged, with `problems.jsonl` split into train / test / test_hard | Tue 9 AM | **Tue 11 AM** | Full run uses the 21 problems we have (Fallback) |
| Nick | `run_pipeline.sh`: one script that runs every stage in order | Tue 10 AM | Tue noon | — |
| Nick | Full run, part 1: M0 generation, VAL check, build the 4 datasets | Tue 3 PM | Tue 4 PM | — |
| Nick | Full run, part 2: training (15 runs) | Tue 7 PM | Tue 9 PM | Fewer seeds (see run order) |
| Nick | Full run, part 3: test generation, VAL check, scoring; **push all results to `main`** | Tue 9 PM | Before leaving Tue night | Someone else finishes the run (Backup) |
| Quinn or Will or Shirley| **Backup only:** finish the run with `run_pipeline.sh` if it isn't done | Wed | Fri noon | Present what's finished |
| Nick | `analyze.py` and final figures (no GPU needed) | Thu | Fri 6 PM (freeze) | — |
| Quinn | Shortcut reading: ~20 plans per condition, pick 2–3 examples | Sat | Sat night | — |
| Everyone | Slides for your own section | Sun | Sun night | — |
| Everyone | Rehearse together | Mon 11/30 | Mon 11/30 | — |

**Ideally, on Tuesday from noon to 9 PM, everyone is on call.** If your stage crashes during the run, Groupchat will be messaged for help.

---

## How Tuesday's run works

Nick runs every stage on his PC with `run_pipeline.sh`. Nobody hands files to anyone; it all goes through `main`.

**Run order,** so that if time runs out we still have usable results:
1. M0 generates training data (4 conditions × 4 samples), then the VAL check, then the 4 datasets are built
2. Check M0's no-hint solve rate. If it's under 30%, regenerate with 8 samples.
3. Train seed 1 for all 4 conditions, plus the gold-plan baseline
4. Run M0 and those 5 models on the test set, and score them. **This is enough for a first result.**
5. Train seeds 2 and 3, then test and score them

Results (generations, scores, training files) get committed to a `results/` folder on `main` so everyone can use them after Tuesday. Trained models stay on Nick's PC.

**Backup:** if the run isn't finished by Tuesday night, Quinn or Will (whoever is available) finishes it on their own GPU with `run_pipeline.sh`, starting from whatever is already in `results/`. To be ready, both should have the repo, its Python packages, and VAL set up on their GPU machine before Wednesday.

---

## Where we are (Monday morning)

- **Every piece exists, but they don't connect yet.** 4 of the 6 integration checks failed (details in the fix lists below). The biggest one: generation doesn't write `model`, `hint_len`, or `valid` yet, so nothing downstream can read its output.
- **Data:** only 21 usable problems (all 4 blocks). We need far more. Plan below.

---

## Decisions (so everyone can move today)

| Question | Decision |
| --- | --- |
| Model | **Qwen2.5-1.5B-Instruct everywhere.** We keep the three config files for now; they just all have to name the same model. Nick confirms it fits on his GPU during the pilot. |
| Reasoning before the plan? | **No.** Set `allow_reasoning: false`. Prompts ask for the plan only. That keeps outputs short, avoids token-limit problems, and makes prompts match training completions. Shortcut analysis uses the copy metrics. |
| Hinted conditions | The prompt shows the partial plan and asks the model to continue. The code then saves `parsed_plan` = **hinted actions + the model's continuation** (skipping any repeated hint actions). That's the full plan VAL checks and we train on. |
| More data | **We generate our own Blocks World problems** with a small Python script that finds optimal plans by search (details below). No Fast Downward build needed. |
| Training-data generation | 4 samples per problem per condition at temperature 0.7. If M0's no-hint solve rate is under 30%, we go to 8 samples, since that condition limits how many problems survive equalizing. |
| Test generation | 1 sample, greedy, no hint |
| Test sets | `test`: held-out 4–6 block problems (main result). `test_hard`: 7-block problems (if time). |
| Token limits | `max_seq_length: 1024`, `max_new_tokens: 512` |
| Seeds | 3 per condition |
| Test command | `python -m pytest -q tests` |

---

## Monday fix list (details for the deadline table)

### Quinn
- [ ] Fix `val_validate.py` line 56 (the `append` call with two arguments) and line 70 (`adapthed_instances` typo)
- [ ] New script `validate_generations.py`: reads a generations file, runs VAL on each `parsed_plan`, writes `valid: true/false` back. **Self-check:** feed it real gold plans (all should come back `true`) and one broken plan (should come back `false`).
- [ ] Problem generator (next section), due **Tue 11 AM absolute latest**
- [ ] Be ready to run `run_pipeline.sh` Wednesday as backup (shared with Will)

### Shirley
- [ ] `generate.py`: add `--model-label` (default `M0`) and write `model` and `hint_len` in every row
- [ ] Save `parsed_plan` as hinted actions + continuation (see Decisions)
- [ ] Add `--samples` and `--temperature`
- [ ] Set `allow_reasoning: false`
- [ ] Add `--adapter PATH` so it can run a trained model (reuse `load_adapter` from Will's code)
- [ ] **Self-check:** run `python eval/check_generations.py <your output file>` (Nick is adding this script) and make sure it passes

### Will
- [ ] `configs/model.json`: model to Qwen2.5-1.5B-Instruct; `max_seq_length: 1024`; `max_new_tokens: 512`
- [ ] Add `--seed` to `train.py`
- [ ] Rename `sft/test_adapter.py` to `sft/check_adapter.py` (pytest currently tries to run it)
- [ ] `prepare_gold_data.py`: use only `split == "train"` problems, and the same no-hint prompt that generation uses
- [ ] **Self-check:** train briefly on `outputs/train_none.jsonl` built from the fixtures (`python eval/build_dataset.py --generations eval/fixtures/generations.jsonl --problems eval/fixtures/problems.jsonl --out-dir outputs`)
- [ ] Be ready to run `run_pipeline.sh` Wednesday as backup (shared with Quinn)

### Nick
- [ ] WSL, GPU, and VAL set up on his PC
- [ ] Fix the hint check in `tests/test_pipeline.py` (real prompts say `Hint.`, not `Hint:`)
- [ ] Let `evaluate.py --split` accept any split name (for `test_hard`)
- [ ] New `eval/check_generations.py`: confirms a generations file has every required field with the right types
- [ ] **Pilot:** run all 21 problems end to end
- [ ] `run_pipeline.sh`, then the full run Tuesday
- [ ] `eval/analyze.py`: averages results over seeds and makes the two figures (solve rate with error bars and baselines; yield and copy rate). No GPU needed, so it can be done after Tuesday.

---

## Data plan (Quinn, absolute latest Tue 11 AM)

Blocks World is small enough that a plain search finds the shortest plan quickly for up to about 7 blocks. So we can make as many problems as we want, with known-correct plans, in our own format.

**What to build:** a script (for example `data/generate_blocksworld.py`) that creates new Blocks World problems with known shortest plans.

**Requirements:**
1. **Random problems.** For a given number of blocks, pick a random start arrangement and a random goal arrangement. The start must differ from the goal.
2. **Gold plans by search.** Find the shortest plan with breadth-first search over block arrangements, using the domain's four actions (pick up, put down, stack, unstack).
3. **Same formats as our existing data.** Problem files, gold plans, and naming match `Data/blocksworld` and its `domain.pddl`, so the prompts, `build_problems.py`, and VAL all work without changes. Save the new problems to a new folder under `Data/`.
4. **No duplicates.** Skip any problem with the same start and goal as one already made.
5. **Splits.** 20% of the 4–6 block problems become `test`, all 7-block problems become `test_hard`, and the rest are `train`. `build_problems.py` needs to read the new folder (for example with a `--data-dir` option) and write these splits into `problems.jsonl`.
6. **Reproducible.** Options for block counts, problems per count, a random seed, and the output folder. The same seed gives the same problems.
7. **Checked.** Every new gold plan passes VAL, with any failures reported.

**Targets:**
- **Train:** 200+ problems with 4–6 blocks (minimum 100)
- **`test`:** 50 held-out problems with 4–6 blocks (minimum 30)
- **`test_hard`:** 30 problems with 7 blocks
- No test problem identical to a training problem

**Done when:** a `problems.jsonl` with all three splits is on `main`, and every gold plan passes VAL.

---

## Fallback

If by **Tuesday 11 AM** the new problems aren't on `main`, the full run uses the 21 problems we have. We then present it as a small-scale study focused on yield and copy rate, and frame the full comparison as the final report's job.

## Out of scope (report only, if time)

GRPO, multiple training rounds, bigger-teacher baseline, retention. If results freeze early, the best extra is a **second model size**, which our instructors suggested.

---

## Presentation outline

1. Motivation (Nick)
2. Research question and related work (Nick)
3. Method: pipeline diagram and the 4 conditions (Shirley)
4. Data and VAL (Quinn)
5. Training setup (Will)
6. Results: main chart (Nick)
7. Copying and shortcut analysis (Quinn)
8. Takeaways, limitations, future work (everyone)

## Working rules

- One branch per person; open a pull request into main when your piece works.
- "Done" means merged to `main` with tests passing, not just posted in the chat.
- Run `python -m pytest -q tests` before merging.
- Post in the group chat before changing shared files (config, README, file formats).

---

## Reference: scripts and commands

All commands run from the repo root.

**VAL (Quinn):** problems live in `Data/` (capital D).
- `setup_val.sh`: builds VAL (Linux/WSL). `bash setup_val.sh`
- `val_validate.py`: VAL-checks gold plans. `python val_validate.py blocksworld`

**generation/ (Shirley):** reads `configs/config.json`.
- `build_problems.py`: PDDL + gold plans into `problems.jsonl`. `python generation/build_problems.py --n 25 --out problems.jsonl`
- `generate.py`: writes plans per problem per condition (GPU). `python generation/generate.py --problems problems.jsonl --n 25 --conditions none first_action first_30 full --out generations.jsonl`
- `prompts.py`: prompts and hints per condition. `parser.py`: pulls actions after `PLAN:`; `python generation/parser.py` runs its self-test.

**sft/ (Will):** reads `configs/model.json`. Install with `pip install -r sft/requirements.txt`.
- `prepare_gold_data.py`: gold-plan training file. `python sft/prepare_gold_data.py`
- `train.py`: LoRA SFT (CUDA). `python sft/train.py --data outputs/train_none.jsonl --output outputs/adapter_none`
- `test_adapter.py` (to be renamed `check_adapter.py`): loads an adapter and generates a plan.

**eval/ (Nick):** reads `configs/config.yaml`.
- `build_dataset.py`: the 4 equalized training files. `python eval/build_dataset.py --generations generations.jsonl --problems problems.jsonl --out-dir outputs --model M0`
- `evaluate.py`: scores per (model, condition). `python eval/evaluate.py --generations generations.jsonl --problems problems.jsonl --split test --json-out outputs/results.json`

**Data on hand:**
- `Data/blocksworld`: 21 problems, 4 blocks, plans of 2–12 actions (the only folder the scripts read now)
- `Data/blocksworld-templates`: identical copy of those 21
- `Data/blocksworld/blocksworld_planbench/`: 21 four-block problems with color names (maybe the same problems renamed)
- `Data/blocksworld_scaled-templates`: 21 larger problems (4–15 blocks, plans up to 76 actions), mostly too long for our token limits