#!/usr/bin/env python3
"""
Performance test for optimized Gemini integration
Tests response times and validates speed improvements
"""

import os
import time
import asyncio
from dotenv import load_dotenv

load_dotenv()

def test_speed_optimizations():
    """Test the speed of optimized Gemini service"""
    print("Performance Test - Optimized Gemini Integration")
    print("=" * 50)
    
    try:
        from gemini_service import GeminiService, GeminiAPIError
        
        service = GeminiService.from_env()
        
        # Test data
        test_text = """
        Machine learning is a subset of artificial intelligence that enables computers to learn 
        from data without explicit programming. It uses algorithms to identify patterns in data 
        and make predictions or decisions. Common applications include recommendation systems, 
        image recognition, and natural language processing.
        """
        
        tests = [
            ("Keywords (short)", lambda: service.generate_keywords(test_text[:500], 6)),
            ("Summary (medium)", lambda: service.generate_summary(test_text)),
            ("Questions (2)", lambda: service.generate_questions(test_text, 2)),
        ]
        
        results = []
        
        for test_name, test_func in tests:
            print(f"\nTesting {test_name}...")
            
            start_time = time.time()
            try:
                result = test_func()
                end_time = time.time()
                duration = end_time - start_time
                
                success = bool(result)
                if isinstance(result, list):
                    success = len(result) > 0
                elif isinstance(result, str):
                    success = len(result.strip()) > 10
                
                status = "PASS" if success else "FAIL"
                print(f"   Result: {status} ({duration:.2f}s)")
                
                if success:
                    if isinstance(result, list):
                        print(f"   Generated: {len(result)} items")
                    else:
                        print(f"   Length: {len(str(result))} chars")
                
                results.append((test_name, duration, success))
                
            except GeminiAPIError as e:
                end_time = time.time()
                duration = end_time - start_time
                print(f"   Result: API_ERROR ({duration:.2f}s) - {e}")
                results.append((test_name, duration, False))
                
            except Exception as e:
                end_time = time.time()
                duration = end_time - start_time
                print(f"   Result: ERROR ({duration:.2f}s) - {e}")
                results.append((test_name, duration, False))
        
        # Summary
        print("\n" + "=" * 50)
        print("Performance Summary:")
        
        total_time = sum(r[1] for r in results)
        passed_tests = sum(1 for r in results if r[2])
        
        for test_name, duration, success in results:
            status = "✓" if success else "✗"
            speed_rating = "FAST" if duration < 5 else "SLOW" if duration > 15 else "OK"
            print(f"   {status} {test_name}: {duration:.2f}s ({speed_rating})")
        
        print(f"\nTotal time: {total_time:.2f}s")
        print(f"Success rate: {passed_tests}/{len(results)} tests")
        
        if passed_tests == len(results) and total_time < 30:
            print("\n🎉 Performance test PASSED - Integration is optimized!")
            return True
        else:
            print("\n⚠️ Performance test FAILED - Check configuration")
            return False
            
    except Exception as e:
        print(f"Performance test setup failed: {e}")
        return False

def test_fallback_speed():
    """Test fallback system performance"""
    print("\n" + "=" * 50)
    print("Testing Fallback Performance...")
    
    try:
        from app import generate_fallback_summary, generate_fallback_questions
        
        test_text = "Machine learning algorithms process data to make predictions."
        
        # Test fallback summary
        start_time = time.time()
        summary = generate_fallback_summary(test_text)
        summary_time = time.time() - start_time
        
        # Test fallback questions  
        start_time = time.time()
        questions = generate_fallback_questions(test_text, 'text', 3)
        questions_time = time.time() - start_time
        
        print(f"   Fallback Summary: {summary_time:.3f}s")
        print(f"   Fallback Questions: {questions_time:.3f}s")
        
        if summary_time < 0.1 and questions_time < 0.5:
            print("   ✓ Fallback system is FAST")
            return True
        else:
            print("   ⚠️ Fallback system is slow")
            return False
            
    except Exception as e:
        print(f"   ✗ Fallback test failed: {e}")
        return False

if __name__ == "__main__":
    print("Starting performance validation...\n")
    
    # Test optimized Gemini performance
    gemini_ok = test_speed_optimizations()
    
    # Test fallback performance
    fallback_ok = test_fallback_speed()
    
    print("\n" + "=" * 50)
    if gemini_ok and fallback_ok:
        print("🚀 All performance tests PASSED!")
        print("   - Gemini API is optimized for speed")
        print("   - Fallback system is ready")
        print("   - Integration is production-ready")
    else:
        print("⚠️ Performance issues detected:")
        if not gemini_ok:
            print("   - Gemini API may be slow or unavailable")
        if not fallback_ok:
            print("   - Fallback system has issues")
        print("   - Check configuration and network connection")