#!/usr/bin/env python3
"""Test the fallback summarizer - direct implementation"""

def generate_fallback_summary(text):
    """Fallback: Extract key sentences and create condensed summary"""
    if not text or len(text.strip()) < 20:
        return '• Unable to summarize'
    
    sentences = [s.strip() for s in text.split('.') if s.strip() and len(s.strip()) > 15]
    if not sentences:
        return '• ' + text[:80]
    
    stop_words = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for', 'of', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would', 'could', 'should', 'may', 'might', 'must', 'can', 'this', 'that', 'these', 'those', 'i', 'you', 'he', 'she', 'it', 'we', 'they', 'your', 'his', 'her', 'their', 'which', 'what', 'when', 'where', 'why', 'how'}
    
    important_terms = {}
    for sent in sentences:
        words = sent.lower().split()
        for word in words:
            if word not in stop_words and len(word) > 3 and word.isalpha():
                important_terms[word] = important_terms.get(word, 0) + 1
    
    top_terms = sorted(important_terms.items(), key=lambda x: x[1], reverse=True)[:8]
    key_concepts = [t[0] for t in top_terms]
    
    result = []
    seen_bullets = set()
    
    for sent in sentences[:8]:
        words = sent.split()
        
        if len(words) <= 12:
            condensed = sent
        else:
            matching_terms = [t for t in key_concepts if t.lower() in sent.lower()]
            
            if matching_terms:
                first_verb_idx = -1
                for i, w in enumerate(words):
                    if w.lower() in ['is', 'are', 'provides', 'allows', 'enables', 'offers', 'includes', 'consists', 'involves', 'requires', 'uses', 'creates', 'produces', 'generates']:
                        first_verb_idx = i
                        break
                
                if first_verb_idx > 0:
                    condensed = ' '.join(words[max(0, first_verb_idx-2):min(len(words), first_verb_idx+10)])
                else:
                    condensed = ' '.join(words[:12])
            else:
                condensed = ' '.join(words[:12])
        
        if len(condensed) > 12 and len(condensed) < 150 and condensed not in seen_bullets:
            result.append(f'• {condensed.strip()}')
            seen_bullets.add(condensed)
            if len(result) >= 6:
                break
    
    if len(result) < 3:
        for sent in sentences[:6]:
            short = ' '.join(sent.split()[:12])
            if short and len(short) > 12 and short not in seen_bullets and len(result) < 6:
                result.append(f'• {short}')
                seen_bullets.add(short)
    
    return '\n'.join(result[:6])


test_text = """
Cloud computing is a technology that allows users to access computing resources over the internet.
These resources include servers, storage, databases, and software applications. Users don't need to 
invest in expensive hardware because everything is managed by a cloud provider. Cloud computing offers 
benefits like scalability, flexibility, and cost-effectiveness. Companies can easily increase or decrease 
their computing resources based on their needs. The cloud also provides better security and automatic 
updates for software applications.
"""

print("Testing Fallback Summarizer...")
print("=" * 60)

print(f"\nOriginal Text ({len(test_text.split())} words):")
print(test_text.strip())

print("\n" + "=" * 60)

summary = generate_fallback_summary(test_text)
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
        issues.append(f"Line {i}: Missing bullet point")
    if line.count('•') > 1:
        issues.append(f"Line {i}: Double bullets detected")
    if len(line) > 150:
        issues.append(f"Line {i}: Too long ({len(line)} chars)")

if len(summary_lines) < 3 or len(summary_lines) > 6:
    issues.append(f"Wrong number of bullets: {len(summary_lines)} (need 3-6)")

if not issues:
    print("All validations passed!")
else:
    print("Issues found:")
    for issue in issues:
        print(f"  - {issue}")
