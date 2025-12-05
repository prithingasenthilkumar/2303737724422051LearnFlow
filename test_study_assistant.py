import os
from dotenv import load_dotenv
load_dotenv()

try:
    from gemini_service import get_gemini_service, GeminiAPIError
    
    print("Testing Gemini service for study assistant...")
    service = get_gemini_service()
    
    # Test study content generation
    topic = "Machine Learning"
    action = "study"
    
    print(f"Generating content for topic: {topic}, action: {action}")
    
    content = service.generate_study_content(topic, action)
    
    print(f"Generated content length: {len(content) if content else 0}")
    print(f"Content preview: {content[:200] if content else 'None'}...")
    
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()