"""
main orchestration script for fine-tuning pipeline.

This script coordinates the complete fine-tuning workflow including:
- Data loading and preparation
- Model setup and configuration
- Optional baseline evaluation
- Training
- Post-training evaluation
- Visualization and result saving

Usage:
    # Full pipeline (baseline + train + evaluate)
    python main.py --train-file data/train.jsonl --val-file data/val.jsonl --test-file data/test.jsonl

    # Train only (skip baseline)
    python main.py --mode train --train-file data/train.jsonl --val-file data/val.jsonl

    # Baseline evaluation only
    python main.py --mode baseline --test-file data/test.jsonl

    # Evaluate fine-tuned model only
    python main.py --mode evaluate --test-file data/test.jsonl --model-dir ./phi2-bug-detector
"""

import argparse
import sys
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel

from config import Config
from data_loader import load_datasets, prepare_datasets
from model_setup import check_gpu, load_model_and_tokenizer, setup_lora, create_trainer, save_model
from evaluate import run_evaluation, print_metrics, compare_metrics
from train import create_callbacks, train_model, print_training_summary
from visualize import plot_training_loss, plot_comparison, save_results


def parse_args():
    parser = argparse.ArgumentParser(
        description="Fine-tune Phi-2 model for bug detection and fixing",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Full pipeline with all steps
  python main.py --train-file datasets/train.jsonl --val-file datasets/val.jsonl --test-file datasets/test.jsonl

  # Training only
  python main.py --mode train --train-file datasets/train.jsonl --val-file datasets/val.jsonl

  # Baseline evaluation only
  python main.py --mode baseline --test-file datasets/test.jsonl

  # Evaluate existing fine-tuned model
  python main.py --mode evaluate --test-file datasets/test.jsonl --model-dir ./phi2-bug-detector
        """
    )

    # Execution mode
    parser.add_argument(
        '--mode',
        type=str,
        choices=['full', 'baseline', 'train', 'evaluate'],
        default='full',
        help='Execution mode: full (baseline+train+eval), baseline (only baseline eval), train (only training), evaluate (only eval)'
    )

    # Dataset files
    parser.add_argument('--train-file', type=str, help='Path to training dataset JSONL file')
    parser.add_argument('--val-file', type=str, help='Path to validation dataset JSONL file')
    parser.add_argument('--test-file', type=str, help='Path to test dataset JSONL file')

    # Model configuration
    parser.add_argument('--model-name', type=str, default='microsoft/phi-2', help='Model name or path')
    parser.add_argument('--model-dir', type=str, help='Directory with fine-tuned model (for evaluate mode)')
    parser.add_argument('--output-dir', type=str, default='./phi2-bug-detector', help='Output directory for fine-tuned model')

    # Training parameters
    parser.add_argument('--epochs', type=int, default=3, help='Number of training epochs')
    parser.add_argument('--batch-size', type=int, default=4, help='Training batch size')
    parser.add_argument('--learning-rate', type=float, default=2e-4, help='Learning rate')

    # Options
    parser.add_argument('--skip-baseline', action='store_true', help='Skip baseline evaluation (only for full mode)')
    parser.add_argument('--no-live-plot', action='store_true', help='Disable live loss plotting during training')
    parser.add_argument('--no-visualizations', action='store_true', help='Skip generating visualization plots')

    args = parser.parse_args()

    # Validate arguments
    if args.mode in ['full', 'train']:
        if not args.train_file or not args.val_file:
            parser.error(f"--mode {args.mode} requires --train-file and --val-file")

    if args.mode in ['full', 'baseline', 'evaluate']:
        if not args.test_file:
            parser.error(f"--mode {args.mode} requires --test-file")

    if args.mode == 'evaluate' and not args.model_dir:
        parser.error("--mode evaluate requires --model-dir")

    return args


def run_baseline_evaluation(config: Config, test_dataset):
    """
    baseline evaluation on pre-trained model
    returns: Tuple of (baseline_predictions, baseline_references, baseline_metrics)
    """
    print("\n" + "=" * 80)
    print("BASELINE EVALUATION (Pre-trained Model)")
    print("=" * 80 + "\n")

    baseline_model, baseline_tokenizer = load_model_and_tokenizer(config.model)

    # evaluation
    baseline_predictions, baseline_references, baseline_metrics = run_evaluation(
        baseline_model,
        baseline_tokenizer,
        test_dataset,
        config.evaluation,
        output_file="baseline_predictions.jsonl",
        description="Baseline (Pre-trained)"
    )

    print_metrics(baseline_metrics, "Baseline Results")
    save_results(
        baseline_predictions,
        baseline_references,
        baseline_metrics,
        "baseline_predictions.jsonl",
        "baseline_metrics.json"
    )

    # delete baseline model to free memory
    del baseline_model
    del baseline_tokenizer
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    return baseline_predictions, baseline_references, baseline_metrics


def run_training_pipeline(config: Config, train_dataset, val_dataset):
    """
    execute training pipeline
    returns: Tuple of (trainer, model, tokenizer)
    """
    print("\n" + "=" * 80)
    print("TRAINING PIPELINE")
    print("=" * 80 + "\n")

    model, tokenizer = load_model_and_tokenizer(config.model)

    # LoRA
    model = setup_lora(model, config.model)
    trainer = create_trainer(
        model,
        tokenizer,
        train_dataset,
        val_dataset,
        config.training,
        config.model
    )

    # add callbacks
    enable_live_plot = not config.training.no_live_plot if hasattr(config.training, 'no_live_plot') else True
    callbacks = create_callbacks(enable_live_plot=enable_live_plot)
    for callback in callbacks:
        trainer.add_callback(callback)

    train_model(trainer, config)
    print_training_summary(trainer)
    save_model(model, tokenizer, config.model.output_dir)

    return trainer, model, tokenizer


def run_finetuned_evaluation(config: Config, model, tokenizer, test_dataset):
    """run evaluation on fine-tuned model"""
    print("\n" + "=" * 80)
    print("POST-TRAINING EVALUATION (Fine-tuned Model)")
    print("=" * 80 + "\n")

    finetuned_predictions, finetuned_references, finetuned_metrics = run_evaluation(
        model,
        tokenizer,
        test_dataset,
        config.evaluation,
        output_file="finetuned_predictions.jsonl",
        description="Fine-tuned"
    )

    print_metrics(finetuned_metrics, "Fine-tuned Results")

    save_results(
        finetuned_predictions,
        finetuned_references,
        finetuned_metrics,
        "finetuned_predictions.jsonl",
        "finetuned_metrics.json"
    )

    return finetuned_predictions, finetuned_references, finetuned_metrics


def main():
    args = parse_args()

    print("\n" + "=" * 80)
    print("PHI-2 FINE-TUNING PIPELINE")
    print("=" * 80)
    print(f"Mode:{args.mode}")
    print("=" * 80 + "\n")

    check_gpu()

    config = Config()

    if args.model_name:
        config.model.model_name = args.model_name
    if args.output_dir:
        config.model.output_dir = args.output_dir
    if args.epochs:
        config.training.epochs = args.epochs
    if args.batch_size:
        config.training.batch_size = args.batch_size
    if args.learning_rate:
        config.training.learning_rate = args.learning_rate
    if args.no_live_plot:
        config.training.no_live_plot = True

    # store baseline results
    baseline_metrics = None

    # ========================================================================
    # MODE: BASELINE ONLY
    # ========================================================================
    if args.mode == 'baseline':
        print("Baseline evaluation")
        _, _, test_dataset = load_datasets(test_file=args.test_file)

        run_baseline_evaluation(config, test_dataset)

        print("\n" + "=" * 80)
        print("BASELINE EVALUATION COMPLETE")
        print("=" * 80 + "\n")
        return

    # ========================================================================
    # MODE: TRAIN ONLY
    # ========================================================================
    elif args.mode == 'train':
        print("Running training")
        train_dataset, val_dataset, _ = load_datasets(
            train_file=args.train_file,
            val_file=args.val_file
        )
        train_formatted, val_formatted = prepare_datasets(train_dataset, val_dataset)
        run_training_pipeline(config, train_formatted, val_formatted)
        print("\n" + "=" * 80)
        print("TRAINING COMPLETE")
        print("=" * 80 + "\n")
        return

    # ========================================================================
    # MODE: EVALUATE ONLY
    # ========================================================================
    elif args.mode == 'evaluate':
        print("fine-tuned model evaluation")

        _, _, test_dataset = load_datasets(test_file=args.test_file)

        print(f"Load fine-tuned model from {args.model_dir}")
        model = AutoModelForCausalLM.from_pretrained(
            config.model.model_name,
            device_map="auto",
            trust_remote_code=True
        )
        model = PeftModel.from_pretrained(model, args.model_dir)
        tokenizer = AutoTokenizer.from_pretrained(args.model_dir, trust_remote_code=True)
        tokenizer.pad_token = tokenizer.eos_token
        tokenizer.padding_side = "right"

        run_finetuned_evaluation(config, model, tokenizer, test_dataset)
        print("\n" + "=" * 80)
        print("EVALUATION COMPLETE")
        print("=" * 80 + "\n")
        return

    # ========================================================================
    # MODE: FULL PIPELINE
    # ========================================================================
    elif args.mode == 'full':
        print("Run full pipeline (baseline + train + evaluate)")
        train_dataset, val_dataset, test_dataset = load_datasets(
            train_file=args.train_file,
            val_file=args.val_file,
            test_file=args.test_file
        )

        train_formatted, val_formatted = prepare_datasets(train_dataset, val_dataset)

        # Baseline evaluation
        if not args.skip_baseline:
            _, _, baseline_metrics = run_baseline_evaluation(config, test_dataset)

        # Training
        trainer, model, tokenizer = run_training_pipeline(config, train_formatted, val_formatted)

        # Post-training evaluation
        _, _, finetuned_metrics = run_finetuned_evaluation(
            config, model, tokenizer, test_dataset
        )

        # Comparison and visualization
        if not args.skip_baseline and baseline_metrics:
            print("\n" + "=" * 80)
            print("COMPARISON: BASELINE VS FINE-TUNED")
            print("=" * 80 + "\n")

            compare_metrics(baseline_metrics, finetuned_metrics)

            if not args.no_visualizations:
                print("Generating comparison visualization")
                plot_comparison(
                    baseline_metrics,
                    finetuned_metrics,
                    None,  # No bug types
                    None,  # No bug types
                    save_path="baseline_vs_finetuned_comparison.png"
                )

        # Training loss visualization
        if not args.no_visualizations:
            print("Generating training loss plot")
            plot_training_loss(trainer, save_path="training_loss.png")

        print("\n" + "=" * 80)
        print("FULL PIPELINE COMPLETE")
        print("=" * 80)
        print(f"\nResults saved to:")
        print(f"- Model: {config.model.output_dir}")
        if not args.skip_baseline:
            print(f"- Baseline predictions: baseline_predictions.jsonl")
            print(f"- Baseline metrics: baseline_metrics.json")
        print(f"- Fine-tuned predictions: finetuned_predictions.jsonl")
        print(f"- Fine-tuned metrics: finetuned_metrics.json")
        if not args.no_visualizations:
            print(f"- Training loss plot: training_loss.png")
            if not args.skip_baseline:
                print(f"- Comparison plot: baseline_vs_finetuned_comparison.png")
        print("=" * 80 + "\n")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nInterrupted by user.")
        sys.exit(0)
    except Exception as e:
        print(f"\n\nERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
