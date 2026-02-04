# BugFixer — Web Interface

The browser-based interface for the BugFixer AI bug detection and repair tool.

---

## Prerequisites

- Node.js >= 18

---

## Getting Started

```bash
npm install
npm run dev
```

The app opens at **http://localhost:8080**.

---

## How to Use

1. **Paste your Python code** into the editor on the left side.
2. **Pick an action:**
   - **Analyze** — returns a full bug report: detected bugs, the fixed code, and an explanation of what went wrong.
   - **Fix** — returns only the corrected code.
3. **Read the results** in the output panel on the right.

> The first request may take 60–90 seconds if the backend model is cold-starting. Subsequent requests are faster (30–60 s).

---

## Configuration

The backend API URL is defined in `src/api.ts` (line 8). It currently points to the deployed HuggingFace Space:

```
https://hannounaaa-phi2-python-bugfixer-api.hf.space
```

To use a locally running backend instead, replace that URL with `http://localhost:7860` (the default port of the FastAPI server in `connector/`).

---

## Available Scripts

| Script | What it does |
|---|---|
| `npm run dev` | Start the development server (port 8080) |
| `npm run build` | Build for production |
| `npm run preview` | Preview the production build locally |
| `npm run lint` | Run ESLint |

---

## Tech Stack

React 18, Vite, TypeScript, Tailwind CSS, shadcn/ui
