#!/usr/bin/env python3
"""Debug Gemini API response structure"""

import sys
sys.path.insert(0, '.')

from gemini_service import GeminiService
import json
from dotenv import load_dotenv

load_dotenv()

def debug_gemini_response():
    print("Debugging Gemini API Response...")
    print("=" * 60)
    
    test_text = "Cloud computing allows users to access computing resources over the internet."
    
    try:
        service = GeminiService.from_env()
        
        # Make a direct request to see the raw response
        prompt = f"""Summarize into 4 bullet points starting with •:

{test_text}

Output format:
• Point 1
• Point 2
• Point 3
• Point 4"""
        
        print(f"Prompt: {prompt}")
        print("\n" + "=" * 60)
        
        response = service._make_request(prompt, temperature=0.3, max_tokens=200)
        
        print("Raw API Response:")
        print(json.dumps(response, indent=2))
        
        print("\n" + "=" * 60)
        
        # Try to extract text
        try:
            text = service._extract_text(response)
            print(f"Extracted Text: {text}")
        except Exception as e:
            print(f"Text extraction failed: {e}")
            
            # Manual extraction attempt
            candidates = response.get('candidates', [])
            if candidates:
                candidate = candidates[0]
                print(f"Candidate structure: {json.dumps(candidate, indent=2)}")
        
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == '__main__':
    debug_gemini_response()