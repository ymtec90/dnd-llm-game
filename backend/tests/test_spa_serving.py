from pathlib import Path

from fastapi.testclient import TestClient

from dndllm26.main import create_app


def test_spa_static_serving_and_api_404(tmp_path: Path):
    dist_dir = tmp_path / "dist"
    assets_dir = dist_dir / "assets"
    assets_dir.mkdir(parents=True)
    (dist_dir / "index.html").write_text(
        '<!doctype html><html lang="pt-BR"><title>DNDLLM26</title></html>',
        encoding="utf-8",
    )
    (assets_dir / "app.js").write_text("console.log('ok');", encoding="utf-8")

    spa_app = create_app(frontend_dist=dist_dir)
    with TestClient(spa_app) as client:
        root_res = client.get("/")
        assert root_res.status_code == 200
        assert "DNDLLM26" in root_res.text

        asset_res = client.get("/assets/app.js")
        assert asset_res.status_code == 200
        assert "console.log('ok');" in asset_res.text

        fallback_res = client.get("/mesa/123")
        assert fallback_res.status_code == 200
        assert "DNDLLM26" in fallback_res.text

        missing_api = client.get("/api/inexistente")
        assert missing_api.status_code == 404
        assert missing_api.json()["detail"] == "Endpoint não encontrado."

        scenarios_res = client.get("/api/scenarios")
        assert scenarios_res.status_code == 200
        assert len(scenarios_res.json()) == 5
