import sys, asyncio
sys.path.insert(0, '.')
from app.infrastructure.ai.llm_client import LLMClient
from app.core.config import settings

settings.openai_api_key = '' # explicitly clear
client = LLMClient()

async def test():
    try:
        res = await client.complete(
            "You are a helpful AI. Always output valid JSON.",
            "Say hello and provide a status key.",
            json_mode=True
        )
        print("SUCCESS:", res)
    except Exception as e:
        print("ERROR:", str(e))

asyncio.run(test())
