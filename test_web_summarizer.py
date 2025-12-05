#!/usr/bin/env python3
"""Test the web summarizer endpoint"""

import requests
import json

def test_web_summarizer():
    print("Testing Web Summarizer Endpoint...")
    print("=" * 60)
    
    test_text = """
    Artificial intelligence (AI) is a branch of computer science that aims to create machines 
    capable of performing tasks that typically require human intelligence. These tasks include 
    learning, reasoning, problem-solving, perception, and language understanding. AI systems 
    can be categorized into narrow AI, which is designed for specific tasks, and general AI, 
    which would have human-like cognitive abilities across various domains. Machine learning, 
    a subset of AI, enables systems to automatically learn and improve from experience without 
    being explicitly programmed. Deep learning, a further subset of machine learning, uses 
    neural networks with multiple layers to model and understand complex patterns in data.
    """
    
    url = "http://127.0.0.1:5000/api/summarize"
    payload = {
        "text": test_text.strip(),
        "length": "medium",
        "style": "bullet"
    }
    
    try:
        response = requests.post(url, json=payload, timeout=30)
        
        if response.status_code == 200:
            data = response.json()
            summary = data.get('summary', '')
            
            print(f"Original Text ({len(test_text.split())} words):")
            print(test_text.strip())
            print("\n" + "=" * 60)
            print(f"\nGenerated Summary:")
            print(summary)
            
            # Validate
            lines = summary.strip().split('\n')
            print(f"\nValidation:")
            print(f"  - Number of bullets: {len(lines)}")
            print(f"  - All start with bullet: {all(line.startswith('•') for line in lines)}")
            print(f"  - Summary length: {len(summary.split())} words")
            
            if all(line.startswith('•') for line in lines) and 3 <= len(lines) <= 6:
                print("  - [PASS] Web summarizer working correctly!")
                return True
            else:
                print("  - [FAIL] Validation failed")
                return False
        else:
            print(f"HTTP Error: {response.status_code}")
            print(response.text)
            return False
            
    except requests.exceptions.ConnectionError:
        print("Server not running. Please start the Flask app first.")
        return False
    except Exception as e:
        print(f"Error: {e}")
        return False

if __name__ == '__main__':
    success = test_web_summarizer()
    exit(0 if success else 1)