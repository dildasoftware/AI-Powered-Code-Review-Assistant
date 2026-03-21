import requests
import json
import traceback

def test_api():
    try:
        url = "http://localhost:8000/api/v1/submissions"
        headers = {"Content-Type": "application/json"}
        payload = {
            "code": "print('hello')",
            "language": "python",
            "student_level": "beginner"
        }
        print(f"Sending request to {url}")
        response = requests.post(url, json=payload, headers=headers, timeout=10)
        
        print(f"Status Code: {response.status_code}")
        print(f"Response Body: {response.text}")
    except Exception as e:
        print(f"Error: {e}")
        traceback.print_exc()

if __name__ == "__main__":
    test_api()
