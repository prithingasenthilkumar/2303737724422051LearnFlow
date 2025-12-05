import os
import requests
from dotenv import load_dotenv

load_dotenv()

api_key = os.environ.get('GEMINI_API_KEY')
print(f"API Key: {api_key[:10]}...")

url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"
payload = {
    "contents": [{"parts": [{"text": "Explain machine learning in 2 sentences."}]}],
    "generationConfig": {"temperature": 0.2, "maxOutputTokens": 100}
}

response = requests.post(url, params={'key': api_key}, json=payload, timeout=10)
print(f"Status: {response.status_code}")
print(f"Response: {response.text}")