/**
 * Code Action Provider - Provides the lightbulb quick fixes
 * When user clicks on a diagnostic, they can see "Apply AI Fix" option as action button
 */

import * as vscode from 'vscode';

export class BugFixCodeActionProvider implements vscode.CodeActionProvider {
    public static readonly providedCodeActionKinds = [
        vscode.CodeActionKind.QuickFix
    ];

    // store the fixed code and range (will be set when analysis completes)
    private fixedCode: string | undefined;
    private targetDocument: vscode.Uri | undefined;
    private targetRange: vscode.Range | undefined;

    /**
     * Provide code actions for diagnostics
     */
    provideCodeActions(
        document: vscode.TextDocument,
        range: vscode.Range | vscode.Selection,
        context: vscode.CodeActionContext,
        token: vscode.CancellationToken
    ): vscode.CodeAction[] | undefined {
        // show actions for diagnostics
        const bugFixerDiagnostics = context.diagnostics.filter(
            diagnostic => diagnostic.source === 'Python Bug Fixer (AI)'
        );

        if (bugFixerDiagnostics.length === 0) {
            return;
        }

        const actions: vscode.CodeAction[] = [];

        // If we have fixed code available for this document
        if (this.fixedCode && this.targetDocument?.toString() === document.uri.toString()) {
            const applyFixAction = this.createApplyFixAction(document);
            actions.push(applyFixAction);
        }

        // Add action to re-analyze
        const reAnalyzeAction = this.createReAnalyzeAction();
        actions.push(reAnalyzeAction);

        return actions;
    }

    /**
     * create "Apply AI Fix" code action/button
     */
    private createApplyFixAction(document: vscode.TextDocument): vscode.CodeAction {
        const action = new vscode.CodeAction(
            'Apply AI Fix',
            vscode.CodeActionKind.QuickFix
        );

        action.command = {
            command: 'python-bugfixer.applyFix',
            title: 'Apply AI Fix',
            arguments: [document.uri, this.fixedCode, this.targetRange]
        };

        action.isPreferred = true;

        return action;
    }

    /**
     * Create "Ask AI to analyze again" code action/button
     */
    private createReAnalyzeAction(): vscode.CodeAction {
        const action = new vscode.CodeAction(
            'Ask AI to analyze this code',
            vscode.CodeActionKind.QuickFix
        );

        action.command = {
            command: 'python-bugfixer.analyzeFromEditor',
            title: 'Analyze with AI'
        };

        return action;
    }

    /**
     * update the fixed code and range (called from chat handler after model responds)
     */
    public setFixedCode(
        documentUri: vscode.Uri, 
        fixedCode: string | undefined, 
        range?: { startLine: number; startChar: number; endLine: number; endChar: number }
    ): void {
        this.targetDocument = documentUri;
        this.fixedCode = fixedCode;
        
        // Convert range object to vscode.Range
        if (range) {
            this.targetRange = new vscode.Range(
                new vscode.Position(range.startLine, range.startChar),
                new vscode.Position(range.endLine, range.endChar)
            );
        } else {
            this.targetRange = undefined;
        }
    }

    /**
     * Clear the fixed code
     */
    public clearFixedCode(): void {
        this.fixedCode = undefined;
        this.targetDocument = undefined;
        this.targetRange = undefined;
    }
}
