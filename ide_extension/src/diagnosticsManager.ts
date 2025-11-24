/**
 * Creates VS Code diagnostics from LLM bug detection results
 * This shows red squiggles in the editor and populates the Problems panel
 */

import * as vscode from 'vscode';

export interface BugInfo {
    message: string;
    line?: number;
    severity: vscode.DiagnosticSeverity;
}

/**
 * create diagnostics collection for bug detection
 */
export function createDiagnosticsCollection(): vscode.DiagnosticCollection {
    return vscode.languages.createDiagnosticCollection('pythonBugFixer');
}

/**
 * convert detected bugs to VS Code diagnostics and display them (highlightes the code)
 */
export function createDiagnostics(
    document: vscode.TextDocument,
    bugs: BugInfo[],
    diagnosticCollection: vscode.DiagnosticCollection
): void {
    const diagnostics: vscode.Diagnostic[] = [];
    const usedLines = new Set<number>();
    bugs.forEach(bug => {
        // If we have a specific line number, use it; otherwise, scan the document
        let range: vscode.Range;

        if (bug.line !== undefined) {
            range = document.lineAt(bug.line).range;
        } else {
            range = findBugLocation(document, bug.message, usedLines);
            // Mark this line as used
            const lineNumber = document.lineAt(range.start).lineNumber;
            usedLines.add(lineNumber);
        }

        const diagnostic = new vscode.Diagnostic(
            range,
            bug.message,
            bug.severity
        );

        diagnostic.source = 'Python Bug Fixer (AI)';
        diagnostics.push(diagnostic);
    });

    // Set diagnostics for this document
    diagnosticCollection.set(document.uri, diagnostics);
}

/**
 * Try to find the location of a bug in the code based on keywords
 * this is an example it should be improved
 */
function findBugLocation(document: vscode.TextDocument, bugMessage: string, usedLines: Set<number>): vscode.Range {
    const bugLower = bugMessage.toLowerCase();

    // Look for specific bug patterns
    const bugPatterns = [
        { pattern: /division.*zero|divide.*zero/i, keywords: ['/', 'count', 'len'] },
        { pattern: /type.*error|\.upper\(\)|attribute/i, keywords: ['.upper', '.lower', '.strip'] },
        { pattern: /mutable.*default|default.*argument/i, keywords: ['def', '=[]', '={}'] },
        { pattern: /index.*error|off.*by.*one/i, keywords: ['<=', '>=', 'range', '[i]'] },
        { pattern: /negative|logic.*error/i, keywords: ['max', 'min', '= 0'] },
        { pattern: /missing.*return|return.*statement/i, keywords: ['print', 'if', 'else'] },
        { pattern: /wrong.*value|returns.*wrong/i, keywords: ['return'] }
    ];

    // Try pattern-based matching first
    for (const { pattern, keywords } of bugPatterns) {
        if (pattern.test(bugMessage)) {
            // Search for lines with these keywords that haven't been used
            for (let i = 0; i < document.lineCount; i++) {
                if (usedLines.has(i)) continue;

                const line = document.lineAt(i);
                const lineTextLower = line.text.toLowerCase();

                for (const keyword of keywords) {
                    if (lineTextLower.includes(keyword.toLowerCase())) {
                        return line.range;
                    }
                }
            }
        }
    }

    // fallback: try generic keyword extraction
    const keywords = extractKeywords(bugLower);

    for (let i = 0; i < document.lineCount; i++) {
        if (usedLines.has(i)) continue;

        const line = document.lineAt(i);
        const lineTextLower = line.text.toLowerCase();

        // Check if this line contains relevant keywords
        for (const keyword of keywords) {
            if (lineTextLower.includes(keyword)) {
                return line.range;
            }
        }
    }

    // last resort: find the first unused line
    for (let i = 0; i < document.lineCount; i++) {
        if (!usedLines.has(i)) {
            return document.lineAt(i).range;
        }
    }

    // If all else fails, use line 0
    return document.lineAt(0).range;
}

/**
 * Extract relevant keywords from bug message to help locate the bug
 */
function extractKeywords(bugMessage: string): string[] {
    const keywords: string[] = [];

    // look for function/variable names 
    const identifierMatch = bugMessage.match(/\b([a-z_][a-z0-9_]*)\b/gi);
    if (identifierMatch) {
        keywords.push(...identifierMatch);
    }

    // look for specific Python keywords
    const pythonKeywords = ['def', 'class', 'return', 'if', 'for', 'while', 'try', 'except'];
    pythonKeywords.forEach(keyword => {
        if (bugMessage.includes(keyword)) {
            keywords.push(keyword);
        }
    });

    return keywords.filter((k, i, arr) => arr.indexOf(k) === i);
}

/**
 * Clear all diagnostics for a document
 */
export function clearDiagnostics(
    document: vscode.TextDocument,
    diagnosticCollection: vscode.DiagnosticCollection
): void {
    diagnosticCollection.delete(document.uri);
}

/**
 * Clear all diagnostics
 */
export function clearAllDiagnostics(
    diagnosticCollection: vscode.DiagnosticCollection
): void {
    diagnosticCollection.clear();
}

/**
 * Parse LLM response to extract structured bug information
 */
export function parseBugsFromLLM(
    detectedBugs: string[]
): BugInfo[] {
    return detectedBugs.map(bug => {
        // Try to extract line number if mentioned
        const lineMatch = bug.match(/line\s*(\d+)/i);
        const line = lineMatch ? parseInt(lineMatch[1]) - 1 : undefined; // VS Code uses 0-based

        // Determine severity/error based on keywords
        let severity = vscode.DiagnosticSeverity.Warning;
        if (/error|exception|crash|fail/i.test(bug)) {
            severity = vscode.DiagnosticSeverity.Error;
        } else if (/warning|caution|careful/i.test(bug)) {
            severity = vscode.DiagnosticSeverity.Warning;
        } else if (/info|note|consider/i.test(bug)) {
            severity = vscode.DiagnosticSeverity.Information;
        }

        return {
            message: bug,
            line,
            severity
        };
    });
}
