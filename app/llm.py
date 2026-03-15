from langchain_openai import ChatOpenAI

from app.config import get_settings


def build_llm() -> ChatOpenAI | None:
    settings = get_settings()
    if not settings.llm_api_key:
        return None

    kwargs: dict[str, object] = {
        "api_key": settings.llm_api_key,
        "temperature": 0,
    }
    if settings.llm_base_url:
        kwargs["base_url"] = settings.llm_base_url

    return ChatOpenAI(model=settings.llm_model, **kwargs)
