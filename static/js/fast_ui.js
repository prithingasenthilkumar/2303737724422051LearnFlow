/**
 * Fast UI optimizations for instant question generation
 */

// Performance monitoring
let performanceMetrics = {
    requestStart: 0,
    requestEnd: 0,
    renderStart: 0,
    renderEnd: 0
};

// Fast loading indicators
function showFastLoader(message = 'Generating questions...') {
    const loader = document.getElementById('loadingIndicator');
    if (loader) {
        loader.innerHTML = `
            <div class="d-flex align-items-center">
                <div class="spinner-border spinner-border-sm text-primary me-2" role="status">
                    <span class="visually-hidden">Loading...</span>
                </div>
                <span class="text-primary fw-bold">${message}</span>
                <span class="ms-2 text-muted" id="timer">0s</span>
            </div>
        `;
        loader.style.display = 'block';
        
        // Start timer
        performanceMetrics.requestStart = Date.now();
        startTimer();
    }
}

function hideFastLoader() {
    const loader = document.getElementById('loadingIndicator');
    if (loader) {
        loader.style.display = 'none';
        performanceMetrics.requestEnd = Date.now();
        
        const elapsed = (performanceMetrics.requestEnd - performanceMetrics.requestStart) / 1000;
        console.log(`[PERF] Request completed in ${elapsed.toFixed(2)}s`);
    }
}

function startTimer() {
    const timerElement = document.getElementById('timer');
    if (!timerElement) return;
    
    const updateTimer = () => {
        if (performanceMetrics.requestStart && !performanceMetrics.requestEnd) {
            const elapsed = (Date.now() - performanceMetrics.requestStart) / 1000;
            timerElement.textContent = `${elapsed.toFixed(1)}s`;
            setTimeout(updateTimer, 100);
        }
    };
    
    setTimeout(updateTimer, 100);
}

// Fast question rendering
function renderQuestionsInstantly(questions) {
    performanceMetrics.renderStart = Date.now();
    
    const container = document.getElementById('questionsContainer');
    if (!container) return;
    
    // Use document fragment for faster DOM manipulation
    const fragment = document.createDocumentFragment();
    
    questions.forEach((question, index) => {
        const questionElement = createQuestionElement(question, index + 1);
        fragment.appendChild(questionElement);
    });
    
    // Single DOM update
    container.innerHTML = '';
    container.appendChild(fragment);
    
    performanceMetrics.renderEnd = Date.now();
    const renderTime = (performanceMetrics.renderEnd - performanceMetrics.renderStart) / 1000;
    console.log(`[PERF] Rendered ${questions.length} questions in ${renderTime.toFixed(3)}s`);
    
    // Add animations after render
    setTimeout(() => {
        container.querySelectorAll('.question-card').forEach((card, index) => {
            setTimeout(() => {
                card.classList.add('fade-in');
            }, index * 50);
        });
    }, 10);
}

function createQuestionElement(question, number) {
    const div = document.createElement('div');
    div.className = 'question-card mb-4 p-4 border rounded shadow-sm';
    div.style.opacity = '0';
    div.style.transform = 'translateY(20px)';
    div.style.transition = 'all 0.3s ease';
    
    const options = Array.isArray(question.options) ? question.options : [];
    const optionsHtml = options.map(option => `
        <div class="form-check mb-2">
            <input class="form-check-input" type="radio" name="q${number}" value="${option}" id="q${number}_${option.charAt(0)}">
            <label class="form-check-label" for="q${number}_${option.charAt(0)}">${option}</label>
        </div>
    `).join('');
    
    div.innerHTML = `
        <div class="d-flex justify-content-between align-items-start mb-3">
            <h6 class="text-primary mb-0">Question ${number}</h6>
            <span class="badge bg-light text-dark">MCQ</span>
        </div>
        <p class="fw-bold mb-3">${question.question}</p>
        <div class="options-container">
            ${optionsHtml}
        </div>
        <div class="mt-3">
            <button type="button" class="btn btn-outline-success btn-sm me-2" onclick="showAnswer(this, '${question.answer}')">
                <i class="fas fa-eye me-1"></i>Show Answer
            </button>
            <button type="button" class="btn btn-outline-primary btn-sm" onclick="checkAnswer(this, '${question.answer}')">
                <i class="fas fa-check me-1"></i>Check Answer
            </button>
        </div>
        <div class="answer-feedback mt-2" style="display: none;"></div>
    `;
    
    return div;
}

// Fast form submission with optimizations
function submitQuestionForm(event) {
    event.preventDefault();
    
    const form = event.target;
    const formData = new FormData(form);
    
    // Show fast loader
    showFastLoader('Generating questions...');
    
    // Disable form to prevent double submission
    const submitBtn = form.querySelector('button[type="submit"]');
    const originalText = submitBtn.innerHTML;
    submitBtn.disabled = true;
    submitBtn.innerHTML = '<span class="spinner-border spinner-border-sm me-2"></span>Generating...';
    
    // Prepare optimized request
    const requestData = {
        mode: formData.get('mode'),
        topic: formData.get('topic'),
        text: formData.get('text'),
        count: parseInt(formData.get('count')) || 5,
        type: 'mcq',
        difficulty: 'medium'
    };
    
    // Fast fetch with timeout
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 15000); // 15 second timeout
    
    fetch('/api/generate', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify(requestData),
        signal: controller.signal
    })
    .then(response => {
        clearTimeout(timeoutId);
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}: ${response.statusText}`);
        }
        return response.json();
    })
    .then(data => {
        hideFastLoader();
        
        if (data.error) {
            console.error('API error:', data.error);
        } else if (data.questions && data.questions.length > 0) {
            renderQuestionsInstantly(data.questions);
            showSuccess(`Generated ${data.questions.length} questions successfully!`);
            
            // Scroll to results
            setTimeout(() => {
                document.getElementById('questionsContainer').scrollIntoView({ 
                    behavior: 'smooth',
                    block: 'start'
                });
            }, 300);
        }
    })
    .catch(error => {
        clearTimeout(timeoutId);
        hideFastLoader();
        
        if (error.name === 'AbortError') {
            console.warn('Request timed out:', error);
        } else {
            console.error('Generation error:', error);
        }
    })
    .finally(() => {
        // Re-enable form
        submitBtn.disabled = false;
        submitBtn.innerHTML = originalText;
    });
}

// Fast feedback functions
function showSuccess(message) {
    showToast(message, 'success');
}

function showError(message) {
    showToast(message, 'error');
}

function showToast(message, type = 'info') {
    const toast = document.createElement('div');
    toast.className = `toast-notification toast-${type}`;
    toast.innerHTML = `
        <div class="d-flex align-items-center">
            <i class="fas fa-${type === 'success' ? 'check-circle' : type === 'error' ? 'exclamation-circle' : 'info-circle'} me-2"></i>
            <span>${message}</span>
            <button type="button" class="btn-close ms-auto" onclick="this.parentElement.parentElement.remove()"></button>
        </div>
    `;
    
    // Add styles
    toast.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        z-index: 1050;
        background: ${type === 'success' ? '#d4edda' : type === 'error' ? '#f8d7da' : '#d1ecf1'};
        color: ${type === 'success' ? '#155724' : type === 'error' ? '#721c24' : '#0c5460'};
        border: 1px solid ${type === 'success' ? '#c3e6cb' : type === 'error' ? '#f5c6cb' : '#bee5eb'};
        border-radius: 0.375rem;
        padding: 0.75rem 1rem;
        min-width: 300px;
        box-shadow: 0 0.5rem 1rem rgba(0, 0, 0, 0.15);
        animation: slideInRight 0.3s ease;
    `;
    
    document.body.appendChild(toast);
    
    // Auto remove after 5 seconds
    setTimeout(() => {
        if (toast.parentElement) {
            toast.style.animation = 'slideOutRight 0.3s ease';
            setTimeout(() => toast.remove(), 300);
        }
    }, 5000);
}

// Question interaction functions
function showAnswer(button, correctAnswer) {
    const feedback = button.closest('.question-card').querySelector('.answer-feedback');
    feedback.style.display = 'block';
    feedback.innerHTML = `
        <div class="alert alert-info mb-0">
            <i class="fas fa-lightbulb me-2"></i>
            <strong>Correct Answer:</strong> ${correctAnswer}
        </div>
    `;
    button.disabled = true;
}

function checkAnswer(button, correctAnswer) {
    const questionCard = button.closest('.question-card');
    const selectedOption = questionCard.querySelector('input[type="radio"]:checked');
    const feedback = questionCard.querySelector('.answer-feedback');
    
    if (!selectedOption) {
        showToast('Please select an answer first!', 'error');
        return;
    }
    
    const isCorrect = selectedOption.value === correctAnswer;
    
    feedback.style.display = 'block';
    feedback.innerHTML = `
        <div class="alert alert-${isCorrect ? 'success' : 'danger'} mb-0">
            <i class="fas fa-${isCorrect ? 'check-circle' : 'times-circle'} me-2"></i>
            <strong>${isCorrect ? 'Correct!' : 'Incorrect!'}</strong>
            ${!isCorrect ? ` The correct answer is: ${correctAnswer}` : ''}
        </div>
    `;
    
    // Disable all options
    questionCard.querySelectorAll('input[type="radio"]').forEach(input => {
        input.disabled = true;
    });
    
    button.disabled = true;
}

// Add CSS animations
const style = document.createElement('style');
style.textContent = `
    @keyframes slideInRight {
        from { transform: translateX(100%); opacity: 0; }
        to { transform: translateX(0); opacity: 1; }
    }
    
    @keyframes slideOutRight {
        from { transform: translateX(0); opacity: 1; }
        to { transform: translateX(100%); opacity: 0; }
    }
    
    .fade-in {
        opacity: 1 !important;
        transform: translateY(0) !important;
    }
    
    .question-card {
        transition: all 0.3s ease;
    }
    
    .question-card:hover {
        transform: translateY(-2px);
        box-shadow: 0 0.5rem 1rem rgba(0, 0, 0, 0.15) !important;
    }
`;
document.head.appendChild(style);

// Initialize fast UI when DOM is ready
document.addEventListener('DOMContentLoaded', function() {
    // Attach form submission handler
    const questionForm = document.getElementById('questionForm');
    if (questionForm) {
        questionForm.addEventListener('submit', submitQuestionForm);
    }
    
    console.log('[FAST UI] Initialized successfully');
});