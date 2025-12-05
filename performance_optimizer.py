"""
Performance Optimizer for AI Exam App
Implements caching, request batching, and response optimization
"""

import os
import json
import time
import hashlib
from typing import Dict, Any, Optional, List
from functools import wraps
import threading

class PerformanceCache:
    def __init__(self, ttl: int = 3600):
        self.cache = {}
        self.timestamps = {}
        self.ttl = ttl
        self.lock = threading.Lock()
        
    def get(self, key: str) -> Optional[Any]:
        with self.lock:
            if key in self.cache:
                if time.time() - self.timestamps[key] < self.ttl:
                    return self.cache[key]
                else:
                    # Expired
                    del self.cache[key]
                    del self.timestamps[key]
        return None
    
    def set(self, key: str, value: Any):
        with self.lock:
            self.cache[key] = value
            self.timestamps[key] = time.time()
    
    def clear_expired(self):
        with self.lock:
            current_time = time.time()
            expired_keys = [
                key for key, timestamp in self.timestamps.items()
                if current_time - timestamp >= self.ttl
            ]
            for key in expired_keys:
                del self.cache[key]
                del self.timestamps[key]

# Global cache instances
question_cache = PerformanceCache(ttl=3600)  # 1 hour
summary_cache = PerformanceCache(ttl=1800)   # 30 minutes
keyword_cache = PerformanceCache(ttl=2400)   # 40 minutes

def cache_key(*args, **kwargs) -> str:
    """Generate cache key from arguments"""
    key_data = str(args) + str(sorted(kwargs.items()))
    return hashlib.md5(key_data.encode()).hexdigest()

def cached_response(cache_instance: PerformanceCache, key_prefix: str = ""):
    """Decorator for caching function responses"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Generate cache key
            key = f"{key_prefix}_{cache_key(*args, **kwargs)}"
            
            # Try cache first
            cached_result = cache_instance.get(key)
            if cached_result is not None:
                print(f"[CACHE HIT] {func.__name__}")
                return cached_result
            
            # Execute function
            start_time = time.time()
            result = func(*args, **kwargs)
            elapsed = time.time() - start_time
            
            # Cache result
            cache_instance.set(key, result)
            print(f"[CACHE MISS] {func.__name__} executed in {elapsed:.2f}s")
            
            return result
        return wrapper
    return decorator

def optimize_gemini_request(prompt: str, max_tokens: int = 1000) -> Dict[str, Any]:
    """Optimize Gemini API request parameters for speed"""
    return {
        "temperature": 0.1,  # Lower for faster, more deterministic responses
        "maxOutputTokens": min(max_tokens, 800),  # Limit tokens for speed
        "topP": 0.8,  # Slightly lower for speed
        "topK": 20,   # Lower for speed
        "candidateCount": 1  # Only one candidate for speed
    }

def batch_process_requests(requests: List[Dict], batch_size: int = 3) -> List[Any]:
    """Process multiple requests in batches for better performance"""
    results = []
    
    for i in range(0, len(requests), batch_size):
        batch = requests[i:i + batch_size]
        batch_results = []
        
        # Process batch concurrently if possible
        for request in batch:
            try:
                # Process individual request
                result = process_single_request(request)
                batch_results.append(result)
            except Exception as e:
                print(f"Batch request failed: {e}")
                batch_results.append(None)
        
        results.extend(batch_results)
        
        # Small delay between batches to avoid rate limiting
        if i + batch_size < len(requests):
            time.sleep(0.1)
    
    return results

def process_single_request(request: Dict) -> Any:
    """Process a single request - placeholder for actual implementation"""
    # This would be implemented based on request type
    return request.get('default_response', {})

class ResponseOptimizer:
    """Optimize API responses for faster delivery"""
    
    @staticmethod
    def compress_questions(questions: List[Dict]) -> List[Dict]:
        """Compress question data for faster transmission"""
        compressed = []
        
        for q in questions:
            compressed_q = {
                'q': q.get('question', ''),
                'o': q.get('options', []),
                'a': q.get('answer', '')
            }
            # Remove empty fields
            compressed_q = {k: v for k, v in compressed_q.items() if v}
            compressed.append(compressed_q)
        
        return compressed
    
    @staticmethod
    def expand_questions(compressed_questions: List[Dict]) -> List[Dict]:
        """Expand compressed question data"""
        expanded = []
        
        for cq in compressed_questions:
            expanded_q = {
                'question': cq.get('q', ''),
                'options': cq.get('o', []),
                'answer': cq.get('a', '')
            }
            expanded.append(expanded_q)
        
        return expanded
    
    @staticmethod
    def optimize_summary(summary: str) -> str:
        """Optimize summary for faster processing"""
        if not summary:
            return ""
        
        # Remove excessive whitespace
        lines = [line.strip() for line in summary.split('\n') if line.strip()]
        
        # Limit to 6 bullet points for speed
        if len(lines) > 6:
            lines = lines[:6]
        
        return '\n'.join(lines)

def performance_monitor(func):
    """Monitor function performance"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.time()
        start_memory = get_memory_usage()
        
        try:
            result = func(*args, **kwargs)
            success = True
        except Exception as e:
            result = None
            success = False
            print(f"Function {func.__name__} failed: {e}")
        
        end_time = time.time()
        end_memory = get_memory_usage()
        
        elapsed = end_time - start_time
        memory_used = end_memory - start_memory
        
        print(f"[PERF] {func.__name__}: {elapsed:.2f}s, {memory_used:.1f}MB, {'✓' if success else '✗'}")
        
        return result
    return wrapper

def get_memory_usage() -> float:
    """Get current memory usage in MB"""
    try:
        import psutil
        process = psutil.Process()
        return process.memory_info().rss / 1024 / 1024
    except ImportError:
        return 0.0

def cleanup_caches():
    """Clean up expired cache entries"""
    question_cache.clear_expired()
    summary_cache.clear_expired()
    keyword_cache.clear_expired()
    print("[CACHE] Expired entries cleaned up")

def get_performance_stats() -> Dict[str, Any]:
    """Get current performance statistics"""
    return {
        'question_cache_size': len(question_cache.cache),
        'summary_cache_size': len(summary_cache.cache),
        'keyword_cache_size': len(keyword_cache.cache),
        'memory_usage_mb': get_memory_usage(),
        'timestamp': time.time()
    }

# Auto cleanup every 10 minutes
import threading
import atexit

def auto_cleanup():
    """Automatic cache cleanup"""
    cleanup_timer = threading.Timer(600.0, auto_cleanup)  # 10 minutes
    cleanup_timer.daemon = True
    cleanup_timer.start()
    cleanup_caches()

# Start auto cleanup
auto_cleanup()

# Cleanup on exit
atexit.register(cleanup_caches)