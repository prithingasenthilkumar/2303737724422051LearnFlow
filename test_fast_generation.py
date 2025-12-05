#!/usr/bin/env python3
"""
Test script for fast question generation
Tests the performance improvements
"""

import time
import requests
import json

def test_fast_generation():
    """Test the fast question generation"""
    base_url = "http://127.0.0.1:5000"
    
    test_cases = [
        {
            "name": "Machine Learning Topic",
            "data": {
                "mode": "topic",
                "topic": "machine learning",
                "count": 5,
                "type": "mcq",
                "difficulty": "medium"
            }
        },
        {
            "name": "Cloud Computing Topic", 
            "data": {
                "mode": "topic",
                "topic": "cloud computing",
                "count": 5,
                "type": "mcq",
                "difficulty": "medium"
            }
        },
        {
            "name": "Text Content",
            "data": {
                "mode": "text",
                "text": "Python is a high-level programming language. It is interpreted and has dynamic typing. Python supports multiple programming paradigms including procedural, object-oriented, and functional programming.",
                "count": 3,
                "type": "mcq",
                "difficulty": "medium"
            }
        }
    ]
    
    print("🚀 Testing Fast Question Generation")
    print("=" * 50)
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\n{i}. {test_case['name']}")
        print("-" * 30)
        
        start_time = time.time()
        
        try:
            response = requests.post(
                f"{base_url}/api/generate",
                json=test_case['data'],
                timeout=15
            )
            
            elapsed = time.time() - start_time
            
            if response.status_code == 200:
                data = response.json()
                questions = data.get('questions', [])
                
                print(f"✅ SUCCESS: {len(questions)} questions generated")
                print(f"⏱️  Time: {elapsed:.2f} seconds")
                
                if elapsed < 3.0:
                    print("🎯 FAST: Under 3 seconds!")
                elif elapsed < 5.0:
                    print("⚡ GOOD: Under 5 seconds")
                else:
                    print("⚠️  SLOW: Over 5 seconds")
                
                # Show first question as sample
                if questions:
                    q = questions[0]
                    print(f"📝 Sample: {q.get('question', 'N/A')[:60]}...")
                    
            else:
                print(f"❌ ERROR: HTTP {response.status_code}")
                print(f"Response: {response.text[:100]}...")
                
        except requests.exceptions.Timeout:
            elapsed = time.time() - start_time
            print(f"⏰ TIMEOUT: Request took longer than 15 seconds")
            
        except Exception as e:
            elapsed = time.time() - start_time
            print(f"💥 EXCEPTION: {str(e)}")
            
        print(f"Total time: {elapsed:.2f}s")
    
    print("\n" + "=" * 50)
    print("🏁 Test completed!")

def test_health_check():
    """Test if the server is running"""
    try:
        response = requests.get("http://127.0.0.1:5000/api/health", timeout=5)
        if response.status_code == 200:
            data = response.json()
            print("✅ Server is running")
            print(f"Status: {data.get('status', 'unknown')}")
            
            services = data.get('services', {})
            for service, status in services.items():
                icon = "✅" if status else "❌"
                print(f"{icon} {service}: {status}")
            
            return True
        else:
            print(f"❌ Server returned {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Server not accessible: {e}")
        return False

if __name__ == "__main__":
    print("🔍 Checking server health...")
    if test_health_check():
        print("\n" + "=" * 50)
        test_fast_generation()
    else:
        print("\n❌ Please start the server first:")
        print("   python app.py")