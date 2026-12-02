import requests

r = requests.get('http://127.0.0.1:5174/src/components/Hero3D.tsx', timeout=5)
print('Status:', r.status_code)
if r.status_code == 200:
    import re
    matches = re.findall(r'preset=["\']([^"\']+)["\']', r.text)
    print('Found presets:', matches)
    lines = r.text.split('\n')
    for i, line in enumerate(lines):
        if 'Environment' in line or 'preset' in line:
            print('Line ' + str(i) + ': ' + line.strip())