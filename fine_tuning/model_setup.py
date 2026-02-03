"""this script handles loading the model, configuring quantization, setting up LoRA and initializing the trainer."""

from config import Config
import torch
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    TrainingArguments,
    BitsAndBytesConfig,
)
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from transformers import Trainer, DataCollatorForLanguageModeling
from datasets import Dataset
from typing import Tuple

from config import Config, ModelConfig, TrainingConfig


def check_gpu():
    print(f"PyTorch version: {torch.__version__}")
    print(f"CUDA available: {torch.cuda.is_available()}")

    if torch.cuda.is_available():
        print(f"CUDA device: {torch.cuda.get_device_name(0)}")
        print(f"CUDA version: {torch.version.cuda}")
    else:
        print("No GPU detected! Training will be very slow on CPU.")

def load_model_and_tokenizer(
    model_config: ModelConfig
) -> Tuple[AutoModelForCausalLM, AutoTokenizer]:
    """load model and tokenizer with optional quantization"""
    
    # config quantization
    bnb_config = None
    if model_config.use_qlora:
        bnb_config = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",  # NormalFloat4 - more accurate than fp4
            bnb_4bit_compute_dtype=torch.float16,
            bnb_4bit_use_double_quant=True,  # nested quantization for memory efficiency
        )

    # load model
    model = AutoModelForCausalLM.from_pretrained(
        model_config.model_name,
        quantization_config=bnb_config,
        device_map="auto",  # automatically distribute model across available devices
        trust_remote_code=True,
        dtype=torch.float16
    )

    # load tokenizer
    tokenizer = AutoTokenizer.from_pretrained(
        model_config.model_name,
        trust_remote_code=True
    )

    # config tokenizer
    tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "right"

    # print model size
    model_size_gb = model.get_memory_footprint() / 1e9
    print(f"\nModel loaded successfully")
    print(f"Model size: {model_size_gb:.2f} GB")  
    print(f"Tokenizer loaded")

    return model, tokenizer


def setup_lora(model: AutoModelForCausalLM, model_config: ModelConfig) -> AutoModelForCausalLM:
    """config and apply LoRA to the model"""

    # prepare model for k-bit training if using quantization
    if model_config.use_qlora:
        model = prepare_model_for_kbit_training(model)

    # config LoRA
    lora_config = LoraConfig(
        r=model_config.lora_rank,
        lora_alpha=model_config.lora_alpha,
        target_modules=model_config.target_modules,
        lora_dropout=model_config.lora_dropout,
        bias="none",  # Don't train biases (common in LoRA)
        task_type="CAUSAL_LM"
    )

    # apply LoRA
    model = get_peft_model(model, lora_config)

    # print trainable parameters
    print("\nLoRA configured successfully")
    model.print_trainable_parameters()

    return model


def create_trainer(
    model: AutoModelForCausalLM,
    tokenizer: AutoTokenizer,
    train_dataset: Dataset,
    val_dataset: Dataset,
    training_config: TrainingConfig,
    model_config: ModelConfig
) -> Trainer:
    """create and configure the trainer"""

    def tokenize_function(examples):
          return tokenizer(
              examples["text"],
              truncation=True,
              max_length=training_config.max_seq_length,
              padding=True
          )

    train_tokenized = train_dataset.map(tokenize_function, batched=True)
    val_tokenized = val_dataset.map(tokenize_function, batched=True)
    data_collator = DataCollatorForLanguageModeling(tokenizer=tokenizer,mlm=False)
    # training arguments
    training_args = TrainingArguments(
        output_dir=model_config.output_dir,
        num_train_epochs=training_config.epochs,
        per_device_train_batch_size=training_config.batch_size,
        per_device_eval_batch_size=training_config.batch_size,
        gradient_accumulation_steps=training_config.gradient_accumulation_steps,
        learning_rate=training_config.learning_rate,
        lr_scheduler_type=training_config.lr_scheduler_type,
        warmup_ratio=training_config.warmup_ratio,
        logging_steps=training_config.logging_steps,
        eval_strategy="steps",
        eval_steps=training_config.eval_steps,
        save_strategy="steps",
        save_steps=training_config.save_steps,
        save_total_limit=training_config.save_total_limit,
        load_best_model_at_end=training_config.load_best_model_at_end,
        fp16=training_config.fp16,
        optim=training_config.optim,
        report_to=training_config.report_to,
        push_to_hub=training_config.push_to_hub,
    )

    # trainer
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=train_tokenized,
        eval_dataset=val_tokenized,
        data_collator=data_collator,
    )

    print("\nTrainer initialized successfully")
    print(f"Training examples: {len(train_dataset)}")
    print(f"Validation examples: {len(val_dataset)}")
    print(f"Epochs: {training_config.epochs}")
    print(f"Batch size: {training_config.batch_size}")
    print(f"Effective batch size: {training_config.batch_size * training_config.gradient_accumulation_steps}")
    print(f"Learning rate: {training_config.learning_rate}")
    print("=" * 80 + "\n")

    return trainer


def save_model(model: AutoModelForCausalLM, tokenizer: AutoTokenizer, output_dir: str):
    """
    save the fine-tuned model and tokenizer.

    args:
        model: Fine-tuned model
        tokenizer: Tokenizer
        output_dir: Directory to save model
    """
    print("=" * 80)
    print("SAVING MODEL")
    print("=" * 80)

    print(f"save LoRA adapters to {output_dir}")
    model.save_pretrained(output_dir)

    print(f"save tokenizer to {output_dir}")
    tokenizer.save_pretrained(output_dir)

    print(f"\nModel and tokenizer saved to {output_dir}")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    
    config = Config()
    check_gpu()

    print("test of model and tokenizer")
    model, tokenizer = load_model_and_tokenizer(config.model)

    print("test LoRA setup")
    model = setup_lora(model, config.model)
