#!/usr/bin/env python3
"""Debug API calls"""

import sys
sys.path.insert(0, '.')

from gemini_service import GeminiService
import os
from dotenv import load_dotenv
import json

load_dotenv()

try:
    print(f"GEMINI_MODEL env var: {os.getenv('GEMINI_MODEL')}")
    service = GeminiService.from_env()
    print(f"Service using Model: {service.config.model}")
    print(f"API Key: {service.config.api_key[:20]}...")
    
    print("\nTesting basic request...")
    prompt = "Say 'Hello' in 5 words"
    response = service._make_request(prompt, temperature=0.5, max_tokens=20)
    print(f"Response: {json.dumps(response, indent=2)}")
    
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
