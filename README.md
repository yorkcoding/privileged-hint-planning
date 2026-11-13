# privileged-hint-planning

**Research question:** What form of privileged information helps a model generate the most useful training data for itself?

We test this on Blocks World planning problems from [AutoPlanBench](https://github.com/minecraft-saar/autoplanbench), and use [VAL](https://github.com/KCL-Planning/VAL) to check whether each plan actually works.

## This week's goals

Nobody needs to wait on anyone. Start with a few Blocks World problems pulled straight from the AutoPlanBench repo.

| Who | Goal | Done when |
| --- | --- | --- |
| Quinn | **Get VAL working.** Compile VAL and run it on the Blocks World gold plans. | Every gold plan passes. |
| Shirley | **Get the model writing plans.** Load the model on ARC, have it write plans for 5 problems, and parse out the action list. | 5 parsed plans come out. |
| Will | **Get training working.** LoRA fine-tune on ~50 gold plans. | The adapter saves, reloads, and generates a plan. |
| Nick | **Get the data flow and scoring working.** Write the dataset builder and eval script, and test them on a fake generations file. | Both scripts run on the fake file. |

**End of week:** swap in the real pieces and run the whole pipeline on ~20 problems. The numbers don't need to be good yet; the loop just needs to run.

**To decide at the meeting:** does the model write brief reasoning before its plan, or just the actions?

## Repo layout

```
data/          Quinn: problems, VAL wrapper, EDA
generation/    Shirley: prompts, parser, generation scripts
sft/           Will: training script, adapter loader
eval/          Nick: dataset builder, eval script, analysis
configs/       shared settings (model name, hint wording)
```

Read the model name from `configs/`, never hardcode it. We'll be swapping in other model sizes later.

## File formats

All files are JSON Lines (one JSON object per line).

- **`problems.jsonl`** (Quinn): `problem_id`, `split`, `description`, `gold_plan`, `pddl_file`, `num_blocks`, `plan_length`
- **`generations.jsonl`** (Shirley): `problem_id`, `condition` (none / first_action / first_30 / full), `sample`, `prompt`, `raw_output`, `parsed_plan`, `valid`
- **`train_<condition>.jsonl`** (Nick builds, Will reads): `prompt` (problem with no hint), `completion` (the valid plan)

## Notes

- Quinn will add a script to pull the full dataset from AutoPlanBench. The datasets keep the licenses of their original sources.
- Don't commit model weights, adapters, or large generated files. Keep those on ARC.
