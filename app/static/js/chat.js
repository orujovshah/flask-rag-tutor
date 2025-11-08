// Chat page JavaScript

let currentDocument = null;
let timeTracker = null;

// Load documents on page load
loadDocumentList();

// Check for document_id in URL
const urlParams = new URLSearchParams(window.location.search);
const docIdFromUrl = urlParams.get('document_id');
if (docIdFromUrl) {
    setTimeout(() => selectDocument(parseInt(docIdFromUrl)), 500);
}

async function loadDocumentList() {
    const container = document.getElementById('documentList');
    const username = getCurrentUsername();

    try {
        const result = await apiCall(`/upload/documents?username=${username}`);

        if (result.documents && result.documents.length > 0) {
            const completedDocs = result.documents.filter(doc => doc.processing_status === 'completed');

            if (completedDocs.length > 0) {
                container.innerHTML = completedDocs.map(doc => `
                    <div class="document-item" onclick="selectDocument(${doc.id})">
                        <strong>${doc.original_filename}</strong>
                        <br>
                        <small class="text-muted">${doc.total_chunks} chunks</small>
                    </div>
                `).join('');
            } else {
                container.innerHTML = '<p class="text-muted">No processed documents yet.</p>';
            }
        } else {
            container.innerHTML = '<p class="text-muted">No documents uploaded.</p>';
        }
    } catch (error) {
        container.innerHTML = `<div class="alert alert-error">Failed to load documents</div>`;
    }
}

function selectDocument(docId) {
    // Stop previous time tracker if exists
    if (timeTracker) {
        timeTracker.stop();
    }

    // Remove active class from all documents
    document.querySelectorAll('.document-item').forEach(item => {
        item.classList.remove('active');
    });

    // Add active class to selected document
    event?.target?.closest('.document-item')?.classList.add('active');

    currentDocument = docId;

    // Start time tracking for this document
    const username = getCurrentUsername();
    timeTracker = new TimeTracker(username, docId);

    // Update chat title
    document.getElementById('chatTitle').textContent = 'Loading document...';

    // Enable input
    document.getElementById('questionInput').disabled = false;
    document.getElementById('sendBtn').disabled = false;

    // Clear messages
    const messagesContainer = document.getElementById('chatMessages');
    messagesContainer.innerHTML = `
        <div class="message assistant">
            <div class="message-content">
                Hello! I'm ready to answer questions about this document. What would you like to know?
            </div>
        </div>
    `;

    // Load document details
    loadDocumentDetails(docId);
}

async function loadDocumentDetails(docId) {
    try {
        const doc = await apiCall(`/upload/documents/${docId}`);
        document.getElementById('chatTitle').textContent = doc.original_filename;
    } catch (error) {
        console.error('Failed to load document details:', error);
    }
}

// Handle chat form submission
document.getElementById('chatForm').addEventListener('submit', async (e) => {
    e.preventDefault();

    if (!currentDocument) {
        showAlert('Please select a document first', 'warning');
        return;
    }

    const input = document.getElementById('questionInput');
    const question = input.value.trim();

    if (!question) return;

    // Add user message to chat
    addMessage(question, 'user');

    // Clear input
    input.value = '';

    // Disable input while processing
    input.disabled = true;
    document.getElementById('sendBtn').disabled = true;

    // Add streaming message placeholder
    const messageId = addStreamingMessage();

    try {
        // Use EventSource for Server-Sent Events streaming
        const response = await fetch('/api/chat/ask/stream', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                question: question,
                document_id: currentDocument
            })
        });

        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let fullResponse = '';

        while (true) {
            const {value, done} = await reader.read();
            if (done) break;

            const chunk = decoder.decode(value);
            const lines = chunk.split('\n');

            for (const line of lines) {
                if (line.startsWith('data: ')) {
                    try {
                        const data = JSON.parse(line.substring(6));

                        if (data.error) {
                            updateStreamingMessage(messageId, data.text, true);
                            break;
                        }

                        if (data.text) {
                            fullResponse += data.text;
                            updateStreamingMessage(messageId, fullResponse);
                        }
                    } catch (e) {
                        console.error('Error parsing SSE data:', e);
                    }
                }
            }
        }

        // Mark message as complete
        finalizeStreamingMessage(messageId);

    } catch (error) {
        updateStreamingMessage(messageId, `Sorry, I encountered an error: ${error.message}`, true);
        finalizeStreamingMessage(messageId);
    } finally {
        // Re-enable input
        input.disabled = false;
        document.getElementById('sendBtn').disabled = false;
        input.focus();
    }
});

function addMessage(text, sender, isSmall = false) {
    const messagesContainer = document.getElementById('chatMessages');
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${sender}`;

    const now = new Date().toLocaleTimeString();

    messageDiv.innerHTML = `
        <div class="message-content" style="${isSmall ? 'font-size: 0.875rem; opacity: 0.8;' : ''}">
            ${text}
        </div>
        <div class="message-time">${now}</div>
    `;

    messagesContainer.appendChild(messageDiv);

    // Scroll to bottom
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
}

function addLoadingMessage() {
    const messagesContainer = document.getElementById('chatMessages');
    const messageDiv = document.createElement('div');
    const loadingId = 'loading-' + Date.now();
    messageDiv.id = loadingId;
    messageDiv.className = 'message assistant';

    messageDiv.innerHTML = `
        <div class="message-content" style="display: flex; align-items: center; gap: 0.5rem;">
            <div class="spinner" style="width: 20px; height: 20px; border-width: 2px;"></div>
            <span>Thinking...</span>
        </div>
    `;

    messagesContainer.appendChild(messageDiv);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;

    return loadingId;
}

function removeLoadingMessage(loadingId) {
    const loadingDiv = document.getElementById(loadingId);
    if (loadingDiv) {
        loadingDiv.remove();
    }
}

function addStreamingMessage() {
    const messagesContainer = document.getElementById('chatMessages');
    const messageDiv = document.createElement('div');
    const messageId = 'streaming-' + Date.now();
    messageDiv.id = messageId;
    messageDiv.className = 'message assistant streaming';

    const now = new Date().toLocaleTimeString();

    messageDiv.innerHTML = `
        <div class="message-content">
            <span class="streaming-cursor">▊</span>
        </div>
        <div class="message-time">${now}</div>
    `;

    messagesContainer.appendChild(messageDiv);
    messagesContainer.scrollTop = messagesContainer.scrollHeight;

    return messageId;
}

function updateStreamingMessage(messageId, text, isError = false) {
    const messageDiv = document.getElementById(messageId);
    if (!messageDiv) return;

    const contentDiv = messageDiv.querySelector('.message-content');
    if (contentDiv) {
        // Convert newlines to <br> for proper display
        const formattedText = text.replace(/\n/g, '<br>');
        contentDiv.innerHTML = formattedText + '<span class="streaming-cursor">▊</span>';

        // Scroll to bottom
        const messagesContainer = document.getElementById('chatMessages');
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }
}

function finalizeStreamingMessage(messageId) {
    const messageDiv = document.getElementById(messageId);
    if (!messageDiv) return;

    // Remove streaming class and cursor
    messageDiv.classList.remove('streaming');
    const contentDiv = messageDiv.querySelector('.message-content');
    if (contentDiv) {
        const cursor = contentDiv.querySelector('.streaming-cursor');
        if (cursor) {
            cursor.remove();
        }
    }
}
