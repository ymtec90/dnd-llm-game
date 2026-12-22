import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from sqlmodel import SQLModel, create_engine

from dndllm26.core.settings import get_settings
from dndllm26.db import session as db_session
from dndllm26.llm.ollama_client import ollama_service
from dndllm26.main import app
from dndllm26.rag.store import rag_store


def parse_sse_events(raw_body: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    for block in raw_body.strip().split("\n\n"):
        if not block.strip():
            continue
        event_name = "message"
        data_lines: list[str] = []
        for line in block.splitlines():
            if line.startswith("event: "):
                event_name = line[7:].strip()
            elif line.startswith("data: "):
                data_lines.append(line[6:])
        if data_lines:
            raw_data = "\n".join(data_lines)
            try:
                payload = json.loads(raw_data)
            except json.JSONDecodeError:
                payload = {"raw": raw_data}
            events.append((event_name, payload))
    return events


@pytest.fixture(autouse=True)
def isolated_test_env(tmp_path: Path):
    old_engine = db_session.engine
    old_db_path = rag_store.db_path
    old_db = rag_store.db
    settings = get_settings()
    old_upload_dir = settings.upload_dir
    ollama_snapshot = {
        "ollama_host": ollama_service.host,
        "chat_model": ollama_service.chat_model,
        "utility_model": ollama_service.utility_model,
        "embed_model": ollama_service.embed_model,
        "use_separate_utility_model": ollama_service.use_separate_utility_model,
    }
    old_client = ollama_service.client

    temp_db = tmp_path / "test.db"
    temp_lancedb = tmp_path / "lancedb"
    temp_uploads = tmp_path / "uploads"
    temp_lancedb.mkdir(parents=True, exist_ok=True)
    temp_uploads.mkdir(parents=True, exist_ok=True)

    test_engine = create_engine(
        f"sqlite:///{temp_db}",
        connect_args={"check_same_thread": False},
    )
    db_session.engine = test_engine
    SQLModel.metadata.create_all(test_engine)

    rag_store.db_path = temp_lancedb
    rag_store.db = None
    settings.upload_dir = temp_uploads

    yield temp_uploads

    SQLModel.metadata.drop_all(test_engine)
    test_engine.dispose()
    db_session.engine = old_engine
    rag_store.db_path = old_db_path
    rag_store.db = old_db
    settings.upload_dir = old_upload_dir
    ollama_service.apply_config(ollama_snapshot)
    ollama_service.client = old_client


@pytest.fixture(name="client")
def client_fixture():
    with TestClient(app) as test_client:
        yield test_client
