/**
 * Model integration layer - connects to Ollama or HuggingFace
*/

export interface ModelResponse{
    text: string;
    detectedBugs: string[];
    fixedCode?: string;
    error?: string;
}

export interface ModelConfig{
    backend: 'ollama' | 'huggingface' | 'test';
    ollamaUrl: string;
    ollamaModel: string;
    hfModel: string;
    hfApiKey: string;
}

/**
 * main function to query the model
*/

export async function queryModel(
    code: string,
    task: 'analyze' | 'fix' | 'explain' | 'chat',
    config: ModelConfig
): Promise<ModelResponse> {
    try {
        // Test mode: return mock responses for testing extension features
        if (config.backend === 'test') {
            return getMockResponse(code, task);
        }

        if (config.backend === 'ollama') {
            return await queryOllama(code, task, config)
        }else{
            return await queryHuggingFace(code, task, config)
        }
    } catch (error: any) {
        return {
            text: `Error: ${error.message}`,
            detectedBugs: [],
            error: error.message
        }
    }
}

/**
 * query ollama (local model)
*/

async function queryOllama(
    code: string,
    task: string,
    config: ModelConfig
): Promise<ModelResponse> {
    const prompt = buildPrompt(code, task);

    const response = await fetch(`${config.ollamaUrl}/api/generate`,{
        method: 'POST', 
        headers: {
            'Content-Type' : 'application/json'
        },
        body: JSON.stringify({
            model: config.ollamaModel,
            prompt: prompt,
            stream: false
        })
    });

    if (!response.ok) {
          throw new Error(`Ollama error: ${response.statusText}`);
    }

    const data = await response.json() as {response: string};
    return parseModelResponse(data.response);
}

/**
 * query HuggingFace API
*/
async function queryHuggingFace(code: string, task: string, config: ModelConfig): Promise<ModelResponse> {
    const spaceUrl = config.hfModel || 'https://YOUR-USERNAME-python-bugfixer.hf.space';
    const url = `${spaceUrl}/analyze`;

    const response = await fetch(url, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({
            code: code,
            task: task
        })
    });

    if (!response.ok) {
        const errorText = await response.text();
        throw new Error(`HuggingFace Space error: ${response.statusText} - ${errorText}`);
    }

    const data = await response.json() as {
        text: string;
        detectedBugs: string[];
        fixedCode?: string;
        error?: string;
    };

    return {
        text: data.text,
        detectedBugs: data.detectedBugs || [],
        fixedCode: data.fixedCode,
        error: data.error
    };
}

/**
 * Build prompt based on task
*/
function buildPrompt(code: string, task: string): string {
    switch (task) {
        case 'analyze':
            return `Review this Python code and identify any bugs or potential errors:\n\n${code}\n\nList all bugs you find.`;

        case 'fix':
            return `Fix all bugs in this Python code and provide the corrected version:\n\n${code}\n\nProvide the fixed code in a code block.`;

        case 'explain':
            return `Explain what bugs exist in this Python code and why they occur:\n\n${code}\n\nExplain each bug in detail.`;

        case 'chat':
            return `You are a helpful Python programming assistant. Answer this question or provide assistance:\n\n${code}`;

        default:
            return `Analyze this Python code:\n\n${code}`;
    }
}

/**
 * Parse model response to extract bugs and fixed code
*/
function parseModelResponse(text: string): ModelResponse {
    const detectedBugs: string[] = [];

    // Look for numbered bug lists (e.g., "1. Bug description", "Bug 1:", etc.)
    const numberedBugPattern = /(?:^|\n)(?:\d+[\.)]\s*|Bug\s*\d+:\s*)(.*?)(?=\n(?:\d+[\.)]\s*|Bug\s*\d+:|\n\n|$))/gi;
    let match;
    while ((match = numberedBugPattern.exec(text)) !== null) {
        const bugText = match[1].trim();
        if (bugText.length > 10 && bugText.length < 200) {
            detectedBugs.push(bugText);
        }
    }

    // If no numbered bugs found, look for common bug indicators
    if (detectedBugs.length === 0) {
        const bugPatterns = [
            /mutable.*default.*argument/i,
            /division.*zero/i,
            /type.*error/i,
            /undefined/i,
            /null.*reference/i,
            /index.*out.*bounds/i,
            /attribute.*error/i,
            /off.*by.*one/i,
            /missing.*return/i,
            /wrong.*return.*value/i
        ];

        bugPatterns.forEach(pattern => {
            if (pattern.test(text)) {
                const match = text.match(new RegExp(`.{0,80}${pattern.source}.{0,80}`, 'i'));
                if (match) {
                    detectedBugs.push(match[0].trim());
                }
            }
        });
    }

    // Extract code block if present
    const codeBlockMatch = text.match(/```(?:python)?\n([\s\S]*?)\n```/);
    const fixedCode = codeBlockMatch ? codeBlockMatch[1] : undefined;

    return {
        text,
        detectedBugs,
        fixedCode
    };
}

/**
 * Mock response generator for testing extension features
 * Returns realistic bug reports without calling an actual LLM
 */
function getMockResponse(code: string, task: string): ModelResponse {
    // Detect which bugs are present in the code
    const detectedBugs: string[] = [];

    // Check for common Python bugs
    if (code.includes('/ count') || code.includes('/ len(')) {
        detectedBugs.push('Division by zero error: calculate_average() will crash when passed an empty list');
    }

    if (code.includes('.upper()') && /\d/.test(code)) {
        detectedBugs.push('Type error: Calling .upper() on non-string values (like integers) will raise AttributeError');
    }

    if (/def\s+\w+\([^)]*=\s*\[/.test(code)) {
        detectedBugs.push('Mutable default argument: Using [] as default parameter creates shared state between function calls');
    }

    if (code.includes('if i <= n')) {
        detectedBugs.push('Index error: Off-by-one error with <= instead of < will cause IndexError');
    }

    if (/max_val\s*=\s*0/.test(code)) {
        detectedBugs.push('Logic error: Initializing max_val to 0 fails for lists with all negative numbers');
    }

    if (/def check_password/.test(code)) {
        // Check if the else branch has a return statement
        const checkPasswordMatch = code.match(/def check_password[\s\S]*?(?=\ndef|\nif __name__|$)/);
        if (checkPasswordMatch) {
            const functionBody = checkPasswordMatch[0];
            // Look for else block without return
            if (functionBody.includes('else:') && !functionBody.match(/else:[\s\S]*?return/)) {
                detectedBugs.push('Missing return statement: check_password() returns None in the else branch');
            }
        }
    }

    if (/def calculate_discount/.test(code) && code.includes('return discount')) {
        detectedBugs.push('Wrong return value: calculate_discount() returns the discount amount instead of final price');
    }

    // Build response based on task
    if (task === 'analyze') {
        const bugList = detectedBugs.map((bug, i) => `${i + 1}. ${bug}`).join('\n');
        return {
            text: detectedBugs.length > 0
                ? `I found ${detectedBugs.length} potential bug(s) in your code:\n\n${bugList}\n\n**Recommendation:** Run /fix to get corrected code.`
                : 'The code looks clean! No obvious bugs detected.\n\n**Note:** This is a preliminary analysis. Always test your code thoroughly.',
            detectedBugs
        };
    }

    if (task === 'fix') {
        const fixedCode = generateMockFixedCode(code);
        return {
            text: `I've corrected the bugs in your code. The main changes:\n\n- Fixed division by zero check\n- Added type validation for .upper() calls\n- Removed mutable default argument\n- Fixed off-by-one error\n- Corrected max value initialization\n- Added missing return statement\n- Fixed return value\n\nSee the fixed code above.`,
            detectedBugs,
            fixedCode
        };
    }

    if (task === 'explain') {
        const explanations = detectedBugs.map((bug, i) =>
            `### Bug ${i + 1}: ${bug.split(':')[0]}\n\n**What's wrong:** ${bug}\n\n**Why it happens:** This is a common Python mistake that occurs when the code doesn't handle edge cases properly.\n\n**How to fix:** Add proper validation or change the logic to handle all cases.`
        ).join('\n\n');

        return {
            text: explanations,
            detectedBugs
        };
    }

    return {
        text: 'Mock response for testing',
        detectedBugs
    };
}

/**
 * Generate a mock fixed version of buggy code
 */
function generateMockFixedCode(originalCode: string): string {
    let fixed = originalCode;

    // Apply simple fixes
    fixed = fixed.replace('return total / count', 'return total / count if count > 0 else 0');
    fixed = fixed.replace('result[key] = value.upper()', 'result[key] = str(value).upper()');
    fixed = fixed.replace(/def add_item_to_list\(item, items=\[\]\):/, 'def add_item_to_list(item, items=None):');
    fixed = fixed.replace('items.append(item)', 'if items is None:\n        items = []\n    items.append(item)');
    fixed = fixed.replace('if i <= n:', 'if i < n:');
    fixed = fixed.replace('max_val = 0', 'max_val = float(\'-inf\')');
    fixed = fixed.replace(/else:\s+print\("Password too short"\)/, 'else:\n        print("Password too short")\n        return False');
    fixed = fixed.replace('return discount', 'return price');

    return fixed;
}