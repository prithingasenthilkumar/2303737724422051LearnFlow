#!/usr/bin/env python3
"""
Test only topic generation
"""

import os
import json
from dotenv import load_dotenv

load_dotenv()

def test_topic_generation():
    try:
        from gemini_service import GeminiService
        
        service = GeminiService.from_env()
        
        # Use the exact same method as in the service
        topic = "Python Programming"
        count = 2
        
        prompt = f"""Generate {count} multiple-choice questions about {topic}.

Return only valid JSON array. No explanations, no markdown, no extra text.

Format:
[{{"question":"What is...","options":["A","B","C","D"],"answer_index":0}}]

Rules:
- Questions about {topic} only
- 4 different options each
- One correct answer (0-3)
- Test real knowledge"""
        
        print("Sending prompt:")
        print(prompt)
        print("\n" + "="*50)
        
        response = service._make_request(prompt, temperature=0.1, max_tokens=1000)
        result_text = service._extract_text(response)
        
        print("Raw response:")
        print(repr(result_text))
        print("\nFormatted response:")
        print(result_text)
        
        # Apply the same cleaning logic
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
        
        # Find JSON array boundaries
        start = result_text.find('[')
        end = result_text.rfind(']') + 1
        if start >= 0 and end > start:
            result_text = result_text[start:end]
        
        print(f"\nCleaned JSON:")
        print(repr(result_text))
        
        try:
            questions = json.loads(result_text)
            print(f"\nSuccess! Parsed {len(questions)} questions:")
            for i, q in enumerate(questions, 1):
                print(f"Q{i}: {q}")
        except json.JSONDecodeError as e:
            print(f"\nJSON Error: {e}")
            print(f"Error at position {e.pos}")
            if e.pos < len(result_text):
                print(f"Character at error: {repr(result_text[e.pos])}")
        
    except Exception as e:
        print(f"Test failed: {e}")

if __name__ == "__main__":
    test_topic_generation()