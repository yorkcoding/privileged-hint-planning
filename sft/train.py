import argparse
import json
from pathlib import Path

import torch
from datasets import load_dataset
from transformers import AutoModelForCausalLM, AutoTokenizer, set_seed
from peft import LoraConfig
from trl import SFTTrainer, SFTConfig, DataCollatorForCompletionOnlyLM


ROOT = Path(__file__).resolve().parents[1]
CONFIG_FILE = ROOT / "configs" / "model.json"


def main():

    # Read command-line arguments
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--data",
        default=str(ROOT / "outputs" / "train_gold.jsonl")
    )

    parser.add_argument(
        "--output",
        default=str(ROOT / "outputs" / "gold_adapter")
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=None
    )

    parser.add_argument(
        "--model",
        type=str,
        default=None
    )

    args = parser.parse_args()

    with open(CONFIG_FILE, "r") as f:
        config = json.load(f)

    seed = args.seed if args.seed is not None else config["seed"]
    set_seed(seed)

    model_name = args.model or config["model_name"]

    # Check GPU availability
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is not available.")

    print("GPU:", torch.cuda.get_device_name(0))
    print("Model:", model_name)

    # Load training dataset
    dataset = load_dataset(
        "json",
        data_files=args.data,
        split="train"
    )

    print("Training examples:", len(dataset))

    # Load tokenizer
    tokenizer = AutoTokenizer.from_pretrained(model_name)

    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    tokenizer.padding_side = "right"

    # Format examples using the model's chat template
    def format_example(example):

        messages = [
            {
                "role": "user",
                "content": example["prompt"]
            },
            {
                "role": "assistant",
                "content": example["completion"]
            }
        ]

        return {
            "text": tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=False
            )
        }

    dataset = dataset.map(
        format_example,
        remove_columns=dataset.column_names
    )

    # Check that complete plans fit within the sequence limit
    longest = max(
        len(tokenizer.encode(text, add_special_tokens=False))
        for text in dataset["text"]
    )

    print("Longest training example:", longest, "tokens")

    if longest > config["max_seq_length"]:
        raise ValueError(
            "Training examples exceed max_seq_length. "
            "Increase the limit before training."
        )

    # Train on the answer rather than the question
    collator = DataCollatorForCompletionOnlyLM(
        response_template="<|im_start|>assistant\n",
        tokenizer=tokenizer
    )

    # Load pretrained language model
    model = AutoModelForCausalLM.from_pretrained(
        model_name,
        torch_dtype=torch.bfloat16,
        attn_implementation="eager"
    )
    model.config.use_cache = False

    # Configure LoRA
    lora_config = LoraConfig(
        r=config["lora_r"],
        lora_alpha=config["lora_alpha"],
        lora_dropout=config["lora_dropout"],
        target_modules=["q_proj", "v_proj"],
        bias="none",
        task_type="CAUSAL_LM"
    )

    # Configure supervised fine-tuning
    training_args = SFTConfig(
        output_dir=args.output,
        num_train_epochs=config["num_train_epochs"],
        per_device_train_batch_size=config["batch_size"],
        gradient_accumulation_steps=(
            config["gradient_accumulation_steps"]
        ),
        learning_rate=config["learning_rate"],
        max_seq_length=config["max_seq_length"],
        dataset_text_field="text",
        gradient_checkpointing=True,
        gradient_checkpointing_kwargs={
            "use_reentrant": False
        },
        fp16=False,
        bf16=True,
        packing=False,
        logging_steps=1,
        save_strategy="no",
        optim="adamw_torch",
        report_to="none",
        seed=seed,
        data_seed=seed
    )

    # Initialize trainer
    trainer = SFTTrainer(
        model=model,
        args=training_args,
        train_dataset=dataset,
        processing_class=tokenizer,
        peft_config=lora_config,
        data_collator=collator
    )

    trainer.model.print_trainable_parameters()
    # Verify that completion tokens are included in training
    for example in trainer.train_dataset:

        features = {
            "input_ids": example["input_ids"],
            "attention_mask": example["attention_mask"]
        }

        batch = collator([features])

        supervised_tokens = (
            batch["labels"] != -100
        ).sum().item()

        if supervised_tokens == 0:
            raise RuntimeError(
                "Training example has no supervised tokens."
            )

    print("All training examples passed supervision check.")
    # Train the model
    print("\nStarting LoRA training...")
    trainer.train()

    # Save trained adapter and tokenizer
    trainer.save_model(args.output)
    tokenizer.save_pretrained(args.output)

    print("\nTraining complete.")
    print("Adapter saved to:", args.output)


if __name__ == "__main__":
    main()