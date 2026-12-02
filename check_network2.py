import requests

r = requests.get('http://10.20.38.233:5174', timeout=5)
print('Frontend:', r.status_code)

r = requests.get('http://10.20.38.233:5174/src/components/Hero3D.tsx', timeout=5)
print('Hero3D.tsx:', r.status_code)
if r.status_code == 200:
    if 'preset="studio"' in r.text:
        print('studio preset: YES')
    else:
        print('studio preset: NO')