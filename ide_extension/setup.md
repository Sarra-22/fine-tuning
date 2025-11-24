# Python Bug Fixer Extension

## Editor Integration

This extension does the followings when you ask the AI model to analyze code:

1. **Highlight bugs in editor** with red squiggly lines
2. **Add issues to the Problems panel** (View → Problems)
3. **Provide lightbulb quick fixes** - click to apply AI suggestions
4. **Show a summary in chat** with detailed explanations

---

## How to Use

### 1. Analyze Code (Chat-Triggered)

**Option A: Analyze Open File**
```
1. Open a Python file (e.g., Tests/buggy_snippet.py)
2. Open chat: Cmd+Shift+P
3. Type: @bugfixer /analyze
```

**Option B: Analyze Code Snippet**
```
1. In chat, type: @bugfixer /analyze <paste your code here>
```

### 2. What Happens Next

The extension will:
- Send your code to the LLM (Ollama or HuggingFace)
- Detect bugs and show them in chat
- **Create red squiggles** in your editor under buggy lines
- **Add problems** to the Problems panel (bottom of VS Code)

### 3. View Bugs in Editor

**Problems Panel:**
- Go to: `View → Problems` (or Cmd+Shift+M)
- See all detected bugs listed
- Click any bug to jump to its location

**Red Squiggles:**
- Bugs are underlined with red lines in editor
- Hover over them to see the bug description

### 4. Fix Bugs with Lightbulb

When you see a red squiggle:
1. Click on the buggy line
2. Look for the **lightbulb icon**
3. Click it and select:
   - **"Apply AI Fix"** - Replace code with AI-suggested fix
   - **"Ask AI to analyze this code"** - Re-analyze in chat

### 5. Fix Bugs from Chat

After running `/fix`:
1. The chat shows the fixed code
2. Click the **"Apply Fix to File"** button
3. The file is automatically updated!

### 6. Clear Highlights

To remove all bug highlights:
- Command Palette (Cmd+Shift+P)
- Type: `Python Bug Fixer: Clear All Bug Highlights`

---

## Commands Reference

### Chat Commands
- `@bugfixer /analyze` - Analyze code for bugs
- `@bugfixer /fix` - Generate bug fixes
- `@bugfixer /explain` - Explain detected bugs in detail

### Command Palette
- `Python Bug Fixer: Open Chat` - Open chat with @bugfixer
- `Python Bug Fixer: Clear All Bug Highlights` - Remove all diagnostics

---

## Example Workflow

```
Step 1: Open Tests/buggy_snippet.py
        
Step 2: In chat: @bugfixer /analyze

Step 3: See results:
        - Chat shows: "Found 7 potential issues"
        - Editor shows red squiggles under bugs
        - Problems panel lists all bugs

Step 4: Click lightbulb on a red squiggle

Step 5: Select "Apply AI Fix"

Step 6: Bug is fixed automatically!
```

---

## Backend Configuration

### Using Ollama (Local)

```json
{
  "pythonBugFixer.backend": "ollama",
  "pythonBugFixer.ollamaUrl": "http://localhost:11434",
  "pythonBugFixer.ollamaModel": "tinyllama:1.1b"
}
```

Make sure Ollama is running:
```bash
ollama serve
ollama pull tinyllama:1.1b
```

### Using HuggingFace API (Cloud)

```json
{
  "pythonBugFixer.backend": "huggingface",
  "pythonBugFixer.hfModel": "Qwen/Qwen2.5-Coder-0.5B-Instruct",
  "pythonBugFixer.hfApiKey": "your_api_key_here"
}
```

Or set environment variable:
```bash
export HF_API_KEY="your_api_key_here"
```

---

## Troubleshooting

### No bugs highlighted in editor?
- Make sure you're analyzing an **open Python file**
- Try closing and reopening the file
- Check if the LLM actually detected bugs in the chat response

### Lightbulb not showing?
- Click on a line with a red squiggle
- The lightbulb appears on the left side
- Make sure you ran `/fix` or `/analyze` first

### "No fix available" error?
- Run `@bugfixer /fix` command first
- The extension needs to generate a fix before you can apply it

### LLM not responding?
- **Ollama:** Check if `ollama serve` is running
- **HuggingFace:** Verify your API key is correct
- Check the Debug Console for error messages

---

## Architecture Overview

```
User: @bugfixer /analyze
        ↓
chatHandler.ts → Calls LLM via modelClient.ts
        ↓
LLM Response (bugs detected)
        ↓
    ┌───┴────┬─────────────┬──────────────┐
    ↓        ↓             ↓              ↓
  Chat   Diagnostics  Code Actions   Problems
Summary   (squiggles)  (lightbulb)    Panel
```

**Files Added:**
- `diagnosticsManager.ts` - Creates VS Code diagnostics
- `codeActionProvider.ts` - Provides lightbulb quick fixes

**Files Modified:**
- `extension.ts` - Registers diagnostics and providers
- `chatHandler.ts` - Creates diagnostics after LLM analysis
- `package.json` - Adds new commands

---
