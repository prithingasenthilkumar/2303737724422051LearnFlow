#!/usr/bin/env python3
"""
Debug Gemini response format
"""

import os
import json
from dotenv import load_dotenv

load_dotenv()

def debug_response():
    try:
        from gemini_service import GeminiService
        
        service = GeminiService.from_env()
        
        prompt = """Generate 1 question about Python.
Return JSON: [{"question":"What is Python?","options":["A","B","C","D"],"answer_index":0}]"""
        
        response = service._make_request(prompt, temperature=0.1, max_tokens=500)
        
        print("Full response structure:")
        print(json.dumps(response, indent=2))
        
        # Check candidates
        candidates = response.get('candidates', [])
        print(f"\nCandidates count: {len(candidates)}")
        
        if candidates:
            candidate = candidates[0]
            print(f"First candidate: {json.dumps(candidate, indent=2)}")
            
            content = candidate.get('content', {})
            print(f"Content: {json.dumps(content, indent=2)}")
            
            parts = content.get('parts', [])
            print(f"Parts count: {len(parts)}")
            
            if parts:
                text = parts[0].get('text', '')
                print(f"Text: {repr(text)}")
        
    except Exception as e:
        print(f"Debug failed: {e}")

if __name__ == "__main__":
    debug_response()