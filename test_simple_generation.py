#!/usr/bin/env python3
"""
Simple test for question generation
"""

import os
from dotenv import load_dotenv

load_dotenv()

def test_simple_generation():
    """Test basic question generation"""
    try:
        from gemini_service import GeminiService
        
        service = GeminiService.from_env()
        
        # Test topic-based generation
        print("Testing topic: Python Programming")
        questions = service.generate_academic_questions("Python Programming", 3)
        
        print(f"Generated {len(questions)} questions:")
        for i, q in enumerate(questions, 1):
            print(f"\nQ{i}: {q.get('question', 'N/A')}")
            print(f"Options: {q.get('options', [])}")
            print(f"Answer: {q.get('answer', 'N/A')}")
        
        # Test text-based generation
        print("\n" + "="*50)
        print("Testing text-based generation")
        
        text = "Python is a high-level programming language. It was created by Guido van Rossum and first released in 1991. Python emphasizes code readability and uses significant whitespace."
        
        text_questions = service.generate_questions_from_text(text, 2)
        
        print(f"Generated {len(text_questions)} text questions:")
        for i, q in enumerate(text_questions, 1):
            print(f"\nQ{i}: {q.get('question', 'N/A')}")
            print(f"Options: {q.get('options', [])}")
            print(f"Answer: {q.get('answer', 'N/A')}")
        
        return len(questions) > 0 or len(text_questions) > 0
        
    except Exception as e:
        print(f"Test failed: {e}")
        return False

if __name__ == "__main__":
    success = test_simple_generation()
    print(f"\nTest result: {'SUCCESS' if success else 'FAILED'}")