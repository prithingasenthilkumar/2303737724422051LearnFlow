"""
Quick fix for question generation issues
"""

def test_question_generation():
    """Test basic question generation"""
    
    # Simple template questions that always work
    def get_basic_questions(topic, count=5):
        topic_clean = str(topic).replace('<', '').replace('>', '')[:50]
        
        questions = []
        for i in range(count):
            questions.append({
                "question": f"What is an important aspect of {topic_clean}?",
                "options": [
                    "A) Core principles and applications", 
                    "B) Historical background only", 
                    "C) Theoretical concepts only", 
                    "D) Unrelated topics"
                ],
                "answer": "A) Core principles and applications"
            })
        
        return questions
    
    # Test it
    test_topic = "machine learning"
    questions = get_basic_questions(test_topic, 3)
    
    print("Generated questions:")
    for i, q in enumerate(questions, 1):
        print(f"{i}. {q['question']}")
        for opt in q['options']:
            print(f"   {opt}")
        print(f"   Answer: {q['answer']}\n")
    
    return questions

if __name__ == "__main__":
    test_question_generation()