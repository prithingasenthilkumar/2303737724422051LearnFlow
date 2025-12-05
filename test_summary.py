from app import generate_fallback_summary

test_text = """Cloud computing is a technology that allows you to access computing resources such as storage servers databases networking and software over the internet instead of using physical hardware on your own computer. It works on a pay as you go model meaning you only pay for what you use. Cloud computing provides flexibility scalability and high availability allowing businesses and individuals to quickly deploy applications store large amounts of data and access services from anywhere."""

result = generate_fallback_summary(test_text)
print('=== FALLBACK SUMMARY ===')
print(result)
print()
print('Length:', len(result.split('\n')))
