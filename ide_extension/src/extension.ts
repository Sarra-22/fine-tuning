/***
 * the main file called by vs code when the extension is active
 * it registers chat participant and editor integrations
 */

import * as vscode from 'vscode';
import { handleChatRequest, setDiagnosticCollection, setCodeActionProvider } from './chatHandler';
import { createDiagnosticsCollection, clearAllDiagnostics } from './diagnosticsManager';
import { BugFixCodeActionProvider } from './codeActionProvider';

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

    // Pass references to chat handler
    setDiagnosticCollection(diagnosticCollection);
    setCodeActionProvider(codeActionProvider);

    // Create chat participant
    const participant = vscode.chat.createChatParticipant(
        'python-bugfixer.chat', handleChatRequest
    );

    // sets icon
    participant.iconPath = new vscode.ThemeIcon('bug');

    // registers participant
    context.subscriptions.push(participant);

    // Register command to open chat with @bugfixer
    const openChatCommand = vscode.commands.registerCommand(
        'python-bugfixer.openchat',
        () => {vscode.commands.executeCommand('workbench.action.chat.open', '@bugfixer');}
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
            vscode.commands.executeCommand('workbench.action.chat.open', '@bugfixer /analyze');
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

    console.log('Python Bug Fixer: Chat participant and editor integrations registered successfully!');
}

export function deactivate(){
    console.log("Python Bug Fixer extension is now deactivated.");
}