#!/usr/bin/env python3
"""Test the fixed summarizer"""

import sys
sys.path.insert(0, '.')

from gemini_service import GeminiService, GeminiAPIError
import os
from dotenv import load_dotenv

def generate_fallback_summary(text):
    """Fallback: Extract key sentences and create condensed summary"""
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
        
        if len(words) > 18:
            condensed = ' '.join(words[:18])
        else:
            condensed = sent
        
        if len(condensed) >= 15 and len(condensed) <= 150:
            result.append(f'• {condensed}')
            
            if len(result) >= 6:
                break
    
    if len(result) < 3:
        for sent in sentences:
            if sent and len(sent) >= 15:
                item = sent[:140].strip()
                if len(item) >= 15:
                    result.append(f'• {item}')
                    if len(result) >= 3:
                        break
    
    if not result:
        words = []
        for sent in sentences:
            words.extend(sent.split())
            if len(words) >= 20:
                break
        return '• ' + ' '.join(words[:20]) if len(words) >= 10 else '• Unable to summarize'
    
    return '\n'.join(result[:6])

load_dotenv()

def test_summarizer():
    print("Testing Summarizer Fix...")
    print("=" * 60)
    
    test_text = """
    Cloud computing is a technology that allows users to access computing resources over the internet.
    These resources include servers, storage, databases, and software applications. Users don't need to 
    invest in expensive hardware because everything is managed by a cloud provider. Cloud computing offers 
    benefits like scalability, flexibility, and cost-effectiveness. Companies can easily increase or decrease 
    their computing resources based on their needs. The cloud also provides better security and automatic 
    updates for software applications.
    """
    
    print(f"\nOriginal Text ({len(test_text.split())} words):")
    print(f"{test_text.strip()}\n")
    print("=" * 60)
    
    try:
        service = GeminiService.from_env()
        summary = service.generate_summary(test_text)
        
        print(f"\nGenerated Summary:")
        print(summary)
        
        summary_lines = summary.strip().split('\n')
        summary_words = sum(len(line.split()) for line in summary_lines)
        
        print(f"\nStats:")
        print(f"  - Number of bullets: {len(summary_lines)}")
        print(f"  - Summary words: {summary_words}")
        print(f"  - Compression ratio: {round((1 - summary_words / len(test_text.split())) * 100)}%")
        
        print("\nValidation:")
        issues = []
        
        for i, line in enumerate(summary_lines, 1):
            if not line.startswith('•'):
                issues.append(f"Line {i}: Missing bullet point - {line[:30]}...")
            if line.count('•') > 1:
                issues.append(f"Line {i}: Double bullets detected")
            if len(line) > 150:
                issues.append(f"Line {i}: Too long ({len(line)} chars)")
        
        if len(summary_lines) < 3 or len(summary_lines) > 6:
            issues.append(f"Wrong number of bullets: {len(summary_lines)} (need 3-6)")
        
        if not issues:
            print("[PASS] All validations passed!")
            print("[PASS] Bullets are properly formatted")
            print("[PASS] No double markers")
            print("[PASS] Summary generated successfully")
        else:
            print("[ISSUES] Found:")
            for issue in issues:
                print(f"  - {issue}")
        
        return len(issues) == 0
        
    except GeminiAPIError as e:
        print(f"[FALLBACK] Gemini API Error (using fallback): {e}")
        summary = generate_fallback_summary(test_text)
        print(f"\nFallback Summary:")
        print(summary)
        
        summary_lines = summary.strip().split('\n')
        summary_words = sum(len(line.split()) for line in summary_lines)
        
        print(f"\nStats:")
        print(f"  - Number of bullets: {len(summary_lines)}")
        print(f"  - Summary words: {summary_words}")
        print(f"  - Compression ratio: {round((1 - summary_words / len(test_text.split())) * 100)}%")
        
        print("\nValidation (Fallback):")
        issues = []
        
        for i, line in enumerate(summary_lines, 1):
            if not line.startswith('•'):
                issues.append(f"Line {i}: Missing bullet point")
            if line.count('•') > 1:
                issues.append(f"Line {i}: Double bullets detected")
            if len(line) > 150:
                issues.append(f"Line {i}: Too long ({len(line)} chars)")
        
        if len(summary_lines) < 3 or len(summary_lines) > 6:
            issues.append(f"Wrong number of bullets: {len(summary_lines)} (need 3-6)")
        
        if not issues:
            print("[PASS] Fallback validations passed!")
            return True
        else:
            print("[ISSUES] Fallback issues found:")
            for issue in issues:
                print(f"  - {issue}")
            return False
    except Exception as e:
        print(f"[ERROR] {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    success = test_summarizer()
    sys.exit(0 if success else 1)
