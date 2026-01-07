"""
HuggingFace Space - Python Bug Fixer API
FAST API backend for fine-tuned Phi-2
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel
import torch
import uvicorn
import os
import re


app = FastAPI(
    title="Python Bug Fixer API",
    description="AI-powered Python bug detection and fixing",
    version="1.0.0"
)

# Enable CORS for VS Code extension
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

try:
    base_model = AutoModelForCausalLM.from_pretrained(
        "microsoft/phi-2",
        device_map="auto",
        trust_remote_code=True,
        torch_dtype=torch.float16
    )
    
    model = PeftModel.from_pretrained(
        base_model,
        "YOUR_USERNAME/phi2-python-bugfixer"  # ← Change this!
    )
    
    tokenizer = AutoTokenizer.from_pretrained(
        "YOUR_USERNAME/phi2-python-bugfixer",  # ← Change this!
        trust_remote_code=True
    )
    tokenizer.pad_token = tokenizer.eos_token
    
    model.eval()
    print("Model loaded successfully!")
    
except Exception as e:
    print(f"Error loading model: {e}")
    raise


class CodeRequest(BaseModel):
    code: str
    task: str = "fix"


class CodeResponse(BaseModel):
    text: str
    detectedBugs: list[str]
    fixedCode: str | None = None
    error: str | None = None


def generate_response(code: str, task: str) -> str:
    
    # make prompt based on task
    if task == "analyze":
        prompt = f"""### instruction:
Analyze this Python code and identify all bugs.

{code}

List each bug you find.

### output:
"""
    elif task == "fix":
        prompt = f"""### instruction:
Fix this buggy Python code.

{code}

Provide:
1. Bug explanation
2. Fixed code
3. Why the fix works

### output:
"""
    elif task == "explain":
        prompt = f"""### instruction:
Explain what bugs exist in this Python code and why they occur.

{code}

Provide detailed explanations for each bug.

### output:
"""
    else:  # chat
        prompt = f"""### instruction:
{code}

### output:
"""
    
    # Generate
    inputs = tokenizer(prompt, return_tensors="pt").to(model.device)
    
    with torch.no_grad():
        outputs = model.generate(
            **inputs,
            max_new_tokens=1024,
            temperature=0.7,
            do_sample=True,
            top_p=0.9,
            pad_token_id=tokenizer.eos_token_id,
            eos_token_id=tokenizer.eos_token_id
        )
    
    response = tokenizer.decode(outputs[0], skip_special_tokens=True)
    response = response.split("### output:")[-1].strip()
    
    return response


def parse_response(text: str, task: str) -> CodeResponse:
    """parse model response into structured format"""
    
    detected_bugs = []
    fixed_code = None
    
    # extract fixed code from markdown
    code_block_match = re.search(r'```(?:python)?\n([\s\S]*?)\n```', text)
    if code_block_match:
        fixed_code = code_block_match.group(1).strip()
    elif '### Explanation:' in text:
        fixed_code = text.split('### Explanation:')[0].strip()
    
    if task in ["analyze", "fix", "explain"]:
        # check for numbered lists
        bug_pattern = r'(?:^|\n)(?:\d+[\.)]\s*)(.*?)(?=\n\d+[\.)]\s*|\n\n|$)'
        matches = re.findall(bug_pattern, text, re.MULTILINE)
        detected_bugs = [m.strip() for m in matches if len(m.strip()) > 10]
        
        # check for "### Explanation:" section
        if '### Explanation:' in text:
            explanation = text.split('### Explanation:')[1]
            if '### Testing:' in explanation:
                explanation = explanation.split('### Testing:')[0]
            
            # extract first sentence as bug description
            sentences = explanation.strip().split('.')
            if sentences and len(sentences[0]) > 20:
                detected_bugs.insert(0, sentences[0].strip() + '.')
    
    return CodeResponse(
        text=text,
        detectedBugs=detected_bugs,
        fixedCode=fixed_code
    )


@app.get("/")
def read_root():
    return {
        "name": "Python Bug Fixer API",
        "status": "running",
        "model": "phi2-python-bugfixer",
        "endpoints": ["/analyze", "/health"]
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "model_loaded": model is not None
    }


@app.post("/analyze", response_model=CodeResponse)
async def analyze_code(request: CodeRequest):    
    try:
        response_text = generate_response(request.code, request.task)
        result = parse_response(response_text, request.task)
        return result
        
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error processing request: {str(e)}"
        )


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=7860)