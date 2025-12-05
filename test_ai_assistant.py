#!/usr/bin/env python3
"""
Test AI Assistant integration with Gemini API
"""

import os
import sys
import requests
import json
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

def test_gemini_api_direct():
    """Test Gemini API directly"""
    api_key = os.environ.get('GEMINI_API_KEY')
    if not api_key:
        print("❌ GEMINI_API_KEY not found in environment")
        return False
    
    print(f"✅ GEMINI_API_KEY found: {api_key[:10]}...")
    
    # Test API call
    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
    
    payload = {
        "contents": [{
            "parts": [{"text": "Explain machine learning in 2 sentences."}]
        }],
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 100
        }
    }
    
    try:
        response = requests.post(
            url,
            params={'key': api_key},
            json=payload,
            timeout=10
        )
        
        if response.status_code == 200:
            result = response.json()
            text = result['candidates'][0]['content']['parts'][0]['text']
            print(f"✅ Gemini API test successful")
            print(f"📝 Response: {text[:100]}...")
            return True
        else:
            print(f"❌ Gemini API error: {response.status_code}")
            print(f"📝 Error: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Gemini API request failed: {e}")
        return False

def test_ai_assistant_endpoint():
    """Test AI Assistant endpoint"""
    print("\n🧪 Testing AI Assistant endpoint...")
    
    # Test data
    test_data = {
        "topic": "machine learning",
        "action": "study"
    }
    
    try:
        response = requests.post(
            "http://127.0.0.1:5000/api/study-assistant",
            json=test_data,
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            content = result.get('content', '')
            if content and len(content) > 50:
                print("✅ AI Assistant endpoint working")
                print(f"📝 Content length: {len(content)} characters")
                print(f"📝 Preview: {content[:150]}...")
                return True
            else:
                print("❌ AI Assistant returned insufficient content")
                return False
        else:
            print(f"❌ AI Assistant endpoint error: {response.status_code}")
            print(f"📝 Error: {response.text}")
            return False
            
    except requests.exceptions.ConnectionError:
        print("❌ Cannot connect to server. Is the Flask app running?")
        return False
    except Exception as e:
        print(f"❌ AI Assistant test failed: {e}")
        return False

def main():
    print("Testing AI Assistant Integration")
    print("=" * 50)
    
    # Test 1: Direct Gemini API
    print("1️⃣ Testing Gemini API directly...")
    gemini_ok = test_gemini_api_direct()
    
    if not gemini_ok:
        print("\n❌ Gemini API test failed. Check your API key.")
        return
    
    # Test 2: AI Assistant endpoint
    assistant_ok = test_ai_assistant_endpoint()
    
    print("\n" + "=" * 50)
    print("📊 Test Results:")
    print(f"   Gemini API: {'✅ PASS' if gemini_ok else '❌ FAIL'}")
    print(f"   AI Assistant: {'✅ PASS' if assistant_ok else '❌ FAIL'}")
    
    if gemini_ok and assistant_ok:
        print("\n🎉 AI Assistant is fully integrated with Gemini API!")
    else:
        print("\n⚠️  Some tests failed. Check the configuration.")

if __name__ == "__main__":
    main()