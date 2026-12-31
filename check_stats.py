import requests
import json

try:
    response = requests.get('http://localhost:8002/system/stats')
    if response.status_code == 200:
        data = response.json()
        print(f"Admin Status: {data.get('is_admin')}")
        print(f"Full Stats: {json.dumps(data, indent=2)}")
    else:
        print(f"Failed: {response.status_code}")
except Exception as e:
    print(f"Error: {e}")
