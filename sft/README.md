# Supervised Fine-Tuning with LoRA

## Overview

This directory implements supervised fine-tuning using SFTTrainer and LoRA for Blocks World planning problems. The training pipeline supports separate adapters for each privileged information condition.

## Files

- `prepare_gold_data.py` — The script reads problems.jsonl, uses training-split problems only, and shares its prompt format with generation.
- `train.py` — Fine-tunes the base model using LoRA and saves the adapter.
- `check_adapter.py` — Reloads the trained adapter and generates a plan without privileged information.
- `requirements.txt` — Lists the dependencies used for local training.

The model name and training parameters are read from `configs/model.json`.

## Initial Testing

Training was performed locally using an NVIDIA RTX 3050 Laptop GPU with 4 GB of VRAM and Python 3.10.11.

The initial test used Qwen2.5-0.5B-Instruct and 21 available gold-plan examples.

| Metric | Result |
|---|---:|
| Training examples | 21 |
| Trainable parameters | 540,672 |
| Percentage of trainable parameters | 0.1093% |
| First logged loss | 0.6326 |
| Last logged loss | 0.2896 |
| Average training loss | 0.4423 |
| Training runtime | 18.93 seconds |

The adapter was successfully trained, saved, reloaded, and used to generate a Blocks World plan. The generated plan was not valid, so further training and evaluation are necessary.

## Running the Pipeline

Run the following commands from the repository root:

```bash
python sft/prepare_gold_data.py
python sft/train.py
python sft/check_adapter.py
```

## Training on Other Datasets

The training script accepts custom dataset and output paths:

```bash
python sft/train.py --data outputs/train_none.jsonl --output outputs/adapter_none
```

Each training run starts from the original base model.

## Remaining Work

- Expand the initial dataset to approximately 50 gold plans when additional data becomes available.
- Coordinate the final base model selection.
- Train separate adapters for all four privileged information conditions.
- Evaluate generated plans on unseen problems using VAL.

Model weights, adapters, and generated training files are stored locally and excluded from Git.