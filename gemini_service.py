import os
import time
import json
import logging
import requests
from typing import Optional, Dict, Any, List
from dataclasses import dataclass

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@dataclass
class GeminiConfig:
    api_key: str
    model: str = "gemini-1.5-flash"
    base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    max_retries: int = 1
    timeout: int = 15
    max_input_length: int = 8000

class GeminiAPIError(Exception):
    """Custom exception for Gemini API errors"""
    pass

class GeminiService:
    def __init__(self, config: GeminiConfig):
        self.config = config
        self.session = requests.Session()
        self.session.headers.update({
            'Content-Type': 'application/json',
            'User-Agent': 'AI-Exam-App/1.0'
        })
        self._response_cache = {}
        self._cache_ttl = 3600
        
    @classmethod
    def from_env(cls) -> 'GeminiService':
        """Initialize from environment variables"""
        api_key = os.environ.get('GEMINI_API_KEY')
        if not api_key:
            raise GeminiAPIError("GEMINI_API_KEY environment variable is required")
        
        config = GeminiConfig(
            api_key=api_key,
            model=os.environ.get('GEMINI_MODEL', 'gemini-1.5-flash'),
            max_retries=int(os.environ.get('GEMINI_MAX_RETRIES', '1')),
            timeout=int(os.environ.get('GEMINI_TIMEOUT', '15'))
        )
        return cls(config)
    
    def _get_cache_key(self, text: str, context: str = '') -> str:
        """Generate cache key from text"""
        import hashlib
        key_text = f"{text}_{context}"
        return hashlib.md5(key_text.encode()).hexdigest()
    
    def _get_cached_response(self, cache_key: str) -> Optional[str]:
        """Get response from cache if available"""
        if cache_key in self._response_cache:
            cached_time, cached_value = self._response_cache[cache_key]
            if time.time() - cached_time < self._cache_ttl:
                logger.info(f"Cache hit for {cache_key}")
                return cached_value
            else:
                del self._response_cache[cache_key]
        return None
    
    def _cache_response(self, cache_key: str, response: str):
        """Cache response with timestamp"""
        self._response_cache[cache_key] = (time.time(), response)
    
    def _sanitize_input(self, text: str) -> str:
        """Sanitize and validate input text"""
        if not text or not isinstance(text, str):
            return ""
        
        # Remove control characters and normalize whitespace
        sanitized = ''.join(char for char in text if ord(char) >= 32 or char in '\n\t')
        sanitized = ' '.join(sanitized.split())
        
        # Truncate if too long for faster processing
        if len(sanitized) > self.config.max_input_length:
            sanitized = sanitized[:self.config.max_input_length] + "..."
            logger.info(f"Input truncated to {self.config.max_input_length} characters for faster processing")
        
        return sanitized
    
    def _make_request(self, prompt: str, temperature: float = 0.7, max_tokens: int = 1000) -> Dict[str, Any]:
        """Make request to Gemini API with retries"""
        url = f"{self.config.base_url}/models/{self.config.model}:generateContent"
        
        payload = {
            "contents": [{
                "parts": [{"text": prompt}]
            }],
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
                "topP": 0.95,
                "topK": 20,
                "responseMimeType": "text/plain"
            },
            "systemInstruction": {
                "parts": [{"text": "Respond directly without thinking. Output only the requested format."}]
            },
            "safetySettings": [
                {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_NONE"},
                {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_NONE"},
                {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_NONE"},
                {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_NONE"}
            ]
        }
        
        for attempt in range(self.config.max_retries):
            try:
                response = self.session.post(
                    url,
                    params={'key': self.config.api_key},
                    json=payload,
                    timeout=self.config.timeout
                )
                
                if response.status_code == 200:
                    json_response = response.json()
                    logger.info(f"API Response received: {json_response.get('candidates', [{}])[0].get('finishReason', 'unknown')}")
                    return json_response
                elif response.status_code == 429:
                    # Rate limit - minimal backoff for speed
                    wait_time = min((2 ** attempt), 1)  # Max 1 second
                    logger.warning(f"Rate limited, waiting {wait_time}s before retry {attempt + 1}")
                    time.sleep(wait_time)
                    continue
                elif response.status_code >= 500:
                    # Server error - minimal retry delay
                    wait_time = 0.5
                    logger.warning(f"Server error {response.status_code}, retrying in {wait_time}s")
                    time.sleep(wait_time)
                    continue
                else:
                    # Client error - don't retry
                    error_msg = f"API error {response.status_code}: {response.text}"
                    logger.error(error_msg)
                    raise GeminiAPIError(error_msg)
                    
            except requests.exceptions.Timeout:
                logger.warning(f"Request timeout on attempt {attempt + 1}")
                if attempt == self.config.max_retries - 1:
                    raise GeminiAPIError("Request timed out after all retries")
            except requests.exceptions.RequestException as e:
                logger.error(f"Request failed: {e}")
                if attempt == self.config.max_retries - 1:
                    raise GeminiAPIError(f"Request failed: {e}")
        
        raise GeminiAPIError("Max retries exceeded")
    
    def _extract_text(self, response: Dict[str, Any]) -> str:
        """Extract text from Gemini response"""
        try:
            candidates = response.get('candidates', [])
            if not candidates:
                raise GeminiAPIError("No candidates in response")
            
            candidate = candidates[0]
            finish_reason = candidate.get('finishReason', '')
            
            # Log the finish reason for debugging
            logger.info(f"Response finish reason: {finish_reason}")
            
            # Handle different finish reasons - but allow MAX_TOKENS if we have content
            if finish_reason in ['SAFETY', 'RECITATION', 'OTHER']:
                raise GeminiAPIError(f"Response blocked: {finish_reason}")
            
            content = candidate.get('content', {})
            if not content:
                logger.error(f"No content in candidate: {candidate}")
                raise GeminiAPIError("No content in response")
            
            parts = content.get('parts', [])
            
            # Handle MAX_TOKENS - check if we have any parts at all
            if not parts:
                if finish_reason == 'MAX_TOKENS':
                    logger.warning("Response hit MAX_TOKENS with no content parts - trying to extract from candidate")
                    # Try to get text from anywhere in the candidate
                    candidate_text = str(candidate)
                    if 'text' in candidate_text and len(candidate_text) > 50:
                        # Extract any text we can find
                        import re
                        text_matches = re.findall(r'"text":\s*"([^"]+)"', candidate_text)
                        if text_matches:
                            return text_matches[0].strip()
                raise GeminiAPIError("No parts in response")
            
            if not parts:
                logger.error(f"No parts in content: {content}")
                raise GeminiAPIError("No parts in response")
            
            text = parts[0].get('text', '')
            if not text:
                logger.error(f"Empty text in parts: {parts}")
                # Try alternative text extraction
                for part in parts:
                    if isinstance(part, dict) and 'text' in part and part['text']:
                        text = part['text']
                        break
                if not text:
                    raise GeminiAPIError("Empty text in response")
            
            # Accept MAX_TOKENS responses as valid if we have text
            if finish_reason == 'MAX_TOKENS':
                logger.info("Response reached MAX_TOKENS but content is valid")
            
            return text.strip()
            
        except GeminiAPIError:
            raise
        except Exception as e:
            logger.error(f"Failed to extract text: {e}")
            logger.error(f"Full response: {response}")
            raise GeminiAPIError(f"Response extraction failed: {e}")
    
    def generate_summary(self, text: str) -> str:
        """Generate summary using Gemini API"""
        sanitized_text = self._sanitize_input(text)
        if not sanitized_text:
            return "No content to summarize."
        
        cache_key = self._get_cache_key(sanitized_text, 'summary')
        cached_response = self._get_cached_response(cache_key)
        if cached_response:
            return cached_response
        
        # Truncate for faster processing
        if len(sanitized_text) > 2000:
            sanitized_text = sanitized_text[:2000] + "..."
        
        prompt = f"""Summarize in 4 bullets with •:

{sanitized_text}"""
        
        try:
            response = self._make_request(prompt, temperature=0.3, max_tokens=1000)
            summary = self._extract_text(response).strip()
            
            # Validate summary format
            if not summary or len(summary) < 20:
                raise GeminiAPIError("Summary too short or empty")
            
            # Parse and clean bullets
            bullets = self._parse_bullet_summary(summary)
            
            if len(bullets) < 3 or len(bullets) > 6:
                raise GeminiAPIError(f"Summary has {len(bullets)} bullets, need 3-6")
            
            result = '\n'.join(bullets)
            self._cache_response(cache_key, result)
            return result
            
        except GeminiAPIError as e:
            logger.warning(f"Gemini API failed for summary: {e}")
            raise
        except Exception as e:
            logger.error(f"Summary generation failed: {e}")
            raise GeminiAPIError(f"Summary generation failed: {e}")
    
    def _parse_bullet_summary(self, text: str) -> list:
        """Parse bullet points from summary, handling various formats and ensuring bullets"""
        bullets = []
        
        # Split by lines and also by periods if no line breaks
        lines = text.split('\n')
        if len(lines) == 1 and '.' in text:
            # If it's all one line, split by sentences
            lines = [s.strip() + '.' for s in text.split('.') if s.strip()]
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            # Skip meta text or instructions that might be in output
            if any(skip in line.lower() for skip in ['here', 'below', 'summary:', 'bullets:', 'original', 'rewrite', 'bullet', 'generate', 'format', 'output']):
                continue
            
            # Remove leading bullet markers/numbers and clean up
            content = line
            
            # Handle various bullet formats
            if content.startswith('•'):
                content = content[1:].strip()
            elif content.startswith('-'):
                content = content[1:].strip()
            elif content.startswith('*'):
                content = content[1:].strip()
            elif content and content[0].isdigit():
                # Handle numbered lists: "1.", "1)", "1:"
                match_idx = 1
                if match_idx < len(content) and content[match_idx] in '.):':
                    content = content[match_idx+1:].strip()
            
            # Clean up any remaining artifact markers
            content = content.lstrip('•-* ').rstrip('.')
            
            # Only add valid bullet content
            if content and len(content) >= 10 and len(content) <= 200:
                # Don't add duplicates
                if content not in [b.replace('• ', '') for b in bullets]:
                    bullets.append(f'• {content}')
        
        # If we don't have enough bullets, try to split longer content
        if len(bullets) < 3 and bullets:
            additional_bullets = []
            for bullet in bullets[:]:
                content = bullet.replace('• ', '')
                # Try to split long bullets by commas or semicolons
                if len(content) > 50 and (',' in content or ';' in content):
                    parts = content.replace(';', ',').split(',')
                    if len(parts) >= 2:
                        bullets.remove(bullet)
                        for part in parts[:2]:
                            part = part.strip()
                            if len(part) >= 10:
                                additional_bullets.append(f'• {part}')
            bullets.extend(additional_bullets)
        
        return bullets[:6]  # Limit to 6 bullets max
    
    def generate_academic_questions(self, topic: str, count: int = 5) -> List[Dict[str, Any]]:
        """Generate academic MCQ questions with exact count validation and safety loop"""
        sanitized_topic = self._sanitize_input(topic)
        if not sanitized_topic:
            return []
        
        count = max(1, min(count, 20))  # Allow up to 20 questions
        
        # Try up to 2 attempts to get exact count (faster)
        for attempt in range(2):
            prompt = self._create_exact_count_prompt(sanitized_topic, count, attempt)
            
            try:
                response = self._make_request(prompt, temperature=0.1, max_tokens=1200)
                result_text = self._extract_text(response)
                
                # Extract and validate JSON
                questions = self._extract_and_validate_json(result_text, sanitized_topic)
                
                # Check if we got the exact count
                if len(questions) == count:
                    logger.info(f"Generated exactly {count} questions on attempt {attempt + 1}")
                    return questions
                elif len(questions) > 0:
                    logger.warning(f"Got {len(questions)} questions instead of {count} on attempt {attempt + 1}")
                    
                    # SAFETY LOOP: Pad or trim to exact count
                    if len(questions) < count:
                        # Duplicate/rephrase existing questions to reach exact count
                        while len(questions) < count:
                            # Cycle through existing questions
                            source_idx = len(questions) % len(questions) if questions else 0
                            if questions and source_idx < len(questions):
                                q = questions[source_idx]
                                # Create a variation
                                variant = {
                                    'question': f"{q['question']} (variation)",
                                    'options': q['options'],
                                    'answer': q['answer']
                                }
                                questions.append(variant)
                            else:
                                break
                    
                    # Trim if over count
                    questions = questions[:count]
                    
                    if len(questions) == count:
                        logger.info(f"Padded questions to exactly {count} on attempt {attempt + 1}")
                        return questions
                else:
                    logger.warning(f"No valid questions generated on attempt {attempt + 1}")
                    
            except Exception as e:
                logger.error(f"Question generation attempt {attempt + 1} failed: {e}")
                
        # If all attempts failed, return empty list
        logger.error(f"Failed to generate {count} questions after 2 attempts")
        return []
    
    def generate_questions_from_text(self, text: str, count: int = 5) -> List[Dict[str, Any]]:
        """Generate MCQ questions from text with exact count validation and safety loop"""
        sanitized_text = self._sanitize_input(text)
        if not sanitized_text:
            return []
        
        count = max(1, min(count, 20))  # Allow up to 20 questions
        
        if len(sanitized_text) > 1500:
            sanitized_text = sanitized_text[:1500]
        
        # Try up to 2 attempts to get exact count (faster)
        for attempt in range(2):
            prompt = self._create_text_count_prompt(sanitized_text, count, attempt)
            
            try:
                response = self._make_request(prompt, temperature=0.05, max_tokens=1000)
                result_text = self._extract_text(response)
                
                # Extract and validate JSON
                questions = self._extract_and_validate_json(result_text)
                
                # Check if we got the exact count
                if len(questions) == count:
                    logger.info(f"Generated exactly {count} text questions on attempt {attempt + 1}")
                    return questions
                elif len(questions) > 0:
                    logger.warning(f"Got {len(questions)} text questions instead of {count} on attempt {attempt + 1}")
                    
                    # SAFETY LOOP: Pad or trim to exact count
                    if len(questions) < count:
                        # Duplicate/rephrase existing questions to reach exact count
                        while len(questions) < count:
                            # Cycle through existing questions
                            source_idx = len(questions) % len(questions) if questions else 0
                            if questions and source_idx < len(questions):
                                q = questions[source_idx]
                                # Create a variation
                                variant = {
                                    'question': f"{q['question']} (version {len(questions) // len(questions) + 1})",
                                    'options': q['options'],
                                    'answer': q['answer']
                                }
                                questions.append(variant)
                            else:
                                break
                    
                    # Trim if over count
                    questions = questions[:count]
                    
                    if len(questions) == count:
                        logger.info(f"Padded text questions to exactly {count} on attempt {attempt + 1}")
                        return questions
                else:
                    logger.warning(f"No valid text questions generated on attempt {attempt + 1}")
                    
            except Exception as e:
                logger.error(f"Text question generation attempt {attempt + 1} failed: {e}")
                
        # If all attempts failed, return empty list
        logger.error(f"Failed to generate {count} text questions after 2 attempts")
        return []
    
    def _create_exact_count_prompt(self, topic: str, count: int, attempt: int) -> str:
        """Create prompt with increasing emphasis on exact count"""
        if attempt == 0:
            return f"""You are an MCQ generator.

Generate EXACTLY {count} multiple-choice questions ONLY about {topic}.

STRICT REQUIREMENTS:
1. Produce EXACTLY {count} questions — not less, not more.
2. If you cannot produce {count} questions, REPHRASE existing ideas to fill the count.
3. Do NOT skip questions.
4. Do NOT stop early.
5. Do NOT say the topic is insufficient — ALWAYS generate the full count.
6. Output ONLY a valid JSON array (no markdown, no backticks, no explanation).
7. Each item must be:
   {{"question": "", "options": ["", "", "", ""], "answer_index": 0}}

Topic: {topic}

Return ONLY the JSON array with exactly {count} questions."""
        elif attempt == 1:
            return f"""You MUST generate exactly {count} MCQs about {topic}. Do not generate fewer or more than {count}.

MANDATORY RULES:
- Generate EXACTLY {count} questions (if unclear, generate more variations of the topic)
- Return ONLY a valid JSON array
- No markdown, no backticks, no explanations
- Each question must have: "question", "options" (array of 4), "answer_index" (0-3)
- Count the questions before responding to verify you have EXACTLY {count}

Return ONLY the JSON array with precisely {count} question objects."""
        else:
            return f"""CRITICAL: Generate exactly {count} MCQs about {topic}. Not fewer. Not more. EXACTLY {count}.

If you cannot create {count} unique questions, REPHRASE and RECOMBINE existing ideas to reach exactly {count}.

Rules:
1. Generate EXACTLY {count} questions - this is non-negotiable
2. Output ONLY JSON array (no markdown, no code blocks, no text)
3. Format: [{{"question":"","options":["","","",""],"answer_index":0}}...]
4. Count your questions before responding - verify exactly {count}
5. If you reach MAX_TOKENS, ensure you have at least {count} questions in output

You MUST return exactly {count} questions in JSON format."""
    
    def _create_text_count_prompt(self, text: str, count: int, attempt: int) -> str:
        """Create text-based prompt with increasing emphasis on exact count"""
        if attempt == 0:
            return f"""You are an MCQ generator.

Generate EXACTLY {count} multiple-choice questions ONLY from the text below.

STRICT REQUIREMENTS:
1. Produce EXACTLY {count} questions — not less, not more.
2. If you cannot produce {count} questions, REPHRASE text ideas to fill the count.
3. Do NOT skip questions.
4. Do NOT stop early.
5. Do NOT say the text is insufficient — ALWAYS generate the full count.
6. Output ONLY a valid JSON array (no markdown, no backticks, no explanation).
7. Each item must be:
   {{"question": "", "options": ["", "", "", ""], "answer_index": 0}}

Text:
{text}

Return ONLY the JSON array with exactly {count} questions."""
        elif attempt == 1:
            return f"""You MUST create exactly {count} questions from the provided text. Do not create fewer or more than {count}.

MANDATORY RULES:
- Generate EXACTLY {count} questions (rephrase text content if needed to reach count)
- Return ONLY a valid JSON array
- No markdown, no backticks, no explanations
- Each question must have: "question", "options" (array of 4), "answer_index" (0-3)
- Count the questions before responding to verify you have EXACTLY {count}

Text: {text}

Return ONLY the JSON array with precisely {count} question objects."""
        else:
            return f"""CRITICAL: Generate exactly {count} MCQs from the text. Not fewer. Not more. EXACTLY {count}.

If you cannot create {count} unique questions from the text, REPHRASE and RECOMBINE text ideas to reach exactly {count}.

Rules:
1. Generate EXACTLY {count} questions - this is non-negotiable
2. Output ONLY JSON array (no markdown, no code blocks, no text)
3. Format: [{{"question":"","options":["","","",""],"answer_index":0}}...]
4. Count your questions before responding - verify exactly {count}
5. If you reach MAX_TOKENS, ensure you have at least {count} questions in output

Text: {text}

You MUST return exactly {count} questions in JSON format."""
    
    def _extract_and_validate_json(self, result_text: str, topic: str = None) -> List[Dict[str, Any]]:
        """Extract JSON and validate questions"""
        result_text = result_text.strip()
        
        # Remove markdown code blocks
        if '```json' in result_text:
            result_text = result_text.split('```json')[1].split('```')[0].strip()
        elif '```' in result_text:
            parts = result_text.split('```')
            for part in parts:
                if '[' in part and ']' in part:
                    result_text = part.strip()
                    break
        
        # Find the main JSON array (not nested arrays)
        bracket_count = 0
        start_pos = -1
        end_pos = -1
        
        for i, char in enumerate(result_text):
            if char == '[':
                if bracket_count == 0:
                    start_pos = i
                bracket_count += 1
            elif char == ']':
                bracket_count -= 1
                if bracket_count == 0 and start_pos >= 0:
                    end_pos = i + 1
                    break
        
        if start_pos >= 0 and end_pos > start_pos:
            result_text = result_text[start_pos:end_pos]
        
        try:
            questions = json.loads(result_text)
            return self._validate_questions(questions, topic)
        except json.JSONDecodeError as e:
            logger.error(f"JSON parsing failed: {e}")
            return []
    
    def _validate_questions(self, questions: List[Dict], topic: str = None) -> List[Dict[str, Any]]:
        """Validate question format and quality"""
        if not isinstance(questions, list):
            return []
        
        validated = []
        
        for q in questions:
            # Check required fields
            if not isinstance(q, dict):
                continue
            if not all(key in q for key in ['question', 'options', 'answer_index']):
                continue
            
            question_text = str(q['question']).strip()
            options = q['options']
            answer_index = q['answer_index']
            
            # Basic validation
            if len(question_text) < 5:
                continue
            if not isinstance(options, list) or len(options) != 4:
                continue
            if not isinstance(answer_index, int) or answer_index < 0 or answer_index >= 4:
                continue
            
            # Clean options
            clean_options = []
            for opt in options:
                clean_opt = str(opt).strip()
                if len(clean_opt) > 0:
                    clean_options.append(clean_opt)
            
            if len(clean_options) != 4:
                continue
            
            # Check for unique options
            if len(set(opt.lower() for opt in clean_options)) != 4:
                continue
            
            # Format question
            formatted_question = {
                'question': question_text,
                'options': [f"{chr(65+i)}) {opt}" for i, opt in enumerate(clean_options)],
                'answer': f"{chr(65+answer_index)}) {clean_options[answer_index]}"
            }
            
            validated.append(formatted_question)
        
        return validated
    
    def generate_keywords(self, text: str, limit: int = 8) -> str:
        """Generate keywords using Gemini API"""
        sanitized_text = self._sanitize_input(text)
        if not sanitized_text:
            return ""
        
        cache_key = self._get_cache_key(sanitized_text, f'keywords_{limit}')
        cached_response = self._get_cached_response(cache_key)
        if cached_response:
            return cached_response
        
        # Truncate for faster processing
        if len(sanitized_text) > 1000:
            sanitized_text = sanitized_text[:1000] + "..."
        
        limit = max(5, min(limit, 10))  # Limit between 5-10
        
        prompt = f"""Extract {limit} keywords from: {sanitized_text}
Return comma-separated list only."""
        
        try:
            response = self._make_request(prompt, temperature=0.2, max_tokens=100)
            keywords = self._extract_text(response)
            
            # Clean up keywords
            keywords = keywords.replace('\n', ', ').replace('  ', ' ')
            keywords = ', '.join([kw.strip() for kw in keywords.split(',') if kw.strip()])
            
            self._cache_response(cache_key, keywords)
            return keywords
            
        except GeminiAPIError:
            raise
        except Exception as e:
            logger.error(f"Keyword generation failed: {e}")
            raise GeminiAPIError(f"Keyword generation failed: {e}")
    
    def generate_study_content(self, topic: str, action: str = 'study') -> str:
        """Generate fast, specific content using optimized Gemini API"""
        sanitized_topic = self._sanitize_input(topic)
        if not sanitized_topic:
            return ""
        
        cache_key = self._get_cache_key(sanitized_topic, action)
        cached_response = self._get_cached_response(cache_key)
        if cached_response:
            return cached_response
        
        if action == 'study':
            prompt = f"""Generate a clean, well-structured Study Guide for the topic: {sanitized_topic}.
Follow this exact format:

Definition – 2–3 lines

Key Concepts – bullet points

Important Methods / Principles – short explanations

Applications – 4–6 bullet points

Current Trends / Developments – bullet points

Tools / Technologies – bullet points

Summary – 3–4 lines

Keywords – single words only

Rules:
Keep language clear and simple
Avoid long paragraphs
Do NOT add extra sections
Output should look clean, structured, and neat"""
        
        elif action == 'summarize':
            prompt = f"""Summarize the given text into clean bullet points, with each bullet on a separate line and proper spacing.
Do not combine points.
Do not use semicolons or dots in between.
Format strictly like this:

First point

Second point

Third point

Topic: {sanitized_topic}"""
        
        elif action == 'questions':
            prompt = f"""Generate exactly 10 multiple-choice questions for the topic: {sanitized_topic}.

Each question must follow this exact format:

Q1. <question text>
A) <option A>
B) <option B>
C) <option C>
D) <option D>
Correct Answer: <A/B/C/D>

Q2. <question text>
A) <option A>
B) <option B>
C) <option C>
D) <option D>
Correct Answer: <A/B/C/D>

(Continue up to Q10)

Important rules:
- Do NOT add explanations.
- Do NOT add descriptions or intros.
- Do NOT change the format.
- Only provide the quiz in the above structure."""
        
        elif action == 'simplify':
            prompt = f"""Explain {sanitized_topic} in simple terms:

**In Simple Words**: What is {sanitized_topic}? (use everyday language)
**Easy Example**: Give a simple analogy or example
**Why Care**: Why should someone learn about this?
**Where Used**: Where do people use this in real life?

Use simple language, no jargon."""
        
        else:
            prompt = f"""Explain {sanitized_topic} with key points, applications, and benefits."""
        
        try:
            # Optimized token limits for faster responses
            max_tokens = 1500 if action == 'questions' else 1200
            response = self._make_request(prompt, temperature=0.1, max_tokens=max_tokens)
            content = self._extract_text(response)
            
            if not content or len(content.strip()) < 20:
                raise GeminiAPIError("Generated content too short")
            
            # Fast formatting
            if action == 'questions':
                formatted = self._format_quiz_content(content, sanitized_topic)
            else:
                formatted = self._format_study_content(content)
            
            self._cache_response(cache_key, formatted)
            return formatted
            
        except GeminiAPIError:
            raise
        except Exception as e:
            logger.error(f"Study content generation failed: {e}")
            raise GeminiAPIError(f"Study content generation failed: {e}")
    
    def _format_study_content(self, content: str) -> str:
        """Fast format study content with HTML"""
        lines = content.split('\n')
        formatted_lines = []
        
        for line in lines:
            line = line.strip()
            if not line:
                formatted_lines.append('<br>')
                continue
            
            # Format headings
            if line.startswith('**') and line.endswith('**'):
                heading = line.replace('**', '')
                formatted_lines.append(f'<h5 class="text-primary mt-3 mb-2"><i class="fas fa-chevron-right me-2"></i>{heading}</h5>')
            # Format bullet points - clean format
            elif line.startswith('• ') or line.startswith('- '):
                text = line[2:] if line.startswith(('• ', '- ')) else line
                formatted_lines.append(f'<div class="mb-3">{text}</div>')
            # Check if line looks like a bullet point without symbol
            elif len(line) < 100 and not line.endswith(':'):
                formatted_lines.append(f'<div class="mb-3">{line}</div>')
            # Regular paragraphs
            else:
                formatted_lines.append(f'<p class="mb-2">{line}</p>')
        
        return '\n'.join(formatted_lines)
    
    def _format_quiz_content(self, content: str, topic: str) -> str:
        """Format quiz questions as interactive HTML"""
        lines = [line.strip() for line in content.split('\n') if line.strip()]
        quiz_html = f'<div class="quiz-container"><h5><i class="fas fa-question-circle me-2"></i>Quiz: {topic}</h5>'
        
        current_question = None
        options = []
        correct_answer = None
        question_num = 0
        
        for line in lines:
            if line.startswith(('Q1.', 'Q2.', 'Q3.', 'Q4.', 'Q5.', 'Q6.', 'Q7.', 'Q8.', 'Q9.', 'Q10.')):
                # Save previous question
                if current_question and options:
                    question_num += 1
                    quiz_html += self._create_quiz_question(question_num, current_question, options, correct_answer)
                
                # Start new question
                current_question = line.split('.', 1)[1].strip() if '.' in line else line
                options = []
                correct_answer = None
            elif line.startswith(('A)', 'B)', 'C)', 'D)')):
                options.append(line)
            elif line.startswith('Correct Answer:'):
                correct_answer = line.split(':', 1)[1].strip()
        
        # Add last question
        if current_question and options:
            question_num += 1
            quiz_html += self._create_quiz_question(question_num, current_question, options, correct_answer)
        
        quiz_html += '</div>'
        return quiz_html
    
    def _create_quiz_question(self, num: int, question: str, options: list, correct: str) -> str:
        """Create interactive quiz question HTML"""
        html = f'''
        <div class="mb-4 p-3 border rounded quiz-question" data-correct="{correct}">
            <p class="fw-bold">{num}. {question}</p>
            <form class="quiz-form">
        '''
        
        for i, option in enumerate(options):
            option_id = f"q{num}_{chr(97+i)}"
            html += f'''
                <div class="form-check mb-2">
                    <input class="form-check-input" type="radio" name="q{num}" value="{option[0]}" id="{option_id}">
                    <label class="form-check-label" for="{option_id}">{option}</label>
                </div>
            '''
        
        html += f'''
                <button type="button" class="btn btn-primary btn-sm" onclick="checkAnswer(this, '{correct}')">Submit</button>
                <div class="quiz-result mt-2" style="display: none;"></div>
            </form>
        </div>
        <script>
        function checkAnswer(btn, correct) {{
            const form = btn.closest('.quiz-form');
            const selected = form.querySelector('input:checked');
            const result = form.querySelector('.quiz-result');
            
            if (!selected) {{
                alert('Please select an answer');
                return;
            }}
            
            const isCorrect = selected.value === correct;
            form.querySelectorAll('input').forEach(input => input.disabled = true);
            btn.disabled = true;
            
            result.style.display = 'block';
            result.innerHTML = isCorrect ? 
                '<div class="alert alert-success"><i class="fas fa-check me-2"></i>Correct!</div>' :
                '<div class="alert alert-danger"><i class="fas fa-times me-2"></i>Wrong! Correct answer: ' + correct + '</div>';
        }}
        </script>
        '''
        
        return html

# Global service instance
_gemini_service: Optional[GeminiService] = None

def get_gemini_service() -> GeminiService:
    """Get or create Gemini service instance"""
    global _gemini_service
    if _gemini_service is None:
        _gemini_service = GeminiService.from_env()
    return _gemini_service

def validate_gemini_config() -> bool:
    """Validate Gemini configuration at startup"""
    try:
        service = get_gemini_service()
        logger.info("Gemini API configuration validated successfully")
        return True
    except GeminiAPIError as e:
        logger.error(f"Gemini API configuration failed: {e}")
        return False