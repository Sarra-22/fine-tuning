/**
 * Main entry point for the Python Bug Fixer VS Code extension.
 * Registers chat participant and editor integrations.
 */

import * as vscode from 'vscode';
import { createDiagnosticsCollection, clearAllDiagnostics } from './diagnosticsManager';
import { BugFixCodeActionProvider } from './codeActionProvider';
import { BugFixerWebviewProvider } from './webviewProvider';
import { ChatController } from './chatController';

export function activate(context: vscode.ExtensionContext) {
    console.log('Python Bug Fixer extension is now active!');

    // Diagnostics collection for showing bugs in editor
    const diagnosticCollection = createDiagnosticsCollection();
    context.subscriptions.push(diagnosticCollection);

    // Code action provider for lightbulb quick fixes
    const codeActionProvider = new BugFixCodeActionProvider();
    context.subscriptions.push(
        vscode.languages.registerCodeActionsProvider(
            { language: 'python', scheme: 'file' },
            codeActionProvider,
            { providedCodeActionKinds: BugFixCodeActionProvider.providedCodeActionKinds }
        )
    );

    // chat controller
    const chatController = new ChatController(
        diagnosticCollection,
        codeActionProvider,
        context.globalState
    );

    // Webview provider for sidebar
    const webviewProvider = new BugFixerWebviewProvider(
        context.extensionUri,
        chatController
    );

    context.subscriptions.push(
        vscode.window.registerWebviewViewProvider(
            'python-bugfixer.chatView',
            webviewProvider,
            { webviewOptions: { retainContextWhenHidden: true } }
        )
    );

    // init Commands
    // helper to get selected code from active editor
    const getSelectedCode = (): { code: string; selection: vscode.Selection; editor: vscode.TextEditor } | null => {
        const editor = vscode.window.activeTextEditor;
        if (!editor) {
            vscode.window.showWarningMessage('No active editor found.');
            return null;
        }
        if (editor.selection.isEmpty) {
            vscode.window.showWarningMessage('Please select some code first.');
            return null;
        }
        return {
            code: editor.document.getText(editor.selection),
            selection: editor.selection,
            editor
        };
    };

    // create selection range object
    const createSelectionRange = (selection: vscode.Selection) => ({
        startLine: selection.start.line,
        startChar: selection.start.character,
        endLine: selection.end.line,
        endChar: selection.end.character
    });

    // Command: Open chat sidebar
    context.subscriptions.push(
        vscode.commands.registerCommand('python-bugfixer.openchat', () => {
            vscode.commands.executeCommand('python-bugfixer.chatView.focus');
        })
    );

    // Command: Apply fix to code
    context.subscriptions.push(
        vscode.commands.registerCommand(
            'python-bugfixer.applyFix',
            async (documentUri: vscode.Uri, fixedCode: string, targetRange: vscode.Range) => {
                if (!fixedCode) {
                    vscode.window.showWarningMessage('No fix available. Try running analysis first.');
                    return;
                }
                if (!targetRange) {
                    vscode.window.showErrorMessage('No target range specified. Please select code and analyze again.');
                    return;
                }

                const document = await vscode.workspace.openTextDocument(documentUri);
                const editor = await vscode.window.showTextDocument(document);

                const success = await editor.edit(editBuilder => {
                    editBuilder.replace(targetRange, fixedCode);
                });

                if (success) {
                    vscode.window.showInformationMessage('AI fix applied successfully!');
                    diagnosticCollection.delete(documentUri);
                    codeActionProvider.clearFixedCode();
                } else {
                    vscode.window.showErrorMessage('Failed to apply fix.');
                }
            }
        )
    );

    // Command: Analyze from editor (lightbulb action)
    context.subscriptions.push(
        vscode.commands.registerCommand('python-bugfixer.analyzeFromEditor', () => {
            vscode.commands.executeCommand('python-bugfixer.chatView.focus');
        })
    );

    // Command: Clear all diagnostics
    context.subscriptions.push(
        vscode.commands.registerCommand('python-bugfixer.clearDiagnostics', () => {
            clearAllDiagnostics(diagnosticCollection);
            codeActionProvider.clearFixedCode();
            vscode.window.showInformationMessage('All bug highlights cleared.');
        })
    );

    // context Menu Commands for Selected Code
    // Command: Analyze selected code
    context.subscriptions.push(
        vscode.commands.registerCommand('python-bugfixer.analyzeSelection', async () => {
            const selected = getSelectedCode();
            if (!selected) return;

            await vscode.commands.executeCommand('python-bugfixer.chatView.focus');
            await chatController.analyzeSelection(
                selected.code,
                selected.editor.document.uri.toString(),
                createSelectionRange(selected.selection)
            );
        })
    );

    // Command: Fix selected code
    context.subscriptions.push(
        vscode.commands.registerCommand('python-bugfixer.fixSelection', async () => {
            const selected = getSelectedCode();
            if (!selected) return;

            await vscode.commands.executeCommand('python-bugfixer.chatView.focus');
            await chatController.fixSelection(
                selected.code,
                selected.editor.document.uri.toString(),
                createSelectionRange(selected.selection)
            );
        })
    );

    // Command: Send selected code to chat
    context.subscriptions.push(
        vscode.commands.registerCommand('python-bugfixer.sendToChat', async () => {
            const selected = getSelectedCode();
            if (!selected) return;

            await vscode.commands.executeCommand('python-bugfixer.chatView.focus');
            chatController.sendToChat(selected.code);
        })
    );

    // event Listeners
    // update file display when active editor changes
    context.subscriptions.push(
        vscode.window.onDidChangeActiveTextEditor(() => {
            chatController.sendCurrentFileInfo();
        })
    );

    console.log('Python Bug Fixer: All integrations registered successfully!');
}

export function deactivate() {
    console.log('Python Bug Fixer extension is now deactivated.');
}