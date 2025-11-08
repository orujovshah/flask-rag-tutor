// Upload page JavaScript

let refreshInterval = null;

// Set username from localStorage
document.getElementById('username').value = getCurrentUsername();

// Load recent documents on page load
loadRecentDocuments();

// Start auto-refresh to check for processing status updates
startAutoRefresh();

// Handle form submission
document.getElementById('uploadForm').addEventListener('submit', async (e) => {
    e.preventDefault();

    const fileInput = document.getElementById('file');
    const usernameInput = document.getElementById('username');
    const statusDiv = document.getElementById('uploadStatus');
    const progressDiv = document.getElementById('uploadProgress');

    // Validate
    if (!fileInput.files || fileInput.files.length === 0) {
        statusDiv.innerHTML = '<div class="alert alert-error">Please select a file</div>';
        return;
    }

    const file = fileInput.files[0];
    const username = usernameInput.value.trim();

    if (!username) {
        statusDiv.innerHTML = '<div class="alert alert-error">Please enter a username</div>';
        return;
    }

    // Save username
    setCurrentUsername(username);

    // Show progress
    statusDiv.innerHTML = '';
    progressDiv.classList.remove('hidden');

    // Create form data
    const formData = new FormData();
    formData.append('file', file);
    formData.append('username', username);

    try {
        const response = await fetch('/api/upload', {
            method: 'POST',
            body: formData
        });

        const result = await response.json();

        progressDiv.classList.add('hidden');

        if (response.ok) {
            statusDiv.innerHTML = `
                <div class="alert alert-success">
                    <strong>Success!</strong> Document uploaded and processing started.
                    <br>Document ID: ${result.document.id}
                    <br>Status: ${result.document.processing_status}
                </div>
            `;

            // Clear form
            fileInput.value = '';

            // Reload recent documents and start auto-refresh
            setTimeout(() => {
                loadRecentDocuments();
                startAutoRefresh(); // Ensure auto-refresh is running for the new processing document
            }, 1000);
        } else {
            statusDiv.innerHTML = `
                <div class="alert alert-error">
                    <strong>Error:</strong> ${result.error || 'Upload failed'}
                </div>
            `;
        }
    } catch (error) {
        progressDiv.classList.add('hidden');
        statusDiv.innerHTML = `
            <div class="alert alert-error">
                <strong>Error:</strong> ${error.message}
            </div>
        `;
    }
});

// Load recent documents
async function loadRecentDocuments() {
    const container = document.getElementById('recentDocuments');
    const username = getCurrentUsername();

    try {
        const result = await apiCall(`/upload/documents?username=${username}`);

        if (result.documents && result.documents.length > 0) {
            // Check if any documents are still processing
            const hasProcessing = result.documents.some(doc =>
                doc.processing_status === 'processing' || doc.processing_status === 'pending'
            );

            container.innerHTML = `
                <div class="documents-list">
                    ${result.documents.map(doc => `
                        <div class="card mb-2" style="padding: 1rem; border: 1px solid var(--border-color);">
                            <div style="display: flex; justify-content: space-between; align-items: center;">
                                <div>
                                    <strong>${doc.original_filename}</strong>
                                    <br>
                                    <small class="text-muted">
                                        ${formatFileSize(doc.file_size)} •
                                        Uploaded ${formatDate(doc.upload_date)} •
                                        Status: <span style="color: ${getStatusColor(doc.processing_status)}">${doc.processing_status}</span>
                                    </small>
                                </div>
                                <div>
                                    ${doc.processing_status === 'completed' ?
                                        `<a href="/documents" class="btn btn-primary">View</a>` :
                                        `<span class="badge">${doc.processing_status}</span>`
                                    }
                                </div>
                            </div>
                        </div>
                    `).join('')}
                </div>
            `;

            // Stop auto-refresh if no documents are processing
            if (!hasProcessing && refreshInterval) {
                stopAutoRefresh();
            }
        } else {
            container.innerHTML = '<p class="text-muted">No documents uploaded yet.</p>';
            stopAutoRefresh();
        }
    } catch (error) {
        container.innerHTML = `<div class="alert alert-error">Failed to load documents: ${error.message}</div>`;
    }
}

// Get status color
function getStatusColor(status) {
    switch (status) {
        case 'completed': return 'var(--success-color)';
        case 'processing': return 'var(--primary-color)';
        case 'failed': return 'var(--error-color)';
        case 'cancelled': return 'var(--text-muted)';
        default: return 'var(--text-muted)';
    }
}

// Start auto-refresh every 5 seconds to check for status updates
function startAutoRefresh() {
    if (!refreshInterval) {
        refreshInterval = setInterval(loadRecentDocuments, 5000);
    }
}

// Stop auto-refresh
function stopAutoRefresh() {
    if (refreshInterval) {
        clearInterval(refreshInterval);
        refreshInterval = null;
    }
}

// Stop auto-refresh when leaving page
window.addEventListener('beforeunload', stopAutoRefresh);
