import requests

print('=== TEST: RAG for test.txt ===')
r = requests.post('http://localhost:8000/api/kb/answer', json={'query': 'test document content', 'strategy': 'hybrid_rrf', 'top_k': 8, 'user_id': 'demo-user'})
data = r.json()
print('Answer:', data['answer'][:150])
print('Citations:', len(data['citations']))
print('Confidence:', data['confidence'])
print('Abstention:', data.get('abstention_reason'))

print()
print('=== TEST: KB Upload and Answer ===')
files = {'file': ('faq.txt', b'Q: What are your business hours?\nA: We are open 9 AM to 5 PM, Monday to Friday.\nQ: What is your phone number?\nA: Call us at 555-123-4567.', 'text/plain')}
r = requests.post('http://localhost:8000/api/kb/upload?user_id=demo-user', files=files)
print('Upload:', r.status_code, r.json())

r = requests.post('http://localhost:8000/api/kb/answer', json={'query': 'What are your business hours?', 'strategy': 'hybrid_rrf', 'top_k': 8, 'user_id': 'demo-user'})
data = r.json()
print('Answer:', data['answer'][:150])
print('Citations:', len(data['citations']))
print('Confidence:', data['confidence'])
print('Abstention:', data.get('abstention_reason'))