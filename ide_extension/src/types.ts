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
    type: 'chat' | 'command' | 'getFiles' | 'selectFile' | 'applyFix' | 'ready';
    text?: string;
    command?: 'analyze' | 'fix' | 'explain';
    fileUri?: string;
    fixedCode?: string;
    applyMode?: ApplyMode;
    range?: TextRange;
}

// message from extension to webview
export interface ExtensionMessage {
    type: 'response' | 'error' | 'progress' | 'fileList' | 'userMessage' | 'setActiveFile' | 'insertCode';
    role?: 'user' | 'assistant';
    content?: string;
    markdown?: string;
    detectedBugs?: string[];
    fixedCode?: string;
    fileUri?: string;
    files?: FileInfo[];
    message?: string;
    troubleshooting?: string[];
    code?: string;
}

// script information for file picker
export interface FileInfo {
    uri: string;
    name: string;
    relativePath: string;
}

// chat message for conversation history
export interface ChatMessage {
    role: 'user' | 'assistant';
    content: string;
    timestamp: number;
}
