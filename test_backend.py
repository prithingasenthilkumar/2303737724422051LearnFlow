#!/usr/bin/env python3

import requests
import json

def test_backend_connection():
    """Test if backend is running and endpoints work"""
    base_url = "http://127.0.0.1:5000"
    
    # Test 1: Check if server is running
    try:
        response = requests.get(f"{base_url}/")
        print(f"[OK] Server is running: {response.status_code}")
    except requests.exceptions.ConnectionError:
        print("[ERROR] Server is not running. Please start the Flask app first.")
        return False
    
    # Test 2: Test /generate-mcqs endpoint with dynamic count
    test_data = {
        "text": "Machine learning is a subset of artificial intelligence that enables computers to learn from data without being explicitly programmed. It uses algorithms to identify patterns in data and make predictions or decisions.",
        "count": 8  # Test with 8 questions
    }
    
    try:
        response = requests.post(
            f"{base_url}/generate-mcqs",
            headers={"Content-Type": "application/json"},
            json=test_data
        )
        
        if response.status_code == 200:
            result = response.json()
            print(f"[OK] /generate-mcqs endpoint works: {response.status_code}")
            print(f"Response keys: {list(result.keys())}")
            if 'result' in result:
                print(f"Generated content length: {len(result['result'])} characters")
                # Count questions in response
                question_count = result['result'].count('Question')
                print(f"Questions found in response: {question_count}")
        else:
            print(f"[ERROR] /generate-mcqs failed: {response.status_code}")
            print(f"Error: {response.text}")
    except Exception as e:
        print(f"[ERROR] Error testing /generate-mcqs: {e}")
    
    # Test 3: Test /api/generate endpoint with dynamic count
    test_data_api = {
        "mode": "topic",
        "topic": "cloud computing",
        "count": 7,  # Test with 7 questions
        "difficulty": "medium",
        "type": "mcq"
    }
    
    try:
        response = requests.post(
            f"{base_url}/api/generate",
            headers={"Content-Type": "application/json"},
            json=test_data_api
        )
        
        if response.status_code == 200:
            result = response.json()
            print(f"[OK] /api/generate endpoint works: {response.status_code}")
            print(f"Response keys: {list(result.keys())}")
            if 'questions' in result:
                print(f"Number of questions generated: {len(result['questions'])}")
        else:
            print(f"[ERROR] /api/generate failed: {response.status_code}")
            print(f"Error: {response.text}")
    except Exception as e:
        print(f"[ERROR] Error testing /api/generate: {e}")
    
    return True

if __name__ == "__main__":
    print("Testing Backend Connection and Dynamic Count...")
    print("=" * 50)
    test_backend_connection()