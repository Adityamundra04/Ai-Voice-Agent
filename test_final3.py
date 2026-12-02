import requests
import json

print('=== TEST: RAG for test.txt ===')
r = requests.post('http://localhost:8000/api/kb/answer', json={'query': 'test document content', 'strategy': 'hybrid_rrf', 'top_k': 8, 'user_id': 'demo-user'})
data = r.json()
with open('output1.txt', 'w', encoding='utf-8') as f:
    f.write('Answer: ' + data['answer'][:150] + '\n')
    f.write('Citations: ' + str(len(data['citations'])) + '\n')
    f.write('Confidence: ' + str(data['confidence']) + '\n')
    f.write('Abstention: ' + str(data.get('abstention_reason')) + '\n')
print('Output written to output1.txt')

print()
print('=== TEST: KB Upload and Answer ===')
files = {'file': ('faq.txt', b'Q: What are your business hours?\nA: We are open 9 AM to 5 PM, Monday to Friday.\nQ: What is your phone number?\nA: Call us at 555-123-4567.', 'text/plain')}
r = requests.post('http://localhost:8000/api/kb/upload?user_id=demo-user', files=files)
with open('output2.txt', 'w', encoding='utf-8') as f:
    f.write('Upload: ' + str(r.status_code) + ' ' + r.text + '\n')

r = requests.post('http://localhost:8000/api/kb/answer', json={'query': 'What are your business hours?', 'strategy': 'hybrid_rrf', 'top_k': 8, 'user_id': 'demo-user'})
data = r.json()
with open('output2.txt', 'w', encoding='utf-8') as f:
    f.write('Answer: ' + data['answer'][:150] + '\n')
    f.write('Citations: ' + str(len(data['citations'])) + '\n')
    f.write('Confidence: ' + str(data['confidence']) + '\n')
    f.write('Abstention: ' + str(data.get('abstention_reason')) + '\n')
print('Output written to output2.txt')