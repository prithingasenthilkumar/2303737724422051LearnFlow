#!/usr/bin/env python3
import os
import sys
from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, os.path.dirname(__file__))

from fast_question_generator import get_fast_generator

def test_fast_generator_count():
    generator = get_fast_generator()
    
    test_cases = [
        ("python programming", 10),
        ("machine learning", 15),
        ("web development", 8),
        ("cloud computing", 12),
        ("cybersecurity", 10),
    ]
    
    print("Testing FastQuestionGenerator with Exact Count")
    print("=" * 60)
    
    for topic, count in test_cases:
        print(f"\nRequesting {count} questions about: {topic}")
        try:
            questions = generator.generate_questions_fast(topic, count)
            actual = len(questions)
            
            status = "PASS" if actual == count else "FAIL"
            print(f"Result: {actual}/{count} questions - [{status}]")
            
            if questions:
                print(f"Sample Q1: {questions[0]['question'][:50]}...")
        except Exception as e:
            print(f"ERROR: {e}")
    
    print("\n" + "=" * 60)

if __name__ == "__main__":
    test_fast_generator_count()
