import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session
import uvicorn

from dndllm26.api.routes import router
from dndllm26.core.settings import get_settings
from dndllm26.db import session as db_session
from dndllm26.llm.ollama_client import ollama_service

DEFAULT_FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


def create_app(frontend_dist: Path | None = None) -> FastAPI:
    settings = get_settings()
    db_session.init_db()
    with Session(db_session.engine) as session:
        ollama_service.apply_config(db_session.get_or_create_app_config(session))

    app = FastAPI(title=settings.app_name)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router, prefix="/api")

    dist_dir = (frontend_dist or DEFAULT_FRONTEND_DIST).resolve()
    index_file = dist_dir / "index.html"
    if dist_dir.is_dir() and index_file.is_file():
        assets_dir = dist_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=assets_dir), name="frontend-assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def serve_spa(full_path: str) -> FileResponse:
            if full_path == "api" or full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="Endpoint não encontrado.")
            if full_path:
                candidate = (dist_dir / full_path).resolve()
                if candidate.is_relative_to(dist_dir) and candidate.is_file():
                    return FileResponse(candidate)
            return FileResponse(index_file)

    return app


app = create_app()


def run() -> None:
    settings = get_settings()
    reload_enabled = os.getenv("API_RELOAD", "false").strip().lower() in {"1", "true", "yes"}
    uvicorn.run(
        "dndllm26.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=reload_enabled,
    )


if __name__ == "__main__":
    run()
