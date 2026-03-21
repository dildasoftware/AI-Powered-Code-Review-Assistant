import urllib.request
import json
from urllib.error import HTTPError

data = json.dumps({
    'email': 'fake@example.com',
    'password': 'wrongpassword'
}).encode('utf-8')

success_count = 0
error_count = 0
status_codes = []

# Auth login limit is 10 per minute
for i in range(12):
    req = urllib.request.Request(
        'http://localhost:8000/api/v1/auth/login',
        data=data,
        headers={'Content-Type': 'application/json'}
    )
    try:
        response = urllib.request.urlopen(req)
        success_count += 1
        status_codes.append(200)
    except HTTPError as e:
        error_count += 1
        status_codes.append(e.code)
    except Exception as e:
        print(f"Request {i+1}: Other Error - {e}")

print(f"\n--- Results ---")
print(f"Success: {success_count}, Errors: {error_count}")
print(f"Status codes: {status_codes}")
