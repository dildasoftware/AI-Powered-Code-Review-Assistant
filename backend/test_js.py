import urllib.request
import json
import uuid

code_js = """function calculate(x) {
    if (x == 1) {
        return eval("1+1");
    }
    const unused = 42;
    var badHabit = true;
}"""

data = json.dumps({
    'client_submission_id': str(uuid.uuid4()),
    'code': code_js,
    'language': 'javascript',
    'student_level': 'beginner',
    'assignment_goal': 'Test JS support'
}).encode('utf-8')

req = urllib.request.Request(
    'http://localhost:8000/api/v1/submissions',
    data=data,
    headers={'Content-Type': 'application/json'}
)

try:
    response = urllib.request.urlopen(req)
    out = json.loads(response.read().decode('utf-8'))
    print("SUCCESS: 200 OK")
    print(f"Bugs: {len(out.get('bugs', []))}")
    for b in out.get('bugs', []):
        print(f" - {b['title']}: {b['description']}")
    print(f"Smells: {len(out.get('code_smells', []))}")
    for s in out.get('code_smells', []):
        print(f" - {s['title']}: {s['description']}")
    print(f"Security: {len(out.get('security_issues', []))}")
    for sec in out.get('security_issues', []):
        print(f" - {sec['title']}: {sec['description']}")
    print(f"AI Summary: {out.get('ai_summary', '')[:100]}...")
except urllib.error.HTTPError as e:
    print(f'HTTP Error: {e.code}')
    print(e.read().decode('utf-8'))
except Exception as e:
    print(f'Other error: {e}')
