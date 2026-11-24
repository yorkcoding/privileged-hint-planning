import argparse
import json
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel


ROOT = Path(__file__).resolve().parents[1]
CONFIG_FILE = ROOT / "configs" / "model.json"


def load_adapter(adapter_path, config):

    model_name = config["model_name"]

    device = "cuda" if torch.cuda.is_available() else "cpu"

    dtype = (
        torch.bfloat16
        if device == "cuda"
        else torch.float32
    )

    # Load the saved tokenizer
    tokenizer = AutoTokenizer.from_pretrained(adapter_path)

    # Load the original base model
    model = AutoModelForCausalLM.from_pretrained(
        model_name,
        torch_dtype=dtype,
        attn_implementation="eager"
    )

    # Load the trained LoRA adapter
    model = PeftModel.from_pretrained(
        model,
        adapter_path
    )

    model = model.to(device)
    model.eval()
    model.config.use_cache = True

    return model, tokenizer


def generate_plan(model, tokenizer, prompt, config):

    messages = [
        {
            "role": "user",
            "content": prompt
        }
    ]

    formatted_prompt = tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True
    )

    inputs = tokenizer(
        formatted_prompt,
        return_tensors="pt",
        add_special_tokens=False
    ).to(model.device)

    with torch.no_grad():

        outputs = model.generate(
            **inputs,
            max_new_tokens=config["max_new_tokens"],
            do_sample=False,
            temperature=None,
            top_p=None,
            top_k=None,
            pad_token_id=tokenizer.pad_token_id
        )

    # Remove the original prompt from the output
    generated_tokens = outputs[
        0, inputs["input_ids"].shape[1]:
    ]

    plan = tokenizer.decode(
        generated_tokens,
        skip_special_tokens=True
    )

    return plan.strip()


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--adapter",
        default=str(ROOT / "outputs" / "gold_adapter")
    )

    parser.add_argument(
        "--data",
        default=str(ROOT / "outputs" / "train_gold.jsonl")
    )

    parser.add_argument(
        "--index",
        type=int,
        default=0
    )

    args = parser.parse_args()

    # Load configuration
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        config = json.load(f)

    # Load training examples
    with open(args.data, "r", encoding="utf-8") as f:
        examples = [
            json.loads(line)
            for line in f
            if line.strip()
        ]

    example = examples[args.index]

    print("Loading model:", config["model_name"])
    print("Loading adapter:", args.adapter)

    model, tokenizer = load_adapter(
        args.adapter,
        config
    )

    print("Adapter loaded successfully.")

    # Generate a plan without a hint
    plan = generate_plan(
        model,
        tokenizer,
        example["prompt"],
        config
    )

    print("\nPROMPT:")
    print(example["prompt"])

    print("\nGOLD PLAN:")
    print(example["completion"])

    print("\nGENERATED PLAN:")
    print(plan)

    print("\nPlan generation complete.")


if __name__ == "__main__":
    main()