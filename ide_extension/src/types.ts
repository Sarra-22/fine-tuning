/**
 * Type definitions for message protocol between webview and extension
 */

type ApplyMode = 'full' | 'range';

export interface TextRange {
    startLine: number;
    startChar: number;
    endLine: number;
    endChar: number;
}
// message from webview to extension
export interface WebviewMessage {
    type: 'chat' | 'command' | 'getFiles' | 'selectFile' | 'applyFix' | 'ready' | 'selectModel';
    text?: string;
    command?: 'analyze' | 'fix';
    fileUri?: string;
    fixedCode?: string;
    applyMode?: ApplyMode;
    range?: TextRange;
    useBaseModel?: boolean
}

// message from extension to webview
export interface ExtensionMessage {
    type: 'response' | 'error' | 'progress' | 'fileList' | 'userMessage' | 'setActiveFile' | 'insertCode' | 'modelSelected';
    role?: 'user' | 'assistant';
    content?: string;
    markdown?: string;
    detectedBugs?: string[];
    fixedCode?: string;
    fileUri?: string;
    message?: string;
    troubleshooting?: string[];
    code?: string;
    range?: TextRange;  // for range-based Apply Fix
    useBaseModel?: boolean;
}
