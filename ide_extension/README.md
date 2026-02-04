# Python Bug Fixer Extension

A VS Code extension that brings the BugFixer AI directly into your editor — analyze and fix Python bugs without leaving your IDE.

## Features

- **Chat Interface** - Interact with AI to analyze and fix Python code
- **Model Selection** - Choose between fine-tuned or base Phi-2 model
- **Real-time Bug Detection** - Red squiggles highlight bugs in editor
- **Problems Panel Integration** - All detected bugs listed in VS Code Problems panel
- **Quick Fixes** - Lightbulb menu provides one-click AI fixes
- **Context Menu** - Right-click to analyze, fix or copy in chat selected code
- **Automatic Code Fixes** - Apply AI suggestions directly to files

## Prerequisites

- Node.js >= 16 and npm
- Visual Studio Code >= 1.75
- An active HuggingFace Space backend (default: https://ashkanhsn-phi2-python-bugfixer-api.hf.space)

## Installation

### Step 1: Build the Extension

```bash
cd ide_extension
npm install
npm run compile
```

### Step 2: Configure VS Code Settings

Open Settings (Cmd+, or Ctrl+,) and add:

```json
{
  "pythonBugFixer.hfSpaceUrl": "https://ashkanhsn-phi2-python-bugfixer-api.hf.space"
}
```

### Step 3: Install the Extension

**Option A: Development Mode**
1. Open the `ide_extension` folder in VS Code
2. Press **F5** to launch Extension Development Host
3. A new VS Code window opens with the extension loaded

**Option B: Package and Install**
```bash
npm run package
```
This creates `python-bugfixer-0.1.0.vsix`

Install via: Extensions → `···` menu → Install from VSIX

## Quick Start

1. Open a Python file in VS Code
2. **Right-click** → "Analyze with Bug Fixer"
   - Or open the bug fixer sidebar (bug icon in Activity Bar)
3. **Select model** - Click "Fine-tuned Phi-2" or "Base Phi-2" button
4. **View results**:
   - Bugs appear as red squiggles in editor
   - Problems panel lists all detected issues
   - Chat shows detailed explanation
5. **Apply fixes**:
   - Click lightbulb on buggy lines → "Apply AI Fix"
   - Or click "Apply Fix to File" button in chat

## Available Commands

| Command | Description |
|---------|-------------|
| `Python Bug Fixer: Open Chat` | Open chat sidebar |
| `Analyze with Bug Fixer` | Context menu: analyze selected code |
| `Fix with Bug Fixer` | Context menu: fix selected code |
| `Send to Bug Fixer Chat` | Context menu: paste code to chat |
| `Apply AI Fix` | Apply suggested fix from lightbulb |
| `Ask AI to analyze this code` | Re-analyze from lightbulb menu |
| `Clear All Bug Highlights` | Remove all diagnostics from editor |

## Chat Commands

In the chat interface, you can use:
- `/analyze` - Full analysis with bugs + explanation + fix
- `/fix` - Quick fix (returns corrected code only)
- Free-form questions about your code

## Response Times

- **First request**: 60-90 seconds (model cold start)
- **Subsequent requests**: 30-60 seconds
- Uses free CPU tier on HuggingFace Space

## Troubleshooting

### Extension not responding?

Check if the HuggingFace Space is running:
```bash
curl https://ashkanhsn-phi2-python-bugfixer-api.hf.space/health
```
Should return: `{"status":"healthy","model_loaded":true}`

### No bugs highlighted?

- Ensure you're analyzing an open Python file
- Try closing and reopening the file
- Check extension output logs: View → Output → "Python Bug Fixer"

### Lightbulb not showing?

- Click on a line with a red squiggle
- Make sure you ran `/analyze` or `/fix` first
- Lightbulb appears on the left side of the editor

## Development

To make changes to the extension:

```bash
npm run watch  # Auto-compile on save
```

Reload extension in Development Host: Cmd+R (Mac) or Ctrl+R (Windows)

View logs: Help → Toggle Developer Tools → Console

## API Endpoint

The extension connects to: `https://ashkanhsn-phi2-python-bugfixer-api.hf.space/analyze`

Request format:
```json
{
  "code": "def foo():\n    print(x)",
  "task": "fix",
  "use_base_model": false
}
```

Response format:
```json
{
  "text": "Full response text...",
  "detectedBugs": ["Variable 'x' is undefined"],
  "fixedCode": "def foo():\n    x = 1\n    print(x)",
  "explanation": "...",
  "error": null
}
```
