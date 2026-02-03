/**
 * Webview UI JavaScript
 * Handles client-side interactions and message passing
 */

(function() {
    const vscode = acquireVsCodeApi();

    // state
    let uiState = vscode.getState() || {messages: [], currentModelIsBase: false};
    let currentModelIsBase = uiState.currentModelIsBase;


    // DOM Elements
    const messageInput = document.getElementById('messageInput');
    const sendButton = document.getElementById('sendButton');
    const chatMessages = document.getElementById('chatMessages');
    const currentFileDisplay = document.getElementById('currentFileDisplay');

    // init
    function init() {
        createModelSelector();        
        sendButton.addEventListener('click', handleSend);
        messageInput.addEventListener('keydown', (e) => {
            // tap Enter to send (Shift+Enter for newline)
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                handleSend();
            }
        });
        // listen for messages from extension
        window.addEventListener('message', handleExtensionMessage);
        showWelcomeMessage();
    }

    /**
     * Handle send button click
     */
    function handleSend() {
        const text = messageInput.value.trim();
        if (!text) return;

        // send message to extension
        vscode.postMessage({
            type: 'chat',
            text: text
        });

        // clear input
        messageInput.value = '';

        // disable send button temporarily
        sendButton.disabled = true;
        setTimeout(() => {
            sendButton.disabled = false;
            messageInput.focus();
        }, 500);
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

                // Debug: Log what we received
                console.log('Response received:', {
                    hasFixedCode: !!message.fixedCode,
                    hasFileUri: !!message.fileUri,
                    hasRange: !!message.range,
                    fixedCodeLength: message.fixedCode?.length,
                    fileUri: message.fileUri
                });

                // Add apply fix button if fixedCode is available
                if (message.fixedCode && message.fileUri) {
                    console.log('Adding Apply Fix button');
                    addApplyFixButton(message.fileUri, message.fixedCode, message.range);
                } else {
                    console.log('NOT adding button - missing:', {
                        fixedCode: !message.fixedCode,
                        fileUri: !message.fileUri
                    });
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
            
            case 'modelSelected':
                // Update UI to reflect model selection
                currentModelIsBase = message.useBaseModel || false;
                const finetunedBtn = document.getElementById('finetunedBtn');
                const baseBtn = document.getElementById('baseBtn');
                
                if (currentModelIsBase) {
                    baseBtn.classList.add('active');
                    finetunedBtn.classList.remove('active');
                } else {
                    finetunedBtn.classList.add('active');
                    baseBtn.classList.remove('active');
                }
                break;
        }

        scrollToBottom();
    }

    /**
     * append a message to the chat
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
        uiState.messages.push({role, content});
        vscode.setState(uiState);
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
    function addApplyFixButton(fileUri, fixedCode, range) {
        const lastMessage = chatMessages.querySelector('.message.assistant:last-child');
        if (!lastMessage) {
            console.error('No last message found');
            return;
        }

        // Check if button already exists
        const existingActions = lastMessage.querySelector('.message-actions');
        if (existingActions) {
            console.log('Button already exists, skipping');
            return;
        }

        const actionsDiv = document.createElement('div');
        actionsDiv.className = 'message-actions';
        actionsDiv.style.marginTop = '10px';

        const applyButton = document.createElement('button');
        applyButton.className = 'btn-apply-fix';
        applyButton.style.padding = '8px 16px';
        applyButton.style.backgroundColor = '#007acc';
        applyButton.style.color = 'white';
        applyButton.style.border = 'none';
        applyButton.style.borderRadius = '4px';
        applyButton.style.cursor = 'pointer';
        applyButton.style.fontSize = '14px';
        
        // Determine button text based on whether we have a range
        if (range) {
            applyButton.textContent = 'Apply Fix to Selection';
        } else {
            applyButton.textContent = 'Apply Fix to File';
        }
        
        applyButton.onclick = () => {
            // Disable button immediately to prevent double-clicks
            applyButton.disabled = true;
            applyButton.style.opacity = '0.5';
            applyButton.style.cursor = 'not-allowed';
            applyButton.textContent = 'Fix Applied';
            
            if (range) {
                // Range-based replacement (selected code only)
                vscode.postMessage({
                    type: 'applyFix',
                    fileUri: fileUri,
                    fixedCode: fixedCode,
                    applyMode: 'range',
                    range: range
                });
            } else {
                // Full file replacement
                vscode.postMessage({
                    type: 'applyFix',
                    fileUri: fileUri,
                    fixedCode: fixedCode,
                    applyMode: 'full'
                });
            }
        };

        actionsDiv.appendChild(applyButton);
        lastMessage.appendChild(actionsDiv);
        console.log('Button added successfully');
    }

    /**
     * Show welcome message
     */
    /**
     * Create model selection UI
     */
    function createModelSelector() {
        const container = document.querySelector('.chat-container');
        
        const selectorDiv = document.createElement('div');
        selectorDiv.className = 'model-selector';
        selectorDiv.innerHTML = `
            <div class="model-selector-label">Model:</div>
            <button id="finetunedBtn" class="model-btn active">
                Fine-tuned Phi-2
            </button>
            <button id="baseBtn" class="model-btn">
                Base Phi-2
            </button>
        `;
        
        // Insert at the top of chat container
        container.insertBefore(selectorDiv, chatMessages);
        
        // Add event listeners
        document.getElementById('finetunedBtn').addEventListener('click', () => selectModel(false));
        document.getElementById('baseBtn').addEventListener('click', () => selectModel(true));
    }
    
    /**
     * Handle model selection
     */
    function selectModel(useBase) {
        currentModelIsBase = useBase;
        
        // Update UI
        const finetunedBtn = document.getElementById('finetunedBtn');
        const baseBtn = document.getElementById('baseBtn');
        
        if (useBase) {
            baseBtn.classList.add('active');
            finetunedBtn.classList.remove('active');
        } else {
            finetunedBtn.classList.add('active');
            baseBtn.classList.remove('active');
        }
        
        // Notify extension
        vscode.postMessage({
            type: 'selectModel',
            useBaseModel: useBase
        });
        
        // Show feedback message
        const modelName = useBase ? "Base Phi-2" : "Fine-tuned Phi-2 ✨";
        appendMessage('system', `Switched to ${modelName}`);
    }

    function showWelcomeMessage() {
        const welcomeDiv = document.createElement('div');
        welcomeDiv.className = 'message assistant';

        const html = `
            <div class="message-role">Python Bug Fixer</div>
            <div class="message-content">
                <p>Welcome! I can help you analyze and fix Python bugs.</p>
                <p><strong>How to use:</strong></p>
                <ul>
                    <li>Select code in your editor</li>
                    <li>Right-click → <strong>Analyze with Bug Fixer</strong> or <strong>Fix with Bug Fixer</strong></li>
                    <li>Or right-click → <strong>Send to Chat</strong> to ask custom questions</li>
                </ul>
                <p>You can also paste code here and ask me questions!</p>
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