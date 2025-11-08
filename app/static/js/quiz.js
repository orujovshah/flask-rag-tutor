// Quiz page JavaScript

let quizData = null;
let userAnswers = [];
let startTime = null;
let documentId = null;

// Load quiz on page load
loadQuiz();

async function loadQuiz() {
    const container = document.getElementById('quizContainer');

    try {
        const quiz = await apiCall(`/quiz/${quizId}`);
        quizData = quiz;
        documentId = quiz.document_id; // Store document_id for later use
        userAnswers = new Array(quiz.questions.length).fill(null);
        startTime = Date.now();

        renderQuiz();
    } catch (error) {
        container.innerHTML = `
            <div class="alert alert-error">
                Failed to load quiz: ${error.message}
            </div>
        `;
    }
}

function renderQuiz() {
    const container = document.getElementById('quizContainer');
    document.getElementById('quizTitle').textContent =
        `Quiz ${quizId} - ${quizData.difficulty_level || 'Mixed'} Level`;

    container.innerHTML = `
        <div class="quiz-progress">
            <div>Question <span id="currentQuestion">1</span> of ${quizData.total_questions}</div>
            <div class="progress-bar-container">
                <div class="progress-bar" id="progressBar" style="width: ${(1 / quizData.total_questions) * 100}%"></div>
            </div>
        </div>

        <div id="questionsContainer">
            ${quizData.questions.map((q, index) => renderQuestion(q, index)).join('')}
        </div>

        <div class="quiz-navigation">
            <button class="btn btn-secondary" onclick="previousQuestion()" id="prevBtn" disabled>
                Previous
            </button>
            <button class="btn btn-primary" onclick="nextQuestion()" id="nextBtn">
                Next
            </button>
            <button class="btn btn-success hidden" onclick="submitQuiz()" id="submitBtn">
                Submit Quiz
            </button>
        </div>
    `;

    showQuestion(0);
}

function renderQuestion(question, index) {
    const options = question.options || ['True', 'False'];

    return `
        <div class="question-card" id="question-${index}" style="display: none;">
            <div class="question-number">Question ${index + 1}</div>
            <div class="question-text">${question.question}</div>

            <div class="options">
                ${options.map((option, optIndex) => `
                    <label class="option" id="option-${index}-${optIndex}">
                        <input
                            type="radio"
                            name="question-${index}"
                            value="${option}"
                            onchange="selectAnswer(${index}, '${option.replace(/'/g, "\\'")}')"
                        >
                        ${option}
                    </label>
                `).join('')}
            </div>

            ${question.type === 'short_answer' ? `
                <input
                    type="text"
                    class="form-control mt-3"
                    id="short-answer-${index}"
                    placeholder="Type your answer here..."
                    onchange="selectAnswer(${index}, this.value)"
                >
            ` : ''}
        </div>
    `;
}

let currentQuestionIndex = 0;

function showQuestion(index) {
    // Hide all questions
    document.querySelectorAll('.question-card').forEach(card => {
        card.style.display = 'none';
    });

    // Show current question
    document.getElementById(`question-${index}`).style.display = 'block';
    currentQuestionIndex = index;

    // Update progress
    document.getElementById('currentQuestion').textContent = index + 1;
    document.getElementById('progressBar').style.width =
        `${((index + 1) / quizData.total_questions) * 100}%`;

    // Update buttons
    document.getElementById('prevBtn').disabled = index === 0;

    if (index === quizData.total_questions - 1) {
        document.getElementById('nextBtn').classList.add('hidden');
        document.getElementById('submitBtn').classList.remove('hidden');
    } else {
        document.getElementById('nextBtn').classList.remove('hidden');
        document.getElementById('submitBtn').classList.add('hidden');
    }

    // Restore previous answer if exists
    if (userAnswers[index] !== null) {
        const question = quizData.questions[index];
        if (question.type === 'short_answer') {
            document.getElementById(`short-answer-${index}`).value = userAnswers[index];
        } else {
            const radioInputs = document.querySelectorAll(`input[name="question-${index}"]`);
            radioInputs.forEach(input => {
                if (input.value === userAnswers[index]) {
                    input.checked = true;
                    input.closest('.option').classList.add('selected');
                }
            });
        }
    }
}

function selectAnswer(questionIndex, answer) {
    userAnswers[questionIndex] = answer;

    // Update option styling
    document.querySelectorAll(`input[name="question-${questionIndex}"]`).forEach(input => {
        input.closest('.option').classList.remove('selected');
        if (input.checked) {
            input.closest('.option').classList.add('selected');
        }
    });
}

function nextQuestion() {
    if (currentQuestionIndex < quizData.total_questions - 1) {
        showQuestion(currentQuestionIndex + 1);
    }
}

function previousQuestion() {
    if (currentQuestionIndex > 0) {
        showQuestion(currentQuestionIndex - 1);
    }
}

async function submitQuiz() {
    // Check if all questions are answered
    const unanswered = userAnswers.findIndex(answer => answer === null);
    if (unanswered !== -1) {
        if (!confirm(`Question ${unanswered + 1} is not answered. Submit anyway?`)) {
            return;
        }
    }

    // Calculate time taken
    const timeTaken = Math.floor((Date.now() - startTime) / 1000);
    const username = getCurrentUsername();

    try {
        const result = await apiCall('/quiz/submit', 'POST', {
            quiz_id: quizId,
            username: username,
            answers: userAnswers,
            time_taken_seconds: timeTaken
        });

        // Save time spent to progress tracking
        if (documentId) {
            try {
                await apiCall('/progress/update', 'POST', {
                    username: username,
                    document_id: documentId,
                    time_spent_seconds: timeTaken
                });
            } catch (progressError) {
                console.error('Failed to update progress with time:', progressError);
                // Don't block quiz results if progress update fails
            }
        }

        showResults(result);
    } catch (error) {
        showAlert('Failed to submit quiz: ' + error.message, 'error');
    }
}

function showResults(result) {
    const container = document.getElementById('quizContainer');
    const resultsDiv = document.getElementById('quizResults');

    container.classList.add('hidden');
    resultsDiv.classList.remove('hidden');

    const passedClass = result.passed ? 'success' : 'warning';
    const passedMessage = result.passed ? 'Congratulations! You passed!' : 'Keep practicing!';

    resultsDiv.innerHTML = `
        <div class="result-summary">
            <div class="result-score">${result.score_percentage}</div>
            <div class="result-message ${passedClass}">${passedMessage}</div>
            <p class="text-muted">
                You scored ${result.correct} out of ${result.total} questions correctly
            </p>
        </div>

        <div class="result-details">
            <div class="result-detail">
                <div class="stat-value">${result.score_percentage}</div>
                <div class="stat-label">Score</div>
            </div>
            <div class="result-detail">
                <div class="stat-value">${result.correct}/${result.total}</div>
                <div class="stat-label">Correct Answers</div>
            </div>
            <div class="result-detail">
                <div class="stat-value">${Math.floor(result.time_taken_seconds / 60)}m ${result.time_taken_seconds % 60}s</div>
                <div class="stat-label">Time Taken</div>
            </div>
            <div class="result-detail">
                <div class="stat-value">${result.passed ? 'Yes' : 'No'}</div>
                <div class="stat-label">Passed</div>
            </div>
        </div>

        <div class="answer-review">
            <h3>Answer Review</h3>
            ${result.results.map(r => `
                <div class="answer-item ${r.is_correct ? 'correct' : 'incorrect'}">
                    <span class="answer-label ${r.is_correct ? 'correct' : 'incorrect'}">
                        ${r.is_correct ? '✓ Correct' : '✗ Incorrect'}
                    </span>
                    <h4>Question ${r.question_id}</h4>
                    <p><strong>${r.question}</strong></p>
                    <p>
                        <strong>Your Answer:</strong>
                        <span style="color: ${r.is_correct ? 'var(--success-color)' : 'var(--error-color)'}">
                            ${r.user_answer || 'Not answered'}
                        </span>
                    </p>
                    ${!r.is_correct ? `
                        <p>
                            <strong>Correct Answer:</strong>
                            <span style="color: var(--success-color)">${r.correct_answer}</span>
                        </p>
                    ` : ''}
                    ${r.explanation ? `
                        <p class="mt-2">
                            <strong>Explanation:</strong> ${r.explanation}
                        </p>
                    ` : ''}
                </div>
            `).join('')}
        </div>

        <div class="text-center mt-4">
            <a href="/progress${documentId ? '?document_id=' + documentId : ''}" class="btn btn-primary">View Progress</a>
            <a href="/documents" class="btn btn-secondary">Back to Documents</a>
        </div>
    `;
}
