// Documents page JavaScript

let refreshInterval = null;

// Load documents on page load
loadDocuments();

// Auto-refresh every 5 seconds if there are processing documents
startAutoRefresh();

async function loadDocuments() {
    const container = document.getElementById('documentsContainer');
    const username = getCurrentUsername();

    try {
        const result = await apiCall(`/upload/documents?username=${username}`);

        if (result.documents && result.documents.length > 0) {
            const hasProcessing = result.documents.some(doc =>
                doc.processing_status === 'processing' || doc.processing_status === 'pending'
            );

            container.innerHTML = result.documents.map(doc => createDocumentCard(doc)).join('');

            // Continue auto-refresh if any document is processing
            if (!hasProcessing && refreshInterval) {
                stopAutoRefresh();
            }
        } else {
            container.innerHTML = `
                <div class="text-center" style="padding: 3rem;">
                    <p class="text-muted">No documents uploaded yet.</p>
                    <a href="/upload" class="btn btn-primary mt-2">Upload Document</a>
                </div>
            `;
            stopAutoRefresh();
        }
    } catch (error) {
        container.innerHTML = `
            <div class="alert alert-error">
                Failed to load documents: ${error.message}
            </div>
        `;
    }
}

function createDocumentCard(doc) {
    const statusClass = `status-${doc.processing_status}`;
    const showProgress = (doc.processing_status === 'processing' || doc.processing_status === 'pending') && doc.progress;

    return `
        <div class="document-card" id="doc-card-${doc.id}">
            <div class="document-header">
                <div class="document-info">
                    <h3>${doc.original_filename}</h3>
                    <p class="text-muted">
                        ${formatFileSize(doc.file_size)} •
                        ${doc.file_type.toUpperCase()} •
                        Uploaded ${formatDate(doc.upload_date)}
                    </p>
                    <span class="status-badge ${statusClass}" id="status-${doc.id}">
                        ${doc.processing_status}
                    </span>
                </div>
                <div class="document-actions" id="actions-${doc.id}">
                    ${doc.processing_status === 'completed' ? `
                        <button class="btn btn-primary" onclick="viewDocument(${doc.id})">
                            View
                        </button>
                        <button class="btn btn-secondary" onclick="generateQuiz(${doc.id})">
                            Quiz
                        </button>
                        <button class="btn btn-secondary" onclick="deleteDocument(${doc.id})" style="background-color: var(--error-color);" title="Delete this document">
                            Delete
                        </button>
                    ` : doc.processing_status === 'processing' ? `
                        <button class="btn btn-secondary" id="cancel-btn-${doc.id}" onclick="cancelProcessing(${doc.id})" style="background-color: var(--error-color);">
                            Cancel
                        </button>
                    ` : doc.processing_status === 'pending' ? `
                        <button class="btn btn-secondary" disabled>
                            <span class="spinner" style="width: 16px; height: 16px; border-width: 2px; margin-right: 0.5rem;"></span>
                            Pending...
                        </button>
                    ` : doc.processing_status === 'failed' ? `
                        <button class="btn btn-secondary" onclick="deleteDocument(${doc.id})" style="background-color: var(--error-color);" title="Delete this document">
                            Delete
                        </button>
                    ` : `
                        <button class="btn btn-secondary" disabled>
                            ${doc.processing_status}
                        </button>
                    `}
                </div>
            </div>

            ${showProgress ? `
                <div class="processing-progress" style="margin-top: 1rem;">
                    <div class="progress-info" style="display: flex; justify-content: space-between; margin-bottom: 0.5rem; font-size: 0.875rem;">
                        <span class="progress-message">${doc.progress.message}</span>
                        <span class="progress-percentage">${doc.progress.progress}%</span>
                    </div>
                    <div class="progress-bar" style="height: 8px; background-color: var(--bg-secondary); border-radius: 4px; overflow: hidden;">
                        <div class="progress-fill" style="height: 100%; background: linear-gradient(90deg, var(--primary-color), var(--accent-color)); width: ${doc.progress.progress}%; transition: width 0.3s ease;"></div>
                    </div>
                </div>
            ` : ''}

            ${doc.processing_status === 'completed' ? `
                <div class="document-stats">
                    <div class="stat-item">
                        <div class="stat-value">${doc.total_chunks || 0}</div>
                        <div class="stat-label">Chunks</div>
                    </div>
                    <div class="stat-item">
                        <div class="stat-value">${doc.section_count || 0}</div>
                        <div class="stat-label">Sections</div>
                    </div>
                </div>
            ` : ''}

            ${doc.processing_status === 'failed' ? `
                <div class="alert alert-error mt-2">
                    Processing failed. Please try uploading again.
                </div>
            ` : ''}
        </div>
    `;
}

async function viewDocument(docId) {
    const modal = document.getElementById('documentModal');
    const modalBody = document.getElementById('modalBody');
    const modalTitle = document.getElementById('modalTitle');

    modalTitle.textContent = 'Document Details';
    modalBody.innerHTML = '<div class="spinner"></div>';
    modal.classList.remove('hidden');

    try {
        const doc = await apiCall(`/upload/documents/${docId}`);

        modalBody.innerHTML = `
            <h4>${doc.original_filename}</h4>
            <p><strong>Status:</strong> ${doc.processing_status}</p>
            <p><strong>File Type:</strong> ${doc.file_type.toUpperCase()}</p>
            <p><strong>Size:</strong> ${formatFileSize(doc.file_size)}</p>
            <p><strong>Uploaded:</strong> ${formatDate(doc.upload_date)}</p>
            <p><strong>Total Chunks:</strong> ${doc.total_chunks}</p>
            <p><strong>Sections:</strong> ${doc.section_count}</p>
            <p><strong>Vector Collection:</strong> ${doc.vector_collection_id}</p>

            <div class="mt-3">
                <a href="/chat?document_id=${doc.id}" class="btn btn-primary btn-block">
                    Chat with Document
                </a>
            </div>
        `;
    } catch (error) {
        modalBody.innerHTML = `
            <div class="alert alert-error">
                Failed to load document details: ${error.message}
            </div>
        `;
    }
}

async function generateQuiz(docId) {
    return generateQuizForDocument(docId);
}

function closeModal() {
    const modal = document.getElementById('documentModal');
    modal.classList.add('hidden');
}

function startAutoRefresh() {
    if (!refreshInterval) {
        refreshInterval = setInterval(loadDocuments, 5000);
    }
}

function stopAutoRefresh() {
    if (refreshInterval) {
        clearInterval(refreshInterval);
        refreshInterval = null;
    }
}

// Close modal when clicking outside
document.getElementById('documentModal').addEventListener('click', (e) => {
    if (e.target.id === 'documentModal') {
        closeModal();
    }
});

// Stop auto-refresh when leaving page
window.addEventListener('beforeunload', stopAutoRefresh);

// Cancel document processing
async function cancelProcessing(docId) {
    if (!confirm('Cancel processing for this document?')) {
        return;
    }

    // Immediately update UI to show cancelling state
    const cancelBtn = document.getElementById(`cancel-btn-${docId}`);
    const statusBadge = document.getElementById(`status-${docId}`);
    const actionsDiv = document.getElementById(`actions-${docId}`);

    if (cancelBtn) {
        cancelBtn.disabled = true;
        cancelBtn.innerHTML = '<span class="spinner" style="width: 16px; height: 16px; border-width: 2px; margin-right: 0.5rem;"></span>Cancelling...';
        cancelBtn.style.backgroundColor = 'var(--text-muted)';
    }

    try {
        const result = await apiCall(`/upload/documents/${docId}/cancel`, 'POST');

        // Remove the document card from UI immediately (it's been deleted)
        const docCard = document.getElementById(`doc-card-${docId}`);
        if (docCard) {
            docCard.style.opacity = '0.5';
        }

        showAlert(result.message || 'Document cancelled and deleted', 'success');

        // Reload documents to get fresh data
        setTimeout(() => {
            loadDocuments();
        }, 800);

    } catch (error) {
        // Revert UI on error
        if (cancelBtn) {
            cancelBtn.disabled = false;
            cancelBtn.innerHTML = 'Cancel';
            cancelBtn.style.backgroundColor = 'var(--error-color)';
        }
        showAlert('Failed to cancel: ' + error.message, 'error');
    }
}

// Clear all documents
async function clearAllDocuments() {
    const username = getCurrentUsername();

    if (!confirm(`Are you sure you want to delete ALL documents for user "${username}"? This cannot be undone!`)) {
        return;
    }

    // Double confirmation for safety
    if (!confirm('This will permanently delete all your documents, quizzes, and progress. Are you absolutely sure?')) {
        return;
    }

    try {
        showAlert('Deleting all documents...', 'info');

        const result = await apiCall('/upload/documents/clear-all', 'POST', {
            username: username
        });

        showAlert(result.message || 'All documents deleted successfully', 'success');

        // Reload the documents list
        setTimeout(() => {
            loadDocuments();
        }, 1500);

    } catch (error) {
        showAlert('Failed to delete documents: ' + error.message, 'error');
    }
}

// Delete a single document
async function deleteDocument(docId) {
    if (!confirm('Are you sure you want to delete this document? This will delete the file, embeddings, and all associated data. This cannot be undone!')) {
        return;
    }

    try {
        showAlert('Deleting document...', 'info');

        const result = await apiCall(`/upload/documents/${docId}`, 'DELETE');

        showAlert(result.message || 'Document deleted successfully', 'success');

        // Remove the document card from UI with animation
        const docCard = document.getElementById(`doc-card-${docId}`);
        if (docCard) {
            docCard.style.transition = 'opacity 0.3s ease';
            docCard.style.opacity = '0';
            setTimeout(() => {
                loadDocuments();
            }, 300);
        } else {
            loadDocuments();
        }

    } catch (error) {
        showAlert('Failed to delete document: ' + error.message, 'error');
    }
}
