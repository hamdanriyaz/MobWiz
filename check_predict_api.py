import urllib.request
import json
import os

base_url = os.environ.get("MOBWIZ_API_URL", "http://127.0.0.1:8000").rstrip("/")
username = os.environ.get("MOBWIZ_USERNAME", "manager")
password = os.environ.get("MOBWIZ_PASSWORD")

if not password:
    raise SystemExit("Set MOBWIZ_PASSWORD before running this check.")

try:
    login_request = urllib.request.Request(
        base_url + "/login",
        data=json.dumps({"username": username, "password": password}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(login_request, timeout=15) as response:
        token = json.loads(response.read().decode())["token"]

    request = urllib.request.Request(
        base_url + "/sales/predict",
        headers={"Authorization": "Bearer " + token},
    )
    with urllib.request.urlopen(request, timeout=15) as r:
        print('STATUS', r.status)
        print(json.dumps(json.loads(r.read().decode()), indent=2))
except Exception as e:
    print('ERROR', repr(e))
