"""This module provides functions to create plots and charts for training progress, evaluation metrics, and baseline vs fine-tuned comparisons."""

import argparse
import matplotlib.pyplot as plt
import numpy as np
import json
from pathlib import Path
from typing import Dict, List, Union
from trl import SFTTrainer

from evaluate import EvaluationMetrics


def plot_training_loss(trainer: Union["SFTTrainer", object], save_path: str = "training_loss.png"):
    """create comprehensive training visualization with 2x2 subplots"""
    # check for both trainer.state.log_history and trainer.log_history
    if hasattr(trainer, 'state'):
        log_history = trainer.state.log_history
    elif hasattr(trainer, 'log_history'):
        log_history = trainer.log_history
    else:
        raise ValueError("Trainer object must have either 'state.log_history' or 'log_history' attribute")

    # separate training, evaluation, and learning rate logs
    train_logs = [log for log in log_history if 'loss' in log and 'eval_loss' not in log]
    eval_logs = [log for log in log_history if 'eval_loss' in log]
    lr_logs = [log for log in log_history if 'learning_rate' in log]

    # extract data
    train_steps = [log['step'] for log in train_logs if 'step' in log]
    train_loss = [log['loss'] for log in train_logs if 'loss' in log]

    eval_steps = [log['step'] for log in eval_logs if 'step' in log]
    eval_loss = [log['eval_loss'] for log in eval_logs if 'eval_loss' in log]

    lr_steps = [log['step'] for log in lr_logs if 'step' in log]
    learning_rates = [log['learning_rate'] for log in lr_logs if 'learning_rate' in log]

    # create comprehensive 2x2 visualization
    fig = plt.figure(figsize=(18, 10))
    gs = fig.add_gridspec(2, 2, hspace=0.3, wspace=0.3)

    # Plot 1: Training Loss Over Time
    ax1 = fig.add_subplot(gs[0, 0])
    if train_loss:
        ax1.plot(train_steps, train_loss, 'b-', linewidth=2, label='Training Loss', alpha=0.8)
        ax1.set_xlabel('Training Steps', fontsize=12)
        ax1.set_ylabel('Loss', fontsize=12)
        ax1.set_title('Training Loss Over Time', fontsize=14, fontweight='bold')
        ax1.grid(True, alpha=0.3)
        ax1.legend(fontsize=11)

    # Plot 2: Training vs Validation Loss
    ax2 = fig.add_subplot(gs[0, 1])
    if train_loss:
        ax2.plot(train_steps, train_loss, 'b-', linewidth=2, label='Training Loss', alpha=0.7)
    if eval_loss:
        ax2.plot(eval_steps, eval_loss, 'r-', linewidth=2, label='Validation Loss',
                alpha=0.7, marker='o', markersize=5)
    ax2.set_xlabel('Training Steps', fontsize=12)
    ax2.set_ylabel('Loss', fontsize=12)
    ax2.set_title('Training vs Validation Loss', fontsize=14, fontweight='bold')
    ax2.grid(True, alpha=0.3)
    ax2.legend(fontsize=11)

    # Plot 3: Learning Rate Schedule
    ax3 = fig.add_subplot(gs[1, 0])
    if learning_rates:
        ax3.plot(lr_steps, learning_rates, 'g-', linewidth=2, alpha=0.8)
        ax3.set_xlabel('Training Steps', fontsize=12)
        ax3.set_ylabel('Learning Rate', fontsize=12)
        ax3.set_title('Learning Rate Schedule', fontsize=14, fontweight='bold')
        ax3.grid(True, alpha=0.3)
        ax3.ticklabel_format(style='scientific', axis='y', scilimits=(0, 0))
    else:
        ax3.text(0.5, 0.5, 'Learning rate not logged',
                ha='center', va='center', fontsize=12)
        ax3.set_title('Learning Rate Schedule', fontsize=14, fontweight='bold')

    # Plot 4: Summary Statistics Table
    ax4 = fig.add_subplot(gs[1, 1])
    if train_loss and eval_loss:
        summary_data = {
            'Metric': ['Initial Loss', 'Final Loss', 'Best Loss', 'Improvement'],
            'Training': [
                f"{train_loss[0]:.4f}",
                f"{train_loss[-1]:.4f}",
                f"{min(train_loss):.4f}",
                f"{((train_loss[0] - train_loss[-1]) / train_loss[0] * 100):.1f}%"
            ],
            'Validation': [
                f"{eval_loss[0]:.4f}" if eval_loss else "N/A",
                f"{eval_loss[-1]:.4f}" if eval_loss else "N/A",
                f"{min(eval_loss):.4f}" if eval_loss else "N/A",
                f"{((eval_loss[0] - eval_loss[-1]) / eval_loss[0] * 100):.1f}%" if len(eval_loss) > 0 else "N/A"
            ]
        }

        ax4.axis('tight')
        ax4.axis('off')
        table = ax4.table(
            cellText=[[summary_data['Metric'][i],
                      summary_data['Training'][i],
                      summary_data['Validation'][i]]
                     for i in range(len(summary_data['Metric']))],
            colLabels=['Metric', 'Training', 'Validation'],
            cellLoc='center',
            loc='center',
            colWidths=[0.35, 0.3, 0.3]
        )

        table.auto_set_font_size(False)
        table.set_fontsize(11)
        table.scale(1, 2)

        for i in range(3):
            table[(0, i)].set_facecolor('#4CAF50')
            table[(0, i)].set_text_props(weight='bold', color='white')

        for i in range(1, len(summary_data['Metric']) + 1):
            for j in range(3):
                if i % 2 == 0:
                    table[(i, j)].set_facecolor('#f0f0f0')

        ax4.set_title('Training Summary Statistics', fontsize=14, fontweight='bold', pad=20)

    plt.savefig(save_path, dpi=150, bbox_inches='tight')
    plt.close()

    if train_steps:
        print(f"\nTraining Summary:")
        print(f"  Total Steps: {train_steps[-1]}")
    if train_loss:
        print(f"  Training Loss: {train_loss[0]:.4f} → {train_loss[-1]:.4f} (Best: {min(train_loss):.4f})")
        print(f"  Improvement: {((train_loss[0] - train_loss[-1]) / train_loss[0] * 100):.2f}%")
    if eval_loss:
        print(f"  Validation Loss: {eval_loss[0]:.4f} → {eval_loss[-1]:.4f} (Best: {min(eval_loss):.4f})")
        print(f"  Improvement: {((eval_loss[0] - eval_loss[-1]) / eval_loss[0] * 100):.2f}%")

    print(f"\nSaved training visualization to {save_path}")


def plot_comparison(
    baseline_metrics: EvaluationMetrics,
    finetuned_metrics: EvaluationMetrics,
    save_path: str = "baseline_vs_finetuned_comparison.png"
):
    """create visualization to compare baseline and fine-tuned models"""
    _, axes = plt.subplots(2, 2, figsize=(16, 12))

    # plot Code Similarity Metrics Comparison (TER excluded due to scale mismatch - shown in table instead)
    metric_names = ['Exact\nMatch', 'Jaccard\nSimilarity', 'Levenshtein\nSimilarity', 'CodeBLEU']
    baseline_values = [
        baseline_metrics.exact_match * 100,
        baseline_metrics.jaccard_similarity * 100,
        baseline_metrics.levenshtein_similarity * 100,
        baseline_metrics.codebleu_score * 100
    ]
    finetuned_values = [
        finetuned_metrics.exact_match * 100,
        finetuned_metrics.jaccard_similarity * 100,
        finetuned_metrics.levenshtein_similarity * 100,
        finetuned_metrics.codebleu_score * 100
    ]

    x = np.arange(len(metric_names))
    width = 0.35

    bars1 = axes[0, 0].bar(x - width/2, baseline_values, width,
                          label='Baseline', color = '#e74c3c', alpha=0.8)
    bars2 = axes[0, 0].bar(x + width/2, finetuned_values, width,
                          label='Fine-tuned', color='#2ecc71', alpha=0.8)

    axes[0, 0].set_ylabel('Percentage (%)', fontsize=12)
    axes[0, 0].set_title('Baseline vs Fine-tuned: Code Similarity Metrics',
                         fontsize=14, fontweight='bold')
    axes[0, 0].set_xticks(x)
    axes[0, 0].set_xticklabels(metric_names)
    axes[0, 0].legend(fontsize=11)
    axes[0, 0].set_ylim([0, 100])
    axes[0, 0].grid(axis='y', alpha=0.3)

    # value labels on bars
    for bars in [bars1, bars2]:
        for bar in bars:
            height = bar.get_height()
            axes[0, 0].text(bar.get_x() + bar.get_width()/2., height,
                           f'{height:.1f}%',
                           ha='center', va='bottom', fontsize=9)

    # plot Improvement Visualization
    improvements = [finetuned_values[i] - baseline_values[i] for i in range(len(metric_names))]
    colors = ['#2ecc71' if imp > 0 else '#e74c3c' for imp in improvements]

    bars = axes[0, 1].bar(metric_names, improvements, color=colors, alpha=0.8)
    axes[0, 1].set_ylabel('Improvement (%)', fontsize=12)
    axes[0, 1].set_title('Performance Improvement After Fine-tuning',
                         fontsize=14, fontweight='bold')
    axes[0, 1].axhline(y=0, color='black', linestyle='-', linewidth=0.8)
    axes[0, 1].grid(axis='y', alpha=0.3)

    # value labels
    for bar in bars:
        height = bar.get_height()
        axes[0, 1].text(bar.get_x() + bar.get_width()/2., height,
                       f'{height:+.1f}%',
                       ha='center', va='bottom' if height > 0 else 'top',
                       fontsize=9)

    # plot Summary Table
    summary_data = {
        'Metric': ['Exact Match', 'Jaccard Similarity', 'Levenshtein Similarity',
                  'CodeBLEU', 'TER Score', 'Avg Length'],
        'Baseline': [
            f"{baseline_metrics.exact_match * 100:.1f}%",
            f"{baseline_metrics.jaccard_similarity * 100:.1f}%",
            f"{baseline_metrics.levenshtein_similarity * 100:.1f}%",
            f"{baseline_metrics.codebleu_score * 100:.1f}%",
            f"{baseline_metrics.ter_score:.4f}",
            f"{baseline_metrics.avg_response_length:.0f} chars"
        ],
        'Fine-tuned': [
            f"{finetuned_metrics.exact_match * 100:.1f}%",
            f"{finetuned_metrics.jaccard_similarity * 100:.1f}%",
            f"{finetuned_metrics.levenshtein_similarity * 100:.1f}%",
            f"{finetuned_metrics.codebleu_score * 100:.1f}%",
            f"{finetuned_metrics.ter_score:.4f}",
            f"{finetuned_metrics.avg_response_length:.0f} chars"
        ],
        'Improvement': [
            f"{(finetuned_metrics.exact_match - baseline_metrics.exact_match) * 100:+.1f}%",
            f"{(finetuned_metrics.jaccard_similarity - baseline_metrics.jaccard_similarity) * 100:+.1f}%",
            f"{(finetuned_metrics.levenshtein_similarity - baseline_metrics.levenshtein_similarity) * 100:+.1f}%",
            f"{(finetuned_metrics.codebleu_score - baseline_metrics.codebleu_score) * 100:+.1f}%",
            f"{(baseline_metrics.ter_score - finetuned_metrics.ter_score):+.4f}",
            f"{finetuned_metrics.avg_response_length - baseline_metrics.avg_response_length:+.0f}"
        ]
    }

    axes[1, 1].axis('tight')
    axes[1, 1].axis('off')
    table = axes[1, 1].table(
        cellText=[[summary_data['Metric'][i],
                  summary_data['Baseline'][i],
                  summary_data['Fine-tuned'][i],
                  summary_data['Improvement'][i]]
                 for i in range(len(summary_data['Metric']))],
        colLabels=['Metric', 'Baseline', 'Fine-tuned', 'Improvement'],
        cellLoc='center',
        loc='center',
        colWidths=[0.25, 0.2, 0.2, 0.2]
    )

    table.auto_set_font_size(False)
    table.set_fontsize(10)
    table.scale(1, 2)

    # header row
    for i in range(4):
        table[(0, i)].set_facecolor('#3498db')
        table[(0, i)].set_text_props(weight='bold', color='white')

    # row colors
    for i in range(1, len(summary_data['Metric']) + 1):
        for j in range(4):
            if i % 2 == 0:
                table[(i, j)].set_facecolor('#f0f0f0')

    axes[1, 1].set_title('Complete Comparison Summary',
                        fontsize=14, fontweight='bold', pad=20)

    # plot Syntax Validity Comparison
    baseline_syntax = baseline_metrics.syntax_valid * 100
    finetuned_syntax = finetuned_metrics.syntax_valid * 100
    syntax_improvement = finetuned_syntax - baseline_syntax

    bars_syntax = axes[1, 0].bar(['Baseline', 'Fine-tuned'],
                                 [baseline_syntax, finetuned_syntax],
                                 color=['#e74c3c', '#2ecc71'], alpha=0.8, width=0.6)

    axes[1, 0].set_ylabel('Percentage (%)', fontsize=12)
    axes[1, 0].set_title('Syntax Validity Comparison',
                         fontsize=14, fontweight='bold')
    axes[1, 0].set_ylim([0, 100])
    axes[1, 0].grid(axis='y', alpha=0.3)

    # Add value labels on bars
    for bar in bars_syntax:
        height = bar.get_height()
        axes[1, 0].text(bar.get_x() + bar.get_width()/2., height,
                       f'{height:.1f}%',
                       ha='center', va='bottom', fontsize=10, fontweight='bold')

    # Add improvement annotation
    if syntax_improvement >= 0:
        improvement_text = f'Improvement: {syntax_improvement:.1f}%'
    else:
        improvement_text = f'Deterioration: {syntax_improvement:.1f}%'

    axes[1, 0].text(0.5, max(baseline_syntax, finetuned_syntax) + 5,
                   improvement_text,
                   ha='center', fontsize=11, fontweight='bold',
                   color='#2ecc71' if syntax_improvement > 0 else '#e74c3c')

    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches='tight')
    plt.close()

    print(f"Saved comparison visualization to {save_path}")


def save_results(
    predictions: List[str],
    references: List[str],
    metrics: EvaluationMetrics,
    output_file: str,
    metrics_file: str
):
    """save evaluation results and metrics to files"""
    # predictions
    with open(output_file, 'w', encoding='utf-8') as f:
        for i, (pred, ref) in enumerate(zip(predictions, references)):
            f.write(json.dumps({
                "example_id": i,
                "prediction": pred,
                "reference": ref
            }, ensure_ascii=False) + '\n')

    print(f"Saved predictions to {output_file}")

    # metrics
    metrics_dict = {
        "total_examples": metrics.total_examples,
        "exact_match": metrics.exact_match,
        "jaccard_similarity": metrics.jaccard_similarity,
        "levenshtein_similarity": metrics.levenshtein_similarity,
        "codebleu_score": metrics.codebleu_score,
        "ter_score": metrics.ter_score,
        "avg_response_length": metrics.avg_response_length
    }

    with open(metrics_file, 'w', encoding='utf-8') as f:
        json.dump(metrics_dict, f, indent=2, ensure_ascii=False)

    print(f"Saved metrics to {metrics_file}")


def load_metrics_from_summary(summary_file: str):
    """Load baseline and finetuned metrics from evaluation_summary.json."""
    with open(summary_file, 'r') as f:
        summary = json.load(f)

    # Reconstruct baseline metrics
    baseline_data = summary['baseline_metrics']
    baseline_metrics = EvaluationMetrics(
        total_examples=summary['test_size'],
        syntax_valid=baseline_data.get('syntax_valid', 0),
        exact_match=baseline_data.get('exact_match', 0.0),
        jaccard_similarity=baseline_data.get('jaccard_similarity', 0.0),
        levenshtein_similarity=baseline_data.get('levenshtein_similarity', 0.0),
        codebleu_score=baseline_data.get('codebleu', 0.0),
        ter_score=baseline_data.get('ter', 0.0),
        avg_response_length=baseline_data.get('avg_response_length', 0.0)
    )

    # Reconstruct finetuned metrics
    finetuned_data = summary['finetuned_metrics']
    finetuned_metrics = EvaluationMetrics(
        total_examples=summary['test_size'],
        syntax_valid=finetuned_data.get('syntax_valid', 0),
        exact_match=finetuned_data.get('exact_match', 0.0),
        jaccard_similarity=finetuned_data.get('jaccard_similarity', 0.0),
        levenshtein_similarity=finetuned_data.get('levenshtein_similarity', 0.0),
        codebleu_score=finetuned_data.get('codebleu', 0.0),
        ter_score=finetuned_data.get('ter', 0.0),
        avg_response_length=finetuned_data.get('avg_response_length', 0.0)
    )

    return baseline_metrics, finetuned_metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate visualization plots from evaluation results"
    )
    parser.add_argument(
        "--results-dir",
        type=str,
        default="./evaluation_results",
        help="Directory containing evaluation_summary.json (default: ./evaluation_results)"
    )
    parser.add_argument(
        "--output",
        type=str,
        default="comparison_plot.png",
        help="Output filename for comparison plot (default: comparison_plot.png)"
    )

    args = parser.parse_args()

    results_dir = Path(args.results_dir)
    summary_file = results_dir / "evaluation_summary.json"

    if not summary_file.exists():
        print(f"Error: {summary_file} not found!")
        print(f"Run evaluate.py first to generate evaluation results.")
        exit(1)

    print(f"Loading evaluation results from {summary_file}")
    baseline_metrics, finetuned_metrics = load_metrics_from_summary(summary_file)

    print(f"\nGenerating comparison visualization.")
    output_path = results_dir / args.output
    plot_comparison(
        baseline_metrics,
        finetuned_metrics,
        save_path=str(output_path)
    )

    print(f"Visualization saved to {output_path}")
    print(f"\nMetrics Summary:")
    print(f" Baseline Exact Match: {baseline_metrics.exact_match*100:.1f}%")
    print(f" Fine-tuned Exact Match: {finetuned_metrics.exact_match*100:.1f}%")
    print(f" Improvement: {(finetuned_metrics.exact_match - baseline_metrics.exact_match)*100:+.1f}%")
