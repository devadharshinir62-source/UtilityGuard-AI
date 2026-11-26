import asyncio
from google import genai
from backend.config import settings

async def main():
    print("Model:", settings.LLM_MODEL)
    print("API key loaded:", bool(settings.LLM_API_KEY))

    try:
        async with genai.Client(api_key=settings.LLM_API_KEY).aio as client:
            response = await asyncio.wait_for(
                client.models.generate_content(
                    model=settings.LLM_MODEL,
                    contents="Reply with only the word OK.",
                ),
                timeout=30,
            )

        print("Gemini connection successful!")
        print("Response:", response.text)

    except Exception as exc:
        print("Gemini connection failed.")
        print("Error type:", type(exc).__name__)
        print("Error:", str(exc)[:500])

asyncio.run(main())
