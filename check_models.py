#!/usr/bin/env python3
"""
Check available Gemini models
"""

import os
import requests
from dotenv import load_dotenv

load_dotenv()

def check_available_models():
    api_key = os.environ.get('GEMINI_API_KEY')
    if not api_key:
        print("No GEMINI_API_KEY found")
        return
    
    # Try different API versions and endpoints
    endpoints = [
        "https://generativelanguage.googleapis.com/v1beta/models",
        "https://generativelanguage.googleapis.com/v1/models"
    ]
    
    for endpoint in endpoints:
        print(f"Checking endpoint: {endpoint}")
        try:
            response = requests.get(
                endpoint,
                params={'key': api_key},
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                models = data.get('models', [])
                print(f"Found {len(models)} models:")
                for model in models[:10]:  # Show first 10
                    name = model.get('name', 'Unknown')
                    print(f"  - {name}")
                return
            else:
                print(f"  Status: {response.status_code}")
                print(f"  Response: {response.text[:200]}")
        except Exception as e:
            print(f"  Error: {e}")
    
    print("Could not retrieve models. Trying common model names...")
    
    # Test common model names
    common_models = [
        "gemini-pro",
        "gemini-1.5-pro",
        "gemini-1.5-flash",
        "models/gemini-pro",
        "models/gemini-1.5-pro",
        "models/gemini-1.5-flash"
    ]
    
    base_url = "https://generativelanguage.googleapis.com/v1beta"
    
    for model in common_models:
        url = f"{base_url}/models/{model}:generateContent"
        payload = {
            "contents": [{"parts": [{"text": "Hello"}]}],
            "generationConfig": {"maxOutputTokens": 10}
        }
        
        try:
            response = requests.post(
                url,
                params={'key': api_key},
                json=payload,
                timeout=5
            )
            
            print(f"Model {model}: Status {response.status_code}")
            if response.status_code == 200:
                print(f"  SUCCESS: {model} works!")
                return model
            elif response.status_code != 404:
                print(f"  Response: {response.text[:100]}")
                
        except Exception as e:
            print(f"Model {model}: Error {e}")
    
    return None

if __name__ == "__main__":
    working_model = check_available_models()
    if working_model:
        print(f"\nWorking model found: {working_model}")
    else:
        print("\nNo working model found. Check API key and permissions.")