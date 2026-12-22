from collections.abc import Generator
from typing import Any

from sqlmodel import Session, SQLModel, create_engine

from dndllm26.core.settings import get_settings
from dndllm26.db.models import AppConfig, now_utc

settings = get_settings()
engine = create_engine(settings.database_url, connect_args={"check_same_thread": False})


def init_db() -> None:
    SQLModel.metadata.create_all(engine)


def get_session() -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session


def get_or_create_app_config(session: Session) -> AppConfig:
    config = session.get(AppConfig, 1)
    if config is not None:
        return config
    cfg_settings = get_settings()
    utility = cfg_settings.ollama_utility_model.strip()
    chat = cfg_settings.ollama_chat_model.strip()
    config = AppConfig(
        id=1,
        ollama_host=cfg_settings.ollama_host,
        chat_model=chat,
        utility_model=utility,
        embed_model=cfg_settings.ollama_embed_model.strip(),
        use_separate_utility_model=bool(utility and utility != chat),
    )
    session.add(config)
    session.commit()
    session.refresh(config)
    return config


def save_app_config(session: Session, updates: dict[str, Any]) -> AppConfig:
    config = get_or_create_app_config(session)
    allowed_fields = {
        "ollama_host",
        "chat_model",
        "utility_model",
        "embed_model",
        "use_separate_utility_model",
    }
    for key, value in updates.items():
        if key in allowed_fields and value is not None:
            setattr(config, key, value)
    config.updated_at = now_utc()
    session.add(config)
    session.commit()
    session.refresh(config)
    return config

