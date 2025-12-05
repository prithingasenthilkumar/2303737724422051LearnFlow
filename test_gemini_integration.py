#!/usr/bin/env python3
"""
Test script for Gemini API integration
Run this to validate the integration before deployment
"""

import os
import sys
import json
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def test_gemini_config():
    """Test Gemini API configuration"""
    print("Testing Gemini API configuration...")
    
    api_key = os.environ.get('GEMINI_API_KEY')
    if not api_key:
        print("[FAIL] GEMINI_API_KEY not found in environment variables")
        return False
    
    if api_key == 'your_gemini_api_key_here':
        print("[FAIL] GEMINI_API_KEY is still set to placeholder value")
        return False
    
    # Mask API key in output
    masked_key = api_key[:8] + "..." + api_key[-4:] if len(api_key) > 12 else "***"
    print(f"[PASS] GEMINI_API_KEY found: {masked_key}")
    return True

def test_gemini_service():
    """Test Gemini service functionality"""
    print("\nTesting Gemini service...")
    
    try:
        from gemini_service import GeminiService, GeminiAPIError
        
        # Initialize service
        service = GeminiService.from_env()
        print("[PASS] Gemini service initialized successfully")
        
        # Test summary generation
        test_text = "Machine learning is a subset of artificial intelligence that enables computers to learn from data without explicit programming."
        
        print("Testing summary generation...")
        summary = service.generate_summary(test_text)
        if summary and len(summary) > 20:
            print("[PASS] Summary generation successful")
            print(f"   Sample: {summary[:100]}...")
        else:
            print("[FAIL] Summary generation failed or too short")
            return False
        
        # Test keyword extraction
        print("Testing keyword extraction...")
        keywords = service.generate_keywords(test_text)
        if keywords and len(keywords) > 5:
            print("[PASS] Keyword extraction successful")
            print(f"   Keywords: {keywords}")
        else:
            print("[FAIL] Keyword extraction failed")
            return False
        
        # Test question generation
        print("Testing question generation...")
        questions = service.generate_questions(test_text, 2)
        if questions and len(questions) > 0:
            print("[PASS] Question generation successful")
            print(f"   Generated {len(questions)} questions")
            for i, q in enumerate(questions[:1], 1):
                print(f"   Q{i}: {q.get('question', 'N/A')[:60]}...")
        else:
            print("[FAIL] Question generation failed")
            return False
        
        return True
        
    except GeminiAPIError as e:
        print(f"[FAIL] Gemini API Error: {e}")
        return False
    except Exception as e:
        print(f"[FAIL] Unexpected error: {e}")
        return False

def test_app_integration():
    """Test app integration"""
    print("\nTesting app integration...")
    
    try:
        # Import app components
        from app import GEMINI_AVAILABLE, get_gemini_service
        
        if not GEMINI_AVAILABLE:
            print("[FAIL] Gemini not available in app")
            return False
        
        print("[PASS] Gemini available in app")
        
        # Test service access
        service = get_gemini_service()
        if service:
            print("[PASS] Gemini service accessible from app")
            return True
        else:
            print("[FAIL] Cannot access Gemini service from app")
            return False
            
    except Exception as e:
        print(f"[FAIL] App integration error: {e}")
        return False

def main():
    """Run all tests"""
    print("Gemini API Integration Test Suite")
    print("=" * 50)
    
    tests = [
        ("Configuration", test_gemini_config),
        ("Service", test_gemini_service),
        ("App Integration", test_app_integration)
    ]
    
    results = []
    for test_name, test_func in tests:
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"[CRASH] {test_name} test crashed: {e}")
            results.append((test_name, False))
    
    print("\n" + "=" * 50)
    print("Test Results:")
    
    all_passed = True
    for test_name, passed in results:
        status = "PASS" if passed else "FAIL"
        print(f"   {test_name}: {status}")
        if not passed:
            all_passed = False
    
    print("\n" + "=" * 50)
    if all_passed:
        print("All tests passed! Gemini integration is ready.")
        return 0
    else:
        print("Some tests failed. Please check configuration and try again.")
        return 1

if __name__ == "__main__":
    sys.exit(main())