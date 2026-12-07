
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
    def __init__(self):
        self.LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
        self.LLM_API_KEY: str = os.getenv("LLM_API_KEY", "").strip()
        self.LLM_MODEL: str = os.getenv("LLM_MODEL", "").strip()

        # OpenAI configuration (falls back to LLM_API_KEY / LLM_MODEL if unset)
        self.OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "").strip()
        self.OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "").strip()

        # Tavily web search API
        self.TAVILY_API_KEY: str = os.getenv("TAVILY_API_KEY", "").strip()

        self.HOST: str = os.getenv("HOST", "0.0.0.0")
        self.PORT: int = int(os.getenv("PORT", "8000"))
        self.REQUEST_TIMEOUT: float = 60.0


settings = Settings()
