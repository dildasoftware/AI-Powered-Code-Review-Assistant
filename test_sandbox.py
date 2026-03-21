import requests, json

payload = {
    "code": 'tahmin = int(input("Tahminini yaz: "))\nprint("Girilen:", tahmin)',
    "language": "python",
    "assignment_goal": "",
    "assignment_constraints": [],
    "attempt_number": 1
}

r = requests.post('http://localhost:8000/api/v1/submissions', json=payload)
print(json.dumps(r.json().get("execution_result", {}), ensure_ascii=False, indent=2))
