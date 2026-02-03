"""configuration file for Phi-2 fine-tuning"""

from dataclasses import dataclass

@dataclass
class ModelConfig:
    model_name: str = "microsoft/phi-2"
    output_dir: str = "./phi2-bug-detector"
    use_qlora: bool = True # 4-bit quantization

    # LoRA configuration
    lora_rank: int = 16
    lora_alpha: int = 2 * lora_rank
    lora_dropout: float = 0.05
    target_modules: list = None  # Will be set in __post_init__

    def __post_init__(self):
        if self.target_modules is None:
            self.target_modules = ["q_proj", "k_proj", "v_proj", "dense"]
        self.lora_alpha = 2 * self.lora_rank


@dataclass
class TrainingConfig:
    epochs: int = 3
    batch_size: int = 8
    gradient_accumulation_steps: int = 2
    learning_rate: float = 2e-4
    max_seq_length: int = 768
    lr_scheduler_type: str = "cosine"
    warmup_ratio: float = 0.1
    logging_steps: int = 25
    eval_steps: int = 125
    save_steps: int = 125
    save_total_limit: int = 3
    fp16: bool = True
    optim: str = "paged_adamw_8bit"
    load_best_model_at_end: bool = True
    report_to: str = "none"
    push_to_hub: bool = False
    max_grad_norm: float = 1.0  # gradient clipping
    weight_decay: float = 0.01  # regularization
    dataloader_num_workers: int = 2  # parallel data loading


@dataclass
class DataConfig:
    train_file: str = None
    val_file: str = None
    test_file: str = None
    input_field: str = "instruction"
    output_field: str = "output"
    instruction_template: str = (
        "### instruction:\n{instruction}\n\n"
        "### output:\n{output}"
    )


@dataclass
class EvaluationConfig:
    max_input_length: int = 768
    max_new_tokens: int = 256
    temperature: float = 0.7
    top_p: float = 0.9
    do_sample: bool = True

    # evaluation frequency
    run_baseline: bool = True
    save_baseline_results: bool = True

    baseline_results_file: str = "baseline_results.jsonl"
    finetuned_results_file: str = "finetuned_results.jsonl"
    comparison_file: str = "evaluation_results_comparison.jsonl"
    metrics_file: str = "metrics_summary_comparison.json"


@dataclass
class Config:
    """Complete configuration for fine-tuning pipeline."""
    model: ModelConfig = None
    training: TrainingConfig = None
    data: DataConfig = None
    evaluation: EvaluationConfig = None

    def __post_init__(self):
        if self.model is None:
            self.model = ModelConfig()
        if self.training is None:
            self.training = TrainingConfig()
        if self.data is None:
            self.data = DataConfig()
        if self.evaluation is None:
            self.evaluation = EvaluationConfig()

    def update_from_args(self, args):
        if hasattr(args, 'train_file') and args.train_file:
            self.data.train_file = args.train_file
        if hasattr(args, 'val_file') and args.val_file:
            self.data.val_file = args.val_file
        if hasattr(args, 'test_file') and args.test_file:
            self.data.test_file = args.test_file
        if hasattr(args, 'output_dir') and args.output_dir:
            self.model.output_dir = args.output_dir
        if hasattr(args, 'epochs') and args.epochs:
            self.training.epochs = args.epochs
        if hasattr(args, 'batch_size') and args.batch_size:
            self.training.batch_size = args.batch_size
        if hasattr(args, 'learning_rate') and args.learning_rate:
            self.training.learning_rate = args.learning_rate

    def __str__(self):
        lines = ["=" * 80, "CONFIGURATION", "=" * 80]
        lines.append("\n[Model Config]")
        for key, value in self.model.__dict__.items():
            lines.append(f"{key}:{value}")
        lines.append("\n[Training Config]")
        for key, value in self.training.__dict__.items():
            lines.append(f"{key}:{value}")
        lines.append("\n[Data Config]")
        for key, value in self.data.__dict__.items():
            lines.append(f"{key}:{value}")
        lines.append("\n[Evaluation Config]")
        for key, value in self.evaluation.__dict__.items():
            lines.append(f"{key}:{value}")
        lines.append("=" * 80)
        return "\n".join(lines)

default_config = Config()


if __name__ == "__main__":
    config = Config()
    print(config)
