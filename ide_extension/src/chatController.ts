/**
 * Chat Controller - Orchestrates chat interactions and business logic
 * Processes messages, routes commands, and coordinates with model client
 */

import * as vscode from 'vscode';
import * as path from 'path';
import { WebviewMessage, ChatMessage } from './types';
import { queryModel, ModelConfig } from './modelClient';
import { createDiagnostics, parseBugsFromLLM } from './diagnosticsManager';
import { BugFixCodeActionProvider } from './codeActionProvider';
import { BugFixerWebviewProvider } from './webviewProvider';

export class ChatController {
    private webviewProvider?: BugFixerWebviewProvider;
    private conversationHistory: ChatMessage[] = [];

    constructor(
        private readonly diagnosticCollection: vscode.DiagnosticCollection,
        private readonly codeActionProvider: BugFixCodeActionProvider
    ) {}

    public setWebviewProvider(provider: BugFixerWebviewProvider): void {
        this.webviewProvider = provider;
    }

    public sendCurrentFileInfo(): void {
        if (!this.webviewProvider) {
            return;
        }

        const editor = vscode.window.activeTextEditor;
        if (editor && editor.document.languageId === 'python') {
            const fileName = path.basename(editor.document.uri.fsPath);
            this.webviewProvider.postMessage({
                type: 'setActiveFile',
                content: fileName,
                fileUri: editor.document.uri.toString()
            });
        } else {
            this.webviewProvider.postMessage({
                type: 'setActiveFile',
                content: 'No Python file open',
                fileUri: undefined
            });
        }
    }

    /**
     * analyze highlighted code
     */
    public async analyzeSelection(selectedCode: string): Promise<void> {
        if (!this.webviewProvider) {
            return;
        }

        // add highlighted code to chat box
        this.webviewProvider.postMessage({
            type: 'userMessage',
            content: `Analyze this code:\n\`\`\`python\n${selectedCode}\n\`\`\``
        });

        // add to conversation history
        this.conversationHistory.push({
            role: 'user',
            content: selectedCode,
            timestamp: Date.now()
        });

        // send progress
        this.webviewProvider.postMessage({
            type: 'progress',
            message: 'Analyzing selected code...'
        });

        // query the model with just the selected code
        const config = this.getModelConfig();
        const result = await queryModel(selectedCode, 'analyze', config);

        if (result.error) {
            this.webviewProvider.postMessage({
                type: 'error',
                message: result.error,
                troubleshooting: this.getTroubleshootingSteps(new Error(result.error))
            });
            return;
        }

        // format and send response (no diagnostics for selection analysis)
        const formattedResponse = this.formatResponse(result, 'analyze');

        this.webviewProvider.postMessage({
            type: 'response',
            role: 'assistant',
            markdown: formattedResponse,
            detectedBugs: result.detectedBugs
        });

        // add to conversation history
        this.conversationHistory.push({
            role: 'assistant',
            content: formattedResponse,
            timestamp: Date.now()
        });
    }

    /**
     * main message handler - processes all incoming messages from webview
     */
    public async handleMessage(message: WebviewMessage): Promise<void> {
        if (!this.webviewProvider) {
            console.error('Webview provider not set');
            return;
        }

        try {
            // Echo user message to chat
            if (message.text) {
                this.webviewProvider.postMessage({
                    type: 'userMessage',
                    content: message.text
                });

                // Add to conversation history
                this.conversationHistory.push({
                    role: 'user',
                    content: message.text,
                    timestamp: Date.now()
                });
            }

            if (message.type === 'command') {
                // Explicit command button clicked
                await this.processCommand(message.command!);
            } else if (message.type === 'chat') {
                // Check if text starts with slash command
                const commandMatch = message.text?.match(/^\/(analyze|fix|explain)\s*/);

                if (commandMatch) {
                    const command = commandMatch[1] as 'analyze' | 'fix' | 'explain';
                    await this.processCommand(command);
                } else {
                    // Free-form chat
                    await this.processFreeFormChat(message.text!);
                }
            }
        } catch (error: any) {
            console.error('Error handling message:', error);
            this.webviewProvider.postMessage({
                type: 'error',
                message: error.message,
                troubleshooting: this.getTroubleshootingSteps(error)
            });
        }
    }

    /**
     * Process a structured command (/analyze, /fix, /explain)
     */
    private async processCommand(
        command: 'analyze' | 'fix' | 'explain'
    ): Promise<void> {
        if (!this.webviewProvider) {
            return;
        }

        // Send progress indicator
        const taskMessages: Record<string, string> = {
            'analyze': 'Analyzing code for bugs...',
            'fix': 'Generating bug fixes...',
            'explain': 'Explaining detected bugs...'
        };

        this.webviewProvider.postMessage({
            type: 'progress',
            message: taskMessages[command]
        });

        // Get code from active editor
        const code = await this.getCodeFromActiveEditor();
        if (!code) {
            this.webviewProvider.postMessage({
                type: 'error',
                message: 'No Python code found. Please select a file or open a Python file in the editor.',
                troubleshooting: [
                    'Select a file from the dropdown above',
                    'Or open a Python file in the editor'
                ]
            });
            return;
        }

        // Query the model
        const config = this.getModelConfig();
        const result = await queryModel(code, command, config);

        console.log('Model result:', result);

        // Handle errors
        if (result.error) {
            this.webviewProvider.postMessage({
                type: 'error',
                message: result.error,
                troubleshooting: this.getTroubleshootingSteps(new Error(result.error))
            });
            return;
        }

        // Create diagnostics if we have bugs and a document
        let document: vscode.TextDocument | undefined;
        if (result.detectedBugs.length > 0) {
            const editor = vscode.window.activeTextEditor;
            if (editor && editor.document.languageId === 'python') {
                document = editor.document;
                const bugInfos = parseBugsFromLLM(result.detectedBugs);
                createDiagnostics(document, bugInfos, this.diagnosticCollection);

                // Store fixed code for code action provider
                if (result.fixedCode) {
                    this.codeActionProvider.setFixedCode(document.uri, result.fixedCode);
                }
            }
        }

        // Format and send response
        const formattedResponse = this.formatResponse(result, command, document?.uri.toString());

        this.webviewProvider.postMessage({
            type: 'response',
            role: 'assistant',
            markdown: formattedResponse,
            detectedBugs: result.detectedBugs,
            fixedCode: result.fixedCode,
            fileUri: document?.uri.toString()
        });

        // Add to conversation history
        this.conversationHistory.push({
            role: 'assistant',
            content: formattedResponse,
            timestamp: Date.now()
        });
    }

    /**
     * Process free-form chat (general questions, not specific commands)
     */
    private async processFreeFormChat(text: string): Promise<void> {
        if (!this.webviewProvider) {
            return;
        }

        // Send progress
        this.webviewProvider.postMessage({
            type: 'progress',
            message: 'Thinking...'
        });

        // Build prompt
        // If the message contains code (has def/class/import keywords or triple backticks),
        // treat it as code to analyze, otherwise add file context
        let prompt = text;
        const looksLikeCode = /```|^\s*(def|class|import|from|if|for|while)\s/m.test(text);

        if (!looksLikeCode) {
            // Only add full file context for general questions, not when user sends code
            const code = await this.getCodeFromActiveEditor();
            if (code) {
                const editor = vscode.window.activeTextEditor;
                if (editor) {
                    const fileName = path.basename(editor.document.uri.fsPath);
                    prompt = `Context (from ${fileName}):\n\`\`\`python\n${code}\n\`\`\`\n\nQuestion: ${text}`;
                }
            }
        }

        // Query model with 'chat' task type
        const config = this.getModelConfig();
        const result = await queryModel(prompt, 'chat', config);

        // Handle errors
        if (result.error) {
            this.webviewProvider.postMessage({
                type: 'error',
                message: result.error,
                troubleshooting: this.getTroubleshootingSteps(new Error(result.error))
            });
            return;
        }

        // Send response (no diagnostics for free-form chat)
        this.webviewProvider.postMessage({
            type: 'response',
            role: 'assistant',
            markdown: result.text
        });

        // Add to conversation history
        this.conversationHistory.push({
            role: 'assistant',
            content: result.text,
            timestamp: Date.now()
        });
    }

    /**
     * Get code from active editor
     */
    private async getCodeFromActiveEditor(): Promise<string | null> {
        const editor = vscode.window.activeTextEditor;
        if (editor && editor.document.languageId === 'python') {
            return editor.document.getText();
        }
        return null;
    }

    /**
     * format response based on task type
     */
    private formatResponse(result: any, task: string, fileUri?: string): string {
        let markdown = '';

        if (task === 'analyze') {
            markdown += '## Bug Analysis\n\n';

            if (result.detectedBugs.length === 0) {
                markdown += 'No bugs detected! The code looks good.\n\n';
                markdown += '**Note:** This is a preliminary analysis. Always test your code thoroughly.\n';
            } else {
                markdown += `Found **${result.detectedBugs.length}** potential issue(s):\n\n`;
                result.detectedBugs.forEach((bug: string, index: number) => {
                    markdown += `${index + 1}. ${bug}\n`;
                });
                markdown += '\n';

                if (fileUri) {
                    markdown += '---\n\n';
                    markdown += '**Editor Integration:**\n\n';
                    markdown += '- Bugs are highlighted with red squiggles in your editor\n';
                    markdown += '- Check the **Problems panel** (View → Problems) to see all issues\n';
                    markdown += '- Click the lightbulb on highlighted code for quick fixes\n\n';
                }
            }

            markdown += '**Full Analysis:**\n\n';
            markdown += result.text;

        } else if (task === 'fix') {
            markdown += '## Bug Fix Suggestion\n\n';

            if (result.fixedCode) {
                markdown += '**Fixed Code:**\n\n';
                markdown += `\`\`\`python\n${result.fixedCode}\n\`\`\`\n\n`;
                markdown += '**Changes Made:**\n\n';
                markdown += result.text;

                if (fileUri) {
                    markdown += '\n\n---\n\n';
                    markdown += 'Click the **"Apply Fix"** button below to replace your code with the fixed version.\n';
                }
            } else {
                markdown += result.text;
            }

        } else if (task === 'explain') {
            markdown += '## Bug Explanation\n\n';
            markdown += result.text;
        }

        return markdown;
    }

    /**
     * get model configuration from VS Code settings
     */
    private getModelConfig(): ModelConfig {
        const config = vscode.workspace.getConfiguration('pythonBugFixer');

        return {
            backend: config.get<'ollama' | 'huggingface' | 'test'>('backend') || 'test',
            ollamaUrl: config.get<string>('ollamaUrl') || 'http://localhost:11434',
            ollamaModel: config.get<string>('ollamaModel') || 'tinyllama:1.1b',
            hfModel: config.get<string>('hfModel') || 'Qwen/Qwen2.5-Coder-0.5B-Instruct',
            hfApiKey: config.get<string>('hfApiKey') || ''
        };
    }

    /**
     * make troubleshooting steps based on error
     */
    private getTroubleshootingSteps(error: Error): string[] {
        const config = this.getModelConfig();
        const errorMessage = error.message.toLowerCase();

        if ((errorMessage.includes('econnrefused') || errorMessage.includes('fetch')) && config.backend === 'ollama') {
            return [
                'Is Ollama running? Try: `ollama serve`',
                `Is the model downloaded? Try: \`ollama pull ${config.ollamaModel}\``,
                `Check Ollama URL: ${config.ollamaUrl}`
            ];
        }

        if (config.backend === 'huggingface') {
            return [
                'Is your HuggingFace API key set?',
                'Check model name in settings',
                'Verify API key permissions'
            ];
        }

        return ['Check extension logs for details'];
    }
}
