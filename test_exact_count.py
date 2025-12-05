#!/usr/bin/env python3
"""
Test script to verify exact question count functionality
"""

import os
import sys
import json
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add the app directory to Python path
sys.path.insert(0, os.path.dirname(__file__))

def test_gemini_exact_count():
    """Test Gemini service exact count functionality"""
    try:
        from gemini_service import get_gemini_service, GeminiAPIError
        
        service = get_gemini_service()
        
        # Test different counts
        test_cases = [
            ("machine learning", 3),
            ("cloud computing", 7),
            ("artificial intelligence", 10),
            ("cybersecurity", 15),
            ("data science", 20)
        ]
        
        print("Testing Gemini API exact count functionality...")
        print("=" * 60)
        
        for topic, count in test_cases:
            print(f"\nTesting: {topic} - Requesting {count} questions")
            
            try:
                questions = service.generate_academic_questions(topic, count)
                actual_count = len(questions)
                
                if actual_count == count:
                    print(f"✓ SUCCESS: Generated exactly {count} questions")
                else:
                    print(f"✗ FAILED: Generated {actual_count} questions instead of {count}")
                    
                # Show first question as sample
                if questions:
                    print(f"  Sample: {questions[0]['question'][:60]}...")
                    
            except Exception as e:
                print(f"✗ ERROR: {e}")
        
        print("\n" + "=" * 60)
        
    except ImportError as e:
        print(f"Cannot import Gemini service: {e}")
    except Exception as e:
        print(f"Test failed: {e}")

def test_text_based_count():
    """Test text-based question generation count"""
    try:
        from gemini_service import get_gemini_service
        
        service = get_gemini_service()
        
        sample_text = """
        Machine learning is a subset of artificial intelligence that enables computers to learn 
        and make decisions from data without being explicitly programmed. It involves algorithms 
        that can identify patterns in data and make predictions or decisions based on those patterns.
        Key concepts include supervised learning, unsupervised learning, and reinforcement learning.
        """
        
        test_counts = [2, 5, 8, 12, 18]
        
        print("Testing text-based question generation...")
        print("=" * 60)
        
        for count in test_counts:
            print(f"\nTesting text generation - Requesting {count} questions")
            
            try:
                questions = service.generate_questions_from_text(sample_text, count)
                actual_count = len(questions)
                
                if actual_count == count:
                    print(f"✓ SUCCESS: Generated exactly {count} questions")
                else:
                    print(f"✗ FAILED: Generated {actual_count} questions instead of {count}")
                    
            except Exception as e:
                print(f"✗ ERROR: {e}")
        
        print("\n" + "=" * 60)
        
    except Exception as e:
        print(f"Text-based test failed: {e}")

def test_api_endpoints():
    """Test API endpoints for exact count"""
    import requests
    
    base_url = "http://127.0.0.1:5000"
    
    test_cases = [
        {
            "endpoint": "/generate-mcqs",
            "data": {"topic": "python programming", "count": 6},
            "expected_count": 6
        },
        {
            "endpoint": "/generate-mcqs", 
            "data": {"topic": "web development", "count": 12},
            "expected_count": 12
        },
        {
            "endpoint": "/api/generate",
            "data": {"mode": "topic", "topic": "database design", "count": 8},
            "expected_count": 8
        }
    ]
    
    print("Testing API endpoints for exact count...")
    print("=" * 60)
    
    for test in test_cases:
        print(f"\nTesting {test['endpoint']} - Requesting {test['expected_count']} questions")
        
        try:
            response = requests.post(
                f"{base_url}{test['endpoint']}", 
                json=test['data'],
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                
                if 'result' in result:
                    questions = json.loads(result['result'])
                elif 'questions' in result:
                    questions = result['questions']
                else:
                    print("✗ FAILED: No questions in response")
                    continue
                
                actual_count = len(questions)
                
                if actual_count == test['expected_count']:
                    print(f"✓ SUCCESS: API returned exactly {test['expected_count']} questions")
                else:
                    print(f"✗ FAILED: API returned {actual_count} questions instead of {test['expected_count']}")
                    
            else:
                print(f"✗ FAILED: HTTP {response.status_code} - {response.text}")
                
        except requests.exceptions.ConnectionError:
            print("✗ FAILED: Cannot connect to server. Make sure the app is running.")
        except Exception as e:
            print(f"✗ ERROR: {e}")
    
    print("\n" + "=" * 60)

if __name__ == "__main__":
    print("EXACT COUNT VALIDATION TEST")
    print("=" * 60)
    print("This script tests whether the question generation system")
    print("produces exactly the number of questions requested.")
    print("=" * 60)
    
    # Test Gemini service directly
    test_gemini_exact_count()
    
    # Test text-based generation
    test_text_based_count()
    
    # Test API endpoints (requires running server)
    print("\nTo test API endpoints, make sure the Flask app is running, then run:")
    print("python test_exact_count.py --api")
    
    if len(sys.argv) > 1 and sys.argv[1] == "--api":
        test_api_endpoints()
    
    print("\nTest completed!")