# Privileged-Hint Planning

CS 5624 Final Project, Fall 2026

By: Nick York, Quinn Domanski, William Tuck, Shirley Collins

**Research question:** What form of privileged information helps a model generate the most
useful training data for itself?


## Setup

Tested on Ubuntu (WSL) with Python 3.12 and an NVIDIA RTX 4080 SUPER (16 GB).

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt        
bash setup_val.sh                      
python -m pytest -q tests           
```

## Running the experiment

```bash
bash run_full.sh 2>&1 | tee results/full/run.log
python eval/analyze.py                 
```

`run_full.sh` generates the training data with hints then validattes with VAL and builds the training sets and finetunes each condition then evaluates. 

## Results

| Model | Training plans | Test solve rate (51 problems) |
|---|---|---|
| Untrained (M0) | 0 | 0.0% |
| SFT on `first_75` data | 45 | 5.9% |
| SFT on `full` (human plans) | 45 | 3.9% |
| SFT on all human plans | 204 | 17.6 ± 2.0% |
