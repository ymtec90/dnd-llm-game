import json
from unittest.mock import AsyncMock, patch

import pytest
from sqlmodel import Session, select

from dndllm26.db import session as db_session
from dndllm26.db.models import Adventure, AdventureCharacter, AdventureMessage
from dndllm26.game.service import analyze_dm_turn, normalize_inventory


def test_normalize_inventory_legacy_strings_and_dicts():
    inv = normalize_inventory(
        [
            "Poção de Cura",
            "Espada de Ferro",
            "Escudo de Madeira",
            "Corda",
            {"id": "custom1", "name": "Medigel", "type": "consumable", "effect": "Cura 5 HP"},
            {"id": "custom1", "name": "Duplicado", "type": "invalid", "effect": ""},
        ]
    )
    assert len(inv) == 6
    by_name = {item["name"]: item for item in inv}
    assert by_name["Poção de Cura"]["type"] == "consumable"
    assert by_name["Espada de Ferro"]["type"] == "weapon"
    assert by_name["Escudo de Madeira"]["type"] == "armor"
    assert by_name["Corda"]["type"] == "utility"
    assert by_name["Medigel"]["id"] == "custom1"
    assert by_name["Duplicado"]["id"] != "custom1"
    assert by_name["Duplicado"]["type"] == "utility"

    assert len(normalize_inventory("Tocha, Adaga")) == 2
    assert normalize_inventory(None) == []


@pytest.mark.anyio
async def test_analyze_dm_turn_updates_status_and_level_up():
    with Session(db_session.engine) as session:
        adv = Adventure(
            id=20,
            title="Torre da Magia",
            scenario_id="medieval",
            setting="Torre",
            tone="fantasia",
            currency_label="PO",
        )
        session.add(adv)
        session.commit()

        char = AdventureCharacter(
            id=301,
            adventure_id=20,
            name="Kael",
            ancestry="Elfo",
            character_class="Mago",
            backstory="Sábio",
            inventory_json=json.dumps(
                [
                    {"id": "pot1", "name": "Poção de Cura Menor", "type": "consumable", "effect": "cura 6 HP"},
                    {"id": "swd1", "name": "Cajado do Fogo", "type": "weapon", "effect": "lança bolas de fogo"},
                ]
            ),
            is_human=True,
            hp=4,
            max_hp=10,
            level=1,
            xp=80,
            currency=15,
        )
        session.add(char)
        session.commit()

    mock_json = {
        "location": "Salão da Torre",
        "objective": "Avançar até o topo",
        "summary": "Kael derrota o goblin e recebe recompensas.",
        "choices": ["Subir a escada", "Revistar o salão"],
        "character_updates": [
            {
                "name": "Kael",
                "xp_gained": 30,
                "currency_gained": 25,
                "hp_change": -2,
                "items_added": [
                    {"name": "Pergaminho de Escudo", "type": "consumable", "effect": "bloqueia ataques"}
                ],
                "items_removed": ["Cajado do Fogo"],
            }
        ],
    }

    with patch("dndllm26.game.service.ollama_service.chat_json", new_callable=AsyncMock) as mock_chat:
        mock_chat.return_value = mock_json
        with Session(db_session.engine) as session:
            state, updates = await analyze_dm_turn(
                session,
                adventure_id=20,
                dm_text="Kael derrota o goblin e acha ouro.",
            )
            assert mock_chat.await_count == 1
            assert state.current_location == "Salão da Torre"
            assert len(updates) == 1
            up = updates[0]
            assert up["name"] == "Kael"
            assert up["xp_gained"] == 30
            assert up["currency_gained"] == 25
            assert up["hp_change"] == -2
            assert up["level_up"] is True
            assert up["level"] == 2

            reloaded = session.get(AdventureCharacter, 301)
            assert reloaded is not None
            assert reloaded.level == 2
            assert reloaded.xp == 10
            assert reloaded.currency == 40
            assert reloaded.hp == reloaded.max_hp == 15
            inv = json.loads(reloaded.inventory_json)
            names = {item["name"] for item in inv}
            assert "Pergaminho de Escudo" in names
            assert "Cajado do Fogo" not in names


def test_use_item_endpoint(client):
    with Session(db_session.engine) as session:
        session.add(Adventure(id=21, title="Torre", scenario_id="medieval"))
        session.commit()
        session.add(
            AdventureCharacter(
                id=302,
                adventure_id=21,
                name="Kael",
                ancestry="Elfo",
                character_class="Mago",
                backstory="Sábio",
                inventory_json=json.dumps(
                    [
                        {"id": "pot1", "name": "Poção de Cura Menor", "type": "consumable", "effect": "cura 6 HP"},
                        {"id": "swd1", "name": "Cajado do Fogo", "type": "weapon", "effect": "lança fogo"},
                    ]
                ),
                is_human=True,
                hp=4,
                max_hp=10,
                level=1,
                xp=0,
                currency=15,
            )
        )
        session.commit()

    response = client.post(
        "/api/adventures/21/items/use",
        json={"character_id": 302, "item_id": "pot1"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["healing_applied"] == 6
    assert data["used_item"]["name"] == "Poção de Cura Menor"
    assert data["character"]["hp"] == 10

    with Session(db_session.engine) as session:
        reloaded = session.get(AdventureCharacter, 302)
        assert reloaded is not None
        assert reloaded.hp == 10
        inv = json.loads(reloaded.inventory_json)
        assert [item["id"] for item in inv] == ["swd1"]
        messages = session.exec(
            select(AdventureMessage)
            .where(AdventureMessage.adventure_id == 21)
            .order_by(AdventureMessage.created_at)
        ).all()
        assert len(messages) == 1
        assert "usou Poção de Cura Menor" in messages[0].content
