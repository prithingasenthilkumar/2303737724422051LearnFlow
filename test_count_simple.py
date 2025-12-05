#!/usr/bin/env python3
import os
import sys
from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, os.path.dirname(__file__))

from gemini_service import get_gemini_service

def test_exact_count():
    service = get_gemini_service()
    
    test_cases = [
        ("Python programming", 10),
        ("machine learning", 15),
        ("web development", 8),
        ("cloud computing", 12),
    ]
    
    print("Testing Exact Question Count Generation")
    print("=" * 50)
    
    for topic, count in test_cases:
        print(f"\nRequesting {count} questions about: {topic}")
        try:
            questions = service.generate_academic_questions(topic, count)
            actual = len(questions)
            
            status = "PASS" if actual == count else "FAIL"
            print(f"Result: {actual}/{count} questions - [{status}]")
            
            if questions:
                print(f"Sample Q1: {questions[0]['question'][:50]}...")
        except Exception as e:
            print(f"ERROR: {e}")
    
    print("\n" + "=" * 50)

if __name__ == "__main__":
    test_exact_count()
