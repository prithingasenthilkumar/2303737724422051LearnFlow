import os
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

class GeminiSummarizer:
    def __init__(self):
        self.api_key = os.getenv('GEMINI_API_KEY') or os.getenv('GOOGLE_API_KEY')
        self.enabled = os.getenv('ENABLE_GEMINI', 'false').lower() == 'true'
        self.model = None
        
        if self.api_key and self.enabled:
            try:
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel('gemini-2.5-flash')
            except Exception as e:
                print(f"Gemini summarizer init failed: {e}")
                self.enabled = False
    
    def is_available(self):
        return self.enabled and self.model is not None
    
    def summarize_fast(self, text, length='medium'):
        if not self.is_available():
            return None
        
        try:
            if length == 'short':
                prompt = f"Summarize in 2 sentences: {text[:800]}"
            elif length == 'long':
                prompt = f"Summarize in 4-5 sentences: {text[:1200]}"
            else:
                prompt = f"Summarize in 3 sentences: {text[:1000]}"
            
            config = genai.types.GenerationConfig(
                temperature=0.3,
                max_output_tokens=200
            )
            
            response = self.model.generate_content(prompt, generation_config=config)
            return response.text if response.text else None
            
        except Exception as e:
            print(f"Gemini summarization error: {e}")
            return None
    
    def extract_keywords_fast(self, text):
        if not self.is_available():
            return None
        
        try:
            prompt = f"Extract 8 key terms from: {text[:600]}"
            
            config = genai.types.GenerationConfig(
                temperature=0.2,
                max_output_tokens=100
            )
            
            response = self.model.generate_content(prompt, generation_config=config)
            return response.text if response.text else None
            
        except Exception as e:
            print(f"Gemini keyword extraction error: {e}")
            return None

# Global instance
gemini_summarizer = GeminiSummarizer()

def summarize_with_gemini(text, length='medium', style='bullet'):
    return gemini_summarizer.summarize_fast(text, length)

def extract_keywords_with_gemini(text):
    return gemini_summarizer.extract_keywords_fast(text)