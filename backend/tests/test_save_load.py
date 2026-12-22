import json
from unittest.mock import AsyncMock, patch

import pytest
from sqlmodel import Session, select

from dndllm26.db import session as db_session
from dndllm26.db.models import (
    Adventure,
    AdventureCharacter,
    AdventureEvent,
    AdventureLore,
    AdventureMessage,
    DiceRoll,
    LoreDocument,
    PendingRoll,
)


@pytest.mark.anyio
async def test_adventure_save_checkpoint_rename_and_cascade_delete(client):
    with Session(db_session.engine) as session:
        doc = LoreDocument(filename="mapa.txt", status="ready", chunks=2)
        session.add(doc)
        session.commit()
        session.refresh(doc)
        doc_id = doc.id

        adv = Adventure(
            id=10,
            title="Tumba do Terror",
            scenario_id="medieval",
            setting="Ruínas Antigas",
            tone="sombrio",
            currency_label="PO",
            current_location="Entrada da Tumba",
            active_objective="Encontrar uma saída",
            scene_summary="Porta fechada.",
            choices_json=json.dumps(["Investigar a porta", "Acender uma tocha"]),
        )
        session.add(adv)
        session.commit()

        session.add(
            AdventureCharacter(
                id=101,
                adventure_id=10,
                name="Roderick",
                ancestry="Humano",
                character_class="Paladino",
                backstory="Cavaleiro nobre",
                inventory_json=json.dumps(["Tocha"]),
                is_human=True,
                hp=9,
                max_hp=12,
                level=2,
                xp=35,
                currency=40,
            )
        )
        session.add(
            AdventureMessage(
                adventure_id=10,
                speaker="DM",
                content="Vocês entram na tumba escura. A porta se fecha atrás de vocês.",
            )
        )
        session.add(AdventureLore(adventure_id=10, lore_document_id=doc_id))
        session.add(
            PendingRoll(
                adventure_id=10,
                action_text="Testar trava",
                formula="1d20",
                ability="Força",
                dc=12,
                reason="Forçar porta",
                status="resolved",
            )
        )
        session.commit()

    # 1. Criar checkpoint / ramificação
    cp_resp = client.post(
        "/api/adventures/10/checkpoint",
        json={"title": "Ramo Seguro Roderick"},
    )
    assert cp_resp.status_code == 200
    cp_data = cp_resp.json()
    cp_id = cp_data["adventure"]["id"]
    assert cp_data["adventure"]["title"] == "Ramo Seguro Roderick"
    assert cp_data["adventure"]["parent_adventure_id"] == 10
    assert len(cp_data["characters"]) == 1
    assert cp_data["characters"][0]["inventory"][0]["name"] == "Tocha"
    assert len(cp_data["messages"]) == 1
    assert len(cp_data["lore_documents"]) == 1
    assert cp_data["pending_roll"] is None

    # 2. Renomear checkpoint
    ren_resp = client.patch(
        f"/api/adventures/{cp_id}",
        json={"title": "Ramo Renomeado"},
    )
    assert ren_resp.status_code == 200
    assert ren_resp.json()["title"] == "Ramo Renomeado"

    # 3. Jogar um turno SSE no checkpoint (não altera a aventura original)
    async def mock_stream_dm(*args, **kwargs):
        yield "A tocha revela escritas antigas na parede. "
        yield "Escolhas:\n1. Tentar ler as escritas.\n2. Seguir pelo corredor."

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
                "requires_roll": False,
                "location": "Entrada da Tumba",
                "objective": "Decifrar as escritas",
                "summary": "Escritas reveladas.",
                "choices": ["Tentar ler as escritas.", "Seguir pelo corredor."],
                "character_updates": [],
            },
        ),
    ):
        action_resp = client.post(
            f"/api/adventures/{cp_id}/actions/stream",
            json={"content": "Acendo a tocha e examino a parede."},
        )
        assert action_resp.status_code == 200
        assert "choices_updated" in action_resp.text

    orig_detail = client.get("/api/adventures/10").json()
    cp_detail = client.get(f"/api/adventures/{cp_id}").json()
    assert len(orig_detail["messages"]) == 1
    assert len(cp_detail["messages"]) == 3

    # 4. Listar aventuras
    listing = client.get("/api/adventures")
    assert listing.status_code == 200
    assert {item["id"] for item in listing.json()} == {10, cp_id}

    # 5. Excluir aventura pai desvincula checkpoint filho sem quebrar FK
    del_parent = client.delete("/api/adventures/10")
    assert del_parent.status_code == 200
    with Session(db_session.engine) as session:
        assert session.get(Adventure, 10) is None
        assert session.exec(select(AdventureCharacter).where(AdventureCharacter.adventure_id == 10)).all() == []
        assert session.exec(select(AdventureMessage).where(AdventureMessage.adventure_id == 10)).all() == []
        assert session.exec(select(PendingRoll).where(PendingRoll.adventure_id == 10)).all() == []
        assert session.exec(select(DiceRoll).where(DiceRoll.adventure_id == 10)).all() == []
        assert session.exec(select(AdventureEvent).where(AdventureEvent.adventure_id == 10)).all() == []
        assert session.exec(select(AdventureLore).where(AdventureLore.adventure_id == 10)).all() == []

        child = session.get(Adventure, cp_id)
        assert child is not None
        assert child.parent_adventure_id is None

    # 6. Excluir checkpoint
    del_child = client.delete(f"/api/adventures/{cp_id}")
    assert del_child.status_code == 200
    assert client.get(f"/api/adventures/{cp_id}").status_code == 404
