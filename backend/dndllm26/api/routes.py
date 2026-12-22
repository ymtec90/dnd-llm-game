import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from dndllm26.core.settings import get_settings
from dndllm26.db import session as db_session
from dndllm26.db.models import (
    Adventure,
    AdventureCharacter,
    AdventureLore,
    Hero,
    LoreDocument,
    PendingRoll,
    now_utc,
)
from dndllm26.db.session import get_or_create_app_config, get_session, save_app_config
from dndllm26.game.service import (
    add_event,
    add_message,
    analyze_dm_turn,
    build_dm_prompt_with_meta,
    build_roll_resolution_prompt_with_meta,
    choices_from_state,
    create_adventure,
    create_checkpoint,
    create_pending_roll,
    decide_roll,
    delete_adventure,
    get_adventure_detail,
    get_adventure_lore_ids,
    get_dm_system_prompt,
    get_pending_roll,
    list_adventures,
    normalize_inventory,
    pending_roll_payload,
    perform_pending_roll,
    rename_adventure,
    seed_default_heroes,
    serialize_adventure,
    serialize_hero,
    trim_dm_text,
    use_adventure_item,
)
from dndllm26.llm.ollama_client import model_is_available, ollama_service
from dndllm26.rag.lore_manager import get_scenario, get_scenarios
from dndllm26.rag.store import rag_store

router = APIRouter()
MAX_STREAM_SAFETY_CHARS = 4000


def sse_data(data: str, event: str | None = None) -> str:
    lines = []
    if event:
        lines.append(f"event: {event}")
    for line in data.splitlines() or [""]:
        lines.append(f"data: {line}")
    return "\n".join(lines) + "\n\n"


def sse_json(event: str, payload: dict[str, Any]) -> str:
    return sse_data(json.dumps(payload, ensure_ascii=False), event=event)


def register_uploaded_files(session: Session) -> list[LoreDocument]:
    settings = get_settings()
    documents: list[LoreDocument] = []
    paths: list[Path] = []
    for pattern in ("*.pdf", "*.txt"):
        paths.extend(settings.upload_dir.glob(pattern))
    for path in sorted(paths, key=lambda p: p.name):
        existing = session.exec(
            select(LoreDocument).where(LoreDocument.filename == path.name)
        ).first()
        if existing:
            documents.append(existing)
            continue
        doc = LoreDocument(filename=path.name, status="queued")
        session.add(doc)
        session.commit()
        session.refresh(doc)
        documents.append(doc)
    return documents


async def index_lore_document(document_id: int) -> None:
    settings = get_settings()
    with Session(db_session.engine) as job_session:
        record = job_session.get(LoreDocument, document_id)
        if not record:
            return
        safe_name = Path(record.filename).name
        path = settings.upload_dir / safe_name
        if not path.exists():
            record.status = "error"
            record.error = "Arquivo enviado não encontrado no disco."
            job_session.add(record)
            job_session.commit()
            return
        try:
            record.status = "indexing"
            record.error = None
            job_session.add(record)
            job_session.commit()
            chunks, mode_status = await rag_store.index_document_with_mode(path, document_id)
            if mode_status == "lexical_only":
                record.status = "lexical_only"
                record.chunks = chunks
                record.error = "Modelo de embeddings indisponível; operando em busca textual local."
            else:
                record.status = "ready"
                record.chunks = chunks
                record.error = None
        except Exception as exc:
            record.status = "error"
            record.error = str(exc)
        job_session.add(record)
        job_session.commit()


def queue_lore_indexing(session: Session, background_tasks: BackgroundTasks) -> None:
    for doc in register_uploaded_files(session):
        if doc.id is None:
            continue
        if doc.status == "lexical_only" or (doc.status in {"queued", "error"} and doc.chunks == 0):
            background_tasks.add_task(index_lore_document, doc.id)


def _app_config_payload(config: Any) -> dict[str, Any]:
    return {
        "ollama_host": config.ollama_host,
        "chat_model": config.chat_model,
        "utility_model": config.utility_model,
        "effective_utility_model": ollama_service.effective_utility_model,
        "use_separate_utility_model": config.use_separate_utility_model,
        "embed_model": config.embed_model,
    }


def lore_payload(doc: LoreDocument) -> dict[str, Any]:
    return {
        "id": doc.id,
        "filename": doc.filename,
        "status": doc.status,
        "chunks": doc.chunks,
        "created_at": doc.created_at,
        "error": doc.error,
    }


class ModelConfigUpdate(BaseModel):
    ollama_host: str | None = None
    chat_model: str | None = None
    utility_model: str | None = None
    embed_model: str | None = None
    use_separate_utility_model: bool | None = None


class ModelPullRequest(BaseModel):
    model: str


class AdventureCreate(BaseModel):
    scenario_id: str = "medieval"
    title: str | None = None
    setting: str | None = None
    tone: str | None = None
    hero_ids: list[int] = Field(default_factory=list)
    lore_document_ids: list[int] = Field(default_factory=list)
    quick_start: bool = False
    ai_companions_count: int = Field(default=0, ge=0, le=3)
    ai_companions_archetypes: list[str] = Field(default_factory=list)


class AdventureUpdate(BaseModel):
    title: str


class CheckpointCreate(BaseModel):
    title: str | None = None


class HeroCreate(BaseModel):
    name: str
    ancestry: str = "Humano"
    character_class: str = "Guerreiro"
    backstory: str = "Um aventureiro em busca de um motivo para arriscar tudo."
    inventory: list[Any] = Field(default_factory=lambda: ["Tocha", "Rações", "Adaga"])
    is_human: bool = True
    preferred_scenario_id: str | None = None


class HeroUpdate(BaseModel):
    name: str | None = None
    ancestry: str | None = None
    character_class: str | None = None
    backstory: str | None = None
    inventory: list[Any] | None = None
    is_human: bool | None = None
    preferred_scenario_id: str | None = None


class PlayerAction(BaseModel):
    content: str


class ItemUsePayload(BaseModel):
    character_id: int
    item_id: str


@router.get("/health")
async def health(session: Session = Depends(get_session)) -> dict[str, Any]:
    config = get_or_create_app_config(session)
    ollama_service.apply_config(config)
    try:
        models_list = await ollama_service.list_models()
        ollama = "ok"
    except Exception as exc:
        models_list = []
        ollama = f"error: {ollama_service.error_message(exc)}"
    chat_model_available = model_is_available(config.chat_model, models_list)
    embed_model_available = model_is_available(config.embed_model, models_list)
    rag_mode = "vector" if (ollama == "ok" and embed_model_available) else "lexical_fallback"
    return {
        "status": "ok",
        "ollama": ollama,
        **_app_config_payload(config),
        "models": models_list,
        "chat_model_available": chat_model_available,
        "embed_model_available": embed_model_available,
        "rag_mode": rag_mode,
    }


@router.get("/models")
async def models(session: Session = Depends(get_session)) -> dict[str, Any]:
    config = get_or_create_app_config(session)
    ollama_service.apply_config(config)
    try:
        detailed = await ollama_service.list_models_detailed()
        ollama = "ok"
    except Exception as exc:
        detailed = []
        ollama = f"error: {ollama_service.error_message(exc)}"
    model_names = [item["name"] for item in detailed if item.get("name")]
    return {
        "ollama": ollama,
        "models": model_names,
        "models_detailed": detailed,
        **_app_config_payload(config),
        "chat_model_available": model_is_available(config.chat_model, model_names),
        "embed_model_available": model_is_available(config.embed_model, model_names),
    }


@router.put("/models/config")
def update_models_config(
    payload: ModelConfigUpdate,
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    updates = payload.model_dump(exclude_unset=True)
    if "ollama_host" in updates and updates["ollama_host"] is not None:
        host = updates["ollama_host"].strip().rstrip("/")
        if not (host.startswith("http://") or host.startswith("https://")):
            raise HTTPException(
                status_code=400,
                detail="O endereço do Ollama deve começar com http:// ou https://.",
            )
        updates["ollama_host"] = host
    if "chat_model" in updates and updates["chat_model"] is not None:
        chat = updates["chat_model"].strip()
        if not chat:
            raise HTTPException(status_code=400, detail="O modelo de chat não pode ser vazio.")
        updates["chat_model"] = chat
    if "embed_model" in updates and updates["embed_model"] is not None:
        embed = updates["embed_model"].strip()
        if not embed:
            raise HTTPException(status_code=400, detail="O modelo de embeddings não pode ser vazio.")
        updates["embed_model"] = embed
    if "utility_model" in updates and updates["utility_model"] is not None:
        updates["utility_model"] = updates["utility_model"].strip()

    config = save_app_config(session, updates)
    ollama_service.apply_config(config)
    return _app_config_payload(config)


@router.post("/models/pull/stream")
async def pull_model_stream_endpoint(
    payload: ModelPullRequest,
    session: Session = Depends(get_session),
):
    model = payload.model.strip()
    if not model:
        raise HTTPException(
            status_code=400,
            detail="Informe o nome do modelo do Ollama para download.",
        )
    config = get_or_create_app_config(session)
    ollama_service.apply_config(config)

    async def event_stream():
        try:
            async for progress in ollama_service.pull_model_stream(model):
                yield sse_json("pull_progress", progress)
            yield sse_json("done", {"status": "pulled", "model": model})
        except Exception as exc:
            yield sse_json("error", {"message": ollama_service.error_message(exc)})
            yield sse_json("done", {"status": "error", "model": model})

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.get("/scenarios")
def list_scenarios() -> list[dict[str, Any]]:
    return get_scenarios()


@router.get("/scenarios/{scenario_id}")
def scenario_detail(scenario_id: str) -> dict[str, Any]:
    scenario = get_scenario(scenario_id)
    if not scenario:
        raise HTTPException(status_code=404, detail="Cenário não encontrado.")
    return scenario


@router.get("/adventures")
def adventures_list(session: Session = Depends(get_session)) -> list[dict[str, Any]]:
    return list_adventures(session)


@router.post("/adventures")
async def create_adventure_endpoint(
    payload: AdventureCreate,
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    adventure, rag_mode = await create_adventure(
        session,
        scenario_id=payload.scenario_id,
        title=payload.title,
        setting=payload.setting,
        tone=payload.tone,
        hero_ids=payload.hero_ids,
        lore_document_ids=payload.lore_document_ids,
        quick_start=payload.quick_start,
        ai_companions_count=payload.ai_companions_count,
        ai_companions_archetypes=payload.ai_companions_archetypes,
    )
    detail = get_adventure_detail(session, adventure.id)
    if detail is None:
        raise HTTPException(status_code=500, detail="Erro ao carregar aventura recém-criada.")
    detail["rag_mode"] = rag_mode
    return detail


@router.get("/adventures/{adventure_id}")
def adventure_detail(
    adventure_id: int,
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    detail = get_adventure_detail(session, adventure_id)
    if detail is None:
        raise HTTPException(status_code=404, detail="Aventura não encontrada.")
    return detail


@router.patch("/adventures/{adventure_id}")
def update_adventure(
    adventure_id: int,
    payload: AdventureUpdate,
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    try:
        adventure = rename_adventure(session, adventure_id, payload.title)
        return serialize_adventure(session, adventure)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.delete("/adventures/{adventure_id}")
def remove_adventure(
    adventure_id: int,
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    try:
        delete_adventure(session, adventure_id)
        return {"status": "deleted", "id": adventure_id}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/adventures/{adventure_id}/checkpoint")
def checkpoint_adventure(
    adventure_id: int,
    payload: CheckpointCreate | None = None,
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    try:
        cloned = create_checkpoint(session, adventure_id, title=payload.title if payload else None)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    detail = get_adventure_detail(session, cloned.id)
    if detail is None:
        raise HTTPException(status_code=500, detail="Erro ao carregar checkpoint criado.")
    return detail


@router.post("/adventures/{adventure_id}/actions/stream")
async def stream_adventure_action(
    adventure_id: int,
    payload: PlayerAction,
    session: Session = Depends(get_session),
):
    adventure = session.get(Adventure, adventure_id)
    if not adventure:
        raise HTTPException(status_code=404, detail="Aventura não encontrada.")
    if get_pending_roll(session, adventure_id):
        raise HTTPException(
            status_code=409,
            detail="Resolva o teste de dados pendente antes de enviar outra ação.",
        )

    action = payload.content.strip()
    if not action:
        raise HTTPException(status_code=400, detail="A ação não pode estar vazia.")

    add_message(session, adventure_id, "Player", action)
    add_event(session, adventure_id, "player_action", {"content": action})

    decision = await decide_roll(session, adventure_id, action)
    if decision["requires_roll"]:
        pending = create_pending_roll(session, adventure_id, action, decision)

        async def roll_required_stream():
            if pending.narration:
                yield sse_json("narration", {"content": pending.narration})
            yield sse_json("roll_required", pending_roll_payload(pending))
            yield sse_json("done", {"status": "roll_required"})

        return StreamingResponse(roll_required_stream(), media_type="text/event-stream")

    has_lore_context = bool(adventure.scenario_id or get_adventure_lore_ids(session, adventure_id))
    prompt, rag_mode = await build_dm_prompt_with_meta(session, adventure_id, action)
    system_prompt = get_dm_system_prompt(session, adventure_id)

    async def event_stream():
        parts: list[str] = []
        total_len = 0
        yield sse_json("phase", {"status": "dm_streaming"})
        if rag_mode == "lexical_fallback" and has_lore_context:
            yield sse_json(
                "rag_notice",
                {
                    "mode": "lexical_fallback",
                    "message": "Modelo de embeddings indisponível. Usando busca textual local no lore.",
                },
            )
        try:
            async for token in ollama_service.stream_dm(prompt, system_prompt=system_prompt):
                if total_len >= MAX_STREAM_SAFETY_CHARS:
                    break
                remaining = MAX_STREAM_SAFETY_CHARS - total_len
                chunk = token[:remaining]
                parts.append(chunk)
                total_len += len(chunk)
                yield sse_json("narration_delta", {"content": chunk})
        except Exception as exc:
            message = (
                "[Erro no Ollama local] "
                f"{ollama_service.error_message(exc)} "
                "Verifique se o Ollama está em execução e se o modelo de chat configurado está disponível."
            )
            parts.append(message)
            yield sse_json("error", {"message": message})

        dm_text = trim_dm_text("".join(parts))
        if dm_text:
            with Session(db_session.engine) as write_session:
                add_message(write_session, adventure_id, "DM", dm_text)
                yield sse_json("phase", {"status": "utility_analyzing"})
                add_event(write_session, adventure_id, "dm_response", {"content": dm_text})
                state, updates = await analyze_dm_turn(write_session, adventure_id, dm_text)
                yield sse_json(
                    "choices_updated",
                    {
                        "choices": choices_from_state(state),
                        "location": state.current_location,
                        "objective": state.active_objective,
                        "summary": state.scene_summary,
                    },
                )
                if updates:
                    yield sse_json("status_updates", {"updates": updates})
        yield sse_json("done", {"status": "complete"})

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.post("/adventures/{adventure_id}/rolls/{pending_roll_id}/resolve/stream")
async def resolve_adventure_roll_stream(
    adventure_id: int,
    pending_roll_id: int,
    session: Session = Depends(get_session),
):
    adventure = session.get(Adventure, adventure_id)
    if not adventure:
        raise HTTPException(status_code=404, detail="Aventura não encontrada.")
    pending = session.get(PendingRoll, pending_roll_id)
    if not pending or pending.adventure_id != adventure_id:
        raise HTTPException(status_code=404, detail="Teste de dados pendente não encontrado.")

    try:
        roll = perform_pending_roll(session, adventure_id, pending_roll_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    mod_text = (
        f" + {roll.modifier}"
        if roll.modifier > 0
        else (f" - {abs(roll.modifier)}" if roll.modifier < 0 else "")
    )
    roll_text = (
        f"{pending.ability}{f' ({pending.skill})' if pending.skill else ''}: "
        f"{roll.formula} -> {roll.rolls_json}{mod_text} = {roll.total} "
        f"vs CD {pending.dc}: {roll.outcome}"
    )
    add_message(session, adventure_id, "Roll", roll_text)

    has_lore_context = bool(adventure.scenario_id or get_adventure_lore_ids(session, adventure_id))
    prompt, rag_mode = await build_roll_resolution_prompt_with_meta(
        session,
        adventure_id,
        pending,
        roll,
    )
    system_prompt = get_dm_system_prompt(session, adventure_id)

    async def event_stream():
        parts: list[str] = []
        total_len = 0
        yield sse_json(
            "roll_result",
            {
                "pending_roll_id": pending.id,
                "formula": roll.formula,
                "rolls": json.loads(roll.rolls_json),
                "modifier": roll.modifier,
                "total": roll.total,
                "dc": roll.dc,
                "outcome": roll.outcome,
                "reason": roll.reason,
            },
        )
        if rag_mode == "lexical_fallback" and has_lore_context:
            yield sse_json(
                "rag_notice",
                {
                    "mode": "lexical_fallback",
                    "message": "Modelo de embeddings indisponível. Usando busca textual local no lore.",
                },
            )
        try:
            async for token in ollama_service.stream_dm(prompt, system_prompt=system_prompt):
                if total_len >= MAX_STREAM_SAFETY_CHARS:
                    break
                remaining = MAX_STREAM_SAFETY_CHARS - total_len
                chunk = token[:remaining]
                parts.append(chunk)
                total_len += len(chunk)
                yield sse_json("narration_delta", {"content": chunk})
        except Exception as exc:
            message = (
                "[Erro no Ollama local] "
                f"{ollama_service.error_message(exc)} "
                "O resultado do dado foi salvo, mas a resposta do Mestre falhou."
            )
            parts.append(message)
            yield sse_json("error", {"message": message})

        dm_text = trim_dm_text("".join(parts))
        if dm_text:
            with Session(db_session.engine) as write_session:
                add_message(write_session, adventure_id, "DM", dm_text)
                yield sse_json("phase", {"status": "utility_analyzing"})
                add_event(write_session, adventure_id, "dm_response", {"content": dm_text})
                state, updates = await analyze_dm_turn(write_session, adventure_id, dm_text)
                yield sse_json(
                    "choices_updated",
                    {
                        "choices": choices_from_state(state),
                        "location": state.current_location,
                        "objective": state.active_objective,
                        "summary": state.scene_summary,
                    },
                )
                if updates:
                    yield sse_json("status_updates", {"updates": updates})
        yield sse_json("done", {"status": "complete"})

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.post("/adventures/{adventure_id}/items/use")
def use_item_endpoint(
    adventure_id: int,
    payload: ItemUsePayload,
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    try:
        return use_adventure_item(
            session,
            adventure_id,
            payload.character_id,
            payload.item_id,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/heroes")
def heroes(session: Session = Depends(get_session)) -> list[dict[str, Any]]:
    seed_default_heroes(session)
    rows = session.exec(select(Hero).order_by(Hero.updated_at.desc())).all()
    return [serialize_hero(hero) for hero in rows]


@router.post("/heroes")
def create_hero(payload: HeroCreate, session: Session = Depends(get_session)) -> dict[str, Any]:
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="O nome do herói não pode ser vazio.")
    inventory = normalize_inventory(payload.inventory)
    hero = Hero(
        name=name,
        ancestry=payload.ancestry.strip() or "Humano",
        character_class=payload.character_class.strip() or "Guerreiro",
        backstory=payload.backstory.strip()
        or "Um aventureiro em busca de um motivo para arriscar tudo.",
        inventory_json=json.dumps(inventory, ensure_ascii=False),
        is_human=payload.is_human,
        preferred_scenario_id=payload.preferred_scenario_id,
    )
    session.add(hero)
    session.commit()
    session.refresh(hero)
    return serialize_hero(hero)


@router.patch("/heroes/{hero_id}")
def update_hero(
    hero_id: int,
    payload: HeroUpdate,
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    hero = session.get(Hero, hero_id)
    if not hero:
        raise HTTPException(status_code=404, detail="Herói não encontrado.")
    updates = payload.model_dump(exclude_unset=True)
    for key, value in updates.items():
        if key == "inventory":
            hero.inventory_json = json.dumps(normalize_inventory(value), ensure_ascii=False)
        elif isinstance(value, str):
            setattr(hero, key, value.strip())
        else:
            setattr(hero, key, value)
    hero.updated_at = now_utc()
    session.add(hero)
    session.commit()
    session.refresh(hero)
    return serialize_hero(hero)


@router.delete("/heroes/{hero_id}")
def delete_hero(hero_id: int, session: Session = Depends(get_session)) -> dict[str, Any]:
    hero = session.get(Hero, hero_id)
    if not hero:
        raise HTTPException(status_code=404, detail="Herói não encontrado.")
    linked_characters = session.exec(
        select(AdventureCharacter).where(AdventureCharacter.hero_id == hero_id)
    ).all()
    for char in linked_characters:
        char.hero_id = None
        session.add(char)
    session.delete(hero)
    session.commit()
    return {"status": "deleted", "id": hero_id}


@router.post("/lore/upload")
async def upload_lore(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
) -> LoreDocument:
    safe_filename = Path(file.filename or "").name.strip()
    filename_lower = safe_filename.lower()
    if not safe_filename or not (filename_lower.endswith(".pdf") or filename_lower.endswith(".txt")):
        raise HTTPException(status_code=400, detail="Somente arquivos PDF e TXT são suportados.")
    settings = get_settings()
    path = settings.upload_dir / safe_filename
    path.write_bytes(await file.read())
    doc = LoreDocument(filename=safe_filename, status="queued")
    session.add(doc)
    session.commit()
    session.refresh(doc)

    background_tasks.add_task(index_lore_document, doc.id)
    return doc


@router.get("/lore")
def lore(
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
) -> list[LoreDocument]:
    queue_lore_indexing(session, background_tasks)
    return list(session.exec(select(LoreDocument).order_by(LoreDocument.created_at.desc())).all())


@router.post("/lore/refresh-index")
def refresh_lore_index(
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    queue_lore_indexing(session, background_tasks)
    docs = session.exec(select(LoreDocument).order_by(LoreDocument.created_at.desc())).all()
    queued = [
        doc.id
        for doc in docs
        if doc.id is not None
        and (doc.status == "lexical_only" or (doc.status in {"queued", "error"} and doc.chunks == 0))
    ]
    return {"status": "queued", "queued": queued, "documents": [lore_payload(doc) for doc in docs]}


@router.delete("/lore/{document_id}")
def delete_lore_document(
    document_id: int,
    session: Session = Depends(get_session),
) -> dict[str, Any]:
    record = session.get(LoreDocument, document_id)
    if not record:
        raise HTTPException(status_code=404, detail="Documento de lore não encontrado.")

    links = session.exec(
        select(AdventureLore).where(AdventureLore.lore_document_id == document_id)
    ).all()
    for link in links:
        session.delete(link)

    rag_store.delete_document_chunks(document_id)

    settings = get_settings()
    upload_root = settings.upload_dir.resolve()
    safe_name = Path(record.filename).name
    target_path = (upload_root / safe_name).resolve()
    if target_path.is_relative_to(upload_root) and target_path.exists():
        target_path.unlink()

    session.delete(record)
    session.commit()
    return {"status": "deleted", "id": document_id}
