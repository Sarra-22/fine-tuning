import * as vscode from 'vscode';
import { queryModel, ModelConfig } from './modelClient';
import { createDiagnostics, parseBugsFromLLM } from './diagnosticsManager';
import { BugFixCodeActionProvider } from './codeActionProvider';

/**
 * main chat handler
 * called everytime when the user sends a message
 */

// Store references (will be set from extension.ts)
let diagnosticCollection: vscode.DiagnosticCollection;
let codeActionProvider: BugFixCodeActionProvider;

export function setDiagnosticCollection(collection: vscode.DiagnosticCollection): void {
    diagnosticCollection = collection;
}

export function setCodeActionProvider(provider: BugFixCodeActionProvider): void {
    codeActionProvider = provider;
}

export async function handleChatRequest(
    request: vscode.ChatRequest,
    context: vscode.ChatContext,
    stream: vscode.ChatResponseStream,
    token: vscode.CancellationToken
): Promise<void> {
    const config = getModelConfig();

    const task = request.command || 'analyze';

    let code = '';
    let document: vscode.TextDocument | undefined;

    if (request.prompt.trim()){
        code = request.prompt;
    } else {
        const editor = vscode.window.activeTextEditor;
        if (editor && editor.document.languageId === 'python') {
            code = editor.document.getText();
            document = editor.document;
        } else {
            stream.markdown("Please provide Python code or open a Python file")
            return;
        }
    }

    if(!code.trim()) {
        stream.markdown("no code provided.")
        return;
    }

    const taskMessages: Record<string, string> = {
        'analyze' : "Analyzing code for bugs",
        'fix' : "Generating bug fixes..",
        'explain': "Explaning detected bugs"
    };

    stream.progress(taskMessages[task] || 'Processing...');

    try {
        const result = await queryModel(code, task as any, config);
        console.log('result.detectedBugs:', result.detectedBugs);
        console.log('result.text:', result.text);

        if (result.error) {
            stream.markdown(`***Error***: ${result.error}\n\n`);
            stream.markdown("***Troubleshooting***\n");
            if (config.backend === 'ollama'){
                stream.markdown("- Is ollama running? (`ollama serve`)\n");
                stream.markdown(`- Is the model "${config.ollamaModel}" downloaded? (\`ollama pull ${config.ollamaModel}\`)\n`);
                stream.markdown(`- Check Ollama URL: ${config.ollamaUrl}\n`);
            }
            else {
                stream.markdown("- Is your HuggingFace API key set? \n");
                stream.markdown("- Check model name in the settings\n");
            }
            return;
        }

        // create diagnostics in the editor if we have a document
        if (document && result.detectedBugs.length > 0 && diagnosticCollection) {
            const bugInfos = parseBugsFromLLM(result.detectedBugs);
            createDiagnostics(document, bugInfos, diagnosticCollection);

            // store fixed code in code action provider
            if (result.fixedCode && codeActionProvider) {
                codeActionProvider.setFixedCode(document.uri, result.fixedCode);
            }
        }

        // display the result based on task
        if (task === 'analyze') {
            displayAnalysisResult(stream, result, document);
        } else if (task === 'fix') {
            displayFixResult(stream, result, document);
        } else if (task === 'explain') {
            displayExplanationResult(stream, result);
        } else {
            // default display
            stream.markdown(result.text);
        }

        // Add follow-up suggestions
        if (result.detectedBugs.length > 0 && document) {
            stream.button({
                command: 'python-bugfixer.applyFix',
                title: 'Apply Fix to File',
                arguments: [document.uri, result.fixedCode]
            });
        }

    } catch (error: any) {
        stream.markdown(`***Unexpected Error:*** ${error.message}`)
    }
}


/**
 * Display analysis result
 */
function displayAnalysisResult(
    stream: vscode.ChatResponseStream,
    result: any,
    document?: vscode.TextDocument
): void {
    stream.markdown('## Bug Analysis\n\n');

    if (result.detectedBugs.length === 0) {
        stream.markdown('No bugs detected! The code looks good.\n\n');
        stream.markdown('**Note:** This is a preliminary analysis. Always test your code thoroughly.\n');
    } else {
        stream.markdown(`Found **${result.detectedBugs.length}** potential issue(s):\n\n`);
        result.detectedBugs.forEach((bug: string, index: number) => {
            stream.markdown(`${index + 1}. ${bug}\n`);
        });
        stream.markdown('\n');

        // information about editor integration
        if (document) {
            stream.markdown('---\n\n');
            stream.markdown('**Editor Integration:**\n\n');
            stream.markdown('- Bugs are highlighted with red squiggles in your editor\n');
            stream.markdown('- Check the **Problems panel** (View → Problems) to see all issues\n');
            stream.markdown('- Click the lightbulb on highlighted code for quick fixes\n\n');
        }
    }

    stream.markdown('**Full Analysis:**\n\n');
    stream.markdown(result.text);
}


/**
 * Display fix results with code
 */
function displayFixResult(
    stream: vscode.ChatResponseStream,
    result: any,
    document?: vscode.TextDocument
): void {
    stream.markdown('## Bug Fix Suggestion\n\n');

    if (result.fixedCode) {
        stream.markdown('**Fixed Code:**\n\n');
        stream.markdown(`\`\`\`python\n${result.fixedCode}\n\`\`\`\n`);
        stream.markdown('\n**Changes Made:**\n\n');

        if (document) {
            stream.markdown('\n---\n\n');
            stream.markdown('Click the **"Apply Fix to File"** button below to replace your code with the fixed version.\n\n');
        }
    }

    stream.markdown(result.text);
}

/**
 * Display explanation
 */
function displayExplanationResult(
    stream: vscode.ChatResponseStream,
    result: any
): void {
    stream.markdown('##Bug Explanation\n\n');
    stream.markdown(result.text);
}

/**
 * get model configuration
 */
function getModelConfig(): ModelConfig{
    const config = vscode.workspace.getConfiguration('pythonBugFixer');

    return{
        backend: config.get<'ollama' | 'huggingface'>('backend') || 'ollama',
        ollamaUrl: config.get<string>('ollamaUrl') || 'http://localhost:11434',
        ollamaModel: config.get<string>('ollamaModel') || 'tinyllama:1.1b',
        hfModel: config.get<string>('hfModel') || 'Qwen/Qwen2.5-Coder-0.5B-Instruct',
        hfApiKey: config.get<string>('hfApiKey') || ''
    };
}


