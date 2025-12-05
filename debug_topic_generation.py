#!/usr/bin/env python3
"""
Debug topic generation
"""

import os
from dotenv import load_dotenv

load_dotenv()

def debug_topic_generation():
    try:
        from gemini_service import GeminiService
        
        service = GeminiService.from_env()
        
        # Test with a simple prompt
        prompt = """Generate 2 questions about Python Programming.

Return only JSON array:
[{"question":"What is Python?","options":["A","B","C","D"],"answer_index":0}]

No explanations."""
        
        response = service._make_request(prompt, temperature=0.1, max_tokens=500)
        result_text = service._extract_text(response)
        
        print("Raw response:")
        print(repr(result_text))
        print("\nFormatted response:")
        print(result_text)
        
        # Try to extract JSON
        result_text = result_text.strip()
        start = result_text.find('[')
        end = result_text.rfind(']') + 1
        if start >= 0 and end > start:
            json_part = result_text[start:end]
            print(f"\nExtracted JSON:")
            print(repr(json_part))
            
            import json
            try:
                questions = json.loads(json_part)
                print(f"\nParsed successfully: {len(questions)} questions")
                for i, q in enumerate(questions):
                    print(f"Q{i+1}: {q}")
            except json.JSONDecodeError as e:
                print(f"\nJSON parse error: {e}")
        
    except Exception as e:
        print(f"Debug failed: {e}")

if __name__ == "__main__":
    debug_topic_generation()