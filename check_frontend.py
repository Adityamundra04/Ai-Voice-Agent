import requests

r = requests.get('http://localhost:5174')
print('Frontend:', r.status_code)

r = requests.get('http://localhost:5174/src/components/Hero3D.tsx')
print('Hero3D.tsx accessible:', r.status_code)
if r.status_code == 200:
    if 'preset="studio"' in r.text:
        print('studio preset found in served file: YES')
    else:
        print('studio preset found in served file: NO')