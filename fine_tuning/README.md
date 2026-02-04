# Phi-2 Bug Detection Fine-Tuning Pipeline

A modular, easy-to-understand pipeline for fine-tuning Microsoft's Phi-2 model on bug detection and fixing tasks using QLoRA (Quantized Low-Rank Adaptation).

## Overview

This project structures a fine-tuning pipeline into separate, focused Python modules. Each module has a single, clear purpose, making it easy to understand, debug, and modify individual components.

## Features

- **Modular Architecture**: Clear separation of concerns across 7 focused modules
- **QLoRA Fine-tuning**: Memory-efficient 4-bit quantization with LoRA adapters
- **Comprehensive Evaluation**: Baseline vs fine-tuned comparison with multiple metrics
- **Live Monitoring**: Real-time training loss visualization
- **Flexible Execution**: Run full pipeline or individual components
- **Professional Visualizations**: Publication-ready plots and comparison charts

## Project Structure

```
fine_tuning/
├── config.py              # Central configuration (hyperparameters, paths)
├── data_loader.py         # Dataset loading and prompt formatting
├── model_setup.py         # Model initialization, LoRA setup, trainer creation
├── evaluate.py            # Evaluation functions and metrics computation
├── passatk.py             # Pass@k evaluation metric
├── train.py               # Training callbacks and execution
├── visualize.py           # Plotting and visualization functions
├── main.py                # Main orchestration script (ENTRY POINT)
├── colab_setup_m.ipynb    # Google Colab setup notebook
├── README.md              # This file
└── README_EVALUATION.md   # Evaluation scripts documentation
```

### Module Descriptions

#### `config.py`
Central configuration using Python dataclasses. Contains:
- `ModelConfig`: Model name, LoRA parameters, quantization settings
- `TrainingConfig`: Epochs, batch size, learning rate, optimizer settings
- `DataConfig`: Dataset paths and field names
- `EvaluationConfig`: Generation parameters (temperature, top_p, etc.)

#### `data_loader.py`
Handles all data operations:
- Load train/validation/test datasets from JSONL files
- Format prompts in instruction-response format
- Dataset preparation utilities

#### `model_setup.py`
Model initialization and configuration:
- Load model with 4-bit quantization (BitsAndBytes)
- Configure and apply LoRA adapters
- Create SFTTrainer with training arguments
- GPU availability checking

#### `evaluate.py`
Evaluation and metrics:
- Generate predictions from model
- Compute metrics: exact match, Jaccard similarity, Levenshtein similarity, CodeBLEU, TER, syntax validity
- Code extraction and validation from raw model output
- Run full evaluation pipeline
- Compare baseline vs fine-tuned metrics

#### `passatk.py`
Pass@k evaluation:
- Generate k candidate solutions per problem
- Compute Pass@1, Pass@5, Pass@10 metrics
- Compare fine-tuned model against baseline

#### `train.py`
Training execution:
- `LiveLossPlotCallback`: Real-time training/validation loss plotting
- Training loop execution
- Training summary statistics

#### `visualize.py`
Visualization and result saving:
- Training/validation loss curves
- Baseline vs fine-tuned comparison (4-panel plot)
- Save predictions and metrics to files

#### `main.py`
Orchestration script with CLI:
- Coordinates full pipeline
- Supports multiple execution modes
- Command-line argument parsing

## Installation

### Requirements

- Python 3.8+
- CUDA-capable GPU (recommended, 16GB+ VRAM)

### Local Setup

1. Clone the repository:
```bash
cd fine_tuning
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Verify GPU availability:
```bash
python -c "import torch; print(f'CUDA available: {torch.cuda.is_available()}')"
```

### Google Colab Setup

**Option 1: Use the Colab Notebook (Recommended)**

1. Upload `colab_setup.ipynb` to Google Colab
2. Follow the step-by-step instructions in the notebook
3. The notebook will guide you through:
   - Installing dependencies
   - Uploading Python scripts
   - Uploading datasets
   - Running training with different modes
   - Downloading results

**Option 2: Manual Setup on Colab**

```python
# 1. install dependencies
!pip install -q transformers datasets peft accelerate bitsandbytes sentencepiece trl

# 2. upload Python files (upload all 7 .py files when prompted)
from google.colab import files
uploaded = files.upload()

# 3. upload datasets
uploaded = files.upload()  # upload train/val/test.jsonl

# 4. run training
!python main.py \
  --mode full \
  --train-file train.jsonl \
  --val-file val.jsonl \
  --test-file test.jsonl

# 5. download results
from google.colab import files
!zip -r phi2-bug-detector.zip phi2-bug-detector/
files.download('phi2-bug-detector.zip')
```

## Usage

> **Dataset preparation**: The JSONL dataset files need to be generated first. Run one of the conversion scripts in `datasets/` (e.g., `python datasets/convert_pyx_r.py`) before training. The generated files end up in `datasets/dataset_jsonl/`.

### Full Pipeline

Run baseline evaluation, training, and post-training evaluation:

```bash
python main.py \
  --train-file path/to/train_dataset.jsonl \
  --val-file path/to/validation_dataset.jsonl \
  --test-file path/to/test_dataset.jsonl
```

This will:
1. Evaluate the pre-trained Phi-2 model (baseline)
2. Fine-tune the model on training data
3. Evaluate the fine-tuned model
4. Generate comparison visualizations
5. Save all results and metrics

### Training Only

Skip baseline evaluation and only train:

```bash
python main.py --mode train \
  --train-file path/to/train_dataset.jsonl \
  --val-file path/to/validation_dataset.jsonl
```

### Baseline Evaluation Only

Evaluate only the pre-trained model:

```bash
python main.py --mode baseline \
  --test-file path/to/test_dataset.jsonl
```

### Evaluate Fine-tuned Model

Evaluate an existing fine-tuned model:

```bash
python main.py --mode evaluate \
  --test-file path/to/test_dataset.jsonl \
  --model-dir ./phi2-bug-detector
```

### Custom Configuration

Override default hyperparameters:

```bash
python main.py \
  --train-file datasets/train.jsonl \
  --val-file datasets/val.jsonl \
  --test-file datasets/test.jsonl \
  --epochs 5 \
  --batch-size 8 \
  --learning-rate 1e-4 \
  --output-dir ./my-custom-model
```

### Advanced Options

```bash
# skip baseline evaluation in full mode
python main.py --mode full --skip-baseline \
  --train-file datasets/train.jsonl \
  --val-file datasets/val.jsonl \
  --test-file datasets/test.jsonl

# disable live plotting (for non-interactive environments)
python main.py --mode train --no-live-plot \
  --train-file datasets/train.jsonl \
  --val-file datasets/val.jsonl

# skip visualization generation
python main.py --mode full --no-visualizations \
  --train-file datasets/train.jsonl \
  --val-file datasets/val.jsonl \
  --test-file datasets/test.jsonl
```

## Command-Line Arguments

### Required (depends on mode)

- `--train-file`: Path to training dataset JSONL file
- `--val-file`: Path to validation dataset JSONL file
- `--test-file`: Path to test dataset JSONL file

### Optional

- `--mode`: Execution mode: `full` (default), `baseline`, `train`, `evaluate`
- `--model-name`: Model name or path (default: `microsoft/phi-2`)
- `--model-dir`: Directory with fine-tuned model (for `evaluate` mode)
- `--output-dir`: Output directory for fine-tuned model (default: `./phi2-bug-detector`)
- `--epochs`: Number of training epochs (default: 3)
- `--batch-size`: Training batch size (default: 4)
- `--learning-rate`: Learning rate (default: 2e-4)
- `--skip-baseline`: Skip baseline evaluation in full mode
- `--no-live-plot`: Disable live loss plotting during training
- `--no-visualizations`: Skip generating visualization plots

## Configuration

Modify `config.py` to change default settings:

### Model Configuration

```python
@dataclass
class ModelConfig:
    model_name: str = "microsoft/phi-2"
    output_dir: str = "./phi2-bug-detector"
    use_qlora: bool = True
    lora_rank: int = 16
    lora_alpha: int = 32
    lora_dropout: float = 0.05
```

### Training Configuration

```python
@dataclass
class TrainingConfig:
    epochs: int = 3
    batch_size: int = 8
    gradient_accumulation_steps: int = 2
    learning_rate: float = 2e-4
    max_seq_length: int = 768
```

## Dataset Format

Datasets should be in JSONL format with the following fields:

```json
{
  "instruction": "Identify and fix the bug in this code: def add(x, y): return x + z",
  "output": "The bug is that variable 'z' is not defined. It should be 'y'. Fixed code: def add(x, y): return x + y"
}
```

Alternative field names (`input`/`target`) are also supported. Configure in `config.py`:

```python
@dataclass
class DataConfig:
    input_field: str = "instruction"
    output_field: str = "output"
```

## Evaluation Metrics

The pipeline computes the following metrics:

- **Exact Match**: Percentage of predictions that exactly match references
- **Jaccard Similarity**: Token-level overlap between prediction and reference
- **Levenshtein Similarity**: Edit-distance based similarity score
- **CodeBLEU**: Code-specific BLEU score accounting for syntax and semantics
- **TER**: Translation Error Rate; number of edits needed to transform prediction into reference
- **Syntax Validity**: Percentage of predictions that are syntactically valid Python
- **Code Extraction Success**: Rate at which code was successfully extracted from raw model output
- **Avg Response Length**: Average character count of predictions

## Output Files

After running the full pipeline, you'll find:

### Model Files
- `phi2-bug-detector/`: Directory with fine-tuned LoRA adapters and tokenizer

### Predictions
- `baseline_predictions.jsonl`: Baseline model predictions
- `finetuned_predictions.jsonl`: Fine-tuned model predictions

### Metrics
- `baseline_metrics.json`: Baseline evaluation metrics
- `finetuned_metrics.json`: Fine-tuned evaluation metrics

### Visualizations
- `training_loss.png`: Training and validation loss curves
- `baseline_vs_finetuned_comparison.png`: 4-panel comparison chart

## Using Individual Modules

Each module can be imported and used independently:

### Example: Load and Prepare Data

```python
from data_loader import load_datasets, prepare_datasets

# load datasets
train_ds, val_ds, test_ds = load_datasets(
    train_file="datasets/train.jsonl",
    val_file="datasets/val.jsonl",
    test_file="datasets/test.jsonl"
)

# format prompts
train_formatted, val_formatted = prepare_datasets(train_ds, val_ds)
```

### Example: Setup and Train Model

```python
from config import Config
from model_setup import load_model_and_tokenizer, setup_lora, create_trainer
from train import create_callbacks, train_model

# load config
config = Config()

# setup model
model, tokenizer = load_model_and_tokenizer(config.model)
model = setup_lora(model, config.model)

# create trainer
trainer = create_trainer(model, tokenizer, train_ds, val_ds, config.training, config.model)

# add callbacks
callbacks = create_callbacks(enable_live_plot=True)
for callback in callbacks:
    trainer.add_callback(callback)

# train
train_model(trainer, config)
```

### Example: Evaluate Model

```python
from evaluate import run_evaluation, print_metrics
from config import Config

config = Config()

# run evaluation
predictions, references, metrics = run_evaluation(
    model,
    tokenizer,
    test_dataset,
    config.evaluation,
    output_file="predictions.jsonl",
    description="My Model"
)

# print results
print_metrics(metrics, "Evaluation Results")
```

## Memory Requirements

### With QLoRA (Default)
- **Model Loading**: ~2-3 GB VRAM (4-bit quantization)
- **Training**: ~8-12 GB VRAM (batch_size=4)
- **Total**: ~16 GB VRAM recommended

### Without QLoRA
- **Model Loading**: ~6-8 GB VRAM (FP16)
- **Training**: ~20-24 GB VRAM (batch_size=4)
- **Total**: ~24 GB+ VRAM required

To disable QLoRA, edit `config.py`:
```python
use_qlora: bool = False
```

## Performance Tips

1. **Increase Batch Size**: If you have more VRAM, increase `batch_size` for faster training
2. **Gradient Accumulation**: Use `gradient_accumulation_steps` to simulate larger batches
3. **Mixed Precision**: Keep `fp16=True` in training config for speed
4. **Evaluation Speed**: Evaluation on CPU is slow (~27 sec/example). Use GPU for best performance

## Troubleshooting

### Issue: "CUDA out of memory"
- Reduce `batch_size` in `config.py`
- Increase `gradient_accumulation_steps`
- Reduce `max_seq_length`
- Ensure `use_qlora=True`

### Issue: "test_dataset is not defined"
- This was an issue in the old notebook structure
- The new modular structure prevents this by proper sequencing in `main.py`

### Issue: Training very slow
- Check GPU is available: `python -c "import torch; print(torch.cuda.is_available())"`
- Ensure CUDA drivers are installed
- Training on CPU is 10-100x slower than GPU

### Issue: Import errors
- Install all dependencies: `pip install -r requirements.txt`
- Ensure Python 3.8+ is used

## Acknowledgments

- **Microsoft Phi-2**: Base model for fine-tuning
- **Hugging Face Transformers**: Model loading and training
- **PEFT**: LoRA implementation
- **BitsAndBytes**: 4-bit quantization
- **TRL**: SFTTrainer for supervised fine-tuning
- **Muennighoff Python Bugs**: Dataset for bug detection
