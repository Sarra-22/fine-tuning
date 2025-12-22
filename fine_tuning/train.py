"""This script provides training orchestration, live monitoring callbacks, and training execution logic"""

import matplotlib.pyplot as plt
from IPython.display import clear_output
from transformers import TrainerCallback
from trl import SFTTrainer
from config import Config


class LiveLossPlotCallback(TrainerCallback):
    """
    display live loss plots during training.
    This callback updates a matplotlib plot every logging step, showing both training and validation loss curves.
    """

    def __init__(self):
        self.train_losses = []
        self.train_steps = []
        self.eval_losses = []
        self.eval_steps = []

    def on_log(self, args, state, control, logs=None, **kwargs):
        """called when logging occurs."""
        if logs is not None:
            # training loss
            if 'loss' in logs and 'eval_loss' not in logs:
                self.train_losses.append(logs['loss'])
                self.train_steps.append(state.global_step)

            # validation loss
            if 'eval_loss' in logs:
                self.eval_losses.append(logs['eval_loss'])
                self.eval_steps.append(state.global_step)

            # update plot every logging step
            if len(self.train_losses) > 0:
                self.update_plot(state)

    def update_plot(self, state):
        """update the live loss plot."""
        try:
            clear_output(wait=True)
        except:
            pass
        _, ax = plt.subplots(1, 1, figsize=(12, 6))

        # training loss plot (blue)
        if len(self.train_losses) > 0:
            ax.plot(self.train_steps, self.train_losses, 'b-',
                   linewidth=2, label='Training Loss', alpha=0.8)

        # validation loss plot (red)
        if len(self.eval_losses) > 0:
            ax.plot(self.eval_steps, self.eval_losses, 'r-',
                   linewidth=2, label='Validation Loss', alpha=0.8,
                   marker='o', markersize=6)

        ax.set_xlabel('Training Steps', fontsize=12)
        ax.set_ylabel('Loss', fontsize=12)
        ax.set_title('Live Training Progress', fontsize=14, fontweight='bold')
        ax.grid(True, alpha=0.3)
        ax.legend(fontsize=11)

        # current status text
        status_text = f"Step: {state.global_step}"
        if len(self.train_losses) > 0:
            status_text += f" | Train Loss: {self.train_losses[-1]:.4f}"
        if len(self.eval_losses) > 0:
            status_text += f" | Val Loss: {self.eval_losses[-1]:.4f}"

        ax.text(0.02, 0.98, status_text,
               transform=ax.transAxes,
               fontsize=10,
               verticalalignment='top',
               bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))

        plt.tight_layout()
        plt.show()

        print(f"\n{'='*80}")
        print(f"Training Step: {state.global_step}")
        if len(self.train_losses) > 0:
            print(f"Current Training Loss: {self.train_losses[-1]:.4f}")
            print(f"Best Training Loss: {min(self.train_losses):.4f}")
        if len(self.eval_losses) > 0:
            print(f"Current Validation Loss: {self.eval_losses[-1]:.4f}")
            print(f"Best Validation Loss: {min(self.eval_losses):.4f}")
        print(f"{'='*80}\n")


def create_callbacks(enable_live_plot: bool = True) -> list:
    """create training callbacks"""
    callbacks = []

    if enable_live_plot:
        live_loss_callback = LiveLossPlotCallback()
        callbacks.append(live_loss_callback)
        print("Live loss visualization callback added")
        print("You'll see a live-updating plot during training:")
        print("- Blue line: Training loss (updates every logging step)")
        print("- Red dots: Validation loss (updates every eval step)")

    return callbacks


def train_model(trainer: SFTTrainer, config: Config):
    """execute the training loop"""
    
    print("=" * 80)
    print("STARTING FINE-TUNING")
    print("=" * 80)
    print(f"Model: {config.model.model_name}")
    print(f"Epochs: {config.training.epochs}")
    print(f"Batch size: {config.training.batch_size}")
    print(f"Gradient accumulation: {config.training.gradient_accumulation_steps}")
    print(f"Effective batch size: {config.training.batch_size * config.training.gradient_accumulation_steps}")
    print(f"Learning rate: {config.training.learning_rate}")
    print(f"Output directory: {config.model.output_dir}")
    print("=" * 80 + "\n")

    print("Training started\n")

    result = trainer.train()

    print("\nTraining complete!")
    print("=" * 80 + "\n")

    return result


def print_training_summary(trainer: SFTTrainer):
    """makes a table as summary of training results"""

    log_history = trainer.state.log_history

    # divide training and evaluation logs
    train_logs = [log for log in log_history if 'loss' in log and 'eval_loss' not in log]
    eval_logs = [log for log in log_history if 'eval_loss' in log]

    # get data
    train_steps = [log['step'] for log in train_logs if 'step' in log]
    train_loss = [log['loss'] for log in train_logs if 'loss' in log]

    eval_steps = [log['step'] for log in eval_logs if 'step' in log]
    eval_loss = [log['eval_loss'] for log in eval_logs if 'eval_loss' in log]

    print("=" * 80)
    print("TRAINING SUMMARY")
    print("=" * 80)

    if train_steps:
        print(f"Total Training Steps: {train_steps[-1]}")

    if train_loss:
        print(f"\nTraining Loss:")
        print(f"Initial: {train_loss[0]:.4f}")
        print(f"Final: {train_loss[-1]:.4f}")
        print(f"Best: {min(train_loss):.4f}")
        reduction = ((train_loss[0] - train_loss[-1]) / train_loss[0] * 100)
        print(f"Improvement: {reduction:.2f}%")

    if eval_loss:
        print(f"\nValidation Loss:")
        print(f"Initial: {eval_loss[0]:.4f}")
        print(f"Final: {eval_loss[-1]:.4f}")
        print(f"Best: {min(eval_loss):.4f}")
        reduction = ((eval_loss[0] - eval_loss[-1]) / eval_loss[0] * 100)
        print(f"Improvement: {reduction:.2f}%")

    print("=" * 80 + "\n")


if __name__ == "__main__":
    print("Train module - functions for model training")
    print("\nAvailable functions:")
    print("- LiveLossPlotCallback: Callback for live training visualization")
    print("- create_callbacks(): Create training callbacks")
    print("- train_model(): Execute training loop")
    print("- print_training_summary(): Print training results")
