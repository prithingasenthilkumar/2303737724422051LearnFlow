from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, g
import os
from dotenv import load_dotenv

# Load environment variables from .env file
env_path = os.path.join(os.path.dirname(__file__), '.env')
load_dotenv(env_path)

try:
    from pymongo import MongoClient
    from pymongo.errors import DuplicateKeyError
except ImportError:
    MongoClient = None

    class DuplicateKeyError(Exception):
        pass

try:
    from bson import ObjectId
except ImportError:
    ObjectId = None
from datetime import datetime, timedelta
import bcrypt
import jwt
import requests
import random
import time

OLLAMA_AVAILABLE = True
# Lazy import for google auth
Flow = None
Request = None

def _load_google_auth():
    global Flow, Request
    if Flow is None:
        try:
            from google_auth_oauthlib.flow import Flow as g_flow
            from google.auth.transport.requests import Request as g_request
            Flow = g_flow
            Request = g_request
        except ImportError:
            pass
# Lazy import for firebase
firebase_admin = None
credentials = None
firestore = None

def _load_firebase():
    global firebase_admin, credentials, firestore
    if firebase_admin is None:
        try:
            import firebase_admin as fb_admin
            from firebase_admin import credentials as fb_credentials, firestore as fb_firestore
            firebase_admin = fb_admin
            credentials = fb_credentials
            firestore = fb_firestore
        except ImportError:
            pass
import json
import io
import zipfile
import re
import logging
from collections import Counter
from xml.etree import ElementTree as ET

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Lazy import for PyPDF2
PyPDF2 = None

def _load_pypdf2():
    global PyPDF2
    if PyPDF2 is None:
        try:
            import PyPDF2 as pdf2
            PyPDF2 = pdf2
        except ImportError:
            pass

# Import gemini_summarizer for enhanced summarization
try:
    import google.generativeai as genai
    from gemini_summarizer import gemini_summarizer
    print("[OK] Gemini summarizer loaded for enhanced text summarization")
except ImportError:
    print("[INFO] Gemini summarizer not available - using fallback methods")

# Lazy import for T5 keyword extraction model
t5_model = None
t5_tokenizer = None

def _load_t5_model():
    global t5_model, t5_tokenizer
    if t5_model is None:
        # Check if T5 is enabled
        if not os.environ.get('ENABLE_T5_KEYWORDS', 'true').lower() in ('true', '1', 'yes'):
            print("[INFO] T5 keyword extraction disabled")
            return
            
        try:
            from transformers import T5ForConditionalGeneration, T5Tokenizer
            model_name = os.environ.get('T5_MODEL_PATH', 't5-small')
            
            # Try local model first
            local_model_path = os.path.join(os.path.dirname(__file__), 'topic_keyword_model')
            if os.path.exists(local_model_path):
                try:
                    t5_tokenizer = T5Tokenizer.from_pretrained(local_model_path)
                    t5_model = T5ForConditionalGeneration.from_pretrained(local_model_path)
                    print("[OK] T5 local keyword extraction model loaded successfully")
                    return
                except Exception as e:
                    print(f"[WARN] Local T5 model failed: {e}")
            
            # Fallback to Hugging Face model
            print(f"[INFO] Loading T5 model: {model_name}")
            t5_tokenizer = T5Tokenizer.from_pretrained(model_name)
            t5_model = T5ForConditionalGeneration.from_pretrained(model_name)
            print(f"[OK] T5 keyword extraction model loaded: {model_name}")
            
        except ImportError as e:
            print(f"[WARN] Transformers not installed: {e}")
            print("[INFO] Install with: pip install transformers torch")
        except Exception as e:
            print(f"[ERROR] T5 model loading failed: {e}")

# Transformers disabled to improve startup speed - using Gemini API instead

STOPWORDS = {
    'the', 'and', 'for', 'that', 'with', 'from', 'this', 'will', 'have', 'your', 'about', 'their', 'they',
    'them', 'when', 'where', 'which', 'were', 'into', 'would', 'could', 'should', 'these', 'those', 'there',
    'here', 'shall', 'been', 'being', 'over', 'under', 'such', 'than', 'then', 'also', 'because', 'while',
    'between', 'through', 'other', 'more', 'most', 'some', 'many', 'very', 'each', 'much', 'upon', 'within',
    'without', 'after', 'before', 'around', 'among'
}
WORD_PATTERN = re.compile(r"[A-Za-z']+")
SENTENCE_SPLIT_PATTERN = re.compile(r'(?<=[.!?])\s+')


class InMemoryInsertResult:
    def __init__(self, inserted_id):
        self.inserted_id = inserted_id


class InMemoryUsersCollection:
    def __init__(self):
        self._items = []
        self._next_id = 1

    def create_index(self, *args, **kwargs):
        return None

    def _match(self, document, filter_query):
        for key, value in filter_query.items():
            current = document.get(key)
            if key == '_id':
                if str(current) != str(value):
                    return False
            elif current != value:
                return False
        return True

    def find_one(self, filter_query):
        for document in self._items:
            if self._match(document, filter_query):
                return document
        return None

    def insert_one(self, document):
        email = document.get('email')
        if email and self.find_one({'email': email}):
            raise DuplicateKeyError('duplicate key error collection: users index: email dup key')
        stored = document.copy()
        stored['_id'] = str(self._next_id)
        self._next_id += 1
        self._items.append(stored)
        return InMemoryInsertResult(stored['_id'])

    def update_one(self, filter_query, update):
        target = self.find_one(filter_query)
        if not target:
            return None
        if '$set' in update:
            target.update(update['$set'])
        return None


class InMemoryChatCollection:
    def __init__(self):
        self._items = {}

    def create_index(self, *args, **kwargs):
        return None

    def find_one(self, filter_query):
        user_id = str(filter_query.get('userId', '')).strip()
        messages = self._items.get(user_id)
        if messages is None:
            return None
        return {'userId': user_id, 'messages': [message.copy() for message in messages]}

    def update_one(self, filter_query, update, upsert=False):
        user_id = str(filter_query.get('userId', '')).strip()
        if user_id not in self._items and not upsert:
            return None
        if '$set' in update and isinstance(update['$set'].get('messages'), list):
            self._items[user_id] = [message.copy() for message in update['$set']['messages']]
        elif '$push' in update and update['$push'].get('messages') is not None:
            entry = update['$push']['messages']
            existing = self._items.setdefault(user_id, [])
            existing.append(entry.copy() if isinstance(entry, dict) else entry)
        return None


class FirestoreUsersCollection:
    def __init__(self, client):
        self._collection = client.collection('users')

    def create_index(self, *args, **kwargs):
        return None

    def _format_document(self, snapshot):
        data = snapshot.to_dict() or {}
        data['_id'] = snapshot.id
        return data

    def find_one(self, filter_query):
        filter_query = filter_query or {}
        if '_id' in filter_query:
            document = self._collection.document(str(filter_query['_id'])).get()
            if document.exists:
                return self._format_document(document)
            return None
        query = self._collection
        for key, value in filter_query.items():
            query = query.where(key, '==', value)
        snapshots = list(query.limit(1).stream())
        if snapshots:
            return self._format_document(snapshots[0])
        return None

    def insert_one(self, document):
        email = document.get('email')
        if email and self.find_one({'email': email}):
            raise DuplicateKeyError('duplicate key error collection: users index: email dup key')
        doc_ref = self._collection.document()
        doc_ref.set(document.copy())
        return InMemoryInsertResult(doc_ref.id)

    def update_one(self, filter_query, update):
        target = self.find_one(filter_query)
        if not target:
            return None
        if '$set' in update:
            self._collection.document(str(target['_id'])).set(update['$set'], merge=True)
        return None


class MongoDBUsersCollection:
    def __init__(self, client, db_name, collection_name):
        self._db = client[db_name]
        self._collection = self._db[collection_name]
        # Create unique index on email
        self._collection.create_index('email', unique=True)

    def create_index(self, *args, **kwargs):
        return None

    def find_one(self, filter_query):
        return self._collection.find_one(filter_query)

    def insert_one(self, document):
        email = document.get('email')
        if email and self.find_one({'email': email}):
            raise DuplicateKeyError('duplicate key error collection: users index: email dup key')
        result = self._collection.insert_one(document.copy())
        return InMemoryInsertResult(str(result.inserted_id))

    def update_one(self, filter_query, update):
        result = self._collection.update_one(filter_query, update)
        return result.modified_count > 0


class FileBasedUsersCollection:
    def __init__(self, file_path):
        self._file_path = file_path
        self._items = []
        self._next_id = 1
        self._load_data()

    def _load_data(self):
        try:
            with open(self._file_path, 'r') as f:
                data = json.load(f)
                self._items = data.get('items', [])
                self._next_id = data.get('next_id', 1)
        except (FileNotFoundError, json.JSONDecodeError):
            self._items = []
            self._next_id = 1

    def _save_data(self):
        data = {
            'items': self._items,
            'next_id': self._next_id
        }
        # Use atomic write to prevent corruption
        import tempfile
        import os
        temp_file = self._file_path + '.tmp'
        with open(temp_file, 'w') as f:
            json.dump(data, f, indent=2, default=lambda x: x.isoformat() if isinstance(x, datetime) else str(x))
        os.replace(temp_file, self._file_path)

    def create_index(self, *args, **kwargs):
        return None

    def _match(self, document, filter_query):
        for key, value in filter_query.items():
            current = document.get(key)
            if key == '_id':
                if str(current) != str(value):
                    return False
            elif current != value:
                return False
        return True

    def find_one(self, filter_query):
        for document in self._items:
            if self._match(document, filter_query):
                return document
        return None

    def insert_one(self, document):
        email = document.get('email')
        if email and self.find_one({'email': email}):
            raise DuplicateKeyError('duplicate key error collection: users index: email dup key')
        stored = document.copy()
        stored['_id'] = str(self._next_id)
        self._next_id += 1
        self._items.append(stored)
        self._save_data()
        return InMemoryInsertResult(stored['_id'])

    def update_one(self, filter_query, update):
        target = self.find_one(filter_query)
        if not target:
            return None
        if '$set' in update:
            target.update(update['$set'])
            self._save_data()
        return True


def initialize_firebase_firestore():
    _load_firebase()
    if not firebase_admin or not credentials or not firestore:
        return None
    try:
        firebase_app = firebase_admin.get_app()
    except ValueError:
        firebase_app = None
    if firebase_app and firestore:
        try:
            return firestore.client(app=firebase_app)
        except Exception:
            return None
    options = {}
    project_id = os.environ.get('FIREBASE_PROJECT_ID') or os.environ.get('GOOGLE_CLOUD_PROJECT')
    if project_id:
        options['projectId'] = project_id
    cred = None
    credentials_json = os.environ.get('FIREBASE_CREDENTIALS_JSON')
    credentials_file = os.environ.get('FIREBASE_CREDENTIALS_FILE')
    if credentials_json:
        try:
            cred = credentials.Certificate(json.loads(credentials_json))
        except Exception:
            cred = None
    if not cred and credentials_file and os.path.exists(credentials_file):
        try:
            cred = credentials.Certificate(credentials_file)
        except Exception:
            cred = None
    if not cred:
        fallback_path = os.environ.get('FIREBASE_APPLICATION_CREDENTIALS') or os.environ.get('GOOGLE_APPLICATION_CREDENTIALS')
        if fallback_path and os.path.exists(fallback_path):
            try:
                cred = credentials.Certificate(fallback_path)
            except Exception:
                cred = None
    if not cred:
        try:
            cred = credentials.ApplicationDefault()
        except Exception:
            return None
    try:
        firebase_app = firebase_admin.initialize_app(cred, options or None)
    except ValueError:
        try:
            firebase_app = firebase_admin.get_app()
        except Exception:
            return None
    except Exception:
        return None
    try:
        return firestore.client(app=firebase_app)
    except Exception:
        return None


app = Flask(__name__)
app.secret_key = os.environ.get('FLASK_SECRET_KEY', 'your-secret-key-here')

SUPPORTED_SUMMARY_COMMANDS = {'summarize', 'summarize this', 'summarize topic', 'summarize this topic'}
SUPPORTED_QUIZ_COMMANDS = {'generate questions', 'generate 5 questions', 'generate quiz', 'generate quiz questions'}

mongo_uri = os.environ.get('MONGODB_URI', 'mongodb://localhost:27017')
mongo_db_name = os.environ.get('MONGODB_DB', 'ai_exam_app')

# Initialize database connection
mongo_client = None
db = None
quiz_results_collection = None
study_sessions_collection = None
generated_content_collection = None

try:
    if mongo_uri and MongoClient:
        # Enhanced connection with better timeout handling
        mongo_client = MongoClient(
            mongo_uri, 
            serverSelectionTimeoutMS=30000,
            connectTimeoutMS=30000,
            socketTimeoutMS=30000,
            maxPoolSize=10,
            retryWrites=True
        )
        
        # Test the connection with timeout
        mongo_client.admin.command('ping')
        db = mongo_client[mongo_db_name]
        
        # Test database access
        db.command('ping')
        
        users_collection = MongoDBUsersCollection(mongo_client, mongo_db_name, 'users')
        
        # Initialize collections for basic functionality only
        quiz_results_collection = None
        study_sessions_collection = None
        generated_content_collection = None
        user_stats_collection = None
        
        print("[OK] Connected to MongoDB - using persistent storage")
        print(f"Database: {mongo_db_name}")
    else:
        raise Exception("MongoDB URI not configured")
except Exception as e:
    print(f"X MongoDB connection failed: {e} - using file-based storage")
    mongo_client = None
    db = None
    quiz_results_collection = None
    study_sessions_collection = None
    generated_content_collection = None
    user_stats_collection = None
    users_collection = FileBasedUsersCollection('users.json')

firebase_firestore_client = None

jwt_secret = os.environ.get('JWT_SECRET', app.secret_key)
jwt_algorithm = 'HS256'
jwt_expiration_minutes = int(os.environ.get('JWT_EXP_MINUTES', '120'))

google_client_id = os.environ.get('GOOGLE_CLIENT_ID')
google_client_secret = os.environ.get('GOOGLE_CLIENT_SECRET')
google_redirect_uri = os.environ.get('GOOGLE_REDIRECT_URI', 'http://localhost:5000/auth/google/callback')

# Initialize Ollama
ollama_base_url = os.environ.get('OLLAMA_BASE_URL', 'http://localhost:11434')
ollama_model = os.environ.get('OLLAMA_MODEL', 'mistral:latest')

def should_enable_ollama():
    value = os.environ.get('ENABLE_OLLAMA')
    if value is None:
        return True
    return value.lower() in ('1', 'true', 'yes', 'on')

def initialize_ollama():
    """Check if Ollama is available and has the required model"""
    global OLLAMA_AVAILABLE
    if not should_enable_ollama():
        print("! Ollama disabled via ENABLE_OLLAMA environment variable")
        return False
    try:
        # Check if Ollama server is running
        response = requests.get(f"{ollama_base_url}/api/version", timeout=5)
        if not response.ok:
            print(f"X Ollama server not responding: {response.status_code}")
            return False
        
        # Check if the required model is available
        models_response = requests.get(f"{ollama_base_url}/api/tags", timeout=5)
        if models_response.ok:
            models = models_response.json().get('models', [])
            model_names = [model.get('name', '') for model in models]
            if ollama_model in model_names:
                print(f"[OK] Ollama connected with model: {ollama_model}")
                return True
            else:
                print(f"X Ollama model '{ollama_model}' not found. Available: {model_names}")
                print(f"  Run: ollama pull {ollama_model}")
                return False
        else:
            print("X Failed to get Ollama models list")
            return False
    except Exception as e:
        print(f"X Ollama connection failed: {e}")
        return False

# Initialize Ollama at startup (disabled for AI Assistant)
OLLAMA_AVAILABLE = initialize_ollama()

# Study Assistant configuration - template-based only
AI_ASSISTANT_USE_TEMPLATES_ONLY = os.environ.get('AI_ASSISTANT_USE_TEMPLATES_ONLY', 'true').lower() == 'true'

# Initialize Gemini API
GEMINI_AVAILABLE = False
try:
    from gemini_service import validate_gemini_config, get_gemini_service, GeminiAPIError
    GEMINI_AVAILABLE = validate_gemini_config()
    if GEMINI_AVAILABLE:
        print("[OK] Gemini API integration: ENABLED")
    else:
        print("[ERROR] Gemini API integration: DISABLED - Check GEMINI_API_KEY")
except Exception as e:
    print(f"[ERROR] Gemini API initialization failed: {e}")
    GEMINI_AVAILABLE = False

def call_ollama(prompt, max_tokens=300, temperature=0.7):
    """Enhanced Ollama API call with better parameters"""
    try:
        response = requests.post(
            f"{ollama_base_url}/api/generate",
            json={
                "model": ollama_model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "num_predict": max_tokens,
                    "temperature": temperature,
                    "top_p": 0.9,
                    "repeat_penalty": 1.1,
                    "stop": ["\n\n\n", "---"]
                }
            },
            timeout=30
        )
        if response.ok:
            result = response.json().get('response', '').strip()
            if result:
                print(f"[DEBUG] Ollama response length: {len(result)} chars")
                return result
            else:
                print("[WARN] Ollama returned empty response")
                return None
        else:
            print(f"[ERROR] Ollama API error: {response.status_code}")
            return None
    except requests.exceptions.Timeout:
        print("[ERROR] Ollama request timeout")
        return None
    except Exception as e:
        print(f"[ERROR] Ollama call failed: {e}")
        return None

def sanitize_email(email):
    return (email or '').strip().lower()

def create_token(user_id, name, email):
    payload = {
        'sub': user_id,
        'name': name,
        'email': email,
        'iat': datetime.utcnow(),
        'exp': datetime.utcnow() + timedelta(minutes=jwt_expiration_minutes)
    }
    token = jwt.encode(payload, jwt_secret, algorithm=jwt_algorithm)
    if isinstance(token, bytes):
        token = token.decode('utf-8')
    return token

def serialize_user(user, name_override=None):
    created_at = user.get('created_at')
    if isinstance(created_at, datetime):
        created_at_value = created_at.isoformat()
    else:
        created_at_value = created_at
    return {
        'id': str(user['_id']),
        'name': name_override or user.get('name', ''),
        'email': user.get('email', ''),
        'createdAt': created_at_value,
        'authProvider': user.get('auth_provider', 'local')
    }

def normalize_user_id(user):
    if not user:
        return ''
    identifier = user.get('_id') or user.get('id') or user.get('userId')
    if identifier is None:
        return ''
    if isinstance(identifier, (int, float)):
        return str(int(identifier))
    if ObjectId and isinstance(identifier, ObjectId):
        return str(identifier)
    return str(identifier)


def build_google_flow(state=None):
    _load_google_auth()
    if not Flow or not google_client_id or not google_client_secret:
        return None
    client_config = {
        'web': {
            'client_id': google_client_id,
            'client_secret': google_client_secret,
            'auth_uri': 'https://accounts.google.com/o/oauth2/auth',
            'token_uri': 'https://oauth2.googleapis.com/token'
        }
    }
    flow = Flow.from_client_config(
        client_config,
        scopes=[
            'https://www.googleapis.com/auth/userinfo.email',
            'https://www.googleapis.com/auth/userinfo.profile',
            'openid'
        ],
        state=state
    )
    flow.redirect_uri = google_redirect_uri
    return flow


def extract_pdf_text(data):
    _load_pypdf2()
    if not PyPDF2:
        return ''
    try:
        reader = PyPDF2.PdfReader(io.BytesIO(data))
        parts = []
        for page in reader.pages:
            parts.append(page.extract_text() or '')
        return '\n'.join(parts)
    except Exception:
        return ''


def extract_docx_text(data):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as doc:
            xml = doc.read('word/document.xml')
    except Exception:
        return ''
    try:
        tree = ET.fromstring(xml)
    except ET.ParseError:
        return ''
    parts = []
    for elem in tree.iter():
        if elem.tag.endswith('}t') and elem.text:
            parts.append(elem.text)
    return ' '.join(parts)


def extract_file_content(file_storage):
    data = file_storage.read() or b''
    filename = (file_storage.filename or '').lower()
    if filename.endswith('.txt'):
        return data.decode('utf-8', errors='ignore')
    if filename.endswith('.pdf'):
        return extract_pdf_text(data)
    if filename.endswith('.docx'):
        return extract_docx_text(data)
    if filename.endswith('.doc'):
        return ''
    return data.decode('utf-8', errors='ignore')


def split_sentences(text):
    return [segment.strip() for segment in SENTENCE_SPLIT_PATTERN.split(text) if segment.strip()]


# Removed heavy ML model globals - using Gemini API instead


def generate_enhanced_summary(text):
    """Generate 4-6 bullet points summarizing the text using Gemini API"""
    if not text.strip():
        return 'No content to summarize.'
    
    if not GEMINI_AVAILABLE:
        return generate_fallback_summary(text)
    
    try:
        service = get_gemini_service()
        return service.generate_summary(text)
    except GeminiAPIError as e:
        print(f"Gemini summarization failed: {e}")
        return generate_fallback_summary(text)
    except Exception as e:
        print(f"Unexpected error in summarization: {e}")
        return generate_fallback_summary(text)

def generate_fallback_summary(text):
    """Fallback: Extract key sentences and create condensed summary with proper bullets"""
    if not text or len(text.strip()) < 20:
        return '• Unable to summarize'
    
    text_cleaned = ' '.join(text.split())
    sentences = [s.strip() for s in text_cleaned.split('.') if s.strip() and len(s.strip()) > 10]
    
    if not sentences:
        words = text_cleaned.split()
        return '• ' + ' '.join(words[:20]) if words else '• Unable to summarize'
    
    result = []
    
    for sent in sentences:
        words = sent.split()
        
        if not words:
            continue
        
        # Create shorter, more concise bullets
        if len(words) > 15:
            condensed = ' '.join(words[:15])
        else:
            condensed = sent
        
        if len(condensed) >= 10 and len(condensed) <= 120:
            result.append(f'• {condensed}')
            
            if len(result) >= 4:
                break
    
    # Ensure we have at least 3 bullets
    if len(result) < 3:
        for sent in sentences:
            if sent and len(sent) >= 10:
                item = sent[:100].strip()
                if len(item) >= 10 and f'• {item}' not in result:
                    result.append(f'• {item}')
                    if len(result) >= 4:
                        break
    
    if not result:
        words = []
        for sent in sentences:
            words.extend(sent.split())
            if len(words) >= 15:
                break
        return '• ' + ' '.join(words[:15]) if len(words) >= 10 else '• Unable to summarize'
    
    return '\n'.join(result[:4])



def summarize_text(text, length_pref='medium', style='bullet'):
    """Legacy function - redirects to enhanced summarization"""
    return generate_enhanced_summary(text)

def create_extractive_summary(text, max_length=180):
    """Create summary by extracting key sentences - legacy function"""
    return generate_enhanced_summary(text)


def get_question_generator():
    """Disabled - using Gemini API instead"""
    raise RuntimeError('Using Gemini API for question generation')


def format_question_payload(strings):
    payload = []
    for entry in strings:
        cleaned = (entry or '').strip()
        if not cleaned:
            continue
        payload.append({
            'question': cleaned,
            'options': None,
            'answer': '',
            'explanation': ''
        })
    return payload


def generate_question_items(text, max_questions, question_type='mcq', difficulty='medium', mode='topic', fallback_source=None):
    """Generate exactly max_questions MCQ questions using Gemini API for text content or templates for topics"""
    value = (text or '').strip()
    source = value if value else (fallback_source or '').strip()
    
    if not source:
        return []
    
    # For text mode, use Gemini API to generate questions from the actual text content
    if mode == 'text' and len(source) > 50:
        try:
            import google.generativeai as genai
            
            api_key = os.environ.get('GEMINI_API_KEY')
            if api_key:
                genai.configure(api_key=api_key)
                model = genai.GenerativeModel('gemini-2.5-flash')
                
                prompt = f"""
You are an MCQ generator.

Generate exactly {max_questions} multiple-choice questions ONLY from the text provided below.

STRICT RULES:
1. Use ONLY the information inside the text.
2. Do NOT use outside knowledge.
3. Produce EXACTLY {max_questions} questions — not less, not more.
4. Each question must be directly answerable from the text.
5. Use this format:

Question 1:
A)
B)
C)
D)
Correct Answer:

Text:
{source[:1500]}
"""
                
                response = model.generate_content(prompt)
                if response.text:
                    parsed_questions = parse_gemini_questions(response.text, max_questions)
                    if parsed_questions:
                        return parsed_questions
        except Exception as e:
            print(f"Gemini text question generation failed: {e}")
    
    # Fallback to template questions for topics or when Gemini fails
    topic = source.lower()
    
    if 'machine learning' in topic or 'ml' in topic:
        base_questions = [
            {"question": "What type of learning algorithm uses labeled training data?", "options": ["A) Supervised learning", "B) Unsupervised learning", "C) Reinforcement learning", "D) Transfer learning"], "answer": "A) Supervised learning"},
            {"question": "Which algorithm is commonly used for classification tasks?", "options": ["A) K-means clustering", "B) Decision trees", "C) PCA", "D) DBSCAN"], "answer": "B) Decision trees"},
            {"question": "What happens when a model memorizes training data too well?", "options": ["A) Underfitting", "B) Overfitting", "C) Perfect learning", "D) Regularization"], "answer": "B) Overfitting"},
            {"question": "Which metric is used to evaluate classification model performance?", "options": ["A) Mean Squared Error", "B) R-squared", "C) Accuracy", "D) RMSE"], "answer": "C) Accuracy"},
            {"question": "What is the main goal of feature engineering in ML?", "options": ["A) Reduce model complexity", "B) Improve model performance", "C) Speed up training", "D) Visualize data"], "answer": "B) Improve model performance"},
            {"question": "What is cross-validation used for in machine learning?", "options": ["A) Data cleaning", "B) Model evaluation", "C) Feature selection", "D) Data visualization"], "answer": "B) Model evaluation"},
            {"question": "Which technique helps prevent overfitting?", "options": ["A) Adding more features", "B) Regularization", "C) Increasing training data size", "D) Using complex models"], "answer": "B) Regularization"},
            {"question": "What does gradient descent optimize?", "options": ["A) Model accuracy", "B) Training speed", "C) Cost function", "D) Data quality"], "answer": "C) Cost function"},
            {"question": "Which is an example of unsupervised learning?", "options": ["A) Linear regression", "B) Decision trees", "C) K-means clustering", "D) Logistic regression"], "answer": "C) K-means clustering"},
            {"question": "What is the purpose of a validation set?", "options": ["A) Training the model", "B) Testing final performance", "C) Tuning hyperparameters", "D) Data preprocessing"], "answer": "C) Tuning hyperparameters"}
        ]
        questions = (base_questions * ((max_questions // len(base_questions)) + 1))[:max_questions]
    elif 'cloud computing' in topic or 'cloud' in topic:
        base_questions = [
            {"question": "What does IaaS stand for in cloud computing?", "options": ["A) Infrastructure as a Service", "B) Internet as a Service", "C) Integration as a Service", "D) Information as a Service"], "answer": "A) Infrastructure as a Service"},
            {"question": "Which cloud deployment model offers the highest level of control?", "options": ["A) Public cloud", "B) Private cloud", "C) Hybrid cloud", "D) Community cloud"], "answer": "B) Private cloud"},
            {"question": "What is the main advantage of cloud scalability?", "options": ["A) Fixed costs", "B) Limited resources", "C) Automatic resource adjustment", "D) Manual configuration"], "answer": "C) Automatic resource adjustment"},
            {"question": "Which service model provides complete applications over the internet?", "options": ["A) IaaS", "B) PaaS", "C) SaaS", "D) FaaS"], "answer": "C) SaaS"},
            {"question": "What is a key benefit of cloud computing's pay-as-you-go model?", "options": ["A) Higher upfront costs", "B) Cost efficiency", "C) Fixed pricing", "D) Limited usage"], "answer": "B) Cost efficiency"},
            {"question": "What does PaaS provide to developers?", "options": ["A) Only storage", "B) Development platform and tools", "C) Only networking", "D) Hardware only"], "answer": "B) Development platform and tools"},
            {"question": "Which is a characteristic of public cloud?", "options": ["A) Single tenant", "B) Multi-tenant shared resources", "C) On-premises only", "D) No internet access"], "answer": "B) Multi-tenant shared resources"},
            {"question": "What is cloud elasticity?", "options": ["A) Fixed resource allocation", "B) Manual scaling only", "C) Automatic scaling based on demand", "D) No scaling capability"], "answer": "C) Automatic scaling based on demand"},
            {"question": "Which is a major cloud service provider?", "options": ["A) AWS", "B) Local ISP", "C) Hardware vendor", "D) Software retailer"], "answer": "A) AWS"},
            {"question": "What is the main benefit of cloud backup?", "options": ["A) Local storage only", "B) Disaster recovery and accessibility", "C) Slower access", "D) Higher costs"], "answer": "B) Disaster recovery and accessibility"}
        ]
        questions = (base_questions * ((max_questions // len(base_questions)) + 1))[:max_questions]
    elif 'cybersecurity' in topic or 'security' in topic:
        base_questions = [
            {"question": "What does the CIA triad represent in cybersecurity?", "options": ["A) Confidentiality, Integrity, Availability", "B) Control, Identity, Access", "C) Cyber, Information, Analysis", "D) Central, Intelligence, Agency"], "answer": "A) Confidentiality, Integrity, Availability"},
            {"question": "Which attack method tricks users into revealing sensitive information?", "options": ["A) DDoS attack", "B) Phishing", "C) SQL injection", "D) Buffer overflow"], "answer": "B) Phishing"},
            {"question": "What is the primary purpose of encryption?", "options": ["A) Speed up data transfer", "B) Compress files", "C) Protect data confidentiality", "D) Backup data"], "answer": "C) Protect data confidentiality"},
            {"question": "Which authentication factor is 'something you know'?", "options": ["A) Fingerprint", "B) Password", "C) Smart card", "D) Retina scan"], "answer": "B) Password"},
            {"question": "What does a firewall primarily control?", "options": ["A) User passwords", "B) Network traffic", "C) File permissions", "D) System updates"], "answer": "B) Network traffic"},
            {"question": "What is multi-factor authentication?", "options": ["A) Using multiple passwords", "B) Combining different authentication methods", "C) Single sign-on", "D) Password complexity"], "answer": "B) Combining different authentication methods"},
            {"question": "Which is a common type of malware?", "options": ["A) Antivirus", "B) Firewall", "C) Ransomware", "D) VPN"], "answer": "C) Ransomware"},
            {"question": "What is the purpose of penetration testing?", "options": ["A) Installing software", "B) Finding security vulnerabilities", "C) Data backup", "D) Network setup"], "answer": "B) Finding security vulnerabilities"},
            {"question": "What does HTTPS provide?", "options": ["A) Faster browsing", "B) Encrypted web communication", "C) Better graphics", "D) Automatic updates"], "answer": "B) Encrypted web communication"},
            {"question": "Which is a social engineering attack?", "options": ["A) DDoS", "B) SQL injection", "C) Pretexting", "D) Buffer overflow"], "answer": "C) Pretexting"}
        ]
        questions = (base_questions * ((max_questions // len(base_questions)) + 1))[:max_questions]
    elif 'data science' in topic or 'data' in topic:
        base_questions = [
            {"question": "What is the first step in the data science process?", "options": ["A) Model building", "B) Data collection", "C) Data visualization", "D) Result interpretation"], "answer": "B) Data collection"},
            {"question": "Which Python library is most commonly used for data manipulation?", "options": ["A) NumPy", "B) Pandas", "C) Matplotlib", "D) Scikit-learn"], "answer": "B) Pandas"},
            {"question": "What does EDA stand for in data science?", "options": ["A) Experimental Data Analysis", "B) Exploratory Data Analysis", "C) Extended Data Analysis", "D) External Data Analysis"], "answer": "B) Exploratory Data Analysis"},
            {"question": "Which visualization is best for showing correlation between variables?", "options": ["A) Bar chart", "B) Pie chart", "C) Scatter plot", "D) Line graph"], "answer": "C) Scatter plot"},
            {"question": "What is the purpose of data cleaning in data science?", "options": ["A) Reduce file size", "B) Remove errors and inconsistencies", "C) Speed up processing", "D) Create backups"], "answer": "B) Remove errors and inconsistencies"},
            {"question": "What is feature engineering?", "options": ["A) Building software features", "B) Creating new variables from existing data", "C) Hardware optimization", "D) Database design"], "answer": "B) Creating new variables from existing data"},
            {"question": "Which is a supervised learning algorithm?", "options": ["A) K-means", "B) Linear regression", "C) PCA", "D) DBSCAN"], "answer": "B) Linear regression"},
            {"question": "What is the purpose of cross-validation?", "options": ["A) Data cleaning", "B) Model evaluation", "C) Data collection", "D) Feature selection"], "answer": "B) Model evaluation"},
            {"question": "Which metric is used for regression problems?", "options": ["A) Accuracy", "B) Precision", "C) Mean Squared Error", "D) F1-score"], "answer": "C) Mean Squared Error"},
            {"question": "What is big data characterized by?", "options": ["A) Small datasets only", "B) Volume, Velocity, Variety", "C) Simple analysis", "D) Manual processing"], "answer": "B) Volume, Velocity, Variety"}
        ]
        questions = (base_questions * ((max_questions // len(base_questions)) + 1))[:max_questions]
    else:
        # Generic topic-focused questions
        topic_name = source[:50]
        base_questions = [
            {"question": f"What is the primary focus of {topic_name}?", "options": ["A) Core principles and applications", "B) Historical background only", "C) Theoretical concepts only", "D) Unrelated topics"], "answer": "A) Core principles and applications"},
            {"question": f"Which best describes the importance of {topic_name}?", "options": ["A) Outdated and irrelevant", "B) Highly valuable and practical", "C) Only for academic study", "D) Limited usefulness"], "answer": "B) Highly valuable and practical"},
            {"question": f"How is {topic_name} typically applied?", "options": ["A) In real-world scenarios", "B) Only in laboratories", "C) Never practically used", "D) Only in textbooks"], "answer": "A) In real-world scenarios"},
            {"question": f"What skills are developed through studying {topic_name}?", "options": ["A) Problem-solving and analysis", "B) No useful skills", "C) Only memorization", "D) Irrelevant abilities"], "answer": "A) Problem-solving and analysis"},
            {"question": f"Why should professionals learn about {topic_name}?", "options": ["A) Career advancement opportunities", "B) No professional benefit", "C) Only for personal interest", "D) Waste of time"], "answer": "A) Career advancement opportunities"},
            {"question": f"What makes {topic_name} relevant today?", "options": ["A) Current industry demands", "B) Historical significance only", "C) Academic requirements", "D) No current relevance"], "answer": "A) Current industry demands"},
            {"question": f"How does {topic_name} impact innovation?", "options": ["A) Drives technological advancement", "B) Slows progress", "C) Has no impact", "D) Only theoretical value"], "answer": "A) Drives technological advancement"},
            {"question": f"What is the future outlook for {topic_name}?", "options": ["A) Growing importance and adoption", "B) Declining relevance", "C) Unchanged status", "D) Complete obsolescence"], "answer": "A) Growing importance and adoption"},
            {"question": f"Which industries benefit from {topic_name}?", "options": ["A) Multiple sectors and industries", "B) Only technology sector", "C) No industries", "D) Only academic institutions"], "answer": "A) Multiple sectors and industries"},
            {"question": f"What is the key to mastering {topic_name}?", "options": ["A) Continuous learning and practice", "B) Memorizing facts only", "C) Avoiding practical application", "D) Ignoring updates"], "answer": "A) Continuous learning and practice"}
        ]
        questions = (base_questions * ((max_questions // len(base_questions)) + 1))[:max_questions]
    
    return questions


def prepare_learning_outputs(mode, topic, text_content, file_content, question_count, question_type, difficulty):
    if mode == 'topic':
        summary = ''
        questions = generate_question_items(topic, question_count, question_type, difficulty, mode, fallback_source=topic)
        return summary, questions
    material = file_content if mode == 'file' else text_content
    summary = summarize_text(material)
    question_source = summary if summary else material
    questions = generate_question_items(question_source, question_count, question_type, difficulty, mode, fallback_source=material)
    if isinstance(questions, list) and questions and isinstance(questions[0], str):
        questions = format_question_payload(questions)
    return summary, questions


def extract_keywords_with_model(text, limit=10):
    """Extract keywords using T5 model with enhanced processing"""
    _load_t5_model()
    if t5_model is None or t5_tokenizer is None:
        return None

    try:
        # Enhanced input preparation
        clean_text = ' '.join(text.split())  # Clean whitespace
        input_text = f"extract keywords: {clean_text[:1024]}"
        
        inputs = t5_tokenizer(
            input_text, 
            return_tensors="pt", 
            max_length=512, 
            truncation=True,
            padding=True
        )

        # Enhanced generation parameters
        outputs = t5_model.generate(
            inputs.input_ids,
            max_length=80,
            min_length=10,
            num_beams=6,
            early_stopping=True,
            num_return_sequences=1,
            temperature=0.7,
            do_sample=False,
            repetition_penalty=1.2
        )

        # Enhanced keyword extraction
        generated_text = t5_tokenizer.decode(outputs[0], skip_special_tokens=True)
        
        # Remove task prefix if present
        if generated_text.startswith('extract keywords:'):
            generated_text = generated_text.replace('extract keywords:', '').strip()
        
        # Extract and clean keywords
        keywords = []
        for kw in generated_text.split(','):
            cleaned_kw = kw.strip().lower()
            if cleaned_kw and len(cleaned_kw) > 2 and cleaned_kw not in STOPWORDS:
                keywords.append(cleaned_kw)
        
        # Remove duplicates while preserving order
        unique_keywords = []
        for kw in keywords:
            if kw not in unique_keywords:
                unique_keywords.append(kw)
        
        print(f"[DEBUG] T5 extracted {len(unique_keywords)} keywords")
        return unique_keywords[:limit] if unique_keywords else None
        
    except Exception as e:
        print(f"[ERROR] T5 keyword extraction failed: {e}")
        return None

def extract_technical_keywords(text, limit=10):
    """Fast technical keyword extraction"""
    return extract_fast_keywords(text)

def extract_technical_keywords_fallback(text, limit=10):
    """Rule-based technical keyword extraction"""
    import re
    
    # Extended stopwords list
    stopwords = {
        'the', 'and', 'for', 'that', 'with', 'from', 'this', 'will', 'have', 'your', 'about', 'they',
        'them', 'when', 'where', 'which', 'were', 'into', 'would', 'could', 'should', 'been', 'being',
        'are', 'was', 'can', 'may', 'also', 'such', 'more', 'most', 'some', 'many', 'very', 'much',
        'than', 'then', 'now', 'here', 'there', 'these', 'those', 'other', 'each', 'all', 'any',
        'both', 'few', 'through', 'during', 'before', 'after', 'above', 'below', 'between', 'among',
        'within', 'without', 'against', 'upon', 'under', 'over', 'across', 'around', 'behind',
        'beyond', 'beside', 'beneath', 'inside', 'outside', 'toward', 'towards', 'throughout',
        'including', 'according', 'regarding', 'concerning', 'considering', 'following', 'during',
        'using', 'based', 'related', 'associated', 'connected', 'linked', 'combined', 'together',
        'however', 'therefore', 'furthermore', 'moreover', 'nevertheless', 'nonetheless', 'otherwise',
        'meanwhile', 'subsequently', 'consequently', 'accordingly', 'similarly', 'likewise',
        'example', 'instance', 'case', 'way', 'method', 'approach', 'technique', 'process',
        'system', 'model', 'framework', 'structure', 'component', 'element', 'factor', 'aspect',
        'feature', 'characteristic', 'property', 'attribute', 'quality', 'type', 'kind', 'form',
        'level', 'degree', 'amount', 'number', 'size', 'scale', 'range', 'scope', 'extent',
        'various', 'different', 'multiple', 'several', 'numerous', 'certain', 'specific', 'particular',
        'general', 'common', 'typical', 'standard', 'normal', 'regular', 'usual', 'traditional',
        'conventional', 'classical', 'modern', 'current', 'recent', 'new', 'old', 'existing',
        'available', 'possible', 'potential', 'effective', 'efficient', 'successful', 'important',
        'significant', 'major', 'minor', 'primary', 'secondary', 'main', 'key', 'essential',
        'fundamental', 'basic', 'advanced', 'complex', 'simple', 'easy', 'difficult', 'hard'
    }
    
    # Extract multi-word phrases (2-4 words)
    phrases = []
    
    # Pattern for technical multi-word phrases
    phrase_patterns = [
        r'\b[A-Z][a-z]+\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\b',  # Title Case phrases
        r'\b[a-z]+\s+[a-z]+\s+(?:learning|processing|recognition|analysis|intelligence|computing|networks|algorithms)\b',
        r'\b(?:machine|deep|artificial|natural|computer|data|neural)\s+[a-z]+(?:\s+[a-z]+)?\b',
        r'\b[a-z]+\s+(?:science|technology|engineering|development|programming|software|hardware)\b',
        r'\b(?:big|real|virtual|augmented|cloud|edge|quantum)\s+[a-z]+\b'
    ]
    
    text_lower = text.lower()
    for pattern in phrase_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        for match in matches:
            clean_phrase = match.lower().strip()
            if len(clean_phrase.split()) >= 2 and clean_phrase not in phrases:
                phrases.append(clean_phrase)
    
    # Extract important single technical terms
    technical_terms = {
        'algorithms', 'intelligence', 'automation', 'optimization', 'classification',
        'regression', 'clustering', 'prediction', 'analytics', 'visualization',
        'encryption', 'authentication', 'cybersecurity', 'blockchain', 'cryptocurrency',
        'virtualization', 'containerization', 'microservices', 'scalability', 'reliability',
        'tensorflow', 'pytorch', 'kubernetes', 'docker', 'mongodb', 'postgresql',
        'javascript', 'python', 'java', 'react', 'angular', 'nodejs', 'apis'
    }
    
    # Find technical terms in text
    words = re.findall(r'\b[a-z]+\b', text_lower)
    found_terms = [word for word in words if word in technical_terms and word not in stopwords]
    
    # Combine phrases and terms, remove duplicates
    all_keywords = phrases + list(set(found_terms))
    
    # Score keywords by frequency and importance
    keyword_scores = {}
    for keyword in all_keywords:
        # Count occurrences
        count = text_lower.count(keyword.lower())
        # Bonus for multi-word phrases
        word_bonus = len(keyword.split()) * 2
        # Bonus for technical terms
        tech_bonus = 3 if any(term in keyword for term in technical_terms) else 0
        
        keyword_scores[keyword] = count + word_bonus + tech_bonus
    
    # Sort by score and return top keywords
    sorted_keywords = sorted(keyword_scores.items(), key=lambda x: x[1], reverse=True)
    top_keywords = [kw for kw, _ in sorted_keywords[:limit]]
    
    return ', '.join(top_keywords) if top_keywords else 'data analysis, algorithms, machine learning, artificial intelligence'

def extract_keywords(text, limit=10):
    """Legacy function - redirects to fast extraction"""
    keywords_str = extract_fast_keywords(text)
    return keywords_str.split(', ')[:limit] if keywords_str else []


def generate_topic_keywords(topic, limit=10):
    """Generate technical keywords from a topic using enhanced methods"""
    return extract_technical_keywords(f"The topic is {topic}. This field involves various technical concepts, methodologies, and applications of {topic} in modern technology.", limit)


def generate_fallback_keywords(topic, limit=10):
    """Generate relevant keywords for a topic using dynamic analysis"""
    topic_lower = topic.lower().strip()

    # Expanded topic-keyword mappings with more comprehensive coverage
    topic_keywords = {
        'machine learning': ['machine learning', 'algorithms', 'data', 'training', 'prediction', 'models', 'artificial intelligence', 'supervised learning', 'unsupervised learning'],
        'artificial intelligence': ['artificial intelligence', 'AI', 'neural networks', 'automation', 'intelligence', 'algorithms', 'deep learning', 'machine learning'],
        'data science': ['data science', 'data analysis', 'statistics', 'machine learning', 'python', 'visualization', 'big data', 'analytics'],
        'python': ['python', 'programming', 'coding', 'software development', 'scripting', 'automation', 'libraries', 'django', 'flask'],
        'web development': ['web development', 'html', 'css', 'javascript', 'frontend', 'backend', 'frameworks', 'react', 'node.js'],
        'cloud computing': ['cloud computing', 'AWS', 'Azure', 'GCP', 'scalability', 'virtualization', 'serverless', 'containers', 'kubernetes'],
        'cybersecurity': ['cybersecurity', 'security', 'encryption', 'threats', 'protection', 'authentication', 'firewalls', 'hacking'],
        'database': ['database', 'SQL', 'NoSQL', 'data storage', 'queries', 'relational', 'MongoDB', 'postgresql', 'mysql'],
        'networking': ['networking', 'TCP/IP', 'protocols', 'internet', 'communication', 'routers', 'switches', 'LAN', 'WAN'],
        'software engineering': ['software engineering', 'development', 'coding', 'testing', 'agile', 'version control', 'git', 'CI/CD'],
        'computer science': ['computer science', 'algorithms', 'data structures', 'programming', 'computation', 'theory', 'complexity'],
        'deep learning': ['deep learning', 'neural networks', 'CNN', 'RNN', 'transformers', 'tensorflow', 'pytorch', 'computer vision'],
        'natural language processing': ['NLP', 'natural language processing', 'text analysis', 'sentiment analysis', 'tokenization', 'transformers'],
        'computer vision': ['computer vision', 'image processing', 'opencv', 'CNN', 'object detection', 'image recognition'],
        'blockchain': ['blockchain', 'cryptocurrency', 'bitcoin', 'ethereum', 'decentralized', 'smart contracts', 'distributed ledger'],
        'internet of things': ['IoT', 'internet of things', 'sensors', 'embedded systems', 'connectivity', 'smart devices'],
        'devops': ['devops', 'automation', 'CI/CD', 'docker', 'kubernetes', 'monitoring', 'infrastructure as code'],
        'mobile development': ['mobile development', 'android', 'ios', 'react native', 'flutter', 'app development'],
        'game development': ['game development', 'unity', 'unreal engine', 'graphics', 'physics', 'animation', 'game design'],
        'quantum computing': ['quantum computing', 'qubits', 'superposition', 'entanglement', 'quantum algorithms', 'quantum gates']
    }

    # Try exact match first
    if topic_lower in topic_keywords:
        keywords = topic_keywords[topic_lower][:limit]
        return ', '.join(keywords)

    # Try partial match with better scoring
    best_match = None
    best_score = 0
    for key, keywords in topic_keywords.items():
        score = 0
        if key in topic_lower:
            score += 2  # Exact substring match
        if topic_lower in key:
            score += 1  # Topic contained in key
        # Check for word overlaps
        topic_words = set(topic_lower.split())
        key_words = set(key.split())
        overlap = len(topic_words.intersection(key_words))
        score += overlap

        if score > best_score:
            best_score = score
            best_match = keywords

    if best_match and best_score > 0:
        return ', '.join(best_match[:limit])

    # Enhanced generic fallback: extract meaningful words and add relevant terms
    words = [word.strip() for word in topic_lower.split() if len(word) > 2 and word not in STOPWORDS]

    # Categorize the topic to add relevant terms
    tech_indicators = ['computer', 'software', 'data', 'system', 'network', 'web', 'mobile', 'cloud', 'ai', 'machine', 'learning', 'programming', 'development', 'engineering']
    is_tech_topic = any(indicator in topic_lower for indicator in tech_indicators)

    if words:
        base_keywords = words[:3]  # Use first 3 meaningful words from topic
        if is_tech_topic:
            common_additions = ['concepts', 'fundamentals', 'applications', 'examples', 'overview', 'implementation', 'best practices', 'tools', 'frameworks']
        else:
            common_additions = ['concepts', 'fundamentals', 'applications', 'examples', 'overview', 'principles', 'methods', 'techniques']
        all_keywords = base_keywords + common_additions[:limit - len(base_keywords)]
        return ', '.join(all_keywords[:limit])

    # Ultimate fallback
    return f"{topic}, concepts, fundamentals, applications, examples"


def truncate_text(text, limit=160):
    value = text.strip()
    if len(value) <= limit:
        return value
    truncated = value[:limit].rstrip()
    if ' ' in truncated:
        truncated = truncated[:truncated.rfind(' ')]
    return truncated + '...'


def build_mcq(keyword, sentence, difficulty, subject, question_type=None):
    # 2 LINE QUESTION WITH SHORT OPTIONS
    question = f'What is {keyword} and how does it relate to {subject}?\nConsider its practical applications and significance.'
    
    options = [
        "Key concept",
        "Outdated term", 
        "Simple word",
        "Random idea"
    ]
    
    return {
        'question': question,
        'options': options,
        'answer': "Key concept"
    }


def build_tf(keyword, sentence, subject, index):
    if sentence:
        statement = truncate_text(sentence, 160)
        answer = 'True'
        explanation = sentence
    else:
        if index % 2 == 0:
            statement = f'{keyword.title()} plays a significant role in {subject}.'
            answer = 'True'
            explanation = statement
        else:
            statement = f'{keyword.title()} has no connection to {subject}.'
            answer = 'False'
            explanation = f'{keyword.title()} contributes to {subject}.'
    question = f'True or False: {statement}'
    return {
        'question': question,
        'options': ['True', 'False'],
        'answer': answer,
        'explanation': explanation
    }


def build_short(keyword, sentence, difficulty, subject):
    expected = sentence if sentence else f'{keyword.title()} supports the core themes of {subject}.'
    question = f'Explain how "{keyword}" impacts {subject} at a {difficulty} level.'
    return {
        'question': question,
        'answer': expected,
        'explanation': expected
    }


def build_questions(content, question_type, count, difficulty, mode):
    # FAST QUESTION BUILDING with 2-3 line questions and short options
    questions = []
    topic = content or 'concept'
    
    question_templates = [
        f"What is {topic} and how does it impact practices?\nConsider its role in current applications.",
        f"Why is {topic} considered valuable professionally?\nThink about its practical benefits and advantages.",
        f"How is {topic} implemented in real scenarios?\nConsider various use cases and applications.",
        f"What skills are developed through {topic}?\nFocus on both technical and analytical capabilities.",
        f"Which industries benefit from {topic} principles?\nConsider both traditional and emerging sectors."
    ]
    
    for i in range(count):
        question_text = question_templates[i % len(question_templates)]
        
        if question_type == 'mcq':
            questions.append({
                'question': question_text,
                'options': ["Important concept", "Outdated method", "Simple task", "Irrelevant topic"],
                'answer': "Important concept"
            })
        elif question_type == 'tf':
            questions.append({
                'question': f"{topic} provides significant value professionally.\nIt is widely used across multiple industries.",
                'options': ["True", "False"],
                'answer': "True"
            })
        else:
            questions.append({
                'question': f"Explain the significance of {topic} today.\nDiscuss its key applications and benefits.",
                'answer': f"{topic} is an important concept with practical applications across various fields."
            })
    
    return questions


def resolve_user_from_token(auth_header):
    if not auth_header or not auth_header.startswith('Bearer '):
        return None
    
    token = auth_header.split(' ', 1)[1].strip()
    if not token:
        return None
    
    try:
        payload = jwt.decode(token, jwt_secret, algorithms=[jwt_algorithm])
    except Exception:
        return None
    
    user_id = payload.get('sub')
    if not user_id:
        return None
    
    try:
        if ObjectId and isinstance(user_id, str):
            user_id = ObjectId(user_id)
    except Exception:
        pass
    
    return users_collection.find_one({'_id': user_id})


def get_active_user():
    if getattr(g, 'user', None):
        return g.user
    
    # First try JWT token from Authorization header
    user = resolve_user_from_token(request.headers.get('Authorization'))
    if user:
        g.user = user
        return user
    
    # Fallback to session-based auth
    user_id = session.get('user_id')
    if user_id:
        try:
            if ObjectId and isinstance(user_id, str):
                user_id = ObjectId(user_id)
        except Exception:
            pass
        user = users_collection.find_one({'_id': user_id})
        if user:
            g.user = user
    
    return getattr(g, 'user', None)

# Analytics and tracking functions removed


@app.before_request
def load_user():
    g.user = None
    user = resolve_user_from_token(request.headers.get('Authorization'))
    if user:
        g.user = user
        return
    user_id = session.get('user_id')
    if user_id:
        g.user = users_collection.find_one({'_id': user_id})


@app.route('/')
def home():
    try:
        return render_template('home.html')
    except Exception as e:
        return f'<h1>Error: {str(e)}</h1><p>Check console for details</p>'


def build_standard_response(text):
    cleaned = (text or '').strip()
    if not cleaned:
        return '', None
    sentences = split_sentences(cleaned)
    sections = []
    if sentences:
        sections.append({'type': 'section', 'title': 'Key Points', 'items': sentences[:4]})
    return cleaned, sections if sections else None


def build_quiz_response(question_payload):
    if not question_payload:
        return 'I could not generate quiz questions right now.', None
    items = []
    for item in question_payload[:5]:
        question = item.get('question') if isinstance(item, dict) else str(item)
        if question:
            items.append(question)
    return 'Here are some quiz questions you can practice:', [{'type': 'section', 'title': 'Quiz Questions', 'items': items}] if items else None


def build_summary_response(summary):
    if not summary:
        return 'I was unable to summarize that topic.', None
    sentences = split_sentences(summary)
    return 'Summary:', [{'type': 'section', 'title': 'Summary', 'items': sentences[:5]}] if sentences else None






@app.route('/api/db-status')
def db_status():
    if mongo_client:
        try:
            mongo_client.admin.command('ping')
            return jsonify({'status': 'connected', 'type': 'MongoDB', 'database': mongo_db_name})
        except:
            return jsonify({'status': 'disconnected', 'type': 'file-based'})
    else:
        return jsonify({'status': 'disconnected', 'type': 'file-based'})

@app.route('/api/health')
def health_check():
    """Health check endpoint for monitoring"""
    health_status = {
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat(),
        'services': {
            'gemini_api': GEMINI_AVAILABLE,
            'ollama': OLLAMA_AVAILABLE,
            'database': 'mongodb' if mongo_client else 'file-based'
        }
    }
    
    # Test Gemini API if available
    if GEMINI_AVAILABLE:
        try:
            service = get_gemini_service()
            # Quick test with minimal content
            test_result = service.generate_keywords("test content", limit=3)
            health_status['services']['gemini_test'] = 'pass' if test_result else 'fail'
        except Exception as e:
            health_status['services']['gemini_test'] = f'fail: {str(e)[:50]}'
            health_status['status'] = 'degraded'
    
    status_code = 200 if health_status['status'] == 'healthy' else 503
    return jsonify(health_status), status_code



@app.route('/question-generator')
@app.route('/generate-questions')
def generate_questions():
    return render_template('generate_questions.html')

@app.route('/summarizer')
def summarizer():
    return render_template('summarizer.html')

@app.route('/keyword-generator')
def keyword_generator():
    return render_template('keyword_generator.html')

@app.route('/study-assistant')
def study_assistant():
    return render_template('study_assistant.html')

@app.route('/profile')
def profile():
    # Don't check authentication here - let the frontend handle it
    # This allows the page to load and then check the token via JavaScript
    return render_template('profile.html')

@app.route('/api/profile', methods=['GET'])
@app.route('/api/profile/data', methods=['GET'])
def get_profile_data():
    user = get_active_user()
    if not user:
        return jsonify({'error': 'Not authenticated'}), 401
    
    # Get user stats from database
    user_stats = user.get('stats', {})
    stats = {
        'topics_learned': user_stats.get('topics_generated', 0),
        'summaries_generated': user_stats.get('summaries_generated', 0), 
        'questions_generated': user_stats.get('questions_generated', 0),
        'last_active': user.get('last_active', datetime.utcnow()).isoformat() if isinstance(user.get('last_active'), datetime) else user.get('last_active', datetime.utcnow().isoformat())
    }
    
    profile_data = {
        'id': str(user['_id']),
        'name': user.get('name', ''),
        'email': user.get('email', ''),
        'username': user.get('username', user.get('email', '').split('@')[0]),
        'created_at': user.get('created_at', datetime.utcnow()).isoformat() if isinstance(user.get('created_at'), datetime) else user.get('created_at', datetime.utcnow().isoformat()),
        'auth_provider': user.get('auth_provider', 'local'),
        'profile_picture': user.get('profile_picture', ''),
        'stats': stats
    }
    
    return jsonify(profile_data)

@app.route('/api/profile/update', methods=['POST'])
def update_profile():
    user = get_active_user()
    if not user:
        return jsonify({'error': 'Not authenticated'}), 401
    
    data = request.get_json() or {}
    name = (data.get('name') or '').strip()
    email = sanitize_email(data.get('email'))
    current_password = data.get('currentPassword', '')
    
    if not name or not email:
        return jsonify({'error': 'Name and email are required'}), 400
    
    # For email changes, require current password
    if email != user.get('email'):
        if not current_password:
            return jsonify({'error': 'Current password required for email changes'}), 400
        
        if user.get('password_hash') and not bcrypt.checkpw(current_password.encode('utf-8'), user['password_hash'].encode('utf-8')):
            return jsonify({'error': 'Current password is incorrect'}), 401
    
    # Check if email is already taken by another user
    if email != user.get('email'):
        existing_user = users_collection.find_one({'email': email, '_id': {'$ne': user['_id']}})
        if existing_user:
            return jsonify({'error': 'Email already in use'}), 409
    
    # Update user data
    update_data = {
        'name': name,
        'email': email,
        'updated_at': datetime.utcnow()
    }
    
    try:
        users_collection.update_one({'_id': user['_id']}, {'$set': update_data})
        return jsonify({'message': 'Profile updated successfully'})
    except Exception as e:
        return jsonify({'error': 'Failed to update profile'}), 500

@app.route('/api/profile/change-password', methods=['POST'])
def change_password():
    user = get_active_user()
    if not user:
        return jsonify({'error': 'Not authenticated'}), 401
    
    user_id = str(user['_id'])
    
    # Check rate limiting
    allowed, lockout_time = check_password_attempts(user_id)
    if not allowed:
        return jsonify({
            'error': f'Too many failed attempts. Try again in {int(lockout_time)} seconds.'
        }), 429
    
    data = request.get_json() or {}
    current_password = data.get('currentPassword', '')
    new_password = data.get('newPassword', '')
    confirm_password = data.get('confirmPassword', '')
    
    if not current_password or not new_password or not confirm_password:
        return jsonify({'error': 'All password fields are required'}), 400
    
    if new_password != confirm_password:
        return jsonify({'error': 'New passwords do not match'}), 400
    
    # Validate password strength
    if len(new_password) < 8:
        return jsonify({'error': 'Password must be at least 8 characters long'}), 400
    
    import re
    if not re.search(r'[A-Z]', new_password):
        return jsonify({'error': 'Password must contain at least one uppercase letter'}), 400
    if not re.search(r'[a-z]', new_password):
        return jsonify({'error': 'Password must contain at least one lowercase letter'}), 400
    if not re.search(r'\d', new_password):
        return jsonify({'error': 'Password must contain at least one number'}), 400
    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', new_password):
        return jsonify({'error': 'Password must contain at least one special character'}), 400
    
    # Verify current password
    if not user.get('password_hash'):
        return jsonify({'error': 'Password change not available for this account'}), 400
    
    if not bcrypt.checkpw(current_password.encode('utf-8'), user['password_hash'].encode('utf-8')):
        record_password_attempt(user_id, success=False)
        return jsonify({'error': 'Current password is incorrect'}), 401
    
    # Hash new password
    new_password_hash = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    
    try:
        users_collection.update_one(
            {'_id': user['_id']}, 
            {'$set': {
                'password_hash': new_password_hash,
                'password_changed_at': datetime.utcnow()
            }}
        )
        
        # Log successful password change
        print(f"[AUDIT] Password changed: User ID {user_id}, Email: {user.get('email', 'N/A')}")
        
        # Clear failed attempts on success
        record_password_attempt(user_id, success=True)
        
        return jsonify({'message': 'Password changed successfully'})
    except Exception as e:
        print(f"[ERROR] Password change failed: {e}")
        return jsonify({'error': 'Failed to change password'}), 500

@app.route('/api/profile/upload-picture', methods=['POST'])
def upload_profile_picture():
    user = get_active_user()
    if not user:
        return jsonify({'error': 'Not authenticated'}), 401
    
    if 'file' not in request.files:
        return jsonify({'error': 'No file uploaded'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    # Validate file type
    allowed_extensions = {'png', 'jpg', 'jpeg', 'gif'}
    if not ('.' in file.filename and file.filename.rsplit('.', 1)[1].lower() in allowed_extensions):
        return jsonify({'error': 'Invalid file type. Only PNG, JPG, JPEG, and GIF are allowed'}), 400
    
    # Validate file size (max 5MB)
    file.seek(0, 2)  # Seek to end
    file_size = file.tell()
    file.seek(0)  # Reset to beginning
    
    if file_size > 5 * 1024 * 1024:  # 5MB
        return jsonify({'error': 'File too large. Maximum size is 5MB'}), 400
    
    try:
        # For now, store as base64 in database (in production, use S3 or similar)
        import base64
        file_data = base64.b64encode(file.read()).decode('utf-8')
        file_extension = file.filename.rsplit('.', 1)[1].lower()
        profile_picture_data = f"data:image/{file_extension};base64,{file_data}"
        
        users_collection.update_one(
            {'_id': user['_id']}, 
            {'$set': {'profile_picture': profile_picture_data}}
        )
        
        return jsonify({
            'message': 'Profile picture uploaded successfully',
            'profile_picture': profile_picture_data
        })
    except Exception as e:
        return jsonify({'error': 'Failed to upload profile picture'}), 500

@app.route('/study-materials')
def study_materials():
    return render_template('study_materials.html')

@app.route('/api/profile/stats', methods=['POST'])
def update_user_stats():
    user = get_active_user()
    if not user:
        return jsonify({'error': 'Not authenticated'}), 401
    
    data = request.get_json() or {}
    stat_type = data.get('type')  # 'topic', 'summary', 'question'
    
    if stat_type not in ['topic', 'summary', 'question']:
        return jsonify({'error': 'Invalid stat type'}), 400
    
    try:
        # Update user stats in database
        stat_field = f"stats.{stat_type}s_generated"
        users_collection.update_one(
            {'_id': user['_id']},
            {
                '$inc': {stat_field: 1},
                '$set': {'last_active': datetime.utcnow()}
            }
        )
        return jsonify({'message': 'Stats updated'})
    except Exception as e:
        return jsonify({'error': 'Failed to update stats'}), 500

@app.route('/api/profile/delete-account', methods=['DELETE'])
def delete_account():
    user = get_active_user()
    if not user:
        return jsonify({'error': 'Not authenticated'}), 401
    
    data = request.get_json() or {}
    password = data.get('password', '')
    
    if not password:
        return jsonify({'error': 'Password is required to delete account'}), 400
    
    # Verify password for account deletion
    if not user.get('password_hash'):
        return jsonify({'error': 'Account deletion not available for this account type'}), 400
    
    if not bcrypt.checkpw(password.encode('utf-8'), user['password_hash'].encode('utf-8')):
        return jsonify({'error': 'Incorrect password'}), 401
    
    try:
        # Log the account deletion for audit purposes
        print(f"[AUDIT] Account deletion: User ID {user['_id']}, Email: {user.get('email', 'N/A')}")
        
        # Delete user account
        users_collection.update_one(
            {'_id': user['_id']}, 
            {'$set': {
                'deleted_at': datetime.utcnow(),
                'status': 'deleted',
                'email': f"deleted_{user['_id']}@deleted.local",
                'password_hash': '',
                'profile_picture': ''
            }}
        )
        
        return jsonify({'message': 'Account deleted successfully'})
    except Exception as e:
        print(f"[ERROR] Account deletion failed: {e}")
        return jsonify({'error': 'Failed to delete account'}), 500





@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/test-auth')
def test_auth():
    return open('test_auth.html').read()



@app.route('/login')
def login():
    next_param = request.args.get('next', '')
    if next_param and not next_param.startswith('/'):
        next_param = ''
    return render_template('login.html', next_destination=next_param)

@app.route('/register')
def register():
    return render_template('register.html')

@app.route('/api/auth/register', methods=['POST'])
def api_register():
    data = request.get_json(force=True) or {}
    name = (data.get('name') or '').strip()
    email = sanitize_email(data.get('email'))
    password = data.get('password') or ''
    confirm_password = data.get('confirmPassword') or ''
    if not name or not email or not password or not confirm_password:
        return jsonify({'error': 'All fields are required'}), 400
    if password != confirm_password:
        return jsonify({'error': 'Passwords do not match'}), 400
    if len(password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters'}), 400
    existing_user = users_collection.find_one({'email': email})
    if existing_user:
        return jsonify({'error': 'User already registered'}), 409
    password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
    username = email.split('@')[0]  # Default username from email
    user_doc = {
        'name': name,
        'email': email,
        'username': username,
        'password_hash': password_hash,
        'auth_provider': 'local',
        'created_at': datetime.utcnow(),
        'profile_picture': '',
        'stats': {
            'topics_generated': 0,
            'summaries_generated': 0,
            'questions_generated': 0
        },
        'last_active': datetime.utcnow()
    }
    try:
        result = users_collection.insert_one(user_doc)
    except DuplicateKeyError:
        return jsonify({'error': 'User already registered'}), 409
    user_doc['_id'] = result.inserted_id
    token = create_token(str(result.inserted_id), name, email)
    return jsonify({'token': token, 'user': serialize_user(user_doc)}), 201

@app.route('/api/auth/login', methods=['POST'])
def api_login():
    data = request.get_json(force=True) or {}
    email = sanitize_email(data.get('email'))
    password = data.get('password') or ''
    if not email or not password:
        return jsonify({'error': 'Email and password are required'}), 400
    user = users_collection.find_one({'email': email})
    print(f"DEBUG: Login attempt for email: {email}")
    print(f"DEBUG: User found: {user is not None}")
    if user:
        print(f"DEBUG: User has password_hash: {'password_hash' in user}")
        if 'password_hash' in user:
            print(f"DEBUG: Password hash length: {len(user['password_hash'])}")
            try:
                password_valid = bcrypt.checkpw(password.encode('utf-8'), user['password_hash'].encode('utf-8'))
                print(f"DEBUG: Password check result: {password_valid}")
            except Exception as e:
                print(f"DEBUG: Password check error: {e}")
                return jsonify({'error': 'Invalid email or password'}), 401
        else:
            print("DEBUG: No password_hash in user")
    if not user or not user.get('password_hash'):
        return jsonify({'error': 'Invalid email or password'}), 401
    if not bcrypt.checkpw(password.encode('utf-8'), user['password_hash'].encode('utf-8')):
        return jsonify({'error': 'Invalid email or password'}), 401
    
    # Update last active on successful login
    users_collection.update_one({'_id': user['_id']}, {'$set': {'last_active': datetime.utcnow()}})
    
    # Also set session for fallback auth
    session['user_id'] = str(user['_id'])
    
    token = create_token(str(user['_id']), user.get('name', ''), email)
    return jsonify({'token': token, 'user': serialize_user(user)}), 200

@app.route('/auth/google')
def google_login():
    next_param = request.args.get('next', '')
    if next_param and next_param.startswith('/'):
        session['after_login_redirect'] = next_param
    flow = build_google_flow()
    if not flow:
        flash('Google login is not configured')
        return redirect(url_for('login'))
    authorization_url, state = flow.authorization_url(prompt='consent', access_type='offline', include_granted_scopes='true')
    session['google_oauth_state'] = state
    return redirect(authorization_url)

@app.route('/auth/google/callback')
def google_callback():
    state = session.pop('google_oauth_state', None)
    flow = build_google_flow(state=state)
    if not flow:
        return redirect(url_for('login'))
    try:
        flow.fetch_token(authorization_response=request.url)
    except Exception:
        flash('Google authentication failed')
        return redirect(url_for('login'))
    credentials = flow.credentials
    session.pop('google_oauth_state', None)
    response = requests.get(
        'https://www.googleapis.com/oauth2/v2/userinfo',
        headers={'Authorization': f'Bearer {credentials.token}'}
    )
    if not response.ok:
        flash('Unable to retrieve Google profile')
        return redirect(url_for('login'))
    profile = response.json()
    email = sanitize_email(profile.get('email'))
    name = (profile.get('name') or profile.get('given_name') or '').strip()
    if not email:
        flash('Google account is missing an email address')
        return redirect(url_for('login'))
    user = users_collection.find_one({'email': email})
    if not user:
        username = email.split('@')[0]  # Default username from email
        user_doc = {
            'name': name,
            'email': email,
            'username': username,
            'password_hash': '',
            'auth_provider': 'google',
            'created_at': datetime.utcnow(),
            'profile_picture': '',
            'stats': {
                'topics_generated': 0,
                'summaries_generated': 0,
                'questions_generated': 0
            },
            'last_active': datetime.utcnow()
        }
        result = users_collection.insert_one(user_doc)
        user_doc['_id'] = result.inserted_id
        user = user_doc
    else:
        if user.get('auth_provider') != 'google':
            users_collection.update_one({'_id': user['_id']}, {'$set': {'auth_provider': 'google'}})
        # Update last active
        users_collection.update_one({'_id': user['_id']}, {'$set': {'last_active': datetime.utcnow()}})
    # Set session for fallback auth
    session['user_id'] = str(user['_id'])
    
    token = create_token(str(user['_id']), user.get('name', name), email)
    redirect_url = session.pop('after_login_redirect', url_for('home'))
    script = f"<script>localStorage.setItem('authToken', {json.dumps(token)});localStorage.setItem('userName', {json.dumps(user.get('name', name))});window.location.href = {json.dumps(redirect_url)};</script>"
    return script

def generate_study_content_with_gemini(topic, action='study'):
    """Generate study content using Gemini API with fallback"""
    if not GEMINI_AVAILABLE:
        return generate_fallback_content(topic, action)
    
    try:
        service = get_gemini_service()
        content = service.generate_study_content(topic, action)
        print(f"[OK] Study content for '{action}' generated with Gemini")
        return format_ai_response(content, action)
    except GeminiAPIError as e:
        print(f"Gemini study assistant failed: {e}")
        # Try Ollama as fallback
        if OLLAMA_AVAILABLE:
            try:
                if action == 'study':
                    prompt = f"Create a comprehensive study guide for '{topic}'. Include definition, key concepts, applications, and importance."
                elif action == 'summarize':
                    prompt = f"Provide a clear summary of '{topic}' with main definition, key characteristics, applications, and importance."
                elif action == 'simplify':
                    prompt = f"Explain '{topic}' in simple terms for beginners using everyday language."
                else:
                    prompt = f"Provide educational content about '{topic}'."
                
                response = call_ollama(prompt)
                if response and len(response.strip()) > 50:
                    print(f"[OK] Study content for '{action}' generated with Ollama fallback")
                    return format_ai_response(response, action)
            except Exception as e:
                print(f"Ollama fallback failed for {action}: {e}")
        
        # Final fallback to built-in content
        print(f"[INFO] Using fallback content generation for {action}")
        return generate_fallback_content(topic, action)
    except Exception as e:
        print(f"Unexpected error in study content generation: {e}")
        return generate_fallback_content(topic, action)

def format_ai_response(response, action):
    """Format AI response with proper HTML"""
    if action == 'study':
        return f"<h4>Study Guide</h4><p>{response}</p>"
    elif action == 'summarize':
        points = response.split('\n')[:4]
        return "<ul>" + "".join([f"<li>{point.strip()}</li>" for point in points if point.strip()]) + "</ul>"
    elif action == 'questions':
        return f"<div class='mb-3'><p><strong>Questions:</strong></p><p>{response}</p></div>"
    else:
        return f"<p>{response}</p>"

def get_topic_content(topic):
    """Get specific content for known topics"""
    topic_lower = topic.lower()
    
    # Cloud Computing
    if 'cloud' in topic_lower:
        return {
            'definition': 'Cloud computing is the delivery of computing services including servers, storage, databases, networking, software, analytics, and intelligence over the Internet ("the cloud") to offer faster innovation, flexible resources, and economies of scale.',
            'concepts': [
                'Infrastructure as a Service (IaaS) - Virtual machines, storage, networks',
                'Platform as a Service (PaaS) - Development platforms and tools',
                'Software as a Service (SaaS) - Complete applications delivered online',
                'Public, Private, and Hybrid cloud deployment models',
                'Scalability, elasticity, and pay-as-you-go pricing'
            ],
            'applications': 'Used for web hosting, data backup, software development, big data analytics, disaster recovery, and enterprise applications. Major providers include AWS, Microsoft Azure, and Google Cloud Platform.',
            'summary': 'Cloud computing revolutionizes how businesses access and use technology by providing on-demand, scalable computing resources over the internet, reducing costs and increasing flexibility.'
        }
    
    # Cyber Security
    elif 'cyber' in topic_lower or 'security' in topic_lower:
        return {
            'definition': 'Cybersecurity is the practice of protecting systems, networks, and programs from digital attacks. These cyberattacks are usually aimed at accessing, changing, or destroying sensitive information, extorting money, or interrupting normal business processes.',
            'concepts': [
                'Confidentiality, Integrity, and Availability (CIA Triad)',
                'Threat vectors: malware, phishing, social engineering, DDoS attacks',
                'Authentication, authorization, and access control',
                'Encryption and cryptographic protocols',
                'Network security, endpoint protection, and incident response'
            ],
            'applications': 'Essential for protecting financial systems, healthcare records, government data, e-commerce platforms, and personal information. Used in firewalls, antivirus software, intrusion detection systems, and security audits.',
            'summary': 'Cybersecurity is critical in our digital age, requiring multi-layered defense strategies to protect against evolving threats and ensure data privacy and system integrity.'
        }
    
    # Machine Learning
    elif 'machine learning' in topic_lower or 'ml' in topic_lower:
        return {
            'definition': 'Machine Learning is a subset of artificial intelligence that enables computers to learn and make decisions from data without being explicitly programmed for every task.',
            'concepts': [
                'Supervised learning: classification and regression with labeled data',
                'Unsupervised learning: clustering and pattern discovery',
                'Reinforcement learning: learning through rewards and penalties',
                'Neural networks and deep learning architectures',
                'Feature engineering, model training, and performance evaluation'
            ],
            'applications': 'Powers recommendation systems, image recognition, natural language processing, autonomous vehicles, fraud detection, medical diagnosis, and predictive analytics in various industries.',
            'summary': 'Machine learning transforms raw data into intelligent insights and automated decisions, driving innovation across industries from healthcare to finance to entertainment.'
        }
    
    # Data Science
    elif 'data science' in topic_lower:
        return {
            'definition': 'Data Science is an interdisciplinary field that combines statistics, mathematics, programming, and domain expertise to extract meaningful insights and knowledge from structured and unstructured data.',
            'concepts': [
                'Data collection, cleaning, and preprocessing techniques',
                'Statistical analysis and hypothesis testing',
                'Data visualization and exploratory data analysis',
                'Predictive modeling and machine learning algorithms',
                'Big data technologies and distributed computing'
            ],
            'applications': 'Used in business intelligence, market research, scientific research, healthcare analytics, financial modeling, social media analysis, and evidence-based decision making.',
            'summary': 'Data science turns vast amounts of data into actionable insights, helping organizations make informed decisions and discover hidden patterns in complex datasets.'
        }
    
    # Blockchain
    elif 'blockchain' in topic_lower:
        return {
            'definition': 'Blockchain is a distributed ledger technology that maintains a continuously growing list of records (blocks) that are linked and secured using cryptography, creating an immutable and transparent record of transactions.',
            'concepts': [
                'Decentralized network with no central authority',
                'Cryptographic hashing and digital signatures',
                'Consensus mechanisms: Proof of Work, Proof of Stake',
                'Smart contracts and programmable transactions',
                'Immutability and transparency of transaction records'
            ],
            'applications': 'Cryptocurrencies (Bitcoin, Ethereum), supply chain tracking, digital identity verification, voting systems, healthcare records, and decentralized finance (DeFi) applications.',
            'summary': 'Blockchain technology enables trustless, transparent, and secure transactions without intermediaries, revolutionizing how we think about digital ownership and value transfer.'
        }
    
    # Artificial Intelligence
    elif 'artificial intelligence' in topic_lower or topic_lower == 'ai':
        return {
            'definition': 'Artificial Intelligence is the simulation of human intelligence in machines that are programmed to think, learn, and make decisions like humans, encompassing various technologies that enable machines to perform cognitive tasks.',
            'concepts': [
                'Machine learning and deep learning algorithms',
                'Natural language processing and understanding',
                'Computer vision and image recognition',
                'Expert systems and knowledge representation',
                'Neural networks and cognitive computing'
            ],
            'applications': 'Virtual assistants, autonomous vehicles, medical diagnosis, game playing, robotics, language translation, recommendation systems, and automated decision-making processes.',
            'summary': 'AI represents the frontier of technology, aiming to create machines that can perform tasks requiring human-like intelligence, transforming industries and daily life.'
        }
    
    # Default for unknown topics
    else:
        return {
            'definition': f'{topic} is a significant concept that encompasses various principles, methodologies, and applications within its domain of study.',
            'concepts': [
                f'Core principles and foundational theories of {topic}',
                f'Key methodologies and best practices in {topic}',
                f'Current trends and developments in {topic}',
                f'Tools and technologies used in {topic}',
                f'Standards and frameworks governing {topic}'
            ],
            'applications': f'{topic} finds applications across multiple industries and domains, helping professionals solve complex problems and improve processes through systematic approaches and proven methodologies.',
            'summary': f'Understanding {topic} is essential for professionals in related fields, providing the knowledge and skills needed to excel in modern technological and business environments.'
        }

def process_content_for_action(topic, content, action):
    """Process existing content for bonus features"""
    safe_topic = topic.replace('<', '&lt;').replace('>', '&gt;')
    
    if action == 'summarize':
        # Extract key points from the content
        import re
        # Remove HTML tags for processing
        text_content = re.sub(r'<[^>]+>', '', content)
        sentences = [s.strip() for s in text_content.split('.') if s.strip() and len(s.strip()) > 20]
        key_points = sentences[:4] if len(sentences) >= 4 else sentences
        
        return f"""
        <div class="summary-content">
            <h5><i class="fas fa-compress-alt me-2"></i>Summary of {safe_topic}</h5>
            <ul class="list-group list-group-flush">
                {''.join([f'<li class="list-group-item"><i class="fas fa-check-circle text-success me-2"></i>{point.strip()}.</li>' for point in key_points])}
            </ul>
        </div>
        """
    
    elif action == 'questions':
        # Generate interactive quiz questions
        content_data = get_topic_content(topic)
        quiz_html = f"""
        <div class="questions-content">
            <h5><i class="fas fa-question-circle me-2"></i>Quiz for {safe_topic}</h5>
            
            <div class="mb-4 p-3 border rounded quiz-question" data-correct="A">
                <p class="fw-bold">1. What is the main definition of {safe_topic}?</p>
                <form class="quiz-form">
                    <div class="form-check mb-2">
                        <input class="form-check-input" type="radio" name="q1" value="A" id="q1a">
                        <label class="form-check-label" for="q1a">A) {content_data['concepts'][0]}</label>
                    </div>
                    <div class="form-check mb-2">
                        <input class="form-check-input" type="radio" name="q1" value="B" id="q1b">
                        <label class="form-check-label" for="q1b">B) An outdated technology with no current use</label>
                    </div>
                    <div class="form-check mb-2">
                        <input class="form-check-input" type="radio" name="q1" value="C" id="q1c">
                        <label class="form-check-label" for="q1c">C) A simple tool with limited applications</label>
                    </div>
                    <div class="form-check mb-3">
                        <input class="form-check-input" type="radio" name="q1" value="D" id="q1d">
                        <label class="form-check-label" for="q1d">D) None of the above</label>
                    </div>
                    <button type="button" class="btn btn-primary btn-sm" onclick="submitQuizAnswer(this)">Submit</button>
                    <div class="quiz-result mt-2" style="display: none;"></div>
                </form>
            </div>
            
            <div class="mb-4 p-3 border rounded quiz-question" data-correct="A">
                <p class="fw-bold">2. Which is a key application of {safe_topic}?</p>
                <form class="quiz-form">
                    <div class="form-check mb-2">
                        <input class="form-check-input" type="radio" name="q2" value="A" id="q2a">
                        <label class="form-check-label" for="q2a">A) {content_data['applications'][:60]}...</label>
                    </div>
                    <div class="form-check mb-2">
                        <input class="form-check-input" type="radio" name="q2" value="B" id="q2b">
                        <label class="form-check-label" for="q2b">B) Creating unnecessary complications</label>
                    </div>
                    <div class="form-check mb-2">
                        <input class="form-check-input" type="radio" name="q2" value="C" id="q2c">
                        <label class="form-check-label" for="q2c">C) Replacing all existing methods</label>
                    </div>
                    <div class="form-check mb-3">
                        <input class="form-check-input" type="radio" name="q2" value="D" id="q2d">
                        <label class="form-check-label" for="q2d">D) Serving no practical purpose</label>
                    </div>
                    <button type="button" class="btn btn-primary btn-sm" onclick="submitQuizAnswer(this)">Submit</button>
                    <div class="quiz-result mt-2" style="display: none;"></div>
                </form>
            </div>
            
            <div class="mb-4 p-3 border rounded quiz-question" data-correct="A">
                <p class="fw-bold">3. What makes {safe_topic} important?</p>
                <form class="quiz-form">
                    <div class="form-check mb-2">
                        <input class="form-check-input" type="radio" name="q3" value="A" id="q3a">
                        <label class="form-check-label" for="q3a">A) {content_data['summary'][:60]}...</label>
                    </div>
                    <div class="form-check mb-2">
                        <input class="form-check-input" type="radio" name="q3" value="B" id="q3b">
                        <label class="form-check-label" for="q3b">B) It has no real-world value</label>
                    </div>
                    <div class="form-check mb-2">
                        <input class="form-check-input" type="radio" name="q3" value="C" id="q3c">
                        <label class="form-check-label" for="q3c">C) It only works in theory</label>
                    </div>
                    <div class="form-check mb-3">
                        <input class="form-check-input" type="radio" name="q3" value="D" id="q3d">
                        <label class="form-check-label" for="q3d">D) It's completely outdated</label>
                    </div>
                    <button type="button" class="btn btn-primary btn-sm" onclick="submitQuizAnswer(this)">Submit</button>
                    <div class="quiz-result mt-2" style="display: none;"></div>
                </form>
            </div>
        </div>
        """
        
        js_script = '''
        <script>
        window.submitQuizAnswer = function(button) {
            const form = button.closest('.quiz-form');
            const question = button.closest('.quiz-question');
            const selected = form.querySelector('input[type="radio"]:checked');
            const result = form.querySelector('.quiz-result');
            const correct = question.dataset.correct;
            
            if (!selected) {
                alert('Please select an answer');
                return;
            }
            
            const isCorrect = selected.value === correct;
            
            form.querySelectorAll('input').forEach(input => input.disabled = true);
            button.disabled = true;
            
            result.style.display = 'block';
            if (isCorrect) {
                result.innerHTML = '<div class="alert alert-success"><i class="fas fa-check-circle me-2"></i>Correct Answer!</div>';
            } else {
                result.innerHTML = '<div class="alert alert-danger"><i class="fas fa-times-circle me-2"></i>Incorrect Answer! The correct answer is ' + correct + '</div>';
            }
        };
        </script>
        '''
        
        return quiz_html + js_script
    
    elif action == 'simplify':
        # Simplify the content
        content_data = get_topic_content(topic)
        return f"""
        <div class="simplified-content">
            <div class="alert alert-info">
                <h5><i class="fas fa-child me-2"></i>Simple Explanation of {safe_topic}</h5>
                <p><strong>What is it?</strong><br>
                {safe_topic} is basically a way to {content_data['definition'].split('.')[0].lower()}.</p>
                
                <p><strong>Why is it useful?</strong><br>
                It helps people solve problems and make things work better. Think of it as a helpful tool or method.</p>
                
                <p><strong>Where is it used?</strong><br>
                You can find {safe_topic} being used in many different areas like technology, business, and everyday life.</p>
                
                <p><strong>Key takeaway:</strong><br>
                {content_data['summary'].split('.')[0]}.</p>
            </div>
        </div>
        """

def generate_fallback_content(topic, action):
    """Generate topic-specific content when AI services are unavailable"""
    safe_topic = topic.replace('<', '&lt;').replace('>', '&gt;')
    content_data = get_topic_content(topic)
    
    concepts_html = '\n'.join([f'<li>{concept}</li>' for concept in content_data['concepts']])
    return f"""
    <div class="study-content">
        <h4>Study Guide: {safe_topic}</h4>
        <div class="mb-4">
            <h5><i class="fas fa-book me-2"></i>Definition</h5>
            <p>{content_data['definition']}</p>
        </div>
        <div class="mb-4">
            <h5><i class="fas fa-lightbulb me-2"></i>Key Concepts</h5>
            <ul>{concepts_html}</ul>
        </div>
        <div class="mb-4">
            <h5><i class="fas fa-cogs me-2"></i>Applications</h5>
            <p>{content_data['applications']}</p>
        </div>
        <div class="mb-4">
            <h5><i class="fas fa-clipboard-check me-2"></i>Summary</h5>
            <p>{content_data['summary']}</p>
        </div>
    </div>
    """

def prepare_prompt_topic(source_text, mode):
    value = (source_text or '').strip()
    if not value:
        return ''
    if mode == 'topic':
        return truncate_text(value, 160)
    reduced = create_extractive_summary(value, max_length=240)
    if reduced:
        keywords = WORD_PATTERN.findall(value.lower())
        filtered = [word for word in keywords if word not in STOPWORDS and len(word) > 3]
        top_items = []
        for word, _ in Counter(filtered).most_common(4):
            if word not in top_items:
                top_items.append(word)
        if top_items:
            combined = f"{truncate_text(reduced, 220)} Key focus: {', '.join(top_items)}"
            return truncate_text(combined, 260)
        return truncate_text(reduced, 240)
    return truncate_text(value, 240)


def parse_gemini_questions(response_text, count):
    """Parse Gemini API response into question format"""
    questions = []
    lines = [line.strip() for line in response_text.split('\n') if line.strip()]
    
    i = 0
    while i < len(lines) and len(questions) < count:
        line = lines[i]
        
        if line.startswith('Question') and ':' in line:
            question_text = line.split(':', 1)[1].strip()
            options = []
            answer_letter = None
            
            # Get options A, B, C, D
            for j in range(i + 1, min(i + 6, len(lines))):
                if j < len(lines):
                    opt_line = lines[j]
                    if opt_line.startswith(('A)', 'B)', 'C)', 'D)')):
                        options.append(opt_line)
                    elif opt_line.startswith('Correct Answer:'):
                        answer_letter = opt_line.replace('Correct Answer:', '').strip()
                        break
            
            if question_text and len(options) == 4 and answer_letter:
                answer_index = {'A': 0, 'B': 1, 'C': 2, 'D': 3}.get(answer_letter, 0)
                correct_answer = options[answer_index] if answer_index < len(options) else options[0]
                
                questions.append({
                    'question': question_text,
                    'options': options,
                    'answer': correct_answer
                })
            
            i = j + 1 if 'j' in locals() else i + 1
        else:
            i += 1
    
    return questions[:count]

def generate_questions_with_ollama(source_text, mode, count=5):
    """Generate questions using Ollama with enhanced context and better prompts"""
    
    # Try Gemini API first
    try:
        from gemini_integration import generate_questions_with_gemini
        gemini_questions = generate_questions_with_gemini(source_text, count, 'mcq', 'medium')
        if gemini_questions and len(gemini_questions) > 0:
            print(f"[OK] Generated {len(gemini_questions)} questions using Gemini API")
            return gemini_questions
    except Exception as e:
        print(f"Gemini API failed: {e}")
    
    # Enhanced Ollama question generation
    if OLLAMA_AVAILABLE:
        try:
            prompt_topic = prepare_prompt_topic(source_text, mode)
            display_topic = truncate_text(prompt_topic or source_text, 80)
            print(f"[INFO] Generating {count} questions for: {display_topic}")
            
            # Enhanced prompt for better question generation
            enhanced_prompt = (
                f"Generate {count} multiple-choice questions about '{display_topic}'. "
                "Each question should test understanding and knowledge. "
                "Format each question exactly as follows:\n\n"
                "Q1: [Clear, specific question]\n"
                "A) [Correct answer]\n"
                "B) [Plausible wrong answer]\n"
                "C) [Plausible wrong answer]\n"
                "D) [Plausible wrong answer]\n"
                "Answer: A\n\n"
                "Make questions educational and test real knowledge. "
                "Avoid obvious or trivial questions."
            )
            
            response = call_ollama(enhanced_prompt, max_tokens=500, temperature=0.8)
            if response and len(response.strip()) > 100:
                print(f"[DEBUG] Ollama response: {len(response)} characters")
                parsed_questions = parse_ollama_questions(response, count)
                
                if parsed_questions and len(parsed_questions) >= max(1, count // 2):
                    print(f"[OK] Generated {len(parsed_questions)} questions with Ollama")
                    return parsed_questions
                else:
                    print("[WARN] Ollama parsing failed, trying simplified approach...")
                    
                    # Simplified fallback prompt
                    simple_prompt = (
                        f"Create {count} questions about {display_topic}. "
                        "Use this format:\n"
                        "Q: What is [question]?\n"
                        "A: [answer]\n\n"
                        "Keep questions clear and educational."
                    )
                    simple_response = call_ollama(simple_prompt, max_tokens=400)
                    if simple_response:
                        # Convert simple Q&A to MCQ format
                        from convert_simple_to_mcq import convert_simple_to_mcq
                        simple_questions = convert_simple_to_mcq(simple_response, count)
                        if simple_questions:
                            print(f"[OK] Generated {len(simple_questions)} simplified questions")
                            return simple_questions
            else:
                print("[WARN] Ollama response too short or empty")
            
        except Exception as e:
            print(f"[ERROR] Ollama question generation failed: {e}")
    
    print("[INFO] Using fallback question generation")
    return generate_fallback_questions(source_text, mode, count)

def get_topic_context(topic):
    """Get rich contextual information about a topic"""
    topic_lower = topic.lower()
    
    contexts = {
        'computer': {
            'definition': 'Electronic device that processes data using binary logic, consisting of hardware and software components',
            'concepts': ['CPU (Central Processing Unit)', 'RAM (Random Access Memory)', 'Hard drives and SSDs', 'Motherboard', 'Graphics card', 'Operating systems', 'Input/output devices'],
            'technical': ['Clock speed (GHz)', 'Cache memory', 'Bus architecture', 'Instruction sets', 'Multi-core processing', 'Virtual memory', 'File systems'],
            'applications': ['Personal computing', 'Gaming', 'Scientific calculations', 'Database management', 'Web browsing', 'Software development']
        },
        'printer': {
            'definition': 'Output device that creates physical copies of digital documents using various printing technologies',
            'concepts': ['Inkjet printing', 'Laser printing', 'Print resolution (DPI)', 'Color printing (CMYK)', 'Print drivers', 'Paper handling', 'Duplex printing'],
            'technical': ['Piezoelectric inkjet', 'Thermal inkjet', 'Electrophotographic process', 'Toner cartridges', 'Print head technology', 'PostScript language'],
            'applications': ['Document printing', 'Photo printing', 'Label printing', 'Industrial printing', 'Blueprint printing', 'Marketing materials']
        }
    }
    
    for key, context in contexts.items():
        if key in topic_lower:
            return context
    
    return {
        'definition': f'{topic} encompasses various principles and technologies within its domain',
        'concepts': [f'Core {topic} principles', f'{topic} components', f'{topic} methodologies'],
        'technical': [f'{topic} specifications', f'{topic} protocols', f'{topic} implementations'],
        'applications': [f'{topic} use cases', f'{topic} solutions', f'{topic} benefits']
    }

def create_topic_specific_prompt(topic, count):
    """Create contextually rich prompts for topic-specific questions"""
    context_topic = (topic or '').strip()
    subject = truncate_text(context_topic, 160)
    context = get_topic_context(context_topic)
    definition = truncate_text(context['definition'], 260)
    concepts = [truncate_text(item, 60) for item in context['concepts']]
    technical = [truncate_text(item, 60) for item in context['technical']]
    applications = [truncate_text(item, 60) for item in context['applications']]
    
    return f"""You are a technical expert creating {count} multiple-choice questions about {subject}.

TOPIC CONTEXT:
Definition: {definition}
Key Concepts: {', '.join(concepts[:5])}
Technical Aspects: {', '.join(technical[:3])}
Applications: {', '.join(applications[:3])}

CREATE {count} UNIQUE QUESTIONS that test:
1. Technical specifications and components
2. How {subject} works internally
3. Practical applications and use cases
4. Troubleshooting and problem-solving
5. Comparisons and distinctions

Each question MUST be different and test specific {subject} knowledge.

FORMAT EXACTLY:

Q1: [Specific technical question about {subject} components/features]
A) [Correct technical answer]
B) [Wrong but plausible answer]
C) [Wrong but plausible answer]
D) [Wrong but plausible answer]
Answer: A

Q2: [Question about {subject} functionality/process]
A) [Wrong option]
B) [Correct detailed answer]
C) [Wrong option]
D) [Wrong option]
Answer: B

Make each question test real {subject} expertise, not generic knowledge."""

def parse_ollama_questions(response, count):
    """Parse Ollama response into question format"""
    questions = []
    lines = [line.strip() for line in response.split('\n') if line.strip()]
    
    i = 0
    while i < len(lines) and len(questions) < count:
        line = lines[i]
        
        # Look for question start
        if line.startswith(('Q', 'Question')) and ':' in line:
            question_text = line.split(':', 1)[1].strip()
            options = []
            answer_letter = None
            
            # Get options A, B, C, D
            for j in range(i + 1, min(i + 6, len(lines))):
                opt_line = lines[j]
                if opt_line.startswith(('A)', 'B)', 'C)', 'D)')):
                    options.append(opt_line[2:].strip())
                elif opt_line.startswith('Answer:'):
                    answer_letter = opt_line.replace('Answer:', '').strip()
                    break
            
            # Only add if we have question, 4 options, and answer
            if question_text and len(options) == 4 and answer_letter:
                # Find correct answer text
                answer_index = {'A': 0, 'B': 1, 'C': 2, 'D': 3}.get(answer_letter, 0)
                correct_answer = options[answer_index] if answer_index < len(options) else options[0]
                
                questions.append({
                    'question': question_text,
                    'options': options,
                    'answer': correct_answer
                })
            
            i = j + 1
        else:
            i += 1
    
    return questions[:count]

def generate_simple_questions(source_text, count):
    """Generate simple questions that always work"""
    if not source_text:
        source_text = 'general knowledge'
    
    topic = str(source_text)[:50]
    questions = []
    
    templates = [
        {
            "question": f"What is the main focus of {topic}?",
            "options": ["A) Core principles and applications", "B) Historical background only", "C) Theoretical concepts only", "D) Unrelated topics"],
            "answer": "A) Core principles and applications"
        },
        {
            "question": f"Which best describes {topic}?",
            "options": ["A) Valuable and practical", "B) Outdated and irrelevant", "C) Only for academic study", "D) Limited usefulness"],
            "answer": "A) Valuable and practical"
        },
        {
            "question": f"How is {topic} typically applied?",
            "options": ["A) In real-world scenarios", "B) Only in laboratories", "C) Never practically used", "D) Only in textbooks"],
            "answer": "A) In real-world scenarios"
        },
        {
            "question": f"What skills does {topic} develop?",
            "options": ["A) Problem-solving abilities", "B) No useful skills", "C) Only memorization", "D) Irrelevant capabilities"],
            "answer": "A) Problem-solving abilities"
        },
        {
            "question": f"Why is {topic} important?",
            "options": ["A) Career advancement", "B) No practical benefit", "C) Personal interest only", "D) Waste of time"],
            "answer": "A) Career advancement"
        }
    ]
    
    # Select questions up to count
    for i in range(min(count, len(templates))):
        questions.append(templates[i])
    
    # If need more questions, repeat with variations
    while len(questions) < count:
        base_q = templates[len(questions) % len(templates)]
        questions.append(base_q)
    
    return questions[:count]

def generate_fallback_questions(source_text, mode, count):
    """Generate exactly count MCQ questions in strict format - guaranteed to work"""
    if not source_text:
        source_text = 'general knowledge'
    
    topic = source_text if mode == 'topic' else 'the given content'
    topic_lower = topic.lower()
    count = max(1, min(count, 10))  # Ensure valid count
    
    if 'computer' in topic_lower:
        questions = [
            {"question": "What is the central processing unit (CPU) responsible for?", "options": ["A) Executing instructions", "B) Storing data permanently", "C) Displaying graphics", "D) Connecting to internet"], "answer": "A) Executing instructions", "explanation": "CPU executes program instructions and performs calculations."},
            {"question": "Which component provides temporary storage for active programs?", "options": ["A) Hard drive", "B) RAM", "C) CPU cache", "D) Graphics card"], "answer": "B) RAM", "explanation": "RAM provides temporary storage for currently running programs."},
            {"question": "What does the motherboard connect in a computer system?", "options": ["A) Only CPU and RAM", "B) All major components", "C) Only storage devices", "D) Only input devices"], "answer": "B) All major components", "explanation": "Motherboard connects and allows communication between all components."},
            {"question": "Which storage device offers the fastest data access speeds?", "options": ["A) Hard disk drive", "B) Optical drive", "C) Solid state drive", "D) Floppy disk"], "answer": "C) Solid state drive", "explanation": "SSDs use flash memory for much faster data access than HDDs."},
            {"question": "What is the primary function of a computer's operating system?", "options": ["A) Run games only", "B) Manage hardware and software", "C) Browse internet only", "D) Edit documents only"], "answer": "B) Manage hardware and software", "explanation": "OS manages system resources and provides interface for applications."}
        ]
    else:
        # Generic topic-focused questions with proper format
        topic_name = topic[:50]
        questions = [
            {"question": f"What is the main focus of {topic_name}?", "options": ["A) Practical applications and principles", "B) Historical events only", "C) Theoretical concepts only", "D) Unrelated subjects"], "answer": "A) Practical applications and principles", "explanation": f"{topic_name} emphasizes practical applications and core principles."},
            {"question": f"Which statement best describes {topic_name}?", "options": ["A) Outdated and irrelevant", "B) Valuable and widely applicable", "C) Only for academic research", "D) Has limited practical use"], "answer": "B) Valuable and widely applicable", "explanation": f"{topic_name} offers significant value across multiple domains."},
            {"question": f"How is {topic_name} typically implemented?", "options": ["A) In real-world projects", "B) Only in textbooks", "C) Never practically used", "D) Only in laboratories"], "answer": "A) In real-world projects", "explanation": f"{topic_name} is commonly applied in practical, real-world scenarios."},
            {"question": f"What skills does studying {topic_name} develop?", "options": ["A) Critical thinking and problem-solving", "B) No useful skills", "C) Only memorization abilities", "D) Irrelevant capabilities"], "answer": "A) Critical thinking and problem-solving", "explanation": f"Learning {topic_name} enhances analytical and problem-solving abilities."},
            {"question": f"Why is {topic_name} important for professionals?", "options": ["A) Enhances career opportunities", "B) Provides no benefits", "C) Only for personal interest", "D) Wastes valuable time"], "answer": "A) Enhances career opportunities", "explanation": f"Expertise in {topic_name} significantly improves professional prospects."}
        ]
    
    return questions[:count]

# Import performance monitoring
try:
    from performance_monitor import performance_monitor, monitor_request
    performance_monitor.start_monitoring()
except ImportError:
    def monitor_request(func):
        return func
    performance_monitor = None

@app.route('/generate-mcqs', methods=['POST'])
def generate_mcqs():
    data = request.get_json(silent=True) or {}
    text = (data.get('text') or '').strip()
    topic = (data.get('topic') or '').strip()
    count = int(data.get('count', 5))
    
    # Validate count range
    count = max(1, min(count, 20))
    
    if not text and not topic:
        return jsonify({'error': 'Text or topic is required'}), 400
    
    if not GEMINI_AVAILABLE:
        return jsonify({'error': 'AI service not available. Please contact administrator.'}), 503
    
    try:
        service = get_gemini_service()
        
        # Use appropriate generation method with exact count
        if topic:
            questions = service.generate_academic_questions(topic, count)
        else:
            questions = service.generate_questions_from_text(text, count)
        
        # Always return questions if available
        if questions and len(questions) > 0:
            logger.info(f"Generated {len(questions)} questions (requested {count})")
            return jsonify({'result': json.dumps(questions)})
        
        # Fallback: Generate template questions
        from fast_question_generator import get_fast_generator
        fast_gen = get_fast_generator()
        fallback_source = topic if topic else text
        questions = fast_gen.generate_questions_fast(fallback_source, count)
        
        if questions and len(questions) > 0:
            logger.info(f"Generated {len(questions)} template questions (fallback)")
            return jsonify({'result': json.dumps(questions)})
        else:
            return jsonify({'result': json.dumps([])})
            
    except GeminiAPIError as e:
        logger.error(f"Gemini API error in MCQ generation: {e}")
        from fast_question_generator import get_fast_generator
        try:
            fast_gen = get_fast_generator()
            fallback_source = topic if topic else text
            questions = fast_gen.generate_questions_fast(fallback_source, count)
            return jsonify({'result': json.dumps(questions)})
        except:
            return jsonify({'result': json.dumps([])})
    except Exception as e:
        logger.error(f"Unexpected error in MCQ generation: {e}")
        return jsonify({'result': json.dumps([])})

@app.route('/api/generate', methods=['POST'])
def api_generate():
    """Fast question generation with template fallback"""
    start_time = time.time()
    content_type = request.content_type or ''
    uploaded_text = ''
    text = ''
    topic = ''
    if 'multipart/form-data' in content_type:
        mode = request.form.get('mode', 'topic')
        count_value = request.form.get('count')
        difficulty = request.form.get('difficulty', 'medium')
        question_type = request.form.get('type', 'mcq')
        file_storage = request.files.get('file')
        uploaded_text = extract_file_content(file_storage) if file_storage else ''
        text = request.form.get('text', '')
        topic = request.form.get('topic', '')
    else:
        data = request.get_json(silent=True) or {}
        mode = data.get('mode', 'topic')
        count_value = data.get('count')
        difficulty = data.get('difficulty', 'medium')
        question_type = data.get('type', 'mcq')
        uploaded_text = data.get('fileText', '')
        text = data.get('text', '')
        topic = data.get('topic', '')
    try:
        count = int(count_value) if count_value is not None else 5
    except ValueError:
        count = 5
    count = max(1, min(count, 20))
    mode = mode if mode in {'topic', 'text', 'file'} else 'topic'
    topic_value = (topic or '').strip()
    text_value = (text or '').strip()
    file_value = (uploaded_text or '').strip()
    if mode == 'topic':
        source = topic_value
    elif mode == 'text':
        source = text_value
    else:
        source = file_value
    if not source:
        message = 'Unable to extract text from uploaded file' if mode == 'file' else 'No content provided for question generation'
        return jsonify({'error': message}), 400
    try:
        # Get current user
        user = get_active_user()
        user_id = str(user['_id']) if user else 'anonymous'
        
        # Use fast generator for all modes
        if os.environ.get('FAST_MODE', 'true').lower() == 'true':
            try:
                from fast_question_generator import get_fast_generator
                fast_gen = get_fast_generator()
                questions = fast_gen.generate_questions_fast(source, count, mode)
                
                if questions and len(questions) > 0:
                    elapsed = time.time() - start_time
                    print(f"[FAST SUCCESS] Generated {len(questions)} questions in {elapsed:.2f}s")
                    
                    # Update user stats
                    if user:
                        try:
                            users_collection.update_one(
                                {'_id': user['_id']},
                                {
                                    '$inc': {'stats.questions_generated': 1},
                                    '$set': {'last_active': datetime.utcnow()}
                                }
                            )
                        except Exception as e:
                            print(f"Failed to update question stats: {e}")
                    
                    return jsonify({'summary': '', 'questions': questions})
            except Exception as e:
                print(f"[WARN] Fast generator failed: {e}, using fallback")
        
        # Gemini API fallback
        if GEMINI_AVAILABLE:
            try:
                service = get_gemini_service()
                if mode in ['text', 'file']:
                    questions = service.generate_questions_from_text(source, count)
                else:
                    questions = service.generate_academic_questions(source, count)
                
                if questions and len(questions) > 0:
                    elapsed = time.time() - start_time
                    print(f"[GEMINI] Generated {len(questions)} questions in {elapsed:.2f}s")
                    
                    # Update user stats
                    if user:
                        try:
                            users_collection.update_one(
                                {'_id': user['_id']},
                                {
                                    '$inc': {'stats.questions_generated': 1},
                                    '$set': {'last_active': datetime.utcnow()}
                                }
                            )
                        except Exception as e:
                            print(f"Failed to update question stats: {e}")
                    
                    return jsonify({'summary': '', 'questions': questions})
            except Exception as e:
                print(f"[WARN] Gemini API failed: {e}")
        
        # Final template fallback - always works
        try:
            questions = generate_fallback_questions(source, mode, count)
            elapsed = time.time() - start_time
            print(f"[TEMPLATE] Generated {len(questions)} questions in {elapsed:.2f}s")
            
            # Update user stats
            if user:
                try:
                    users_collection.update_one(
                        {'_id': user['_id']},
                        {
                            '$inc': {'stats.questions_generated': 1},
                            '$set': {'last_active': datetime.utcnow()}
                        }
                    )
                except Exception as e:
                    print(f"Failed to update question stats: {e}")
            
            return jsonify({'summary': '', 'questions': questions})
        except Exception as e:
            print(f"[ERROR] All generation methods failed: {e}")
            return jsonify({'error': 'Question generation temporarily unavailable'}), 500
        
        # Emergency fallback - simple questions that always work
        questions = generate_simple_questions(source, count)
        elapsed = time.time() - start_time
        print(f"[EMERGENCY] Generated {len(questions)} simple questions in {elapsed:.2f}s")
        
        # Update user stats
        if user:
            try:
                users_collection.update_one(
                    {'_id': user['_id']},
                    {
                        '$inc': {'stats.questions_generated': 1},
                        '$set': {'last_active': datetime.utcnow()}
                    }
                )
            except Exception as e:
                print(f"Failed to update question stats: {e}")
        
        return jsonify({'summary': '', 'questions': questions})
    except Exception as e:
        print(f"Question generation error: {e}")
        # Always return questions even if there's an error
        fallback_questions = generate_simple_questions(source or 'general topic', count)
        return jsonify({'summary': '', 'questions': fallback_questions})

@app.route('/api/summarize', methods=['POST'])
def api_summarize():
    data = request.get_json(silent=True) or {}
    text = (data.get('text') or '').strip()
    
    if not text:
        return jsonify({'summary': 'No content to summarize.'})
    
    # Truncate for faster processing
    if len(text) > 2000:
        text = text[:2000] + "..."
        print("[INFO] Text truncated for faster summarization")
    
    try:
        summary = generate_enhanced_summary(text)
    except Exception as e:
        print(f"[ERROR] Summarization failed: {e}")
        summary = generate_fallback_summary(text)
    
    # Update user stats for summary generation
    user = get_active_user()
    if user:
        try:
            users_collection.update_one(
                {'_id': user['_id']},
                {
                    '$inc': {'stats.summaries_generated': 1},
                    '$set': {'last_active': datetime.utcnow()}
                }
            )
        except Exception as e:
            print(f"Failed to update summary stats: {e}")
    
    return jsonify({'summary': summary})


@app.route('/api/keywords', methods=['POST'])
def api_keywords():
    data = request.get_json(silent=True) or {}
    text = (data.get('text') or '').strip()
    if not text:
        return jsonify({'error': 'Text is required for keyword extraction'}), 400
    
    # Truncate for faster processing
    if len(text) > 1000:
        text = text[:1000] + "..."
    
    try:
        keywords = extract_fast_keywords(text)
        if not keywords:
            keywords = generate_fallback_keywords_simple(text)
    except Exception as e:
        print(f"[ERROR] Keyword extraction failed: {e}")
        keywords = generate_fallback_keywords_simple(text)
    
    return jsonify({'keywords': keywords})

def extract_fast_keywords(text):
    """Extract 6-10 meaningful keywords from text using Gemini API"""
    if not text.strip():
        return ''
    
    if not GEMINI_AVAILABLE:
        return generate_fallback_keywords_simple(text)
    
    try:
        service = get_gemini_service()
        return service.generate_keywords(text)
    except GeminiAPIError as e:
        print(f"Gemini keyword extraction failed: {e}")
        return generate_fallback_keywords_simple(text)
    except Exception as e:
        print(f"Unexpected error in keyword extraction: {e}")
        return generate_fallback_keywords_simple(text)

def generate_fallback_keywords_simple(text):
    """Simple fallback keyword extraction"""
    import re
    words = re.findall(r'\b[a-zA-Z]{4,}\b', text.lower())
    stopwords = {'the', 'and', 'for', 'that', 'with', 'from', 'this', 'will', 'have', 'are', 'can', 'use', 'also', 'such', 'more', 'most', 'some', 'many', 'very', 'much'}
    keywords = [w for w in words if w not in stopwords][:8]
    return ', '.join(keywords)


@app.route('/api/topic-keywords', methods=['POST'])
def api_topic_keywords():
    data = request.get_json(silent=True) or {}
    topic = (data.get('topic') or '').strip()
    if not topic:
        return jsonify({'error': 'Topic is required for keyword generation'}), 400
    
    if not GEMINI_AVAILABLE:
        # Fallback keywords
        keywords = f'{topic}, concepts, methods, applications, systems, techniques, principles, frameworks'
        return jsonify({'keywords': keywords})
    
    try:
        service = get_gemini_service()
        # Create expanded text for keyword extraction
        expanded_text = f"{topic} involves technical concepts, methodologies, applications, systems, and frameworks"
        keywords = service.generate_keywords(expanded_text)
        return jsonify({'keywords': keywords})
    except GeminiAPIError as e:
        print(f"Gemini topic keywords failed: {e}")
        # Fallback
        keywords = f'{topic}, concepts, methods, applications, systems, techniques, principles, frameworks'
        return jsonify({'keywords': keywords})
    except Exception as e:
        print(f"Unexpected error in topic keywords: {e}")
        keywords = f'{topic}, concepts, methods, applications'
        return jsonify({'keywords': keywords})

def generate_topic_keywords_fallback(topic):
    """Generate technical keywords for a topic using enhanced mapping"""
    topic_lower = topic.lower().strip()
    
    # Enhanced technical keyword mappings
    technical_mappings = {
        'machine learning': 'machine learning, supervised learning, unsupervised learning, neural networks, deep learning, pattern recognition, feature engineering, model training',
        'artificial intelligence': 'artificial intelligence, machine learning, neural networks, natural language processing, computer vision, expert systems, knowledge representation',
        'data science': 'data science, data analysis, statistical modeling, data visualization, big data analytics, predictive modeling, data mining, business intelligence',
        'cloud computing': 'cloud computing, infrastructure as a service, platform as a service, software as a service, virtualization, containerization, microservices, scalability',
        'cybersecurity': 'cybersecurity, information security, network security, encryption algorithms, threat detection, vulnerability assessment, penetration testing, security protocols',
        'web development': 'web development, frontend development, backend development, full stack development, responsive design, web frameworks, API development, database integration',
        'mobile development': 'mobile development, iOS development, Android development, cross platform development, mobile user interface, app store optimization, mobile security',
        'blockchain': 'blockchain technology, distributed ledger, cryptocurrency, smart contracts, consensus algorithms, decentralized applications, cryptographic hashing',
        'internet of things': 'internet of things, IoT devices, sensor networks, edge computing, wireless communication, embedded systems, real time data processing',
        'quantum computing': 'quantum computing, quantum algorithms, quantum entanglement, quantum superposition, quantum gates, quantum error correction, quantum cryptography'
    }
    
    # Find best match
    for key, keywords in technical_mappings.items():
        if key in topic_lower or any(word in topic_lower for word in key.split()):
            return keywords
    
    # Generate keywords based on topic words
    topic_words = [word for word in topic_lower.split() if len(word) > 2]
    if topic_words:
        base_terms = topic_words[:2]
        technical_suffixes = ['algorithms', 'systems', 'technologies', 'methodologies', 'frameworks', 'architectures', 'protocols']
        combined_keywords = base_terms + technical_suffixes[:5]
        return ', '.join(combined_keywords)
    
    return 'algorithms, data structures, computational methods, system design, software engineering, technical analysis, problem solving'


@app.route('/generate_keywords', methods=['POST'])
def generate_keywords_endpoint():
    data = request.get_json(silent=True) or {}
    topic = (data.get('topic') or '').strip()
    if not topic:
        return 'machine learning, data analysis, algorithms'
    
    # Generate keywords for topic
    expanded_text = f"{topic} involves algorithms, data processing, analysis, optimization, implementation, applications, systems, methods"
    keywords = extract_fast_keywords(expanded_text)
    return keywords if keywords else f'{topic}, algorithms, methods'













@app.route('/api/study-assistant', methods=['POST'])
def api_study_assistant():
    data = request.get_json(silent=True) or {}
    topic = (data.get('topic') or '').strip()
    action = data.get('action', 'study')
    
    if not topic:
        return jsonify({'error': 'Topic is required'}), 400
    
    # Update user stats
    user = get_active_user()
    if user:
        try:
            users_collection.update_one(
                {'_id': user['_id']},
                {
                    '$inc': {'stats.topics_generated': 1},
                    '$set': {'last_active': datetime.utcnow()}
                }
            )
        except Exception as e:
            print(f"Failed to update topic stats: {e}")
    
    # Use Gemini API with fallback
    if GEMINI_AVAILABLE:
        try:
            service = get_gemini_service()
            content = service.generate_study_content(topic, action)
            
            if content and len(content.strip()) > 20:
                return jsonify({'content': content})
        except Exception as e:
            print(f"Gemini failed: {e}")
    
    # Fallback to template content
    if action == 'study':
        result = generate_fallback_content(topic, action)
    elif action == 'summarize':
        result = process_content_for_action(topic, '', 'summarize')
    elif action == 'questions':
        # Generate quiz questions using the fast generator
        try:
            from fast_question_generator import get_fast_generator
            fast_gen = get_fast_generator()
            questions = fast_gen.generate_questions_fast(topic, 3, 'topic')
        except:
            questions = generate_simple_questions(topic, 3)
        
        result = f'<div class="questions-content"><h5><i class="fas fa-question-circle me-2"></i>Quiz: {topic}</h5>'
        for i, q in enumerate(questions, 1):
            options_html = ''
            for j, opt in enumerate(q.get('options', [])):
                option_letter = chr(65 + j)  # A, B, C, D
                options_html += f'''
                <div class="form-check mb-2">
                    <input class="form-check-input" type="radio" name="q{i}" value="{opt}" id="q{i}_{option_letter}">
                    <label class="form-check-label" for="q{i}_{option_letter}">{opt}</label>
                </div>
                '''
            
            result += f'''
            <div class="mb-4 p-3 border rounded quiz-question" data-correct="{q.get('answer', '')}">
                <p class="fw-bold">{i}. {q.get('question', '')}</p>
                <form class="quiz-form">
                    {options_html}
                    <button type="button" class="btn btn-primary btn-sm" onclick="submitQuizAnswer(this)">Submit</button>
                    <div class="quiz-result mt-2" style="display: none;"></div>
                </form>
            </div>
            '''
        result += '</div>'
    else:
        result = process_content_for_action(topic, '', 'simplify')
    
    return jsonify({'content': result.strip()})


# Quiz analytics endpoint removed







# Rate limiting for password attempts (simple in-memory store)
password_attempts = {}
PASSWORD_ATTEMPT_LIMIT = 5
PASSWORD_LOCKOUT_TIME = 300  # 5 minutes

def check_password_attempts(user_id):
    """Check if user has exceeded password attempt limit"""
    now = time.time()
    if user_id in password_attempts:
        attempts, last_attempt = password_attempts[user_id]
        if now - last_attempt < PASSWORD_LOCKOUT_TIME and attempts >= PASSWORD_ATTEMPT_LIMIT:
            return False, PASSWORD_LOCKOUT_TIME - (now - last_attempt)
    return True, 0

def record_password_attempt(user_id, success=False):
    """Record a password attempt"""
    now = time.time()
    if success:
        # Clear attempts on successful password change
        if user_id in password_attempts:
            del password_attempts[user_id]
    else:
        if user_id in password_attempts:
            attempts, _ = password_attempts[user_id]
            password_attempts[user_id] = (attempts + 1, now)
        else:
            password_attempts[user_id] = (1, now)

# Dashboard functionality removed

if __name__ == '__main__':
    print("\n" + "="*60)
    print("AI EXAM GENERATOR STARTING")
    print("="*60)
    
    # Validate Gemini API configuration
    if not GEMINI_AVAILABLE:
        print("[!] CRITICAL: Gemini API not configured!")
        print("   Please set GEMINI_API_KEY environment variable")
        print("   See .env.example for configuration details")
        print("   Application will run with limited functionality")
    else:
        print("[OK] Gemini API: ENABLED")
    
    # Show Ollama status (for question generation only)
    if OLLAMA_AVAILABLE:
        print(f"[OK] Ollama integration: ENABLED ({ollama_model}) - Question generation fallback")
    else:
        print("[INFO] Ollama integration: DISABLED - Question generation uses templates as fallback")
    
    # AI Assistant status
    if GEMINI_AVAILABLE:
        print("[OK] AI Assistant: ENABLED (Gemini API only)")
    else:
        print("[!] AI Assistant: DISABLED (requires Gemini API)")
    
    # Question Generator status
    if GEMINI_AVAILABLE:
        print("[OK] Question Generator: ENABLED (Gemini + fallback)")
    elif OLLAMA_AVAILABLE:
        print("[OK] Question Generator: ENABLED (Ollama + fallback)")
    else:
        print("[OK] Question Generator: ENABLED (Template-based)")

    # Print registered routes for debugging
    print("\nRegistered routes:")
    for rule in app.url_map.iter_rules():
        print(f"  {rule.rule} -> {rule.endpoint}")

    if mongo_client:
        print(f"MongoDB connected: {mongo_db_name}")
        print("All data will be stored in MongoDB Atlas")
        
        # Test collections
        try:
            collections = db.list_collection_names()
            print(f"Available collections: {', '.join(collections) if collections else 'None (will be created)'}")
        except Exception as e:
            print(f"Collection check failed: {e}")
    else:
        print("Using file-based storage")
    
    print("\nServer starting at: http://127.0.0.1:5000")
    print("Debug mode: ON")
    print("Health check: http://127.0.0.1:5000/api/health")
    print("="*60 + "\n")
    
    app.run(debug=True, threaded=True, host='127.0.0.1', port=5000)
