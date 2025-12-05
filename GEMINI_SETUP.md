# Gemini API Integration Setup

## Overview
This application uses Google's Gemini API for AI-powered content generation including:
- Text summarization
- Question generation from text/files
- Keyword extraction
- Study content creation

## Required Configuration

### 1. Get Gemini API Key
1. Go to [Google AI Studio](https://makersuite.google.com/app/apikey)
2. Create a new API key
3. Copy the API key (starts with `AIza...`)

### 2. Set Environment Variables
Create a `.env` file in the project root with:

```bash
# Required
GEMINI_API_KEY=your_actual_api_key_here

# Optional (optimized for speed)
GEMINI_MODEL=gemini-1.5-flash
GEMINI_MAX_RETRIES=2
GEMINI_TIMEOUT=15
```

## Performance Optimizations

The integration is optimized for fast responses:

- **Model**: Uses `gemini-1.5-flash` (faster than `gemini-pro`)
- **Timeouts**: 15-second timeout prevents long waits
- **Input Limits**: Text truncated to 1500-2000 chars for speed
- **Token Limits**: Reduced output tokens for faster generation
- **Retries**: Max 2 retries with shorter backoff
- **Fallbacks**: Ollama and template-based fallbacks for reliability

### Expected Response Times
- **Keywords**: 2-5 seconds
- **Summary**: 3-8 seconds  
- **Questions**: 5-15 seconds
- **Study Content**: 5-12 seconds

### 3. Verify Setup
Run the test script to validate configuration:

```bash
python test_gemini_integration.py
```

## API Endpoints

### Health Check
```
GET /api/health
```
Returns service status including Gemini API availability.

### Generate Questions
```
POST /api/generate
Content-Type: application/json

{
  "mode": "text",
  "text": "Your content here",
  "count": 5,
  "type": "mcq"
}
```

### Summarize Text
```
POST /api/summarize
Content-Type: application/json

{
  "text": "Your content here"
}
```

### Extract Keywords
```
POST /api/keywords
Content-Type: application/json

{
  "text": "Your content here"
}
```

## Error Handling

The integration includes:
- ✅ Exponential backoff for rate limits
- ✅ Automatic retries for transient errors
- ✅ Fallback to template content when API fails
- ✅ Input sanitization and validation
- ✅ Secure API key handling (server-side only)

## Rate Limits & Quotas

Gemini API has usage limits:
- Free tier: 15 requests per minute
- Paid tier: Higher limits available

The application automatically handles rate limiting with exponential backoff.

## Security

- ✅ API keys stored server-side only
- ✅ No API keys exposed to frontend
- ✅ Input sanitization prevents injection
- ✅ HTTPS used for all API calls
- ✅ API keys masked in logs

## Troubleshooting

### Common Issues

1. **"Gemini API not configured"**
   - Check GEMINI_API_KEY is set correctly
   - Verify API key is valid and active

2. **"Rate limit exceeded"**
   - Wait for rate limit reset
   - Consider upgrading to paid tier

3. **"Request timeout" or slow responses**
   - Reduce input text length (< 1500 characters)
   - Reduce question count (≤ 5 questions)
   - Check internet connection
   - Try again - first request may be slower

4. **"Temporary issue with AI service"**
   - API is overloaded, fallback system activated
   - Try again in a few moments
   - Reduce request complexity

### Speed Optimization Tips

- Keep input text under 1500 characters
- Request 5 or fewer questions at a time
- Use shorter, focused content for better results
- First request may be slower (cold start)

### Debug Mode
Set environment variable for detailed logging:
```bash
GEMINI_DEBUG=true
```

## Monitoring

Monitor API usage and errors via:
- Health check endpoint: `/api/health`
- Application logs
- Google Cloud Console (for API usage)

## Fallback Behavior

When Gemini API is unavailable:
1. Ollama (if configured) as secondary AI
2. Template-based content generation
3. Graceful error messages to users

This ensures the application remains functional even when AI services are down.