// Progress page JavaScript

// Load documents on page load
loadDocumentOptions();

async function loadDocumentOptions() {
    const select = document.getElementById('documentSelect');
    const username = getCurrentUsername();

    try {
        const result = await apiCall(`/upload/documents?username=${username}`);

        if (result.documents && result.documents.length > 0) {
            const completedDocs = result.documents.filter(doc => doc.processing_status === 'completed');

            if (completedDocs.length > 0) {
                select.innerHTML = '<option value="">-- Select a document --</option>' +
                    completedDocs.map(doc => `
                        <option value="${doc.id}">${doc.original_filename}</option>
                    `).join('');

                // Check if there's a document_id in URL parameters
                const urlParams = new URLSearchParams(window.location.search);
                const documentId = urlParams.get('document_id');

                if (documentId) {
                    // Auto-select the document from URL parameter
                    select.value = documentId;
                    // Auto-load progress for this document
                    loadProgress();
                }
            } else {
                select.innerHTML = '<option value="">No processed documents</option>';
            }
        } else {
            select.innerHTML = '<option value="">No documents uploaded</option>';
        }
    } catch (error) {
        showAlert('Failed to load documents: ' + error.message, 'error');
    }
}

async function loadProgress() {
    const select = document.getElementById('documentSelect');
    const documentId = select.value;

    const progressContainer = document.getElementById('progressContainer');
    const noProgress = document.getElementById('noProgress');

    if (!documentId) {
        progressContainer.classList.add('hidden');
        noProgress.classList.remove('hidden');
        return;
    }

    noProgress.classList.add('hidden');
    progressContainer.classList.remove('hidden');

    const username = getCurrentUsername();

    try {
        // Get document details
        const doc = await apiCall(`/upload/documents/${documentId}`);

        // Get user's quiz attempts for this document
        const userData = await apiCall(`/progress/user/${username}?document_id=${documentId}`);

        // Calculate stats from quiz attempts
        const quizAttempts = userData.quiz_attempts || [];
        const totalAttempts = quizAttempts.length;

        let totalScore = 0;
        let passedQuizzes = 0;

        // Calculate average score and pass count
        if (totalAttempts > 0) {
            totalScore = quizAttempts.reduce((sum, qa) => sum + qa.score, 0);
            passedQuizzes = quizAttempts.filter(qa => qa.score >= 0.7).length;
        }

        const avgScore = totalAttempts > 0 ? (totalScore / totalAttempts) : 0;
        const completion = totalAttempts > 0 ? Math.min(totalAttempts * 10, 100) : 0;

        // Assess level based on average score
        let level = 'Beginner';
        if (avgScore >= 0.85) {
            level = 'Advanced';
        } else if (avgScore >= 0.7) {
            level = 'Intermediate';
        }

        // Update overall stats
        document.getElementById('completionRate').textContent = `${completion}%`;
        document.getElementById('avgScore').textContent = `${(avgScore * 100).toFixed(1)}%`;
        document.getElementById('totalAttempts').textContent = totalAttempts;
        document.getElementById('assessedLevel').textContent = level;

        // Show document info
        renderDocumentProgress(doc, totalAttempts, avgScore, passedQuizzes);

        // Render recent quiz attempts
        renderRecentQuizAttempts(quizAttempts);

    } catch (error) {
        console.error('Progress error:', error);
        showAlert('Failed to load progress: ' + error.message, 'error');
    }
}

function renderDocumentProgress(doc, totalAttempts, avgScore, passedQuizzes) {
    const container = document.getElementById('learningPath');

    const scoreDisplay = totalAttempts > 0 ? `${(avgScore * 100).toFixed(1)}%` : 'No attempts yet';
    const passRate = totalAttempts > 0 ? `${passedQuizzes}/${totalAttempts} passed` : 'N/A';

    container.innerHTML = `
        <div class="section-item">
            <div class="section-info">
                <strong>${doc.original_filename}</strong>
                <br>
                <small class="text-muted">
                    ${doc.total_chunks || 0} chunks •
                    ${formatFileSize(doc.file_size)}
                </small>
            </div>
            <div class="section-status" style="display: flex; gap: 1.5rem;">
                <div style="text-align: center;">
                    <div style="font-weight: bold; color: var(--primary-color);">
                        ${totalAttempts}
                    </div>
                    <small class="text-muted">Attempts</small>
                </div>
                <div style="text-align: center;">
                    <div style="font-weight: bold; color: var(--success-color);">
                        ${scoreDisplay}
                    </div>
                    <small class="text-muted">Avg Score</small>
                </div>
                <div style="text-align: center;">
                    <div style="font-weight: bold; color: var(--accent-color);">
                        ${passRate}
                    </div>
                    <small class="text-muted">Pass Rate</small>
                </div>
            </div>
        </div>

        <div class="alert alert-info mt-3">
            <strong>Learning Progress:</strong>
            ${totalAttempts === 0
                ? 'Start learning by chatting with the document or taking a quiz!'
                : avgScore >= 0.85
                    ? `Excellent! You've mastered this document with an average score of ${(avgScore * 100).toFixed(1)}%. Consider trying a more advanced document.`
                    : avgScore >= 0.7
                        ? `Good progress! You're proficient with an average score of ${(avgScore * 100).toFixed(1)}%. Keep practicing to reach mastery!`
                        : `You're learning! Average score: ${(avgScore * 100).toFixed(1)}%. Review the material and try more quizzes.`}
        </div>

        <div class="mt-3" style="display: flex; gap: 1rem;">
            <a href="/chat?document_id=${doc.id}" class="btn btn-primary">
                Chat with Document
            </a>
            <button class="btn btn-secondary" onclick="generateQuizForProgress(${doc.id})">
                Take Quiz
            </button>
        </div>
    `;
}

function renderRecentQuizAttempts(quizAttempts) {
    const container = document.getElementById('recentActivity');

    if (!quizAttempts || quizAttempts.length === 0) {
        container.innerHTML = `
            <p class="text-muted">No quiz attempts yet. Start learning by taking a quiz!</p>
        `;
        return;
    }

    // Sort by date, most recent first
    const sortedAttempts = [...quizAttempts].sort((a, b) =>
        new Date(b.attempt_date) - new Date(a.attempt_date)
    );

    // Show last 5 attempts
    const recentAttempts = sortedAttempts.slice(0, 5);

    container.innerHTML = recentAttempts.map(attempt => {
        const scoreColor = attempt.score >= 0.85 ? 'var(--success-color)'
            : attempt.score >= 0.7 ? 'var(--primary-color)'
            : 'var(--warning-color)';

        const statusBadge = attempt.score >= 0.7
            ? '<span style="background: var(--success-color); color: white; padding: 0.25rem 0.5rem; border-radius: 4px; font-size: 0.75rem;">PASSED</span>'
            : '<span style="background: var(--warning-color); color: white; padding: 0.25rem 0.5rem; border-radius: 4px; font-size: 0.75rem;">REVIEW</span>';

        return `
            <div class="activity-item">
                <div style="display: flex; justify-content: space-between; align-items: center;">
                    <div style="flex: 1;">
                        <strong>Quiz #${attempt.quiz_id}</strong>
                        ${statusBadge}
                        <br>
                        <small class="text-muted">
                            ${formatDate(attempt.attempt_date)} •
                            ${Math.floor(attempt.time_taken_seconds / 60)}m ${attempt.time_taken_seconds % 60}s
                        </small>
                    </div>
                    <div style="text-align: right;">
                        <div style="font-size: 1.5rem; font-weight: bold; color: ${scoreColor};">
                            ${attempt.score_percentage}
                        </div>
                        <small class="text-muted">Score</small>
                    </div>
                </div>
            </div>
        `;
    }).join('');

    if (quizAttempts.length > 5) {
        container.innerHTML += `
            <p class="text-muted" style="text-align: center; margin-top: 1rem;">
                Showing 5 most recent of ${quizAttempts.length} total attempts
            </p>
        `;
    }
}

async function generateQuizForProgress(docId) {
    return generateQuizForDocument(docId);
}

async function clearProgress() {
    const select = document.getElementById('documentSelect');
    const documentId = select.value;
    const username = getCurrentUsername();

    if (!documentId) {
        showAlert('Please select a document first', 'error');
        return;
    }

    if (!confirm('Are you sure you want to clear all progress and quiz attempts for this document? This cannot be undone!')) {
        return;
    }

    try {
        showAlert('Clearing progress...', 'info');

        const result = await apiCall('/progress/clear', 'POST', {
            username: username,
            document_id: parseInt(documentId)
        });

        showAlert(
            `Progress cleared: ${result.progress_records_deleted} progress records and ${result.quiz_attempts_deleted} quiz attempts deleted`,
            'success'
        );

        // Reload progress data to reflect changes
        setTimeout(() => {
            loadProgress();
        }, 1500);

    } catch (error) {
        showAlert('Failed to clear progress: ' + error.message, 'error');
    }
}
