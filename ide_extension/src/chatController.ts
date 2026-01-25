/**
 * Chat Controller - Orchestrates chat interactions and business logic
 * Processes messages, routes commands, and coordinates with model client
 */

import * as vscode from 'vscode';
import * as path from 'path';
import { WebviewMessage, TextRange } from './types';
import { queryModel, ModelConfig } from './modelClient';
import { createDiagnostics, parseBugsFromLLM } from './diagnosticsManager';
import { BugFixCodeActionProvider } from './codeActionProvider';
import { BugFixerWebviewProvider } from './webviewProvider';

export class ChatController {
    private webviewProvider?: BugFixerWebviewProvider;
    private useBaseModel: boolean = false;
    private readonly state?: vscode.Memento;
    private static readonly USE_BASE_KEY = 'python-bugfixer.useBaseModel';

    constructor(
        private readonly diagnosticCollection: vscode.DiagnosticCollection,
        private readonly codeActionProvider: BugFixCodeActionProvider,
        state?: vscode.Memento
    ) {
        this.state = state;
        this.useBaseModel = this.state?.get<boolean>(ChatController.USE_BASE_KEY, false) ?? false;
    }

    public setWebviewProvider(provider: BugFixerWebviewProvider): void {
        this.webviewProvider = provider;

        // sync UI with persisted selection as soon as the webview is ready
        this.webviewProvider.postMessage({
            type: 'modelSelected',
            useBaseModel: this.useBaseModel
        });
    }

    /**
     * change between base model and fine-tuned model
     */
    public async setModelSelection(useBase: boolean): Promise<void> {
        this.useBaseModel = useBase;
        const modelName = useBase ? "Base Phi-2" : "Fine-tuned Phi-2";
        console.log(`Switched to: ${modelName}`);

        // persist selection so context-menu commands and reloads keep the same model
        await this.state?.update(ChatController.USE_BASE_KEY, useBase);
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
    public async analyzeSelection(
        selectedCode: string,
        fileUri?: string,
        range?: TextRange
    ): Promise<void> {
        if (!this.webviewProvider) {
            return;
        }

        this.webviewProvider.postMessage({
            type: 'userMessage',
            content: `Analyze this code:\n\`\`\`python\n${selectedCode}\n\`\`\``
        });
        this.webviewProvider.postMessage({
            type: 'progress',
            message: 'Analyzing selected code...'
        });

        const config = this.getModelConfig();
        const result = await queryModel(selectedCode, 'analyze', config, this.useBaseModel);

        if (result.error) {
            this.webviewProvider.postMessage({
                type: 'error',
                message: result.error,
                troubleshooting: this.getTroubleshootingSteps(new Error(result.error))
            });
            return;
        }

        // diagnostics for selected code if we have bugs and fileUri
        if (result.detectedBugs.length > 0 && fileUri && range) {
            try {
                const uri = vscode.Uri.parse(fileUri);
                const document = await vscode.workspace.openTextDocument(uri);
                
                // parse bugs and map to selected range
                const bugInfos = parseBugsFromLLM(result.detectedBugs);
                
                // adjust line numbers to be within the selected range
                const adjustedBugs = bugInfos.map(bug => ({
                    ...bug,
                    line: range.startLine // default to start of selection
                }));
                
                createDiagnostics(document, adjustedBugs, this.diagnosticCollection);

                if (result.fixedCode) {
                    this.codeActionProvider.setFixedCode(document.uri, result.fixedCode, range);
                }
            } catch (error) {
                console.error('Failed to create diagnostics:', error);
            }
        }

        const formattedResponse = this.formatResponse(result, 'analyze', fileUri);

        // send response with fixedCode for Apply Fix button
        this.webviewProvider.postMessage({
            type: 'response',
            role: 'assistant',
            markdown: formattedResponse,
            detectedBugs: result.detectedBugs,
            fixedCode: result.fixedCode,  
            fileUri: fileUri,  
            range: range  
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
            if (message.text) {
                this.webviewProvider.postMessage({
                    type: 'userMessage',
                    content: message.text
                });
            }

            // all messages are now treated as free form chat
            // fix commands come from context menu, not typed commands
            if (message.type === 'chat' && message.text) {
                await this.processFreeFormChat(message.text);
            }

            // handle model selection toggle
            if (message.type === 'selectModel') {
                await this.setModelSelection(message.useBaseModel ?? false);

                // Echo the selection back to the webview so UI stays in sync
                this.webviewProvider.postMessage({
                    type: 'modelSelected',
                    useBaseModel: this.useBaseModel
                });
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
     * fix selected code (called from context menu)
     */
    public async fixSelection(
        selectedCode: string,
        fileUri?: string,
        range?: TextRange
    ): Promise<void> {
        if (!this.webviewProvider) {
            return;
        }

        this.webviewProvider.postMessage({
            type: 'userMessage',
            content: `Fix this code:\n\`\`\`python\n${selectedCode}\n\`\`\``
        });
        this.webviewProvider.postMessage({
            type: 'progress',
            message: 'Generating fix for selected code...'
        });

        const config = this.getModelConfig();
        const result = await queryModel(selectedCode, 'fix', config, this.useBaseModel);

        if (result.error) {
            this.webviewProvider.postMessage({
                type: 'error',
                message: result.error,
                troubleshooting: this.getTroubleshootingSteps(new Error(result.error))
            });
            return;
        }

        const formattedResponse = this.formatResponse(result, 'fix', fileUri);

        this.webviewProvider.postMessage({
            type: 'response',
            role: 'assistant',
            markdown: formattedResponse,
            fixedCode: result.fixedCode,
            fileUri: fileUri,
            range: range
        });
    }

    /**
     * copy selected code to chat box without analyzing
     */
    public sendToChat(selectedCode: string): void {
        if (!this.webviewProvider) {
            return;
        }

        // paste code into chat input box
        this.webviewProvider.postMessage({
            type: 'insertCode',
            code: `\`\`\`python\n${selectedCode}\n\`\`\``
        });
    }

    /**
     * Process free-form chat (general questions)
     * checks if user is asking to fix/analyze code and formats appropriately
     */
    private async processFreeFormChat(text: string): Promise<void> {
        if (!this.webviewProvider) {
            return;
        }

        this.webviewProvider.postMessage({
            type: 'progress',
            message: 'Thinking...'
        });

        // Detect if user is asking to fix or analyze code
        const fixPattern = /fix|correct|repair|debug/i;
        const analyzePattern = /analyze|check|find bugs?|what'?s wrong|issues?/i;
        const hasCodeBlock = /```python|def\s+\w+|class\s+\w+|import\s+/i.test(text);
        
        let task: 'analyze' | 'fix' | 'chat' = 'chat';
        
        if (hasCodeBlock) {
            if (fixPattern.test(text)) {
                task = 'fix';
            } else if (analyzePattern.test(text)) {
                task = 'analyze';
            }
        }

        const config = this.getModelConfig();
        const result = await queryModel(text, task, config, this.useBaseModel);

        if (result.error) {
            this.webviewProvider.postMessage({
                type: 'error',
                message: result.error,
                troubleshooting: this.getTroubleshootingSteps(new Error(result.error))
            });
            return;
        }

        // format response based on detected task
        let formattedResponse: string;
        if (task === 'fix' || task === 'analyze') {
            formattedResponse = this.formatResponse(result, task);
        } else {
            formattedResponse = result.text;
        }

        this.webviewProvider.postMessage({
            type: 'response',
            role: 'assistant',
            markdown: formattedResponse,
            fixedCode: task === 'fix' || task === 'analyze' ? result.fixedCode : undefined
        });
    }

    /**
     * format response based on task type
     * Backend handles all parsing - we just display the pre-parsed fields
     */
    private formatResponse(result: any, task: string, fileUri?: string): string {
        let markdown = '';

        if (task === 'analyze') {
            markdown += '## Bug Analysis\n\n';

            if (result.fixedCode) {
                markdown += '**Fixed Code:**\n\n';
                markdown += '```python\n' + result.fixedCode + '\n```\n\n';
            }

            if (result.explanation) {
                markdown += '**Explanation:**\n\n';
                markdown += result.explanation + '\n\n';
            }

            if (result.whyFix) {
                markdown += '**Why the fix works:**\n\n';
                markdown += result.whyFix + '\n\n';
            }

            if (result.tests) {
                markdown += '**Test Cases:**\n\n';
                markdown += '```python\n' + result.tests + '\n```\n\n';
            }

            // If no code was generated but model returned text, show it
            if (!result.fixedCode && !result.explanation && result.text) {
                markdown += '**Model Response:**\n\n';
                markdown += result.text + '\n\n';
            }

            if (fileUri) {
                markdown += '---\n\n';
                markdown += 'Click **Apply Fix** below to update your code.\n';
            }
        } 
        else if (task === 'fix') {
            markdown += '## Bug Fix Suggestion\n\n';

            if (result.fixedCode) {
                markdown += '**Fixed Code:**\n\n';
                markdown += `\`\`\`python\n${result.fixedCode}\n\`\`\`\n\n`;

                if (fileUri) {
                    markdown += '---\n\n';
                    markdown += 'Click **Apply Fix** to update your code.\n';
                }
            } else {
                markdown += '_No fix could be generated._\n\n';
                // Show what the model actually said
                if (result.text) {
                    markdown += '**Model Response:**\n\n';
                    markdown += result.text + '\n\n';
                }
            }
        }

        return markdown;
    }

    /**
     * get model configuration from VS Code settings
     */
    private getModelConfig(): ModelConfig {
        const config = vscode.workspace.getConfiguration('pythonBugFixer');
        return {
            hfSpaceUrl: config.get<string>('hfSpaceUrl') || 'https://ashkanhsn-phi2-python-bugfixer-api.hf.space'
        };
    }

    /**
     * make troubleshooting steps based on error
     */
    private getTroubleshootingSteps(error: Error): string[] {
        const errorMessage = error.message.toLowerCase();

        if (errorMessage.includes('fetch') || errorMessage.includes('network')) {
            return [
                'Check your internet connection',
                'Verify the HuggingFace Space is running',
                'Check the Space URL in settings'
            ];
        }

        if (errorMessage.includes('timeout')) {
            return [
                'The model is taking too long to respond',
                'Try with simpler code',
                'Check if the HuggingFace Space is awake'
            ];
        }

        if (errorMessage.includes('500') || errorMessage.includes('502')) {
            return [
                'HuggingFace Space server error',
                'Wait a moment and try again',
                'Check Space logs on HuggingFace'
            ];
        }

        return [
            'Check extension logs for details',
            'Verify HuggingFace Space URL in settings'
        ];
    }
}