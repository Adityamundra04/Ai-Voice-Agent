import requests
import time

for i in range(5):
    try:
        r = requests.get('http://10.20.38.233:5174', timeout=5)
        print('Attempt ' + str(i+1) + ': ' + str(r.status_code))
        if r.status_code == 200:
            r2 = requests.get('http://10.20.38.233:5174/src/components/Hero3D.tsx', timeout=5)
            if 'preset="studio"' in r2.text:
                print('FOUND studio preset in served file')
            else:
                print('studio preset NOT found')
            break
    except Exception as e:
        print('Attempt ' + str(i+1) + ': ' + str(e))
    time.sleep(2)