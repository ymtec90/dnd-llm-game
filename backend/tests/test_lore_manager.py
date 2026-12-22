from unittest.mock import AsyncMock, patch

import httpx
import pytest
from sqlmodel import Session

from dndllm26.db import session as db_session
from dndllm26.db.models import Adventure
from dndllm26.rag.lore_manager import ensure_lore_pack_indexed
from dndllm26.rag.store import rag_store


@pytest.mark.anyio
async def test_scenarios_list(client):
    response = client.get("/api/scenarios")
    assert response.status_code == 200
    scenarios = response.json()
    assert len(scenarios) == 5
    ids = {s["id"] for s in scenarios}
    assert ids == {
        "medieval",
        "cyberpunk",
        "grimdark_fantasy",
        "grimdark_scifi",
        "historico_brasil",
    }


@pytest.mark.anyio
async def test_rag_segmentation_isolation():
    with patch(
        "dndllm26.rag.store.ollama_service.embed",
        new_callable=AsyncMock,
        side_effect=RuntimeError("embed offline"),
    ):
        await ensure_lore_pack_indexed("grimdark_scifi")
        await ensure_lore_pack_indexed("historico_brasil")

        sci_fi_results = await rag_store.search(
            "Aegis-9 Nave Estelar",
            limit=4,
            scenario_id="grimdark_scifi",
        )
        assert len(sci_fi_results) >= 1
        for r in sci_fi_results:
            assert (
                "Aegis-9" in r["text"]
                or "reator" in r["text"].lower()
                or "oxigênio" in r["text"].lower()
            )
            assert "Vila Rica" not in r["text"]

        brasil_results = await rag_store.search(
            "Vila Rica Inconfidência Ouro Preto",
            limit=4,
            scenario_id="historico_brasil",
        )
        assert len(brasil_results) >= 1
        for r in brasil_results:
            assert "Vila Rica" in r["text"] or "Derrama" in r["text"] or "Brasil" in r["text"]
            assert "Aegis-9" not in r["text"]


@pytest.mark.anyio
async def test_create_adventure_with_grimdark_scifi_scenario(client):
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
        response = client.post(
            "/api/adventures",
            json={
                "scenario_id": "grimdark_scifi",
                "title": "Aventura Futurista",
                "quick_start": True,
            },
        )
    assert response.status_code == 200
    data = response.json()
    assert data["adventure"]["scenario_id"] == "grimdark_scifi"
    assert data["adventure"]["title"] == "Aventura Futurista"

    with Session(db_session.engine) as session:
        adv = session.get(Adventure, data["adventure"]["id"])
        assert adv is not None
        assert adv.scenario_id == "grimdark_scifi"
