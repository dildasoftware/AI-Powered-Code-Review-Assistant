import requests, json

code = """
def factorial(n):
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

try:
    res = requests.post(
        'http://localhost:8000/api/v1/submissions',
        json={
            'code': code.strip(),
            'language': 'python',
            'student_level': 'beginner',
            'assignment_goal': 'Faktöriyel hesaplayan fonksiyon yaz'
        }
    )
    data = res.json()
    print("STATUS:", res.status_code)
    print("AI SUMMARY:\n", data.get("ai_summary"))
    print("\nINTENT ANALYSIS:\n", data.get("intent_analysis"))
except Exception as e:
    print("ERROR:", str(e))
