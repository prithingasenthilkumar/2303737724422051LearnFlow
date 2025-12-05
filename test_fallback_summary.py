#!/usr/bin/env python3
"""Test the fallback summarizer"""

import sys
sys.path.insert(0, '.')

from app import generate_fallback_summary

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
