import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(slots=True)
class Settings:
    llm_api_key: str | None
    llm_base_url: str | None
    llm_model: str
    user_agent: str


load_dotenv()


def get_settings() -> Settings:
    return Settings(
        llm_api_key=os.getenv("LLM_API_KEY"),
        llm_base_url=os.getenv("LLM_BASE_URL"),
        llm_model=os.getenv("LLM_MODEL", "gpt-4o-mini"),
        user_agent=os.getenv("USER_AGENT", "ObsidianAssistantTool/1.0 (+local)"),
    )
