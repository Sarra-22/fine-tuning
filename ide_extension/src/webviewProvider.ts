/**
 * Webview View Provider for the sidebar chat interface
 * Manages webview lifecycle and message passing
 */

import * as vscode from 'vscode';
import { WebviewMessage, ExtensionMessage } from './types';
import { ChatController } from './chatController';

export class BugFixerWebviewProvider implements vscode.WebviewViewProvider {
    
    public static readonly viewType = 'python-bugfixer.chatView';
    private view?: vscode.WebviewView;

    constructor(
        private readonly extensionUri: vscode.Uri,
        private readonly chatController: ChatController
    ) {}

    public resolveWebviewView(
        webviewView: vscode.WebviewView,
        _context: vscode.WebviewViewResolveContext,
        _token: vscode.CancellationToken
    ) {
        this.view = webviewView;

        webviewView.webview.options = {
            enableScripts: true,
            localResourceRoots: [
                vscode.Uri.joinPath(this.extensionUri, 'media')
            ]
        };

        webviewView.webview.html = this.getHtmlContent(webviewView.webview);

        // messages from the webview
        webviewView.webview.onDidReceiveMessage(
            async (message: WebviewMessage) => {
                await this.handleWebviewMessage(message);
            }
        );

        // chat controller's reference to this provider
        this.chatController.setWebviewProvider(this);

        // Send initial file info
        setTimeout(() => {
            this.chatController.sendCurrentFileInfo();
        }, 100);
    }

    /**
     * send a message to the webview
     */
    public postMessage(message: ExtensionMessage): void {
        if (this.view) {
            this.view.webview.postMessage(message);
        }
    }

    /**
     * handle messages received from the webview
     */
    private async handleWebviewMessage(message: WebviewMessage): Promise<void> {
        console.log('Received message from webview:', message);

        try {
            switch (message.type) {
                case 'chat':
                case 'command':
                    await this.chatController.handleMessage(message);
                    break;

                case 'applyFix':
                    if (!message.fileUri || !message.fixedCode) return;
                    if (!message.applyMode) {
                        this.postMessage({ type: 'error', message: 'Cannot apply fix: missing applyMode.', troubleshooting: [] });
                        return;
                    }
                    if (message.applyMode === 'full') {
                        await this.applyFix(message.fileUri, message.fixedCode);
                        return;
                    }
                    if (message.applyMode === 'range') {
                        if (!message.range) {
                        this.postMessage({ type: 'error', message: 'Cannot apply fix: missing range.', troubleshooting: [] });
                        return;
                        }
                        await this.applyFixRange(message.fileUri, message.fixedCode, message.range);
                        return;
                    }
            }
        } catch (error: any) {
            console.error('Error handling webview message:', error);
            this.postMessage({
                type: 'error',
                message: `Error: ${error.message}`,
                troubleshooting: ['Check extension logs for details']
            });
        }
    }

    /**
     * apply llm generate fix to code (defined range)
     */
    private async applyFixRange(fileUriString: string, fixedCode: string, range: { startLine: number; startChar: number; endLine: number; endChar: number }): Promise<void> {
        const fileUri = vscode.Uri.parse(fileUriString);
        const document = await vscode.workspace.openTextDocument(fileUri);
        const editor = await vscode.window.showTextDocument(document);

        const editRange = new vscode.Range(
            new vscode.Position(range.startLine, range.startChar),
            new vscode.Position(range.endLine, range.endChar)
        );

        const success = await editor.edit(editBuilder => {
            editBuilder.replace(editRange, fixedCode);
        });

        if (success) {
            vscode.window.showInformationMessage('AI fix applied to selection!');
            this.postMessage({ type: 'response', role: 'assistant', markdown: 'Fix applied to selected range.' });
        } else {
            vscode.window.showErrorMessage('Failed to apply range fix.');
        }
    }

    /**
     * apply llm generated fix to code (whole script)
     */
    private async applyFix(fileUriString: string, fixedCode: string): Promise<void> {
        try {
            const fileUri = vscode.Uri.parse(fileUriString);
            const document = await vscode.workspace.openTextDocument(fileUri);
            const editor = await vscode.window.showTextDocument(document);

            const success = await editor.edit(editBuilder => {
                const fullRange = new vscode.Range(
                    document.positionAt(0),
                    document.positionAt(document.getText().length)
                );
                editBuilder.replace(fullRange, fixedCode);
            });

            if (success) {
                vscode.window.showInformationMessage('AI fix applied successfully!');
                this.postMessage({
                    type: 'response',
                    role: 'assistant',
                    markdown: 'Fix applied successfully!'
                });
            } else {
                vscode.window.showErrorMessage('Failed to apply fix.');
            }
        } catch (error: any) {
            vscode.window.showErrorMessage(`Failed to apply fix: ${error.message}`);
        }
    }

    /**
     * generate html content for the webview
     */
    private getHtmlContent(webview: vscode.Webview): string {
        const styleUri = webview.asWebviewUri(
            vscode.Uri.joinPath(this.extensionUri, 'media', 'webview.css')
        );
        const scriptUri = webview.asWebviewUri(
            vscode.Uri.joinPath(this.extensionUri, 'media', 'webview.js')
        );

        const nonce = this.getNonce();

        return `<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src ${webview.cspSource} 'unsafe-inline'; script-src 'nonce-${nonce}'; img-src ${webview.cspSource} https:;">
    <link rel="stylesheet" href="${styleUri}">
    <title>Python Bug Fixer</title>
</head>
<body>
    <div class="container">
        <!-- Header -->
        <div class="header">
            <h3>Python Bug Fixer</h3>
            <div id="currentFileDisplay" class="current-file-display">No file open</div>
            <div class="command-buttons">
                <button class="btn" data-command="analyze" title="Analyze code for bugs">Analyze</button>
                <button class="btn" data-command="fix" title="Generate bug fixes">Fix</button>
                <button class="btn" data-command="explain" title="Explain detected bugs">Explain</button>
            </div>
        </div>

        <!-- Chat Messages Area -->
        <div id="chatMessages" class="chat-messages" role="log" aria-live="polite"></div>

        <!-- Input Area -->
        <div class="input-area">
            <textarea
                id="messageInput"
                placeholder="Ask about Python code or use /analyze, /fix, /explain commands..."
                aria-label="Message input"
                rows="3"
            ></textarea>
            <button id="sendButton" class="btn-send" aria-label="Send message">Send</button>
        </div>
    </div>
    <script nonce="${nonce}" src="${scriptUri}"></script>
</body>
</html>`;
    }

    /**
     * random nonce for security
     */
    private getNonce(): string {
        let text = '';
        const possible = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';
        for (let i = 0; i < 32; i++) {
            text += possible.charAt(Math.floor(Math.random() * possible.length));
        }
        return text;
    }
}
