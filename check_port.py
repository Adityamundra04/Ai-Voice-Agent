import requests

for port in [5174, 5175, 5176, 5177, 5178]:
    try:
        r = requests.get(f'http://localhost:{port}', timeout=2)
        print(f'Port {port}: {r.status_code}')
        r2 = requests.get(f'http://localhost:{port}/src/components/Hero3D.tsx', timeout=5)
        if r2.status_code == 200:
            if 'preset="studio"' in r2.text:
                print(f'  Found studio preset on port {port}: YES')
            else:
                print(f'  Found studio preset: NO')
    except Exception as e:
        print(f'Port {port}: connection refused')