# BugFixer

AI-powered Python bug detection and repair using a fine-tuned Phi-2 model.

---

## What is BugFixer?

BugFixer uses Microsoft's Phi-2 language model, fine-tuned with QLoRA on curated bug-fix datasets, to automatically detect and fix bugs in Python code. You paste your buggy code and BugFixer returns the corrected version along with an explanation of what went wrong.

### Example

**Before** (buggy code):

```python
def add_item(item, lst=[]):      # mutable default argument
    lst.append(item)
    return lst
```

**After** (fixed by BugFixer):

```python
def add_item(item, lst=None):
    if lst is None:
        lst = []
    lst.append(item)
    return lst
```

---

## How it works

```
1.  Paste your Python code
            ↓
2.  BugFixer analyzes it with a fine-tuned AI model
            ↓
3.  Get back fixed code + bug explanation
```

---

## Quick Start

### Option A — Web Interface (easiest)

No model setup needed. Just Node.js and a browser.

Follow the guide in [website/frontend/README.md](website/frontend/README.md).

### Option B — VS Code Extension

Analyze and fix bugs directly inside your editor with inline highlights and one-click fixes.

Follow the guide in [ide_extension/README.md](ide_extension/README.md).

---

## Project Structure

| Directory | Description |
|---|---|
| `fine_tuning/` | Full model training pipeline (QLoRA fine-tuning of Phi-2) |
| `connector/` | FastAPI inference backend — deployed on HuggingFace Spaces |
| `website/frontend/` | React web interface |
| `ide_extension/` | VS Code extension |
| `datasets/` | conversion scripts |
| `Tests/` | API and model test suite |
| `paper/` | Research paper (LaTeX source + compiled PDF) |
| `models/` | Saved fine-tuned LoRA adapter weights |

> For details on the training pipeline, see [fine_tuning/README.md](fine_tuning/README.md).

---

## Results

Performance on the PyX-R test set compared to the base Phi-2 model:

| Metric | Base Phi-2 | Fine-tuned | Improvement |
|---|---|---|---|
| CodeBLEU | 43.8% | 82.9% | +39,1% |
| Syntax Validity | 62.7% | 74.3% | +11,6% |

---

## Tech Stack

**Model & Backend**
- Python 3.9+, PyTorch, Hugging Face Transformers
- PEFT (LoRA adapters), BitsAndBytes (4-bit quantization)
- FastAPI + Uvicorn

**Web Interface**
- React 18, TypeScript, Vite
- Tailwind CSS, shadcn/ui

**VS Code Extension**
- TypeScript, VS Code Extension API

---

## Authors

Ashkan Hassani, Sarra Ouertani, Hanin Ben Fkih — TU Munich
