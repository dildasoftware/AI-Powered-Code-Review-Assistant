import asyncio
import json
from app.core.sandbox import SandboxService

async def test_sandbox():
    sandbox = SandboxService()
    
    # Test Python
    py_code = "print('Hello from Docker!')"
    print("Testing Python...")
    res_py = await sandbox.run_code(py_code, "python")
    print(f"Python Result: {json.dumps(res_py, indent=2)}")

    # Test JS
    js_code = "console.log('Hello from Node inside Docker!')"
    print("\nTesting JavaScript...")
    res_js = await sandbox.run_code(js_code, "javascript")
    print(f"JS Result: {json.dumps(res_js, indent=2)}")

if __name__ == "__main__":
    asyncio.run(test_sandbox())
