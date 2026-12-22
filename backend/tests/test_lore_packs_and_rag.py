import hashlib
from pathlib import Path
from unittest.mock import AsyncMock, patch

from conftest import parse_sse_events
import pytest
from sqlmodel import Session

from dndllm26.api.routes import index_lore_document
from dndllm26.db import session as db_session
from dndllm26.db.models import Adventure, AdventureLore, LoreDocument
from dndllm26.rag.lore_manager import LORE_PACKS_DIR, ensure_lore_pack_indexed
from dndllm26.rag.store import rag_store


def _deterministic_embed(text: str) -> list[float]:
    vec = [0.0] * 32
    for token in text.lower().split():
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        idx = digest[0] % 32
        vec[idx] += 1.0
    norm = sum(v * v for v in vec) ** 0.5 or 1.0
    return [v / norm for v in vec]


def test_all_five_lore_packs_exist_in_git_package():
    expected = [
        "medieval",
        "cyberpunk",
        "grimdark_fantasy",
        "grimdark_scifi",
        "historico_brasil",
    ]
    assert "data" not in LORE_PACKS_DIR.parts[-2:]
    for scenario_id in expected:
        lore_file = LORE_PACKS_DIR / scenario_id / "lore.txt"
        assert lore_file.exists(), f"Lore pack ausente: {lore_file}"
        text = lore_file.read_text(encoding="utf-8")
        word_count = len(text.split())
        assert word_count >= 350, f"Lore pack muito curto ({word_count} palavras): {scenario_id}"


def test_scenarios_endpoints_order_and_metadata(client):
    resp = client.get("/api/scenarios")
    assert resp.status_code == 200
    scenarios = resp.json()
    assert len(scenarios) == 5

    ids = [s["id"] for s in scenarios]
    assert ids == [
        "medieval",
        "cyberpunk",
        "grimdark_fantasy",
        "grimdark_scifi",
        "historico_brasil",
    ]
    assert [s["featured"] for s in scenarios] == [True, True, True, False, False]

    valid_types = {"consumable", "weapon", "armor", "utility"}
    for scenario in scenarios:
        assert scenario["currency_label"]
        assert scenario["theme"] == scenario["id"]
        assert len(scenario["archetypes"]) >= 5
        assert scenario["opening_hook"]
        items = scenario["starter_items"]
        assert any(item["type"] == "consumable" for item in items)
        for item in items:
            assert set(item.keys()) == {"id", "name", "type", "effect"}
            assert item["type"] in valid_types
        hero = scenario["quick_start_hero"]
        assert hero["name"] and hero["ancestry"] and hero["character_class"]
        assert len(hero["inventory"]) >= 1
        assert all(i["type"] in valid_types for i in hero["inventory"])

    detail = client.get("/api/scenarios/cyberpunk")
    assert detail.status_code == 200
    assert detail.json()["name"] == "Neo-Veridian 2099"
    assert detail.json()["currency_label"] == "Créditos (₡)"

    missing = client.get("/api/scenarios/inexistente")
    assert missing.status_code == 404
    assert "não encontrado" in missing.json()["detail"].lower()


@pytest.mark.anyio
async def test_rag_vector_indexing_and_scenario_isolation():
    with patch(
        "dndllm26.rag.store.ollama_service.embed",
        new_callable=AsyncMock,
        side_effect=_deterministic_embed,
    ):
        for sid in ("cyberpunk", "medieval", "historico_brasil"):
            mode = await ensure_lore_pack_indexed(sid)
            assert mode == "vector"

        cp_results, cp_mode = await rag_store.search_with_mode(
            "Neo-Veridian netrunner",
            limit=4,
            scenario_id="cyberpunk",
        )
        assert cp_mode == "vector"
        assert len(cp_results) >= 1
        for row in cp_results:
            assert "Valdris" not in row["text"]
            assert "Vila Rica" not in row["text"]

        br_results, br_mode = await rag_store.search_with_mode(
            "Vila Rica Inconfidência",
            limit=4,
            scenario_id="historico_brasil",
        )
        assert br_mode == "vector"
        assert len(br_results) >= 1
        assert any("Vila Rica" in row["text"] or "Inconfid" in row["text"] for row in br_results)


@pytest.mark.anyio
async def test_rag_lexical_fallback_when_embed_unavailable():
    with patch(
        "dndllm26.rag.store.ollama_service.embed",
        new_callable=AsyncMock,
        side_effect=RuntimeError("model 'nomic-embed-text' not found"),
    ):
        mode = await ensure_lore_pack_indexed("cyberpunk")
        assert mode == "lexical_fallback"

        results, search_mode = await rag_store.search_with_mode(
            "Neo-Veridian netrunner megacorporações",
            limit=4,
            scenario_id="cyberpunk",
        )
        assert search_mode == "lexical_fallback"
        assert len(results) >= 1
        combined = " ".join(r["text"] for r in results)
        assert "Neo-Veridian" in combined or "netrunner" in combined.lower()
        assert "Valdris" not in combined
        assert "Vila Rica" not in combined


@pytest.mark.anyio
async def test_upload_lexical_only_and_delete_lore_document(client, isolated_test_env: Path):
    bad_resp = client.post(
        "/api/lore/upload",
        files={"file": ("imagem.png", b"fake", "image/png")},
    )
    assert bad_resp.status_code == 400
    assert "PDF e TXT" in bad_resp.json()["detail"]

    content = (
        "O segredo do Obelisco de Obsidiana está guardado no templo submerso. "
        "Somente a chave prismática abre a câmara do guardião."
    )
    with patch("dndllm26.api.routes.index_lore_document"):
        up_resp = client.post(
            "/api/lore/upload",
            files={"file": ("obelisco.txt", content.encode("utf-8"), "text/plain")},
        )
    assert up_resp.status_code == 200
    doc_id = up_resp.json()["id"]
    assert (isolated_test_env / "obelisco.txt").exists()

    with Session(db_session.engine) as session:
        session.add(Adventure(id=50, title="Teste Lore", scenario_id="medieval"))
        session.commit()
        session.add(AdventureLore(adventure_id=50, lore_document_id=doc_id))
        session.commit()

    with patch(
        "dndllm26.rag.store.ollama_service.embed",
        new_callable=AsyncMock,
        side_effect=RuntimeError("model 'nomic-embed-text' not found"),
    ):
        await index_lore_document(doc_id)

        with Session(db_session.engine) as session:
            doc = session.get(LoreDocument, doc_id)
            assert doc is not None
            assert doc.status == "lexical_only"
            assert doc.chunks > 0

        results, mode = await rag_store.search_with_mode(
            "chave prismática obelisco",
            limit=2,
            document_ids=[doc_id],
        )
        assert mode == "lexical_fallback"
        assert len(results) == 1
        assert "Obelisco de Obsidiana" in results[0]["text"]

    with patch(
        "dndllm26.rag.store.ollama_service.embed",
        new_callable=AsyncMock,
        side_effect=_deterministic_embed,
    ):
        await index_lore_document(doc_id)

    del_resp = client.delete(f"/api/lore/{doc_id}")
    assert del_resp.status_code == 200
    assert del_resp.json() == {"status": "deleted", "id": doc_id}
    assert not (isolated_test_env / "obelisco.txt").exists()

    with Session(db_session.engine) as session:
        assert session.get(LoreDocument, doc_id) is None

    table = rag_store._table()
    if table is not None:
        assert table.count_rows(f"document_id = {doc_id}") == 0

    del_again = client.delete(f"/api/lore/{doc_id}")
    assert del_again.status_code == 404


@pytest.mark.anyio
async def test_sse_emits_rag_notice_on_lexical_fallback(client):
    with Session(db_session.engine) as session:
        session.add(
            Adventure(
                id=88,
                title="Teste Fallback",
                scenario_id="cyberpunk",
                setting="Neo-Veridian",
                tone="noir",
                currency_label="Créditos (₡)",
                current_location="Boate Pulso Ácido",
                active_objective="Encontrar o fixer",
            )
        )
        session.commit()

    async def mock_stream_dm(*args, **kwargs):
        yield "Chuva ácida cai sob o néon.\n\nEscolhas:\n1. Falar com o fixer.\n2. Sair do beco."

    with (
        patch(
            "dndllm26.rag.store.ollama_service.embed",
            new_callable=AsyncMock,
            side_effect=RuntimeError("model 'nomic-embed-text' not found"),
        ),
        patch("dndllm26.api.routes.ollama_service.stream_dm", side_effect=mock_stream_dm),
        patch(
            "dndllm26.game.service.ollama_service.chat_json",
            new_callable=AsyncMock,
            return_value={
                "requires_roll": False,
                "location": "Boate Pulso Ácido",
                "objective": "Falar com o fixer",
                "summary": "Encontro iniciado.",
                "choices": ["Falar com o fixer.", "Sair do beco."],
                "character_updates": [],
            },
        ),
    ):
        resp = client.post(
            "/api/adventures/88/actions/stream",
            json={"content": "Observo o salão da boate."},
        )
        assert resp.status_code == 200
        events = parse_sse_events(resp.text)
        notices = [payload for name, payload in events if name == "rag_notice"]
        assert len(notices) == 1
        assert notices[0]["mode"] == "lexical_fallback"
        assert events[-1] == ("done", {"status": "complete"})
