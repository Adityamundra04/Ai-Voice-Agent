import requests
import re

r = requests.get('http://localhost:5174/src/components/Hero3D.tsx', timeout=5)
print('Status:', r.status_code)

if r.status_code == 200:
    matches = re.findall(r'preset=["\']([^"\']+)["\']', r.text)
    print('Found presets:', matches)
    
    # Show relevant lines
    lines = r.text.split('\n')
    for i, line in enumerate(lines):
        if 'Environment' in line or 'preset' in line:
            print(f'Line {i}: {line.strip()}')