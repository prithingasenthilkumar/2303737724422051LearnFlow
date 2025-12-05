import os
import requests
import json

def call_gemini_simple(prompt, max_tokens=1000):
    """Simple Gemini API call that works"""
    api_key = os.environ.get('GEMINI_API_KEY')
    if not api_key:
        return None
    
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
    
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.3,
            "maxOutputTokens": max_tokens,
            "topP": 0.8,
            "topK": 40
        }
    }
    
    try:
        response = requests.post(
            url,
            params={'key': api_key},
            json=payload,
            timeout=15
        )
        
        if response.status_code == 200:
            data = response.json()
            candidates = data.get('candidates', [])
            if candidates:
                content = candidates[0].get('content', {})
                parts = content.get('parts', [])
                if parts:
                    return parts[0].get('text', '').strip()
        
        return None
    except Exception as e:
        print(f"Gemini API error: {e}")
        return None

def generate_study_content_simple(topic, action='study'):
    """Generate study content using simple Gemini call"""
    
    if action == 'study':
        prompt = f"Create a study guide for {topic}. Include definition, key concepts, applications, and benefits. Be specific and detailed."
    elif action == 'questions':
        prompt = f"Create 3 multiple choice questions about {topic}. Format: Q1: question? A) option B) option C) option D) option. Answer: A"
    elif action == 'summarize':
        prompt = f"Summarize {topic} in 4 bullet points. Start each with •"
    elif action == 'simplify':
        prompt = f"Explain {topic} in simple terms for beginners. Use everyday language."
    else:
        prompt = f"Explain {topic} with key points and applications."
    
    result = call_gemini_simple(prompt, 800)
    
    if result:
        # Format with basic HTML
        if action == 'study':
            return f"<h5>Study Guide: {topic}</h5><div>{result.replace(chr(10), '<br>')}</div>"
        elif action == 'questions':
            return f"<h5>Quiz: {topic}</h5><div>{result.replace(chr(10), '<br>')}</div>"
        elif action == 'summarize':
            lines = result.split('\n')
            formatted = '<ul>'
            for line in lines:
                if line.strip():
                    formatted += f'<li>{line.strip()}</li>'
            formatted += '</ul>'
            return formatted
        else:
            return f"<div>{result.replace(chr(10), '<br>')}</div>"
    
    return f"<div>Unable to generate content for {topic}. Please try again.</div>"