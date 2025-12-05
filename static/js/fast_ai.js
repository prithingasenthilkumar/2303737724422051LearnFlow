/**
 * Fast AI Integration with Loading States
 * Optimized for quick responses and better UX
 */

// Global loading state management
let activeRequests = new Set();

function showLoading(elementId, message = 'Generating...') {
    const element = document.getElementById(elementId);
    if (element) {
        element.innerHTML = `
            <div class="text-center p-4">
                <div class="spinner-border text-primary mb-3" role="status">
                    <span class="visually-hidden">Loading...</span>
                </div>
                <p class="text-muted">${message}</p>
                <small class="text-muted">This usually takes 5-15 seconds</small>
            </div>
        `;
    }
}

function hideLoading(elementId) {
    // Loading will be replaced by actual content
}

// Fast question generation with timeout
async function generateQuestionsfast(formData, resultElementId) {
    const requestId = Date.now();
    activeRequests.add(requestId);
    
    showLoading(resultElementId, 'Generating questions...');
    
    try {
        // Set a client-side timeout of 20 seconds
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 20000);
        
        const response = await fetch('/api/generate', {
            method: 'POST',
            body: formData,
            signal: controller.signal
        });
        
        clearTimeout(timeoutId);
        
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}: ${response.statusText}`);
        }
        
        const data = await response.json();
        
        if (data.error) {
            throw new Error(data.error);
        }
        
        displayQuestions(data.questions, resultElementId);
        
    } catch (error) {
        console.error('Question generation error:', error);
        if (error.name === 'AbortError') {
            console.warn('Request timed out.');
        }
    } finally {
        activeRequests.delete(requestId);
    }
}

// Fast summarization
async function summarizeTextFast(text, resultElementId) {
    showLoading(resultElementId, 'Creating summary...');
    
    try {
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 15000);
        
        const response = await fetch('/api/summarize', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text: text }),
            signal: controller.signal
        });
        
        clearTimeout(timeoutId);
        
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }
        
        const data = await response.json();
        
        document.getElementById(resultElementId).innerHTML = `
            <div class="card">
                <div class="card-header">
                    <h5><i class="fas fa-file-text me-2"></i>Summary</h5>
                </div>
                <div class="card-body">
                    <div class="summary-content">${data.summary}</div>
                </div>
            </div>
        `;
        
    } catch (error) {
        console.error('Summarization error:', error);
        
        let errorMessage = 'Failed to create summary. ';
        if (error.name === 'AbortError') {
            errorMessage += 'Request timed out. Please try with shorter text.';
        } else {
            errorMessage += 'Please try again.';
        }
        
        document.getElementById(resultElementId).innerHTML = `
            <div class="alert alert-warning">
                <i class="fas fa-exclamation-triangle me-2"></i>
                ${errorMessage}
            </div>
        `;
    }
}

// Fast keyword extraction
async function extractKeywordsFast(text, resultElementId) {
    showLoading(resultElementId, 'Extracting keywords...');
    
    try {
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 10000);
        
        const response = await fetch('/api/keywords', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text: text }),
            signal: controller.signal
        });
        
        clearTimeout(timeoutId);
        
        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }
        
        const data = await response.json();
        
        const keywords = data.keywords.split(',').map(k => k.trim()).filter(k => k);
        
        document.getElementById(resultElementId).innerHTML = `
            <div class="card">
                <div class="card-header">
                    <h5><i class="fas fa-tags me-2"></i>Keywords</h5>
                </div>
                <div class="card-body">
                    <div class="keywords-container">
                        ${keywords.map(keyword => 
                            `<span class="badge bg-primary me-2 mb-2">${keyword}</span>`
                        ).join('')}
                    </div>
                </div>
            </div>
        `;
        
    } catch (error) {
        console.error('Keyword extraction error:', error);
        
        document.getElementById(resultElementId).innerHTML = `
            <div class="alert alert-warning">
                <i class="fas fa-exclamation-triangle me-2"></i>
                Failed to extract keywords. Please try again.
            </div>
        `;
    }
}

// Display questions with better formatting
function displayQuestions(questions, elementId) {
    if (!questions || questions.length === 0) {
        document.getElementById(elementId).innerHTML = `
            <div class="alert alert-info">
                <i class="fas fa-info-circle me-2"></i>
                No questions were generated. Please try with different content.
            </div>
        `;
        return;
    }
    
    let html = `
        <div class="card">
            <div class="card-header d-flex justify-content-between align-items-center">
                <h5><i class="fas fa-question-circle me-2"></i>Generated Questions (${questions.length})</h5>
                <button class="btn btn-outline-primary btn-sm" onclick="downloadQuestions()">
                    <i class="fas fa-download me-1"></i>Download
                </button>
            </div>
            <div class="card-body">
    `;
    
    questions.forEach((q, index) => {
        html += `
            <div class="question-item mb-4 p-3 border rounded">
                <h6 class="text-primary">Question ${index + 1}</h6>
                <p class="fw-bold">${q.question}</p>
                <div class="options">
                    ${q.options ? q.options.map(option => 
                        `<div class="form-check">
                            <input class="form-check-input" type="radio" name="q${index}" value="${option}" disabled>
                            <label class="form-check-label">${option}</label>
                        </div>`
                    ).join('') : ''}
                </div>
                ${q.answer ? `<div class="mt-2"><strong>Answer:</strong> <span class="text-success">${q.answer}</span></div>` : ''}
            </div>
        `;
    });
    
    html += `
            </div>
        </div>
    `;
    
    document.getElementById(elementId).innerHTML = html;
}

// Download questions as text file
function downloadQuestions() {
    // Implementation for downloading questions
    console.log('Download questions functionality');
}

// Cancel active requests on page unload
window.addEventListener('beforeunload', () => {
    activeRequests.forEach(requestId => {
        // Requests will be automatically cancelled by browser
    });
});

// Export functions for global use
window.generateQuestionsfast = generateQuestionsfast;
window.summarizeTextFast = summarizeTextFast;
window.extractKeywordsFast = extractKeywordsFast;