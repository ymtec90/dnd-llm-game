import hashlib
from pathlib import Path
from unittest.mock import AsyncMock, patch

from conftest import parse_sse_events
import httpx
import pytest
from sqlmodel import Session, select

from dndllm26.db import session as db_session
from dndllm26.db.models import AdventureCharacter, AdventureMessage, DiceRoll
from dndllm26.rag.lore_manager import SCENARIOS
from dndllm26.rag.store import rag_store


def _deterministic_embed(text: str) -> list[float]:
    vec = [0.0] * 32
    for token in text.lower().split():
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        vec[digest[0] % 32] += 1.0
    norm = sum(v * v for v in vec) ** 0.5 or 1.0
    return [v / norm for v in vec]


@pytest.mark.anyio
async def test_quick_start_adventure_creation_with_fallback_hook(client):
    with (
        patch(
            "dndllm26.rag.store.ollama_service.embed",
            new_callable=AsyncMock,
            side_effect=RuntimeError("embed offline"),
        ),
        patch(
            "dndllm26.game.service.ollama_service.chat_text",
            new_callable=AsyncMock,
            side_effect=httpx.ConnectError("offline"),
        ),
    ):
        resp = client.post(
            "/api/adventures",
            json={"scenario_id": "cyberpunk", "quick_start": True},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["adventure"]["scenario_id"] == "cyberpunk"
    assert data["adventure"]["currency_label"] == "Créditos (₡)"
    assert data["rag_mode"] == "lexical_fallback"
    assert len(data["characters"]) == 1

    hero = data["characters"][0]
    assert hero["name"] == 'Kira "Glitch" Vale'
    assert hero["hp"] == 10 and hero["max_hp"] == 10
    assert hero["level"] == 1 and hero["xp"] == 0
    assert hero["currency"] == 15
    assert isinstance(hero["inventory"], list) and len(hero["inventory"]) == 3
    assert any(item["type"] == "consumable" for item in hero["inventory"])

    dm_messages = [m for m in data["messages"] if m["speaker"] == "DM"]
    assert len(dm_messages) == 1
    assert "Boate Pulso Ácido" in dm_messages[0]["content"]
    assert len(data["choices"]) == 3


@pytest.mark.anyio
async def test_pending_roll_isolated_between_adventures(client):
    with (
        patch(
            "dndllm26.rag.store.ollama_service.embed",
            new_callable=AsyncMock,
            side_effect=RuntimeError("embed offline"),
        ),
        patch(
            "dndllm26.game.service.ollama_service.chat_text",
            new_callable=AsyncMock,
            side_effect=httpx.ConnectError("offline"),
        ),
    ):
        adv1 = client.post(
            "/api/adventures",
            json={"scenario_id": "medieval", "title": "Aventura 1", "quick_start": True},
        ).json()["adventure"]["id"]
        adv2 = client.post(
            "/api/adventures",
            json={"scenario_id": "grimdark_fantasy", "title": "Aventura 2", "quick_start": True},
        ).json()["adventure"]["id"]

    async def fake_decide(system, user, fallback, **kwargs):
        if "esconder" in user.lower():
            return {
                "requires_roll": True,
                "narration": "Você busca cobertura nas sombras.",
                "formula": "1d20+2",
                "ability": "Destreza",
                "skill": "Furtividade",
                "dc": 13,
                "reason": "Evitar ser visto pela patrulha.",
            }
        return {"requires_roll": False}

    async def mock_stream_dm(*args, **kwargs):
        yield "Você atravessa a rua silenciosamente.\n\nEscolhas:\n1. Observar o beco.\n2. Seguir adiante."

    with (
        patch("dndllm26.game.service.ollama_service.chat_json", side_effect=fake_decide),
        patch("dndllm26.api.routes.ollama_service.stream_dm", side_effect=mock_stream_dm),
        patch(
            "dndllm26.rag.store.ollama_service.embed",
            new_callable=AsyncMock,
            side_effect=RuntimeError("embed offline"),
        ),
    ):
        r1 = client.post(
            f"/api/adventures/{adv1}/actions/stream",
            json={"content": "Tento me esconder atrás do barril."},
        )
        assert r1.status_code == 200
        events1 = parse_sse_events(r1.text)
        roll_events = [p for name, p in events1 if name == "roll_required"]
        assert len(roll_events) == 1
        assert roll_events[0]["adventure_id"] == adv1

        # Aventura 1 fica bloqueada com 409 PT-BR
        blocked = client.post(
            f"/api/adventures/{adv1}/actions/stream",
            json={"content": "Ando pela praça."},
        )
        assert blocked.status_code == 409
        assert "teste de dados pendente" in blocked.json()["detail"].lower()

        # Aventura 2 segue completamente livre
        r2 = client.post(
            f"/api/adventures/{adv2}/actions/stream",
            json={"content": "Caminho calmamente até a estalagem."},
        )
        assert r2.status_code == 200
        events2 = parse_sse_events(r2.text)
        assert events2[-1] == ("done", {"status": "complete"})


@pytest.mark.anyio
async def test_roll_resolution_stream_ptbr_outcome(client):
    with (
        patch(
            "dndllm26.rag.store.ollama_service.embed",
            new_callable=AsyncMock,
            side_effect=RuntimeError("embed offline"),
        ),
        patch(
            "dndllm26.game.service.ollama_service.chat_text",
            new_callable=AsyncMock,
            side_effect=httpx.ConnectError("offline"),
        ),
    ):
        adv_id = client.post(
            "/api/adventures",
            json={"scenario_id": "medieval", "quick_start": True},
        ).json()["adventure"]["id"]

    with patch(
        "dndllm26.game.service.ollama_service.chat_json",
        new_callable=AsyncMock,
        return_value={
            "requires_roll": True,
            "narration": "A fechadura range.",
            "formula": "1d20+2",
            "ability": "Destreza",
            "skill": "Ladinoagem",
            "dc": 12,
            "reason": "Forçar a trava da porta.",
        },
    ):
        req_resp = client.post(
            f"/api/adventures/{adv_id}/actions/stream",
            json={"content": "Tentando arrombar a fechadura."},
        )
        roll_id = next(p["id"] for name, p in parse_sse_events(req_resp.text) if name == "roll_required")

    async def mock_stream_dm(*args, **kwargs):
        yield "A porta cede com um estalo.\n\nEscolhas:\n1. Entrar na sala.\n2. Escutar antes."

    with (
        patch(
            "dndllm26.rag.store.ollama_service.embed",
            new_callable=AsyncMock,
            side_effect=RuntimeError("embed offline"),
        ),
        patch("dndllm26.api.routes.ollama_service.stream_dm", side_effect=mock_stream_dm),
        patch(
            "dndllm26.game.service.ollama_service.chat_json",
            new_callable=AsyncMock,
            return_value={
                "location": "Salão Interno",
                "objective": "Explorar a sala",
                "summary": "Porta aberta após teste.",
                "choices": ["Entrar na sala.", "Escutar antes."],
                "character_updates": [],
            },
        ),
    ):
        res = client.post(f"/api/adventures/{adv_id}/rolls/{roll_id}/resolve/stream")
        assert res.status_code == 200
        events = parse_sse_events(res.text)
        roll_payload = next(p for name, p in events if name == "roll_result")
        assert roll_payload["outcome"] in {"sucesso", "falha"}
        assert any(name == "choices_updated" for name, _ in events)
        assert events[-1] == ("done", {"status": "complete"})

    with Session(db_session.engine) as session:
        rolls = session.exec(select(DiceRoll).where(DiceRoll.adventure_id == adv_id)).all()
        assert len(rolls) == 1
        assert rolls[0].outcome in {"sucesso", "falha"}
        roll_msgs = session.exec(
            select(AdventureMessage)
            .where(AdventureMessage.adventure_id == adv_id)
            .where(AdventureMessage.speaker == "Roll")
        ).all()
        assert len(roll_msgs) == 1
        assert "vs CD 12:" in roll_msgs[0].content


@pytest.mark.anyio
async def test_themed_ai_companions_cyberpunk(client):
    with (
        patch(
            "dndllm26.rag.store.ollama_service.embed",
            new_callable=AsyncMock,
            side_effect=RuntimeError("embed offline"),
        ),
        patch(
            "dndllm26.game.service.ollama_service.chat_text",
            new_callable=AsyncMock,
            side_effect=httpx.ConnectError("offline"),
        ),
        patch(
            "dndllm26.game.service.ollama_service.chat_json",
            new_callable=AsyncMock,
            side_effect=RuntimeError("fallback"),
        ),
    ):
        resp = client.post(
            "/api/adventures",
            json={
                "scenario_id": "cyberpunk",
                "quick_start": True,
                "ai_companions_count": 2,
                "ai_companions_archetypes": ["Solo", "Técnico"],
            },
        )
    assert resp.status_code == 200
    chars = resp.json()["characters"]
    assert len(chars) == 3
    companions = [c for c in chars if not c["is_human"]]
    assert len(companions) == 2

    cp_archetypes = set(SCENARIOS["cyberpunk"]["archetypes"])
    for comp in companions:
        assert comp["character_class"] in cp_archetypes
        assert comp["character_class"] != "Guerreiro"
        item_names = {item["name"] for item in comp["inventory"]}
        assert "Tocha" not in item_names
        assert "Deck Neural Mk-II" in item_names


@pytest.mark.anyio
async def test_hero_crud_ptbr_seed_and_safe_delete(client):
    heroes = client.get("/api/heroes").json()
    assert len(heroes) == 3
    assert {h["preferred_scenario_id"] for h in heroes} == {
        "medieval",
        "cyberpunk",
        "grimdark_fantasy",
    }
    assert all(isinstance(h["inventory"], list) and len(h["inventory"]) > 0 for h in heroes)

    created = client.post(
        "/api/heroes",
        json={
            "name": "Bárbara do Norte",
            "ancestry": "Humana",
            "character_class": "Guerreira",
            "backstory": "Mercenária leal.",
            "inventory": ["Poção de Cura", "Adaga"],
            "is_human": True,
            "preferred_scenario_id": "medieval",
        },
    )
    assert created.status_code == 200
    hero_data = created.json()
    hero_id = hero_data["id"]
    inv_map = {item["name"]: item["type"] for item in hero_data["inventory"]}
    assert inv_map["Poção de Cura"] == "consumable"
    assert inv_map["Adaga"] == "weapon"

    patched = client.patch(
        f"/api/heroes/{hero_id}",
        json={"name": "Bárbara Montanhesa"},
    )
    assert patched.status_code == 200
    assert patched.json()["name"] == "Bárbara Montanhesa"

    with (
        patch(
            "dndllm26.rag.store.ollama_service.embed",
            new_callable=AsyncMock,
            side_effect=RuntimeError("embed offline"),
        ),
        patch(
            "dndllm26.game.service.ollama_service.chat_text",
            new_callable=AsyncMock,
            side_effect=httpx.ConnectError("offline"),
        ),
    ):
        adv_resp = client.post(
            "/api/adventures",
            json={"scenario_id": "medieval", "hero_ids": [hero_id]},
        )
    assert adv_resp.status_code == 200
    adv_id = adv_resp.json()["adventure"]["id"]
    char_id = adv_resp.json()["characters"][0]["id"]

    # Excluir herói global não pode quebrar nem apagar personagem da aventura existente
    del_resp = client.delete(f"/api/heroes/{hero_id}")
    assert del_resp.status_code == 200
    with Session(db_session.engine) as session:
        char = session.get(AdventureCharacter, char_id)
        assert char is not None
        assert char.adventure_id == adv_id
        assert char.hero_id is None


@pytest.mark.anyio
async def test_combined_scenario_and_custom_lore_search(client, isolated_test_env: Path):
    from dndllm26.api.routes import index_lore_document

    custom_text = (
        "O Códice de Safira revela que a torre secreta esconde um relicário astronômico."
    )
    with patch("dndllm26.api.routes.index_lore_document"):
        up = client.post(
            "/api/lore/upload",
            files={"file": ("codice.txt", custom_text.encode("utf-8"), "text/plain")},
        )
    assert up.status_code == 200
    doc_id = up.json()["id"]

    # 1. Vetorial combinado (scenario_id + document_ids usando OR)
    with patch(
        "dndllm26.rag.store.ollama_service.embed",
        new_callable=AsyncMock,
        side_effect=_deterministic_embed,
    ):
        await index_lore_document(doc_id)
        from dndllm26.rag.lore_manager import ensure_lore_pack_indexed

        await ensure_lore_pack_indexed("medieval")
        results_vec, mode_vec = await rag_store.search_with_mode(
            "relicário astronômico Portão Despedaçado",
            limit=8,
            scenario_id="medieval",
            document_ids=[doc_id],
        )
        assert mode_vec == "vector"
        filenames_vec = {r["filename"] for r in results_vec}
        assert "codice.txt" in filenames_vec
        assert "lore.txt" in filenames_vec

    # 2. Fallback léxico combinado
    with patch(
        "dndllm26.rag.store.ollama_service.embed",
        new_callable=AsyncMock,
        side_effect=RuntimeError("embed offline"),
    ):
        results_lex, mode_lex = await rag_store.search_with_mode(
            "relicário astronômico Portão Despedaçado",
            limit=8,
            scenario_id="medieval",
            document_ids=[doc_id],
        )
        assert mode_lex == "lexical_fallback"
        filenames_lex = {r["filename"] for r in results_lex}
        assert "codice.txt" in filenames_lex
        assert "lore.txt" in filenames_lex
