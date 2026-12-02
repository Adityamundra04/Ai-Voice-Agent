import requests
import time

for i in range(10):
    try:
        r = requests.get('http://127.0.0.1:5174', timeout=2)
        print('Attempt ' + str(i+1) + ': ' + str(r.status_code))
        if r.status_code == 200:
            r2 = requests.get('http://127.0.0.1:5174/src/components/Hero3D.tsx', timeout=5)
            if 'preset="studio"' in r2.text:
                print('FOUND studio preset in served file')
            else:
                print('studio preset NOT found')
            break
    except Exception as e:
        print('Attempt ' + str(i+1) + ': ' + str(e))
    time.sleep(2)