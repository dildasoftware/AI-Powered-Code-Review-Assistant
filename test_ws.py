import asyncio
import websockets
import sys

async def test_ws():
    uri = "ws://localhost:8000/api/v1/terminal/test_workspace_1"
    async with websockets.connect(uri) as websocket:
        print("Connected!")
        # Receive banner
        banner1 = await websocket.recv()
        print("Received:", repr(banner1))
        
        # Send a command to see if it echoes
        await websocket.send("echo hello world\n")
        
        for _ in range(5):
            try:
                msg = await asyncio.wait_for(websocket.recv(), timeout=2.0)
                print("Received:", repr(msg))
                if "hello world" in msg:
                    print("SUCCESS! Output contains expected command result.")
                    break
            except asyncio.TimeoutError:
                break

asyncio.run(test_ws())
