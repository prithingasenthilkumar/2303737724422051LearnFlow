try:
    import nltk
    print("NLTK available")
except:
    print("NLTK not available")

try:
    from transformers import pipeline
    print("Transformers available")
except:
    print("Transformers not available")
