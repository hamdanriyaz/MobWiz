import urllib.request
import json

url = 'http://127.0.0.1:8000/sales/predict'
try:
    with urllib.request.urlopen(url, timeout=15) as r:
        print('STATUS', r.status)
        print(json.dumps(json.loads(r.read().decode()), indent=2))
except Exception as e:
    print('ERROR', repr(e))
