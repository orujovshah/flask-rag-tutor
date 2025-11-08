// Dashboard page JavaScript

// Load dashboard on page load
loadDashboard();

async function loadDashboard() {
    const username = getCurrentUsername();

    try {
        // Fetch all documents for the user
        const documentsResult = await apiCall(`/upload/documents?username=${username}`);

        if (!documentsResult.documents || documentsResult.documents.length === 0) {
            showNoDashboardData();
            return;
        }

        const completedDocs = documentsResult.documents.filter(doc => doc.processing_status === 'completed');

        if (completedDocs.length === 0) {
            showNoDashboardData();
            return;
        }

        // Fetch progress data for the user
        const progressData = await apiCall(`/progress/user/${username}`);

        // Fetch overall stats
        const statsData = await apiCall(`/progress/stats/${username}`);

        // Calculate document-level data
        const documentData = await calculateDocumentData(completedDocs, progressData);

        // Render all sections
        renderOverallStats(statsData, completedDocs.length);
        renderMasteryDistribution(documentData);
        renderDocumentsOverview(documentData);
        renderRecentActivity(progressData.quiz_attempts || []);

    } catch (error) {
        console.error('Dashboard error:', error);
        showAlert('Failed to load dashboard: ' + error.message, 'error');
    }
}

async function calculateDocumentData(documents, progressData) {
    const documentData = [];

    for (const doc of documents) {
        try {
            // Get progress for this specific document
            const docProgress = await apiCall(`/progress/user/${getCurrentUsername()}?document_id=${doc.id}`);

            const quizAttempts = docProgress.quiz_attempts || [];
            const avgScore = quizAttempts.length > 0
                ? quizAttempts.reduce((sum, qa) => sum + qa.score, 0) / quizAttempts.length
                : 0;

            // Determine mastery level
            let masteryLevel = 'not-started';
            if (quizAttempts.length === 0) {
                masteryLevel = 'not-started';
            } else if (avgScore >= 0.85) {
                masteryLevel = 'mastered';
            } else if (avgScore >= 0.7) {
                masteryLevel = 'proficient';
            } else {
                masteryLevel = 'learning';
            }

            documentData.push({
                ...doc,
                quizAttempts: quizAttempts.length,
                avgScore: avgScore,
                masteryLevel: masteryLevel
            });
        } catch (error) {
            console.error(`Error loading data for document ${doc.id}:`, error);
        }
    }

    return documentData;
}

function renderOverallStats(stats, totalDocs) {
    document.getElementById('totalDocuments').textContent = totalDocs;
    document.getElementById('totalQuizzes').textContent = stats.quiz_stats.total_attempts;
    document.getElementById('overallAvgScore').textContent = `${stats.quiz_stats.average_score}%`;
    document.getElementById('totalTimeSpent').textContent = `${stats.learning_stats.total_time_spent_hours}h`;
}

function renderMasteryDistribution(documentData) {
    const container = document.getElementById('masteryChart');

    // Count documents in each mastery level
    const distribution = {
        mastered: documentData.filter(d => d.masteryLevel === 'mastered').length,
        proficient: documentData.filter(d => d.masteryLevel === 'proficient').length,
        learning: documentData.filter(d => d.masteryLevel === 'learning').length,
        not_started: documentData.filter(d => d.masteryLevel === 'not-started').length
    };

    const items = [
        { key: 'mastered', label: 'Mastered (85%+)', color: 'success' },
        { key: 'proficient', label: 'Proficient (70-84%)', color: 'primary' },
        { key: 'learning', label: 'Learning (<70%)', color: 'warning' },
        { key: 'not_started', label: 'Not Started', color: 'secondary' }
    ];

    container.innerHTML = items.map(item => `
        <div class="mastery-item ${item.key}">
            <div style="font-size: 2rem; font-weight: bold; margin-bottom: 0.5rem;">
                ${distribution[item.key]}
            </div>
            <div class="text-muted">${item.label}</div>
        </div>
    `).join('');
}

function renderDocumentsOverview(documentData) {
    const container = document.getElementById('documentsOverview');

    if (documentData.length === 0) {
        container.innerHTML = '<p class="text-muted">No documents with progress yet.</p>';
        return;
    }

    // Sort by most recent activity (quizAttempts) and then by average score
    const sortedDocs = [...documentData].sort((a, b) => {
        if (a.quizAttempts !== b.quizAttempts) {
            return b.quizAttempts - a.quizAttempts;
        }
        return b.avgScore - a.avgScore;
    });

    container.innerHTML = sortedDocs.map(doc => {
        const badgeClass = `badge-${doc.masteryLevel}`;
        const badgeText = doc.masteryLevel === 'not-started' ? 'Not Started'
            : doc.masteryLevel === 'learning' ? 'Learning'
            : doc.masteryLevel === 'proficient' ? 'Proficient'
            : 'Mastered';

        return `
            <div class="document-overview-item">
                <div class="document-overview-header">
                    <div class="document-overview-title">${doc.original_filename}</div>
                    <span class="document-overview-badge ${badgeClass}">${badgeText}</span>
                </div>

                <div class="document-overview-stats">
                    <div class="doc-stat">
                        <div class="doc-stat-value">${doc.quizAttempts}</div>
                        <div class="doc-stat-label">Quizzes</div>
                    </div>
                    <div class="doc-stat">
                        <div class="doc-stat-value">${(doc.avgScore * 100).toFixed(1)}%</div>
                        <div class="doc-stat-label">Avg Score</div>
                    </div>
                    <div class="doc-stat">
                        <div class="doc-stat-value">${doc.total_chunks || 0}</div>
                        <div class="doc-stat-label">Chunks</div>
                    </div>
                </div>

                <div class="document-overview-actions">
                    <a href="/progress?document_id=${doc.id}" class="btn btn-primary btn-sm">
                        View Progress
                    </a>
                    <a href="/chat?document_id=${doc.id}" class="btn btn-secondary btn-sm">
                        Chat
                    </a>
                    <button class="btn btn-secondary btn-sm" onclick="generateQuizFromDashboard(${doc.id})">
                        Take Quiz
                    </button>
                </div>
            </div>
        `;
    }).join('');
}

function renderRecentActivity(quizAttempts) {
    const container = document.getElementById('recentActivity');

    if (!quizAttempts || quizAttempts.length === 0) {
        container.innerHTML = '<p class="text-muted">No quiz attempts yet. Start learning by taking a quiz!</p>';
        return;
    }

    // Sort by date, most recent first
    const sortedAttempts = [...quizAttempts].sort((a, b) =>
        new Date(b.attempt_date) - new Date(a.attempt_date)
    );

    // Show last 10 attempts
    const recentAttempts = sortedAttempts.slice(0, 10);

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

    if (quizAttempts.length > 10) {
        container.innerHTML += `
            <p class="text-muted" style="text-align: center; margin-top: 1rem;">
                Showing 10 most recent of ${quizAttempts.length} total attempts
            </p>
        `;
    }
}

function showNoDashboardData() {
    document.querySelector('.card-body').innerHTML = `
        <div style="text-align: center; padding: 3rem;">
            <h3>No Learning Data Yet</h3>
            <p class="text-muted">Upload and process some documents to start your learning journey!</p>
            <a href="/upload" class="btn btn-primary mt-2">Upload Document</a>
        </div>
    `;
}

async function generateQuizFromDashboard(docId) {
    return generateQuizForDocument(docId);
}
