from unittest.mock import AsyncMock, patch

import pytest
from sqlmodel import Session

from dndllm26.db import session as db_session
from dndllm26.db.models import Adventure, AdventureCharacter
from dndllm26.game.service import get_messages


@pytest.mark.anyio
async def test_combat_turn_and_speaker_separation(client):
    with Session(db_session.engine) as session:
        adv = Adventure(
            id=1,
            title="Teste de Combate",
            scenario_id="medieval",
            setting="Caverna",
            tone="heroico",
        )
        session.add(adv)
        session.commit()
        session.add(
            AdventureCharacter(
                adventure_id=1,
                name="Alaric",
                ancestry="Humano",
                character_class="Patrulheiro",
                backstory="Batedor",
                is_human=True,
            )
        )
        session.add(
            AdventureCharacter(
                adventure_id=1,
                name="Valerie",
                ancestry="Elfa",
                character_class="Clériga",
                backstory="Curandeira divina",
                is_human=False,
            )
        )
        session.commit()

    mock_tokens = [
        "O goblin ataca! ",
        "Valerie se defende com o escudo. ",
        "[Valerie]: 'Fiquem atrás de mim!' ",
        "Escolhas:\n1. Atacar o goblin.\n2. Fugir para a saída.",
    ]

    async def mock_stream_dm(*args, **kwargs):
        for token in mock_tokens:
            yield token

    mock_utility_response = {
        "requires_roll": False,
        "location": "Caverna Escura",
        "objective": "Derrotar o goblin",
        "summary": "Combate contra o goblin iniciado.",
        "choices": ["Atacar o goblin.", "Fugir para a saída."],
        "character_updates": [],
    }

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
            return_value=mock_utility_response,
        ),
    ):
        response = client.post(
            "/api/adventures/1/actions/stream",
            json={"content": "Eu ataco o goblin com meu arco."},
        )
        assert response.status_code == 200
        assert "choices_updated" in response.text

        with Session(db_session.engine) as session:
            messages = get_messages(session, 1)
            dm_messages = [m for m in messages if m.speaker == "DM"]
            assert len(dm_messages) > 0
            dm_content = dm_messages[-1].content
            assert "O goblin ataca!" in dm_content
            assert "[Valerie]" in dm_content
