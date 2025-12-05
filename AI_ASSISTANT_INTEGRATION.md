# AI Assistant Integration with Gemini API

## Overview
The AI Assistant feature is now integrated exclusively with Google's Gemini API for high-quality, intelligent content generation.

## Configuration

### Environment Variables
```bash
# Required for AI Assistant
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
GEMINI_MAX_RETRIES=2
GEMINI_TIMEOUT=20

# AI Assistant specific settings
AI_ASSISTANT_USE_GEMINI_ONLY=true
AI_ASSISTANT_DISABLE_OLLAMA=true

# Ollama disabled for AI Assistant
ENABLE_OLLAMA=false
```

## Features

### AI Assistant (Gemini API Only)
- **Study Content Generation**: Comprehensive study guides with definitions, concepts, applications
- **Content Summarization**: Bullet-point summaries of topics
- **Interactive Quizzes**: AI-generated quiz questions with explanations
- **Simplified Explanations**: Complex topics explained in simple terms

### Question Generation (Gemini + Ollama Fallback)
- Primary: Gemini API for high-quality academic questions
- Fallback: Ollama for local generation when Gemini is unavailable
- Template-based: Basic questions when both AI services are unavailable

## API Endpoints

### `/api/study-assistant` (POST)
**Purpose**: Generate AI-powered study content using Gemini API only

**Request Body**:
```json
{
    "topic": "machine learning",
    "action": "study"  // Options: "study", "summarize", "questions", "simplify"
}
```

**Response**:
```json
{
    "content": "<formatted_html_content>"
}
```

**Error Responses**:
- `503`: Gemini API not available
- `400`: Invalid request or insufficient content
- `500`: Unexpected error

## Integration Details

### Gemini Service (`gemini_service.py`)
- **Direct API Integration**: Uses Google's Generative AI REST API
- **Optimized Prompts**: Specialized prompts for different content types
- **Error Handling**: Comprehensive error handling with specific error messages
- **Response Validation**: Validates and formats AI responses
- **Rate Limiting**: Handles API rate limits with exponential backoff

### Key Functions
1. `generate_study_content()`: Main content generation
2. `generate_academic_questions()`: MCQ question generation
3. `generate_summary()`: Text summarization
4. `generate_keywords()`: Keyword extraction

## Quality Assurance

### Content Validation
- Minimum content length requirements
- Format validation for questions and options
- HTML sanitization for safe display

### Error Handling
- Graceful degradation when API is unavailable
- Clear error messages for users
- Logging for debugging and monitoring

## Testing

Run the test script to verify integration:
```bash
python test_ai_assistant.py
```

This tests:
1. Direct Gemini API connectivity
2. AI Assistant endpoint functionality
3. Content generation quality

## Benefits of Gemini-Only Integration

1. **Consistent Quality**: All AI Assistant content uses the same high-quality model
2. **Reliability**: No fallback confusion - either works with Gemini or shows clear error
3. **Performance**: Optimized specifically for Gemini API capabilities
4. **Maintainability**: Single AI service to maintain and monitor

## Monitoring

Check AI Assistant status:
- Health endpoint: `/api/health`
- Logs show Gemini API usage and errors
- User-friendly error messages when service is unavailable

## Future Enhancements

1. **Caching**: Cache frequently requested topics
2. **Personalization**: User-specific content preferences
3. **Multi-language**: Support for multiple languages
4. **Advanced Features**: Code generation, diagram creation, etc.