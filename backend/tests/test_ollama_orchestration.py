from datetime import datetime, timezone
import json
from unittest.mock import AsyncMock, MagicMock, patch

from conftest import parse_sse_events
import httpx
import pytest
from sqlmodel import Session

from dndllm26.db import session as db_session
from dndllm26.db.models import Adventure, AdventureCharacter, AppConfig
from dndllm26.db.session import get_or_create_app_config
from dndllm26.game.service import analyze_dm_turn, extract_choices, trim_dm_text
from dndllm26.llm.ollama_client import (
    OllamaService,
    model_is_available,
    normalize_model_tag,
    ollama_service,
)


def test_normalize_model_tag_and_availability():
    assert normalize_model_tag("llama3.2") == "llama3.2:latest"
    assert normalize_model_tag("  llama3.2:3b  ") == "llama3.2:3b"
    assert normalize_model_tag("localhost:5000/meu-modelo") == "localhost:5000/meu-modelo:latest"
    assert normalize_model_tag("localhost:5000/meu-modelo:q4") == "localhost:5000/meu-modelo:q4"
    assert normalize_model_tag("") == ""

    assert model_is_available("llama3.2", ["llama3.2:latest"]) is True
    assert model_is_available("llama3.2:latest", ["llama3.2"]) is True
    assert model_is_available("llama3.2:3b", ["llama3.2:latest"]) is False
    assert model_is_available("nomic-embed-text", ["nomic-embed-text:latest"]) is True
    assert model_is_available("localhost:5000/custom", ["localhost:5000/custom:latest"]) is True
    assert model_is_available("", ["llama3.2:latest"]) is False
    assert model_is_available("llama3.2", []) is False


def test_app_config_persistence_and_effective_utility_model(client):
    ollama_service.client = object()

    resp = client.put(
        "/api/models/config",
        json={
            "ollama_host": "http://127.0.0.1:11500/",
            "chat_model": "qwen2.5:7b",
            "utility_model": "granite3:2b",
            "embed_model": "nomic-embed-text",
            "use_separate_utility_model": False,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["ollama_host"] == "http://127.0.0.1:11500"
    assert data["effective_utility_model"] == "qwen2.5:7b"
    assert data["use_separate_utility_model"] is False
    assert ollama_service.client is None

    with Session(db_session.engine) as session:
        persisted = session.get(AppConfig, 1)
        assert persisted is not None
        assert persisted.chat_model == "qwen2.5:7b"
        assert persisted.utility_model == "granite3:2b"
        assert persisted.use_separate_utility_model is False

    resp2 = client.put(
        "/api/models/config",
        json={"use_separate_utility_model": True},
    )
    assert resp2.status_code == 200
    assert resp2.json()["effective_utility_model"] == "granite3:2b"
    assert ollama_service.effective_utility_model == "granite3:2b"

    bad_host = client.put("/api/models/config", json={"ollama_host": "127.0.0.1:11434"})
    assert bad_host.status_code == 400
    assert "http://" in bad_host.json()["detail"]

    bad_chat = client.put("/api/models/config", json={"chat_model": "   "})
    assert bad_chat.status_code == 400


@pytest.mark.anyio
async def test_health_and_models_endpoints_tag_matching_and_rag_mode(client):
    with Session(db_session.engine) as session:
        cfg = get_or_create_app_config(session)
        cfg.chat_model = "llama3.2"
        cfg.embed_model = "nomic-embed-text"
        session.add(cfg)
        session.commit()

    detailed_without_embed = [
        {
            "name": "llama3.2:latest",
            "size": 2000000000,
            "modified_at": datetime(2026, 12, 1, tzinfo=timezone.utc).isoformat(),
            "digest": "abc123",
        }
    ]
    with patch(
        "dndllm26.api.routes.ollama_service.list_models_detailed",
        new_callable=AsyncMock,
        return_value=detailed_without_embed,
    ):
        health = client.get("/api/health")
        assert health.status_code == 200
        hdata = health.json()
        assert hdata["ollama"] == "ok"
        assert hdata["chat_model_available"] is True
        assert hdata["embed_model_available"] is False
        assert hdata["rag_mode"] == "lexical_fallback"
        assert hdata["effective_utility_model"] == "llama3.2"

        models_resp = client.get("/api/models")
        assert models_resp.status_code == 200
        mdata = models_resp.json()
        assert mdata["ollama"] == "ok"
        assert mdata["models"] == ["llama3.2:latest"]
        assert len(mdata["models_detailed"]) == 1
        assert mdata["chat_model_available"] is True
        assert mdata["embed_model_available"] is False

    detailed_with_embed = [
        *detailed_without_embed,
        {"name": "nomic-embed-text:latest", "size": 274000000, "modified_at": None, "digest": "def456"},
    ]
    with patch(
        "dndllm26.api.routes.ollama_service.list_models_detailed",
        new_callable=AsyncMock,
        return_value=detailed_with_embed,
    ):
        health2 = client.get("/api/health")
        assert health2.status_code == 200
        assert health2.json()["embed_model_available"] is True
        assert health2.json()["rag_mode"] == "vector"

    with patch(
        "dndllm26.api.routes.ollama_service.list_models_detailed",
        new_callable=AsyncMock,
        side_effect=httpx.ConnectError("connection refused"),
    ):
        offline_health = client.get("/api/health")
        assert offline_health.status_code == 200
        assert offline_health.json()["ollama"].startswith("error:")
        assert offline_health.json()["rag_mode"] == "lexical_fallback"
        assert offline_health.json()["models"] == []

        offline_models = client.get("/api/models")
        assert offline_models.status_code == 200
        assert offline_models.json()["models_detailed"] == []


@pytest.mark.anyio
async def test_pull_model_stream_sse_and_error(client):
    async def mock_pull_ok(model: str):
        yield {"model": model, "status": "pulling manifest", "completed": 0, "total": 0, "percent": 0.0}
        yield {"model": model, "status": "downloading", "completed": 50, "total": 100, "percent": 50.0}
        yield {"model": model, "status": "success", "completed": 100, "total": 100, "percent": 100.0}

    with patch("dndllm26.api.routes.ollama_service.pull_model_stream", side_effect=mock_pull_ok):
        resp = client.post("/api/models/pull/stream", json={"model": "nomic-embed-text"})
        assert resp.status_code == 200
        events = parse_sse_events(resp.text)
        progress_events = [payload for name, payload in events if name == "pull_progress"]
        assert len(progress_events) == 3
        assert progress_events[1]["percent"] == 50.0
        assert events[-1] == ("done", {"status": "pulled", "model": "nomic-embed-text"})

    async def mock_pull_fail(model: str):
        if False:
            yield {}
        raise httpx.ConnectError("connection refused")

    with patch("dndllm26.api.routes.ollama_service.pull_model_stream", side_effect=mock_pull_fail):
        resp_err = client.post("/api/models/pull/stream", json={"model": "llama3.2"})
        assert resp_err.status_code == 200
        events = parse_sse_events(resp_err.text)
        err_events = [payload for name, payload in events if name == "error"]
        assert len(err_events) == 1
        assert "Ollama" in err_events[0]["message"]
        assert events[-1] == ("done", {"status": "error", "model": "llama3.2"})

    bad_req = client.post("/api/models/pull/stream", json={"model": "   "})
    assert bad_req.status_code == 400


def test_extract_choices_ptbr_and_trim_dm_text_preserves_choices():
    sample_escolhas = (
        "O corredor fede a enxofre.\n\n"
        "Escolhas:\n"
        "1. Inspecionar o altar coberto de fuligem.\n"
        "2. Chamar pelo vigia desaparecido.\n"
        "3. Uma ação concisa do jogador.\n"
        "4. Recuar até a escada de pedra."
    )
    assert extract_choices(sample_escolhas) == [
        "Inspecionar o altar coberto de fuligem.",
        "Chamar pelo vigia desaparecido.",
        "Recuar até a escada de pedra.",
    ]

    sample_opcoes = "Opções:\n- Forçar a fechadura enferrujada.\n- Escutar atrás da porta."
    assert extract_choices(sample_opcoes) == [
        "Forçar a fechadura enferrujada.",
        "Escutar atrás da porta.",
    ]

    sample_pergunta = "O que você faz?\n1. Negociar com o mercador.\n2. Sair do beco."
    assert extract_choices(sample_pergunta) == [
        "Negociar com o mercador.",
        "Sair do beco.",
    ]

    long_sentence = (
        "A chuva ácida tamborila contra os vidros rachados do arranha-céu enquanto "
        "drones silenciosos varrem o beco lá embaixo com feixes de luz azulada. "
    )
    long_body = long_sentence * 18
    choices_block = (
        "Escolhas:\n"
        "1. Invadir o terminal da recepção.\n"
        "2. Cortar a energia do corredor norte."
    )
    trimmed = trim_dm_text(f"{long_body}\n\n{choices_block}")
    assert len(trimmed) <= 1800
    assert "Escolhas:\n1. Invadir o terminal da recepção.\n2. Cortar a energia do corredor norte." in trimmed
    body_part = trimmed.split("\n\nEscolhas:")[0]
    assert body_part.endswith((".", "!", "?", "…"))


@pytest.mark.anyio
async def test_analyze_dm_turn_single_call_and_fallback():
    with Session(db_session.engine) as session:
        session.add(
            Adventure(
                id=77,
                title="Operação Néon",
                scenario_id="cyberpunk",
                setting="Distopia",
                tone="tenso",
                currency_label="Créditos (₡)",
                current_location="Beco Molhado",
                active_objective="Encontrar o contato",
                scene_summary="Início.",
                choices_json="[]",
            )
        )
        session.commit()
        session.add(
            AdventureCharacter(
                id=771,
                adventure_id=77,
                name="Kira",
                ancestry="Humana",
                character_class="Netrunner",
                backstory="Invasora",
                inventory_json=json.dumps(
                    [
                        "Deck Antigo",
                        {"id": "med1", "name": "Medigel", "type": "consumable", "effect": "Cura 5 HP"},
                    ]
                ),
                is_human=True,
                hp=6,
                max_hp=10,
                level=1,
                xp=80,
                currency=10,
            )
        )
        session.commit()

    consolidated_json = {
        "location": "Subsolo do Mercado Negro",
        "objective": "Decriptar o chip neural roubado",
        "summary": "Kira elimina o drone e encontra créditos e um chip.",
        "choices": ["Acessar o terminal", "Recuar pela galeria"],
        "character_updates": [
            {
                "name": "Kira",
                "xp_gained": 40,
                "currency_gained": 35,
                "hp_change": -2,
                "items_added": [{"name": "Chip Neural", "type": "utility", "effect": "Dados secretos"}],
                "items_removed": ["Deck Antigo"],
            }
        ],
    }

    with patch(
        "dndllm26.game.service.ollama_service.chat_json",
        new_callable=AsyncMock,
        return_value=consolidated_json,
    ) as mock_chat_json:
        with Session(db_session.engine) as session:
            state, updates = await analyze_dm_turn(
                session,
                adventure_id=77,
                dm_text="Kira vence o drone e recupera um Chip Neural.\n\nEscolhas:\n1. Acessar o terminal",
            )
            assert mock_chat_json.await_count == 1
            assert state.current_location == "Subsolo do Mercado Negro"
            assert state.active_objective == "Decriptar o chip neural roubado"
            assert json.loads(state.choices_json) == ["Acessar o terminal", "Recuar pela galeria"]
            assert len(updates) == 1
            assert updates[0]["level_up"] is True
            assert updates[0]["level"] == 2
            assert updates[0]["currency_gained"] == 35
            assert updates[0]["items_removed"][0]["name"] == "Deck Antigo"

            reloaded = session.get(AdventureCharacter, 771)
            assert reloaded is not None
            assert reloaded.level == 2
            assert reloaded.xp == 20
            assert reloaded.max_hp == 15
            assert reloaded.hp == 15
            assert reloaded.currency == 45
            inv_names = {item["name"] for item in json.loads(reloaded.inventory_json)}
            assert "Chip Neural" in inv_names
            assert "Deck Antigo" not in inv_names

    async def return_fallback(system, user, fallback, **kwargs):
        return fallback

    with patch(
        "dndllm26.game.service.ollama_service.chat_json",
        side_effect=return_fallback,
    ) as mock_fb:
        with Session(db_session.engine) as session:
            state_fb, updates_fb = await analyze_dm_turn(
                session,
                adventure_id=77,
                dm_text="Um alarme dispara.\n\nEscolhas:\n1. Desativar o alarme.\n2. Correr para o elevador.",
            )
            assert mock_fb.await_count == 1
            assert updates_fb == []
            assert state_fb.current_location == "Subsolo do Mercado Negro"
            assert json.loads(state_fb.choices_json) == [
                "Desativar o alarme.",
                "Correr para o elevador.",
            ]


@pytest.mark.anyio
async def test_stream_dm_uses_scenario_prompt_without_dnd_leak():
    captured_kwargs: dict = {}

    async def fake_stream():
        yield {"message": {"content": "Chuva ácida cai sobre Neo-Veridian."}}

    async def fake_chat(**kwargs):
        captured_kwargs.update(kwargs)
        return fake_stream()

    service = OllamaService()
    fake_client = MagicMock()
    fake_client.chat = AsyncMock(side_effect=fake_chat)
    service.client = fake_client

    chunks = []
    async for token in service.stream_dm(
        "Entro no clube de néon.",
        system_prompt="Cenário Cyberpunk em Neo-Veridian 2099.",
    ):
        chunks.append(token)

    assert "".join(chunks) == "Chuva ácida cai sobre Neo-Veridian."
    system_msg = captured_kwargs["messages"][0]["content"]
    assert "Cenário Cyberpunk em Neo-Veridian 2099." in system_msg
    assert "D&D" not in system_msg
    assert "RPG de mesa narrativo" in system_msg
    assert captured_kwargs["options"]["num_predict"] == 480


def test_error_message_ptbr():
    connect_msg = OllamaService.error_message(httpx.ConnectError("refused"))
    assert "ollama serve" in connect_msg.lower()

    timeout_msg = OllamaService.error_message(httpx.ReadTimeout("timeout"))
    assert "timeout" in timeout_msg.lower() or "expirou" in timeout_msg.lower()

    class NotFoundExc(Exception):
        status_code = 404
        error = "model 'llama99' not found"

    not_found_msg = OllamaService.error_message(NotFoundExc())
    assert "não foi encontrado" in not_found_msg.lower()
    assert "interface web" in not_found_msg.lower()
