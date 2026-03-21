import urllib.request
import json
import uuid

code_str = """def factorial(n):
    return n * factorial(n - 1)

password = "supersecret123"

import os
import sys

def long_function():
    x1, x2, x3 = 1, 2, 3
    if True:
        for i in range(10):
            while True:
                if True:
                    magic = 42
    return magic
"""

data = json.dumps({
    'client_submission_id': str(uuid.uuid4()),
    'code': code_str, 
    'language': 'python', 
    'student_level': 'beginner', 
    'assignment_goal': 'Test'
}).encode('utf-8')

req = urllib.request.Request(
    'http://localhost:8000/api/v1/submissions',
    data=data,
    headers={'Content-Type': 'application/json', 'Origin': 'http://localhost:3000'}
)

try:
    response = urllib.request.urlopen(req)
    print("SUCCESS", response.getcode())
    # print(response.read().decode('utf-8'))
except urllib.error.HTTPError as e:
    print(f'HTTP Error: {e.code}')
    print(e.read().decode('utf-8'))
except Exception as e:
    print(f'Other error: {e}')
