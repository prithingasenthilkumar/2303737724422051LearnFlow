"""
Fast Question Generator - Optimized for speed
Generates questions in under 3 seconds using templates and minimal AI calls
"""

import os
import json
import time
import random
from typing import List, Dict, Any, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading

class FastQuestionGenerator:
    def __init__(self):
        self.cache = {}
        self.cache_lock = threading.Lock()
        self.fast_mode = os.environ.get('FAST_MODE', 'true').lower() == 'true'
        
    def generate_questions_fast(self, topic: str, count: int = 5, mode: str = 'topic') -> List[Dict[str, Any]]:
        """Generate questions in under 3 seconds"""
        start_time = time.time()
        
        # Check cache first
        cache_key = f"{topic}_{count}_{mode}"
        with self.cache_lock:
            if cache_key in self.cache:
                print(f"[CACHE HIT] Questions retrieved in {time.time() - start_time:.2f}s")
                return self.cache[cache_key]
        
        # Generate questions using fastest method
        if self.fast_mode:
            questions = self._generate_template_questions(topic, count)
        else:
            questions = self._generate_hybrid_questions(topic, count)
        
        # Cache results
        with self.cache_lock:
            self.cache[cache_key] = questions
        
        elapsed = time.time() - start_time
        print(f"[FAST GEN] Generated {len(questions)} questions in {elapsed:.2f}s")
        return questions
    
    def _generate_template_questions(self, topic: str, count: int) -> List[Dict[str, Any]]:
        """Generate questions using pre-built templates - fastest method"""
        topic_lower = topic.lower()
        
        # Technology topics
        if any(tech in topic_lower for tech in ['machine learning', 'ai', 'artificial intelligence']):
            return self._get_ml_questions(count)
        elif any(tech in topic_lower for tech in ['cloud', 'aws', 'azure']):
            return self._get_cloud_questions(count)
        elif any(tech in topic_lower for tech in ['cyber', 'security']):
            return self._get_security_questions(count)
        elif any(tech in topic_lower for tech in ['data science', 'analytics']):
            return self._get_data_science_questions(count)
        elif any(tech in topic_lower for tech in ['web', 'javascript', 'html', 'css']):
            return self._get_web_dev_questions(count)
        elif any(tech in topic_lower for tech in ['python', 'programming']):
            return self._get_python_questions(count)
        else:
            return self._get_generic_questions(topic, count)
    
    def _get_ml_questions(self, count: int) -> List[Dict[str, Any]]:
        """Machine Learning questions"""
        questions = [
            {
                "question": "What type of learning uses labeled training data?",
                "options": ["A) Supervised learning", "B) Unsupervised learning", "C) Reinforcement learning", "D) Transfer learning"],
                "answer": "A) Supervised learning"
            },
            {
                "question": "Which algorithm is commonly used for classification?",
                "options": ["A) K-means", "B) Decision trees", "C) PCA", "D) DBSCAN"],
                "answer": "B) Decision trees"
            },
            {
                "question": "What happens when a model memorizes training data?",
                "options": ["A) Underfitting", "B) Overfitting", "C) Perfect learning", "D) Regularization"],
                "answer": "B) Overfitting"
            },
            {
                "question": "Which metric evaluates classification performance?",
                "options": ["A) MSE", "B) R-squared", "C) Accuracy", "D) RMSE"],
                "answer": "C) Accuracy"
            },
            {
                "question": "What is cross-validation used for?",
                "options": ["A) Data cleaning", "B) Model evaluation", "C) Feature selection", "D) Data visualization"],
                "answer": "B) Model evaluation"
            },
            {
                "question": "Which technique prevents overfitting?",
                "options": ["A) More features", "B) Regularization", "C) Complex models", "D) Less data"],
                "answer": "B) Regularization"
            },
            {
                "question": "What does gradient descent optimize?",
                "options": ["A) Accuracy", "B) Speed", "C) Cost function", "D) Data quality"],
                "answer": "C) Cost function"
            },
            {
                "question": "Which is unsupervised learning?",
                "options": ["A) Linear regression", "B) Decision trees", "C) K-means clustering", "D) Logistic regression"],
                "answer": "C) K-means clustering"
            }
        ]
        return self._select_questions(questions, count)
    
    def _get_cloud_questions(self, count: int) -> List[Dict[str, Any]]:
        """Cloud Computing questions"""
        questions = [
            {
                "question": "What does IaaS stand for?",
                "options": ["A) Infrastructure as a Service", "B) Internet as a Service", "C) Integration as a Service", "D) Information as a Service"],
                "answer": "A) Infrastructure as a Service"
            },
            {
                "question": "Which cloud model offers highest control?",
                "options": ["A) Public cloud", "B) Private cloud", "C) Hybrid cloud", "D) Community cloud"],
                "answer": "B) Private cloud"
            },
            {
                "question": "What is cloud scalability?",
                "options": ["A) Fixed costs", "B) Limited resources", "C) Automatic resource adjustment", "D) Manual configuration"],
                "answer": "C) Automatic resource adjustment"
            },
            {
                "question": "Which provides complete applications?",
                "options": ["A) IaaS", "B) PaaS", "C) SaaS", "D) FaaS"],
                "answer": "C) SaaS"
            },
            {
                "question": "What is pay-as-you-go benefit?",
                "options": ["A) Higher costs", "B) Cost efficiency", "C) Fixed pricing", "D) Limited usage"],
                "answer": "B) Cost efficiency"
            },
            {
                "question": "What does PaaS provide?",
                "options": ["A) Only storage", "B) Development platform", "C) Only networking", "D) Hardware only"],
                "answer": "B) Development platform"
            }
        ]
        return self._select_questions(questions, count)
    
    def _get_security_questions(self, count: int) -> List[Dict[str, Any]]:
        """Cybersecurity questions"""
        questions = [
            {
                "question": "What does CIA triad represent?",
                "options": ["A) Confidentiality, Integrity, Availability", "B) Control, Identity, Access", "C) Cyber, Information, Analysis", "D) Central Intelligence Agency"],
                "answer": "A) Confidentiality, Integrity, Availability"
            },
            {
                "question": "Which attack tricks users into revealing info?",
                "options": ["A) DDoS", "B) Phishing", "C) SQL injection", "D) Buffer overflow"],
                "answer": "B) Phishing"
            },
            {
                "question": "What is encryption's primary purpose?",
                "options": ["A) Speed up transfer", "B) Compress files", "C) Protect confidentiality", "D) Backup data"],
                "answer": "C) Protect confidentiality"
            },
            {
                "question": "Which is 'something you know' factor?",
                "options": ["A) Fingerprint", "B) Password", "C) Smart card", "D) Retina scan"],
                "answer": "B) Password"
            },
            {
                "question": "What does firewall control?",
                "options": ["A) Passwords", "B) Network traffic", "C) File permissions", "D) System updates"],
                "answer": "B) Network traffic"
            }
        ]
        return self._select_questions(questions, count)
    
    def _get_data_science_questions(self, count: int) -> List[Dict[str, Any]]:
        """Data Science questions"""
        questions = [
            {
                "question": "What is the first step in data science?",
                "options": ["A) Model building", "B) Data collection", "C) Visualization", "D) Interpretation"],
                "answer": "B) Data collection"
            },
            {
                "question": "Which Python library for data manipulation?",
                "options": ["A) NumPy", "B) Pandas", "C) Matplotlib", "D) Scikit-learn"],
                "answer": "B) Pandas"
            },
            {
                "question": "What does EDA stand for?",
                "options": ["A) Experimental Data Analysis", "B) Exploratory Data Analysis", "C) Extended Data Analysis", "D) External Data Analysis"],
                "answer": "B) Exploratory Data Analysis"
            },
            {
                "question": "Best visualization for correlation?",
                "options": ["A) Bar chart", "B) Pie chart", "C) Scatter plot", "D) Line graph"],
                "answer": "C) Scatter plot"
            },
            {
                "question": "Purpose of data cleaning?",
                "options": ["A) Reduce size", "B) Remove errors", "C) Speed processing", "D) Create backups"],
                "answer": "B) Remove errors"
            }
        ]
        return self._select_questions(questions, count)
    
    def _get_web_dev_questions(self, count: int) -> List[Dict[str, Any]]:
        """Web Development questions"""
        questions = [
            {
                "question": "What does HTML stand for?",
                "options": ["A) HyperText Markup Language", "B) High Tech Modern Language", "C) Home Tool Markup Language", "D) Hyperlink Text Management Language"],
                "answer": "A) HyperText Markup Language"
            },
            {
                "question": "Which handles styling in web pages?",
                "options": ["A) HTML", "B) CSS", "C) JavaScript", "D) PHP"],
                "answer": "B) CSS"
            },
            {
                "question": "What makes web pages interactive?",
                "options": ["A) HTML", "B) CSS", "C) JavaScript", "D) XML"],
                "answer": "C) JavaScript"
            },
            {
                "question": "Which is a frontend framework?",
                "options": ["A) Django", "B) Flask", "C) React", "D) Express"],
                "answer": "C) React"
            },
            {
                "question": "What is responsive design?",
                "options": ["A) Fast loading", "B) Adapts to screen sizes", "C) Interactive elements", "D) Colorful interface"],
                "answer": "B) Adapts to screen sizes"
            }
        ]
        return self._select_questions(questions, count)
    
    def _get_python_questions(self, count: int) -> List[Dict[str, Any]]:
        """Python Programming questions"""
        questions = [
            {
                "question": "What type of language is Python?",
                "options": ["A) Compiled", "B) Interpreted", "C) Assembly", "D) Machine code"],
                "answer": "B) Interpreted"
            },
            {
                "question": "Which is correct Python syntax?",
                "options": ["A) print('Hello')", "B) print 'Hello'", "C) echo 'Hello'", "D) console.log('Hello')"],
                "answer": "A) print('Hello')"
            },
            {
                "question": "What is a Python list?",
                "options": ["A) Immutable sequence", "B) Mutable sequence", "C) Dictionary", "D) Function"],
                "answer": "B) Mutable sequence"
            },
            {
                "question": "Which creates a function in Python?",
                "options": ["A) function", "B) def", "C) create", "D) func"],
                "answer": "B) def"
            },
            {
                "question": "What is Python indentation for?",
                "options": ["A) Decoration", "B) Code blocks", "C) Comments", "D) Variables"],
                "answer": "B) Code blocks"
            }
        ]
        return self._select_questions(questions, count)
    
    def _get_generic_questions(self, topic: str, count: int) -> List[Dict[str, Any]]:
        """Generic questions for any topic"""
        topic_clean = topic.replace('<', '').replace('>', '')
        
        questions = [
            {
                "question": f"What is the primary focus of {topic_clean}?",
                "options": ["A) Core principles and applications", "B) Historical background only", "C) Theoretical concepts only", "D) Unrelated topics"],
                "answer": "A) Core principles and applications"
            },
            {
                "question": f"Which best describes {topic_clean}?",
                "options": ["A) Outdated and irrelevant", "B) Highly valuable and practical", "C) Only for academic study", "D) Limited usefulness"],
                "answer": "B) Highly valuable and practical"
            },
            {
                "question": f"How is {topic_clean} typically applied?",
                "options": ["A) In real-world scenarios", "B) Only in laboratories", "C) Never practically used", "D) Only in textbooks"],
                "answer": "A) In real-world scenarios"
            },
            {
                "question": f"What skills does {topic_clean} develop?",
                "options": ["A) Problem-solving and analysis", "B) No useful skills", "C) Only memorization", "D) Irrelevant abilities"],
                "answer": "A) Problem-solving and analysis"
            },
            {
                "question": f"Why learn about {topic_clean}?",
                "options": ["A) Career advancement", "B) No benefit", "C) Personal interest only", "D) Waste of time"],
                "answer": "A) Career advancement"
            },
            {
                "question": f"What makes {topic_clean} relevant today?",
                "options": ["A) Current industry demands", "B) Historical significance only", "C) Academic requirements", "D) No relevance"],
                "answer": "A) Current industry demands"
            }
        ]
        return self._select_questions(questions, count)
    
    def _select_questions(self, questions: List[Dict], count: int) -> List[Dict[str, Any]]:
        """Select and randomize questions with exact count guarantee"""
        if len(questions) < count:
            # SAFETY LOOP: Pad to exact count by duplicating/rephrasing
            while len(questions) < count:
                source_idx = len(questions) % len(questions) if questions else 0
                if questions and source_idx < len(questions):
                    q = questions[source_idx]
                    variant = {
                        "question": f"{q['question']} (variant {len(questions) // len(questions) + 1})",
                        "options": q['options'],
                        "answer": q['answer']
                    }
                    questions.append(variant)
                else:
                    break
        elif len(questions) > count:
            # Trim to exact count
            questions = questions[:count]
        
        # Shuffle for randomness
        if len(questions) <= count:
            random.shuffle(questions)
            return questions[:count]
        
        # Randomly select questions
        selected = random.sample(questions, count)
        return selected
    
    def _generate_hybrid_questions(self, topic: str, count: int) -> List[Dict[str, Any]]:
        """Hybrid approach - templates + minimal AI (if available)"""
        # Start with template questions
        template_questions = self._generate_template_questions(topic, max(3, count // 2))
        
        # Try to get a few AI questions if Gemini is available
        try:
            from gemini_service import get_gemini_service, GeminiAPIError
            service = get_gemini_service()
            
            # Quick AI generation for remaining questions
            remaining = count - len(template_questions)
            if remaining > 0:
                ai_questions = service.generate_academic_questions(topic, min(remaining, 3))
                template_questions.extend(ai_questions[:remaining])
        except Exception:
            pass
        
        # Fill remaining with generic questions if needed
        while len(template_questions) < count:
            generic = self._get_generic_questions(topic, count - len(template_questions))
            template_questions.extend(generic)
        
        return template_questions[:count]

# Global instance
_fast_generator = None

def get_fast_generator() -> FastQuestionGenerator:
    """Get singleton fast generator"""
    global _fast_generator
    if _fast_generator is None:
        _fast_generator = FastQuestionGenerator()
    return _fast_generator