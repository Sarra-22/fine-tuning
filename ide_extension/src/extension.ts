/***
 * the main file called by vs code when the extension is active
 * it registers chat participant and editor integrations
 */

import * as vscode from 'vscode';
import { createDiagnosticsCollection, clearAllDiagnostics } from './diagnosticsManager';
import { BugFixCodeActionProvider } from './codeActionProvider';
import { BugFixerWebviewProvider } from './webviewProvider';
import { ChatController } from './chatController';

export function activate(context: vscode.ExtensionContext){
    console.log('Python Bug Fixer extension is now active!');

    // diagnostics collection for showing bugs in editor
    const diagnosticCollection = createDiagnosticsCollection();
    context.subscriptions.push(diagnosticCollection);

    // code action provider for lightbulb quick fixes
    const codeActionProvider = new BugFixCodeActionProvider();
    const codeActionDisposable = vscode.languages.registerCodeActionsProvider(
        { language: 'python', scheme: 'file' },
        codeActionProvider,
        {
            providedCodeActionKinds: BugFixCodeActionProvider.providedCodeActionKinds
        }
    );
    context.subscriptions.push(codeActionDisposable);

    // Create chat controller
    const chatController = new ChatController(
        diagnosticCollection,
        codeActionProvider
    );

    // Register webview provider for sidebar
    const webviewProvider = new BugFixerWebviewProvider(
        context.extensionUri,
        chatController
    );

    context.subscriptions.push(
        vscode.window.registerWebviewViewProvider(
            'python-bugfixer.chatView',
            webviewProvider,
            {
                webviewOptions: {
                    retainContextWhenHidden: true
                }
            }
        )
    );

    // Register command to open chat sidebar
    const openChatCommand = vscode.commands.registerCommand(
        'python-bugfixer.openchat',
        () => {vscode.commands.executeCommand('python-bugfixer.chatView.focus');}
    );
    context.subscriptions.push(openChatCommand);

    // Register command to apply fix
    const applyFixCommand = vscode.commands.registerCommand(
        'python-bugfixer.applyFix',
        async (documentUri: vscode.Uri, fixedCode: string) => {
            if (!fixedCode) {
                vscode.window.showWarningMessage('No fix available. Try running /fix command first.');
                return;
            }

            const document = await vscode.workspace.openTextDocument(documentUri);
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
                // Clear diagnostics after applying fix
                diagnosticCollection.delete(documentUri);
                codeActionProvider.clearFixedCode();
            } else {
                vscode.window.showErrorMessage('Failed to apply fix.');
            }
        }
    );
    context.subscriptions.push(applyFixCommand);

    // Register command to analyze from editor (called from lightbulb)
    const analyzeFromEditorCommand = vscode.commands.registerCommand(
        'python-bugfixer.analyzeFromEditor',
        () => {
            vscode.commands.executeCommand('python-bugfixer.chatView.focus');
        }
    );
    context.subscriptions.push(analyzeFromEditorCommand);

    // Register command to clear diagnostics
    const clearDiagnosticsCommand = vscode.commands.registerCommand(
        'python-bugfixer.clearDiagnostics',
        () => {
            clearAllDiagnostics(diagnosticCollection);
            codeActionProvider.clearFixedCode();
            vscode.window.showInformationMessage('All bug highlights cleared.');
        }
    );
    context.subscriptions.push(clearDiagnosticsCommand);

    // Register command to analyze selected code
    const analyzeSelectionCommand = vscode.commands.registerCommand(
        'python-bugfixer.analyzeSelection',
        async () => {
            const editor = vscode.window.activeTextEditor;
            if (!editor) {
                return;
            }

            const selection = editor.selection;
            const selectedText = editor.document.getText(selection);

            if (!selectedText.trim()) {
                vscode.window.showWarningMessage('Please select some code first.');
                return;
            }

            // Open chat sidebar
            await vscode.commands.executeCommand('python-bugfixer.chatView.focus');

            // Analyze the selected code automatically
            await chatController.analyzeSelection(selectedText);
        }
    );
    context.subscriptions.push(analyzeSelectionCommand);

    // Listen for active editor changes to update file display
    context.subscriptions.push(
        vscode.window.onDidChangeActiveTextEditor(() => {
            chatController.sendCurrentFileInfo();
        })
    );

    console.log('Python Bug Fixer: Chat participant and editor integrations registered successfully!');
}

export function deactivate(){
    console.log("Python Bug Fixer extension is now deactivated.");
}