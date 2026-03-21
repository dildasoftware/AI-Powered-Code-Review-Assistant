import asyncio
import sys

async def test():
    try:
        process = await asyncio.create_subprocess_exec(
            "cmd.exe",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT
        )
        print("Process created successfully.")
        
        process.stdin.write(b"echo success\r\n")
        await process.stdin.drain()
        
        while True:
            data = await asyncio.wait_for(process.stdout.read(1024), timeout=1.0)
            if not data:
                break
            print(data.decode('utf-8', errors='replace'))
    except Exception as e:
        import traceback
        traceback.print_exc()

if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

asyncio.run(test())
