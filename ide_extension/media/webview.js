/**
 * Webview UI JavaScript
 * Handles client-side interactions and message passing
 */

(function() {
    const vscode = acquireVsCodeApi();

    // DOM Elements
    const messageInput = document.getElementById('messageInput');
    const sendButton = document.getElementById('sendButton');
    const chatMessages = document.getElementById('chatMessages');
    const commandButtons = document.querySelectorAll('[data-command]');
    const currentFileDisplay = document.getElementById('currentFileDisplay');

    // Initialize
    function init() {
        // Event listeners
        sendButton.addEventListener('click', handleSend);

        messageInput.addEventListener('keydown', (e) => {
            // Enter to send (Shift+Enter for newline)
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                handleSend();
            }
        });

        commandButtons.forEach(btn => {
            btn.addEventListener('click', () => {
                handleCommandClick(btn.dataset.command);
            });
        });

        // Listen for messages from extension
        window.addEventListener('message', handleExtensionMessage);

        // Show welcome message
        showWelcomeMessage();
    }

    /**
     * Handle send button click
     */
    function handleSend() {
        const text = messageInput.value.trim();
        if (!text) return;

        // Send message to extension
        vscode.postMessage({
            type: 'chat',
            text: text
        });

        // Clear input
        messageInput.value = '';

        // Disable send button temporarily
        sendButton.disabled = true;
        setTimeout(() => {
            sendButton.disabled = false;
            messageInput.focus();
        }, 500);
    }

    /**
     * Handle command button click
     */
    function handleCommandClick(command) {
        vscode.postMessage({
            type: 'command',
            command: command
        });
    }

    /**
     * Handle messages from extension
     */
    function handleExtensionMessage(event) {
        const message = event.data;

        switch (message.type) {
            case 'userMessage':
                appendMessage('user', message.content);
                break;

            case 'response':
                removeProgressMessage();
                appendMessage('assistant', message.markdown || message.content);

                // Add apply fix button if fixedCode is available
                if (message.fixedCode && message.fileUri) {
                    addApplyFixButton(message.fileUri, message.fixedCode);
                }
                break;

            case 'error':
                removeProgressMessage();
                showError(message.message, message.troubleshooting);
                break;

            case 'progress':
                showProgress(message.message);
                break;

            case 'insertCode':
                if (message.code) {
                    messageInput.value = message.code;
                    messageInput.focus();
                }
                break;

            case 'setActiveFile':
                if (currentFileDisplay && message.content) {
                    currentFileDisplay.textContent = message.content;
                }
                break;
        }

        scrollToBottom();
    }

    /**
     * Append a message to the chat
     */
    function appendMessage(role, content) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${role}`;

        const roleDiv = document.createElement('div');
        roleDiv.className = 'message-role';
        roleDiv.textContent = role === 'user' ? 'You' : 'Assistant';

        const contentDiv = document.createElement('div');
        contentDiv.className = 'message-content';
        contentDiv.innerHTML = renderMarkdown(content);

        messageDiv.appendChild(roleDiv);
        messageDiv.appendChild(contentDiv);

        chatMessages.appendChild(messageDiv);
    }

    /**
     * Show progress indicator
     */
    function showProgress(message) {
        // Remove existing progress message if any
        removeProgressMessage();

        const progressDiv = document.createElement('div');
        progressDiv.className = 'message progress';
        progressDiv.id = 'progress-message';
        progressDiv.textContent = message;

        chatMessages.appendChild(progressDiv);
        scrollToBottom();
    }

    /**
     * Remove progress message
     */
    function removeProgressMessage() {
        const progressMsg = document.getElementById('progress-message');
        if (progressMsg) {
            progressMsg.remove();
        }
    }

    /**
     * Show error message
     */
    function showError(message, troubleshooting) {
        const errorDiv = document.createElement('div');
        errorDiv.className = 'message error';

        let html = `<div class="message-role">Error</div>`;
        html += `<div class="message-content">`;
        html += `<p><strong>Error:</strong> ${escapeHtml(message)}</p>`;

        if (troubleshooting && troubleshooting.length > 0) {
            html += '<p><strong>Troubleshooting:</strong></p><ul>';
            troubleshooting.forEach(step => {
                html += `<li>${escapeHtml(step)}</li>`;
            });
            html += '</ul>';
        }

        html += '</div>';
        errorDiv.innerHTML = html;

        chatMessages.appendChild(errorDiv);
    }

    /**
     * Add "Apply Fix" button to the last assistant message
     */
    function addApplyFixButton(fileUri, fixedCode) {
        const lastMessage = chatMessages.querySelector('.message.assistant:last-child');
        if (!lastMessage) return;

        const actionsDiv = document.createElement('div');
        actionsDiv.className = 'message-actions';

        const applyButton = document.createElement('button');
        applyButton.className = 'btn-apply-fix';
        applyButton.textContent = 'Apply Fix to File';
        applyButton.onclick = () => {
            vscode.postMessage({
                type: 'applyFix',
                fileUri: fileUri,
                fixedCode: fixedCode
            });
        };

        actionsDiv.appendChild(applyButton);
        lastMessage.appendChild(actionsDiv);
    }

    /**
     * Show welcome message
     */
    function showWelcomeMessage() {
        const welcomeDiv = document.createElement('div');
        welcomeDiv.className = 'message assistant';

        const html = `
            <div class="message-role">Python Bug Fixer</div>
            <div class="message-content">
                <p>Welcome! I can help you find and fix bugs in Python code.</p>
                <p><strong>Quick start:</strong></p>
                <ul>
                    <li>Open a Python file in the editor</li>
                    <li>Click <strong>Analyze</strong> to detect bugs</li>
                    <li>Click <strong>Fix</strong> to get corrected code</li>
                    <li>Click <strong>Explain</strong> for detailed explanations</li>
                </ul>
                <p>You can also type commands like <code>/analyze</code>, <code>/fix</code>, or <code>/explain</code>, or ask me anything about Python!</p>
            </div>
        `;

        welcomeDiv.innerHTML = html;
        chatMessages.appendChild(welcomeDiv);
    }

    /**
     * Simple markdown renderer
     */
    function renderMarkdown(text) {
        if (!text) return '';

        let html = text;

        // Escape HTML first
        html = escapeHtml(html);

        // Code blocks (triple backticks)
        html = html.replace(/```(\w+)?\n([\s\S]*?)```/g, (_match, _lang, code) => {
            return `<pre><code>${code.trim()}</code></pre>`;
        });

        // Inline code
        html = html.replace(/`([^`]+)`/g, '<code>$1</code>');

        // Bold
        html = html.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');

        // Italic
        html = html.replace(/\*(.+?)\*/g, '<em>$1</em>');

        // Headers
        html = html.replace(/^### (.+)$/gm, '<h3>$1</h3>');
        html = html.replace(/^## (.+)$/gm, '<h2>$1</h2>');
        html = html.replace(/^# (.+)$/gm, '<h1>$1</h1>');

        // Horizontal rules
        html = html.replace(/^---$/gm, '<hr>');

        // Lists (unordered)
        html = html.replace(/^- (.+)$/gm, '<li>$1</li>');
        html = html.replace(/(<li>.*<\/li>)/s, '<ul>$1</ul>');

        // Lists (ordered)
        html = html.replace(/^\d+\. (.+)$/gm, '<li>$1</li>');

        // Paragraphs
        html = html.split('\n\n').map(para => {
            // Skip if already wrapped in HTML tag
            if (para.match(/^<[^>]+>/)) {
                return para;
            }
            return `<p>${para}</p>`;
        }).join('');

        // Line breaks
        html = html.replace(/\n/g, '<br>');

        return html;
    }

    /**
     * Escape HTML
     */
    function escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    /**
     * Scroll chat to bottom
     */
    function scrollToBottom() {
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    // Initialize when DOM is ready
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
