
import os
from pathlib import Path
from dotenv import load_dotenv

# Search for .env in project root or current working directory
env_path = Path(__file__).resolve().parent.parent / ".env"

if env_path.exists():
    load_dotenv(dotenv_path=env_path)
else:
    load_dotenv()


class Settings:
    LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "gemini").lower()
    LLM_API_KEY: str = os.getenv("LLM_API_KEY", "")
    LLM_MODEL: str = os.getenv("LLM_MODEL", "")

    # Tavily web search API
    TAVILY_API_KEY: str = os.getenv("TAVILY_API_KEY", "")

    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))
    REQUEST_TIMEOUT: float = 60.0


settings = Settings()
