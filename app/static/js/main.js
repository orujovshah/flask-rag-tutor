// Main JavaScript for Flask RAG Tutor

// API base URL
const API_BASE = '/api';

// Utility function to show alerts
function showAlert(message, type = 'info') {
    const alertDiv = document.createElement('div');
    alertDiv.className = `alert alert-${type}`;
    alertDiv.textContent = message;

    const container = document.querySelector('.container');
    if (container) {
        container.insertBefore(alertDiv, container.firstChild);

        // Auto-remove after 5 seconds
        setTimeout(() => {
            alertDiv.remove();
        }, 5000);
    }
}

// Utility function to show loading spinner
function showLoading(elementId) {
    const element = document.getElementById(elementId);
    if (element) {
        element.innerHTML = '<div class="spinner"></div>';
    }
}

// Utility function to hide loading spinner
function hideLoading(elementId) {
    const element = document.getElementById(elementId);
    if (element) {
        element.innerHTML = '';
    }
}

// Utility function to format file size
function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
}

// Utility function to format date
function formatDate(dateString) {
    const date = new Date(dateString);
    return date.toLocaleDateString() + ' ' + date.toLocaleTimeString();
}

// Utility function to make API calls
async function apiCall(endpoint, method = 'GET', data = null) {
    const options = {
        method: method,
        headers: {
            'Content-Type': 'application/json',
        }
    };

    if (data && method !== 'GET') {
        options.body = JSON.stringify(data);
    }

    try {
        const response = await fetch(`${API_BASE}${endpoint}`, options);
        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.error || 'API request failed');
        }

        return result;
    } catch (error) {
        console.error('API Error:', error);
        throw error;
    }
}

// Get current username (from localStorage or default)
function getCurrentUsername() {
    return localStorage.getItem('username') || 'testuser';
}

// Set current username
function setCurrentUsername(username) {
    localStorage.setItem('username', username);
}

// Initialize username on page load
document.addEventListener('DOMContentLoaded', () => {
    // Check if username exists in localStorage
    if (!localStorage.getItem('username')) {
        // Prompt for username
        const username = prompt('Enter your username:', 'testuser');
        if (username) {
            setCurrentUsername(username);
        }
    }
});

// Quiz Generation Progress Widget Functions
function showQuizGenerationWidget() {
    const widget = document.getElementById('quizGenerationWidget');
    if (widget) {
        widget.classList.remove('hidden');
        // Reset progress bar animation
        const progressFill = widget.querySelector('.quiz-gen-progress-fill');
        if (progressFill) {
            progressFill.style.animation = 'none';
            // Force reflow
            void progressFill.offsetWidth;
            progressFill.style.animation = 'fillProgress 60s linear forwards';
        }
    }
}

function hideQuizGenerationWidget() {
    const widget = document.getElementById('quizGenerationWidget');
    if (widget) {
        widget.classList.add('hidden');
    }
}

function updateQuizGenerationMessage(message) {
    const messageElement = document.querySelector('.quiz-gen-message');
    if (messageElement) {
        messageElement.textContent = message;
    }
}

// Unified quiz generation function
async function generateQuizForDocument(docId) {
    if (!confirm('Generate a quiz for this document? This may take 30-60 seconds.')) {
        return;
    }

    try {
        // Show the quiz generation widget
        showQuizGenerationWidget();
        updateQuizGenerationMessage('Analyzing document content...');

        const result = await apiCall('/quiz/generate-from-document', 'POST', {
            document_id: docId,
            num_questions: 5,
            difficulty_level: 'intermediate',
            question_types: ['multiple_choice', 'true_false']
        });

        updateQuizGenerationMessage('Quiz generated successfully! Redirecting...');

        // Redirect to quiz page (widget will be hidden automatically when page changes)
        setTimeout(() => {
            window.location.href = `/quiz/${result.quiz_id}`;
        }, 800);

    } catch (error) {
        hideQuizGenerationWidget();
        showAlert('Failed to generate quiz: ' + error.message, 'error');
    }
}

// Time Tracker Class for tracking learning time
class TimeTracker {
    constructor(username, documentId, autoSaveInterval = 30000) {
        this.username = username;
        this.documentId = documentId;
        this.startTime = Date.now();
        this.elapsedSeconds = 0;
        this.isActive = true;
        this.autoSaveInterval = autoSaveInterval;
        this.lastSaveTime = 0;

        // Start the tracking interval
        this.trackingInterval = setInterval(() => this.tick(), 1000);

        // Auto-save interval
        this.saveInterval = setInterval(() => this.saveProgress(), autoSaveInterval);

        // Handle page visibility
        this.handleVisibilityChange = this.handleVisibilityChange.bind(this);
        document.addEventListener('visibilitychange', this.handleVisibilityChange);

        // Save on page unload
        this.handleBeforeUnload = this.handleBeforeUnload.bind(this);
        window.addEventListener('beforeunload', this.handleBeforeUnload);
    }

    tick() {
        if (this.isActive && !document.hidden) {
            this.elapsedSeconds++;
        }
    }

    handleVisibilityChange() {
        if (document.hidden) {
            // Tab is hidden, pause tracking
            this.isActive = false;
        } else {
            // Tab is visible, resume tracking
            this.isActive = true;
        }
    }

    async saveProgress(force = false) {
        const timeToSave = this.elapsedSeconds - this.lastSaveTime;

        // Only save if we have meaningful time (>= 5 seconds) or forced
        if (timeToSave < 5 && !force) {
            return;
        }

        try {
            await apiCall('/progress/update', 'POST', {
                username: this.username,
                document_id: this.documentId,
                time_spent_seconds: timeToSave
            });

            this.lastSaveTime = this.elapsedSeconds;
        } catch (error) {
            console.error('Failed to save progress:', error);
        }
    }

    handleBeforeUnload() {
        // Synchronous save on page unload (use sendBeacon for reliability)
        const timeToSave = this.elapsedSeconds - this.lastSaveTime;

        if (timeToSave >= 1) {
            const data = JSON.stringify({
                username: this.username,
                document_id: this.documentId,
                time_spent_seconds: timeToSave
            });

            // Use sendBeacon for reliable delivery when page is closing
            navigator.sendBeacon(`${API_BASE}/progress/update`,
                new Blob([data], { type: 'application/json' })
            );
        }
    }

    getElapsedSeconds() {
        return this.elapsedSeconds;
    }

    stop() {
        // Clear intervals
        if (this.trackingInterval) {
            clearInterval(this.trackingInterval);
        }
        if (this.saveInterval) {
            clearInterval(this.saveInterval);
        }

        // Remove event listeners
        document.removeEventListener('visibilitychange', this.handleVisibilityChange);
        window.removeEventListener('beforeunload', this.handleBeforeUnload);

        // Final save
        this.saveProgress(true);

        return this.elapsedSeconds;
    }
}
