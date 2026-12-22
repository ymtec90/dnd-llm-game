from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from dndllm26.rag.store import rag_store


@pytest.mark.anyio
async def test_rag_embedding_generation(tmp_path: Path):
    mock_vector = [0.1] * 768
    with patch("dndllm26.rag.store.ollama_service.embed", new_callable=AsyncMock) as mock_embed:
        mock_embed.return_value = mock_vector

        temp_file = tmp_path / "test_adventure.txt"
        temp_file.write_text(
            "Esta é uma aventura teste para o RAG. O dragão dorme no topo da montanha.",
            encoding="utf-8",
        )

        chunks_count = await rag_store.index_document(temp_file, document_id=999)
        assert chunks_count > 0
        assert mock_embed.called

        results = await rag_store.search("dragão", limit=1, document_ids=[999])
        assert len(results) == 1
        assert "dragão" in results[0]["text"]


def test_upload_endpoints(client):
    with patch("dndllm26.api.routes.index_lore_document"):
        response = client.post(
            "/api/lore/upload",
            files={"file": ("test.png", b"fake binary data", "image/png")},
        )
        assert response.status_code == 400

        response = client.post(
            "/api/lore/upload",
            files={"file": ("test.txt", b"Aventura no deserto", "text/plain")},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["filename"] == "test.txt"
        assert data["status"] == "queued"
