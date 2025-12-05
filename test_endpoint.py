import requests
import json

# Test the study assistant endpoint
url = "http://127.0.0.1:5000/api/study-assistant"
data = {
    "topic": "Machine Learning",
    "action": "study"
}

try:
    response = requests.post(url, json=data, timeout=30)
    print(f"Status: {response.status_code}")
    print(f"Response: {response.text[:500]}...")
except Exception as e:
    print(f"Error: {e}")