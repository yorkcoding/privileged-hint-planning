# Privileged-Hint Planning

CS 5624 Final Project, Fall 2026

By: Nick York, Quinn Domanski, William Tuck, Shirley Collins

**Research question:** What form of privileged information helps a model generate the most
useful training data for itself?

In modern machine learning, good training data is one of the most prominent bottlenecks. Villalobos et al. in their study “Will we run out of data? Limits of LLM scaling based on human-generated data” emphasize the importance of human-generated data to recent progress in language modeling and claim the demand for public human text data is likely to continue. Their paper goes on to argue that human-generated public text data cannot sustain scaling beyond this decade \cite{villalobos2024rundata}. Since human-generated training data is finite, usable reasoning data is even rarer, this scarcity motivates us to explore how a model can generate its own useful training data. This motivates our research question “What form of privileged information helps a model generate the most useful training data for itself?”. With usefulness being measured from test success rate improvement as well as yield (share of problems that succeed in creating a useful training example). Learning using privileged information, as defined by \newcite{vapnik2009privileged}, is when a teacher at the training stage gives some additional information x* about the training example x, information that will not be available at the test stage. A recent study done by \newcite{chakraborty2026pedagogical} called “Pedagogical RL” looks into teaching models to teach themselves from privileged information. They state that typical reinforcement learning and on-policy distillation algorithms rely on privileged information to evaluate rollouts when actually not benefiting from them to potentially find useful rollouts, and they investigate the ability to use this privileged information for this. This approach of theirs we have found to be very intriguing for teaching models to teach themselves which could in turn reduce the human-generated training data bottleneck by making more out of limited human-generated data at training. Our approach to building on \newcite{chakraborty2026pedagogical} is to use a simpler pipeline by generating, filtering and then using supervised fine tuning to evaluate how different amounts of privileged context can improve model performance, our novel approach being our investigation into different privileged information amounts. \newcite{chakraborty2026pedagogical} pushes the idea that a teacher with more relevant information can find shortcuts that the student can’t learn from, which gives the idea that more information is not always best, however, they do not compare different privileged information types. We look to test how different amounts of privileged context (No hint, first action, first 30\% of the plan, 50\%, 75\%, and full plan) perform across planning problems stated in natural language where every plan can be checked automatically.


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
