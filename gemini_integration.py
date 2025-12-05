import os
import json
import google.generativeai as genai
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

class GeminiQuestionGenerator:
    def __init__(self):
        self.api_key = os.getenv('GEMINI_API_KEY') or os.getenv('GOOGLE_API_KEY')
        self.enabled = os.getenv('ENABLE_GEMINI', 'false').lower() == 'true'
        self.model = None
        
        if self.api_key and self.enabled:
            try:
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel('gemini-2.5-flash')
                print("[OK] Gemini API initialized successfully")
            except Exception as e:
                print(f"[ERROR] Gemini initialization failed: {e}")
                self.enabled = False
        else:
            print("[INFO] Gemini API disabled or API key not found")
    
    def is_available(self):
        return self.enabled and self.model is not None
    
    def generate_questions(self, topic, count=5, question_type='mcq', difficulty='medium'):
        """Generate questions using Gemini API"""
        if not self.is_available():
            return None
        
        try:
            prompt = self._create_prompt(topic, count, question_type, difficulty)
            response = self.model.generate_content(prompt)
            
            if response.text:
                return self._parse_response(response.text, count)
            return None
            
        except Exception as e:
            print(f"[ERROR] Gemini API error: {e}")
            return None
    
    def _create_prompt(self, topic, count, question_type, difficulty):
        """Create optimized prompt for question generation"""
        
        if question_type == 'mcq':
            return f"""Generate {count} MCQ about {topic}.

Format:
Q1: [Question]
A) [Option]
B) [Option]
C) [Option]
D) [Option]
Answer: A

Make questions test {topic} knowledge at {difficulty} level."""

        elif question_type == 'tf':
            return f"""Generate {count} T/F about {topic}.

Format:
Q1: [Statement]
Answer: True

Mix true/false, test {topic} knowledge."""

        else:  # short answer
            return f"""Generate {count} short questions about {topic}.

Format:
Q1: [Question]
Answer: [Answer]

Test {topic} understanding."""
    
    def _parse_response(self, response_text, count):
        """Fast parsing of Gemini response"""
        questions = []
        lines = [line.strip() for line in response_text.split('\n') if line.strip()]
        
        i = 0
        while i < len(lines) and len(questions) < count:
            line = lines[i]
            
            if line.startswith(('Q', 'Question')) and ':' in line:
                question_text = line.split(':', 1)[1].strip()
                options = []
                answer = ""
                
                # Quick scan for options and answer
                for j in range(i + 1, min(i + 8, len(lines))):
                    if j < len(lines):
                        if lines[j].startswith(('A)', 'B)', 'C)', 'D)')):
                            options.append(lines[j][2:].strip())
                        elif lines[j].startswith('Answer:'):
                            answer_part = lines[j].replace('Answer:', '').strip()
                            if answer_part in ['A', 'B', 'C', 'D'] and len(options) == 4:
                                idx = {'A': 0, 'B': 1, 'C': 2, 'D': 3}.get(answer_part, 0)
                                answer = options[idx]
                            else:
                                answer = answer_part
                            break
                
                if question_text:
                    questions.append({
                        'question': question_text,
                        'options': options if len(options) == 4 else None,
                        'answer': answer or 'No answer provided',
                        'explanation': answer or question_text
                    })
                
                i = j + 1 if 'j' in locals() else i + 1
            else:
                i += 1
        
        return questions[:count]

# Global instance
gemini_generator = GeminiQuestionGenerator()

def generate_questions_with_gemini(topic, count=5, question_type='mcq', difficulty='medium'):
    """Main function to generate questions using Gemini"""
    return gemini_generator.generate_questions(topic, count, question_type, difficulty)