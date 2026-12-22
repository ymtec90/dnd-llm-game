from copy import deepcopy
import json
import random
import re
from typing import Any
import uuid

from sqlmodel import Session, select

from dndllm26.db.models import (
    Adventure,
    AdventureCharacter,
    AdventureEvent,
    AdventureLore,
    AdventureMessage,
    DiceRoll,
    Hero,
    LoreDocument,
    PendingRoll,
    now_utc,
)
from dndllm26.game.dice import normalize_formula, outcome_for, roll_formula
from dndllm26.llm.ollama_client import ollama_service
from dndllm26.rag.lore_manager import SCENARIOS, ensure_lore_pack_indexed
from dndllm26.rag.store import rag_store

MAX_DM_CHARS = 1800
MAX_DM_WORDS = 300
VALID_ITEM_TYPES = {"consumable", "weapon", "armor", "utility"}

CHOICES_HEADER_RE = re.compile(
    r"(?:^|\n)\s*\*{0,2}(?:escolhas|op[cç][oõ]es|o que voc[eê] faz|o que faz|pr[oó]ximas a[cç][oõ]es|choices|what do you do)\*{0,2}\s*[\?:]?\s*\n(?P<body>.*)$",
    flags=re.IGNORECASE | re.DOTALL,
)

DEFAULT_OPENING_CHOICES = [
    "Procurar pistas ou boatos nas proximidades.",
    "Encontrar um local seguro para planejar o próximo passo.",
    "Observar discretamente as ameaças ao redor.",
]


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _infer_item_type(name: str) -> str:
    lower = name.lower()
    if any(
        token in lower
        for token in (
            "poção",
            "pocao",
            "tônico",
            "tonico",
            "kit",
            "estimulante",
            "infusão",
            "infusao",
            "medigel",
            "cura",
            "elixir",
            "ração",
            "racao",
            "rações",
            "racoes",
        )
    ):
        return "consumable"
    if any(
        token in lower
        for token in (
            "espada",
            "adaga",
            "arco",
            "pistola",
            "besta",
            "cortador",
            "machado",
            "lança",
            "lanca",
            "cajado",
            "sabre",
            "rifle",
        )
    ):
        return "weapon"
    if any(token in lower for token in ("armadura", "escudo", "colete", "elmo", "couraça", "couraca")):
        return "armor"
    return "utility"


def _default_effect_for_type(item_type: str) -> str:
    if item_type == "consumable":
        return "Item consumível"
    if item_type == "weapon":
        return "Arma equipada"
    if item_type == "armor":
        return "Proteção equipada"
    return "Item de utilidade"


def normalize_inventory(raw: Any) -> list[dict[str, str]]:
    if raw is None:
        return []

    parsed: Any = raw
    if isinstance(raw, str):
        stripped = raw.strip()
        if not stripped:
            return []
        try:
            parsed = json.loads(stripped)
        except (TypeError, ValueError, json.JSONDecodeError):
            parsed = [part.strip() for part in stripped.split(",") if part.strip()]

    if not isinstance(parsed, list):
        return []

    normalized: list[dict[str, str]] = []
    used_ids: set[str] = set()

    for entry in parsed:
        if isinstance(entry, dict):
            name = str(entry.get("name") or entry.get("nome") or "").strip()
            if not name:
                continue
            raw_type = str(entry.get("type") or entry.get("tipo") or "").strip().lower()
            item_type = raw_type if raw_type in VALID_ITEM_TYPES else _infer_item_type(name)
            effect = str(
                entry.get("effect") or entry.get("efeito") or _default_effect_for_type(item_type)
            ).strip()
            raw_id = str(entry.get("id") or "").strip()
        else:
            name = str(entry or "").strip()
            if not name:
                continue
            item_type = _infer_item_type(name)
            effect = _default_effect_for_type(item_type)
            raw_id = ""

        item_id = raw_id if (raw_id and raw_id not in used_ids) else uuid.uuid4().hex[:8]
        while item_id in used_ids:
            item_id = uuid.uuid4().hex[:8]
        used_ids.add(item_id)

        normalized.append(
            {
                "id": item_id,
                "name": name,
                "type": item_type,
                "effect": effect,
            }
        )
    return normalized


def serialize_hero(hero: Hero) -> dict[str, Any]:
    inventory = normalize_inventory(hero.inventory_json)
    return {
        "id": hero.id,
        "name": hero.name,
        "ancestry": hero.ancestry,
        "character_class": hero.character_class,
        "backstory": hero.backstory,
        "inventory_json": json.dumps(inventory, ensure_ascii=False),
        "inventory": inventory,
        "is_human": hero.is_human,
        "preferred_scenario_id": hero.preferred_scenario_id,
        "created_at": hero.created_at,
        "updated_at": hero.updated_at,
    }


def serialize_character(char: AdventureCharacter) -> dict[str, Any]:
    inventory = normalize_inventory(char.inventory_json)
    return {
        "id": char.id,
        "adventure_id": char.adventure_id,
        "hero_id": char.hero_id,
        "name": char.name,
        "ancestry": char.ancestry,
        "character_class": char.character_class,
        "backstory": char.backstory,
        "inventory_json": json.dumps(inventory, ensure_ascii=False),
        "inventory": inventory,
        "is_human": char.is_human,
        "hp": char.hp,
        "max_hp": char.max_hp,
        "level": char.level,
        "xp": char.xp,
        "currency": char.currency,
    }


def serialize_adventure(session: Session, adventure: Adventure) -> dict[str, Any]:
    scenario = SCENARIOS.get(adventure.scenario_id)
    messages = get_messages(session, adventure.id) if adventure.id is not None else []
    characters = get_characters(session, adventure.id) if adventure.id is not None else []
    turn_count = sum(1 for msg in messages if msg.speaker != "System")
    return {
        "id": adventure.id,
        "title": adventure.title,
        "scenario_id": adventure.scenario_id,
        "scenario_name": scenario["name"] if scenario else adventure.title,
        "theme": scenario["theme"] if scenario else "medieval",
        "setting": adventure.setting,
        "tone": adventure.tone,
        "currency_label": adventure.currency_label,
        "current_location": adventure.current_location,
        "active_objective": adventure.active_objective,
        "scene_summary": adventure.scene_summary,
        "choices_json": adventure.choices_json,
        "choices": choices_from_state(adventure),
        "parent_adventure_id": adventure.parent_adventure_id,
        "turn_count": turn_count,
        "character_count": len(characters),
        "created_at": adventure.created_at,
        "updated_at": adventure.updated_at,
    }


def pending_roll_payload(pending: PendingRoll) -> dict[str, Any]:
    return {
        "id": pending.id,
        "adventure_id": pending.adventure_id,
        "action_text": pending.action_text,
        "formula": pending.formula,
        "ability": pending.ability,
        "skill": pending.skill,
        "dc": pending.dc,
        "reason": pending.reason,
        "narration": pending.narration,
        "status": pending.status,
    }


def seed_default_heroes(session: Session) -> None:
    if session.exec(select(Hero)).first():
        return
    for scenario_id in ("medieval", "cyberpunk", "grimdark_fantasy"):
        scenario = SCENARIOS[scenario_id]
        template = scenario["quick_start_hero"]
        inventory = normalize_inventory(template["inventory"])
        hero = Hero(
            name=template["name"],
            ancestry=template["ancestry"],
            character_class=template["character_class"],
            backstory=template["backstory"],
            inventory_json=json.dumps(inventory, ensure_ascii=False),
            is_human=True,
            preferred_scenario_id=scenario_id,
        )
        session.add(hero)
    session.commit()


def add_event(
    session: Session,
    adventure_id: int,
    event_type: str,
    payload: dict[str, Any],
    *,
    commit: bool = True,
) -> AdventureEvent:
    event = AdventureEvent(
        adventure_id=adventure_id,
        event_type=event_type,
        payload_json=json.dumps(payload, ensure_ascii=False),
    )
    session.add(event)
    if commit:
        session.commit()
        session.refresh(event)
    return event


def add_message(
    session: Session,
    adventure_id: int,
    speaker: str,
    content: str,
    *,
    commit: bool = True,
) -> AdventureMessage:
    message = AdventureMessage(adventure_id=adventure_id, speaker=speaker, content=content)
    session.add(message)
    adventure = session.get(Adventure, adventure_id)
    if adventure:
        adventure.updated_at = now_utc()
        session.add(adventure)
    if commit:
        session.commit()
        session.refresh(message)
    return message


def add_character(
    session: Session,
    adventure_id: int,
    *,
    name: str,
    ancestry: str,
    character_class: str,
    backstory: str,
    inventory: Any,
    is_human: bool,
    hero_id: int | None = None,
    hp: int = 10,
    max_hp: int = 10,
    level: int = 1,
    xp: int = 0,
    currency: int = 15,
    commit: bool = True,
) -> AdventureCharacter:
    normalized_inv = normalize_inventory(inventory)
    character = AdventureCharacter(
        adventure_id=adventure_id,
        hero_id=hero_id,
        name=name.strip(),
        ancestry=ancestry.strip(),
        character_class=character_class.strip(),
        backstory=backstory.strip(),
        inventory_json=json.dumps(normalized_inv, ensure_ascii=False),
        is_human=is_human,
        hp=hp,
        max_hp=max_hp,
        level=level,
        xp=xp,
        currency=currency,
    )
    session.add(character)
    add_event(
        session,
        adventure_id,
        "character_added",
        {
            "name": character.name,
            "ancestry": character.ancestry,
            "character_class": character.character_class,
            "is_human": is_human,
        },
        commit=False,
    )
    if commit:
        session.commit()
        session.refresh(character)
    return character


def clone_hero_to_adventure(
    session: Session,
    adventure_id: int,
    hero: Hero,
) -> AdventureCharacter:
    return add_character(
        session,
        adventure_id,
        hero_id=hero.id,
        name=hero.name,
        ancestry=hero.ancestry,
        character_class=hero.character_class,
        backstory=hero.backstory,
        inventory=hero.inventory_json,
        is_human=hero.is_human,
        hp=10,
        max_hp=10,
        level=1,
        xp=0,
        currency=15,
    )


def set_adventure_lore(
    session: Session,
    adventure_id: int,
    lore_document_ids: list[int],
) -> None:
    existing = session.exec(
        select(AdventureLore).where(AdventureLore.adventure_id == adventure_id)
    ).all()
    for row in existing:
        session.delete(row)
    seen: set[int] = set()
    for document_id in lore_document_ids:
        if document_id in seen or not session.get(LoreDocument, document_id):
            continue
        seen.add(document_id)
        session.add(AdventureLore(adventure_id=adventure_id, lore_document_id=document_id))
    session.commit()


def get_adventure_lore_ids(session: Session, adventure_id: int) -> list[int]:
    rows = session.exec(
        select(AdventureLore).where(AdventureLore.adventure_id == adventure_id)
    ).all()
    return [row.lore_document_id for row in rows]


def get_adventure_lore_documents(session: Session, adventure_id: int) -> list[LoreDocument]:
    lore_ids = get_adventure_lore_ids(session, adventure_id)
    if not lore_ids:
        return []
    return list(
        session.exec(
            select(LoreDocument)
            .where(LoreDocument.id.in_(lore_ids))
            .order_by(LoreDocument.filename)
        ).all()
    )


def available_lore_documents(session: Session, adventure_id: int) -> str:
    docs = get_adventure_lore_documents(session, adventure_id)
    names = [
        doc.filename
        for doc in docs
        if doc.status in {"ready", "lexical_only"} and doc.chunks > 0
    ]
    return ", ".join(names[:6])


def get_messages(session: Session, adventure_id: int) -> list[AdventureMessage]:
    return list(
        session.exec(
            select(AdventureMessage)
            .where(AdventureMessage.adventure_id == adventure_id)
            .order_by(AdventureMessage.created_at, AdventureMessage.id)
        ).all()
    )


def get_characters(session: Session, adventure_id: int) -> list[AdventureCharacter]:
    return list(
        session.exec(
            select(AdventureCharacter)
            .where(AdventureCharacter.adventure_id == adventure_id)
            .order_by(AdventureCharacter.id)
        ).all()
    )


def list_adventures(session: Session) -> list[dict[str, Any]]:
    adventures = session.exec(select(Adventure).order_by(Adventure.updated_at.desc())).all()
    return [serialize_adventure(session, adv) for adv in adventures]


def get_pending_roll(session: Session, adventure_id: int) -> PendingRoll | None:
    return session.exec(
        select(PendingRoll)
        .where(PendingRoll.adventure_id == adventure_id)
        .where(PendingRoll.status == "pending")
        .order_by(PendingRoll.created_at.desc())
    ).first()


def get_adventure_detail(session: Session, adventure_id: int) -> dict[str, Any] | None:
    adventure = session.get(Adventure, adventure_id)
    if not adventure:
        return None
    pending = get_pending_roll(session, adventure_id)
    lore_docs = get_adventure_lore_documents(session, adventure_id)
    messages = get_messages(session, adventure_id)
    return {
        "adventure": serialize_adventure(session, adventure),
        "characters": [serialize_character(c) for c in get_characters(session, adventure_id)],
        "messages": [msg.model_dump() for msg in messages],
        "choices": choices_from_state(adventure),
        "pending_roll": pending_roll_payload(pending) if pending else None,
        "lore_documents": [doc.model_dump() for doc in lore_docs],
    }


async def generate_ai_companions(
    session: Session,
    adventure_id: int,
    scenario_id: str,
    count: int,
    archetypes: list[str] | None = None,
) -> list[AdventureCharacter]:
    scenario = SCENARIOS.get(scenario_id) or SCENARIOS["medieval"]
    clamped_count = max(0, min(3, count))
    requested = archetypes or []
    archetype_pool = list(scenario["archetypes"])
    names_pool = list(scenario["names_pool"])
    ancestries_pool = list(scenario["ancestries_pool"])
    used_names: set[str] = set()
    companions: list[AdventureCharacter] = []

    for i in range(clamped_count):
        chosen_archetype = (
            requested[i].strip()
            if i < len(requested) and requested[i].strip()
            else random.choice(archetype_pool)
        )
        available_names = [n for n in names_pool if n not in used_names] or names_pool
        fallback_name = random.choice(available_names)
        fallback = {
            "name": fallback_name,
            "ancestry": random.choice(ancestries_pool),
            "backstory": (
                f"Aliado de confiança com passado ligado a {scenario['name']}, "
                f"atuando como {chosen_archetype}."
            ),
        }
        system = (
            "Você é um gerador de companheiros para um RPG de mesa narrativo em português do Brasil. "
            "Mantenha coerência absoluta com o cenário informado. Retorne apenas JSON."
        )
        user = (
            f"Cenário: {scenario['name']} ({scenario['subtitle']}).\n"
            f"Descrição: {scenario['description']}\n"
            f"Gere um companheiro do arquétipo '{chosen_archetype}'. "
            "Retorne JSON com: name (nome curto adequado ao cenário), "
            "ancestry (origem ou raça coerente com o cenário), "
            "backstory (motivação curta de 1 frase em português do Brasil)."
        )
        try:
            generated = await ollama_service.chat_json(system, user, fallback)
        except Exception:
            generated = fallback

        name = str(generated.get("name") or fallback["name"]).strip()
        ancestry = str(generated.get("ancestry") or fallback["ancestry"]).strip()
        backstory = str(generated.get("backstory") or fallback["backstory"]).strip()
        used_names.add(name)

        starter_items = deepcopy(scenario["starter_items"])
        char = add_character(
            session,
            adventure_id,
            name=name,
            ancestry=ancestry,
            character_class=chosen_archetype,
            backstory=backstory,
            inventory=starter_items,
            is_human=False,
            hp=10,
            max_hp=10,
            level=1,
            xp=0,
            currency=10,
        )
        companions.append(char)

    return companions


def _trim_at_sentence_boundary(text: str, max_chars: int, max_words: int) -> str:
    clean = text.strip()
    if not clean or max_chars <= 0 or max_words <= 0:
        return ""
    if len(clean) <= max_chars and len(clean.split()) <= max_words:
        return clean

    words = clean.split()
    candidate = " ".join(words[:max_words]) if len(words) > max_words else clean
    if len(candidate) > max_chars:
        candidate = candidate[:max_chars]
        last_space = candidate.rfind(" ")
        if last_space > int(max_chars * 0.5):
            candidate = candidate[:last_space]

    min_cut = int(len(candidate) * 0.45)
    last_para = candidate.rfind("\n\n")
    if last_para >= min_cut:
        return candidate[:last_para].rstrip()

    sentence_ends = [m.end() for m in re.finditer(r"[.!?…]+(?:[\"”'’\)\]]*)(?=\s|$)", candidate)]
    valid_ends = [pos for pos in sentence_ends if pos >= min_cut]
    if valid_ends:
        return candidate[: valid_ends[-1]].rstrip()

    return candidate.rstrip()


def _format_preserved_choices(header: str, body: str) -> str:
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    kept_lines: list[str] = []
    for line in lines:
        if len(kept_lines) >= 4:
            break
        kept_lines.append(line)
    if not kept_lines:
        return ""
    clean_header = header.strip().rstrip(":?").strip()
    if not clean_header:
        clean_header = "Escolhas"
    return f"{clean_header}:\n" + "\n".join(kept_lines)


def strip_dm_meta_output(text: str) -> str:
    clean = text.strip()
    quoted = re.search(
        r"""(?:here(?:'s| is)|this is|a possible|possible first|first dm message|aqui est[aá]|poss[ií]vel primeira mensagem).*?["“](?P<body>.+?)["”]""",
        clean,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if quoted and len(quoted.group("body").split()) > 20:
        clean = quoted.group("body").strip()
    clean = re.sub(
        r"^\s*(?:here(?:'s| is)|this is|a possible|possible|aqui est[aá]|esta [eé]|poss[ií]vel)\b[^:\n]*:\s*",
        "",
        clean,
        flags=re.IGNORECASE,
    )
    clean = re.split(
        r"\n?\s*this message establishes\b|\n?\s*the message establishes\b|"
        r"\n?\s*esta mensagem estabelece\b|\n?\s*a cena estabelece\b|"
        r"\n?\s*esse trecho estabelece\b",
        clean,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]
    clean = re.split(
        r"\n?\s*(?:it establishes|this establishes) the following\b|"
        r"\n?\s*(?:ela estabelece|isso estabelece) o seguinte\b",
        clean,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]
    return clean.strip()


def trim_dm_text(text: str) -> str:
    clean = "\n".join(line.strip() for line in text.replace("\r\n", "\n").splitlines())
    clean = re.sub(r"\n{3,}", "\n\n", clean).strip()
    clean = strip_dm_meta_output(clean)
    if len(clean) <= MAX_DM_CHARS and len(clean.split()) <= MAX_DM_WORDS:
        return clean

    match = CHOICES_HEADER_RE.search(clean)
    if match:
        body = clean[: match.start()].rstrip()
        header = clean[match.start() : match.start("body")]
        choices_section = _format_preserved_choices(header, match.group("body"))
        if choices_section:
            remaining_chars = max(120, MAX_DM_CHARS - len(choices_section) - 2)
            remaining_words = max(30, MAX_DM_WORDS - len(choices_section.split()))
            trimmed_body = _trim_at_sentence_boundary(body, remaining_chars, remaining_words)
            if trimmed_body:
                return f"{trimmed_body}\n\n{choices_section}"
            return choices_section

    return _trim_at_sentence_boundary(clean, MAX_DM_CHARS, MAX_DM_WORDS)


def get_dm_system_prompt(session: Session, adventure_id: int) -> str | None:
    adventure = session.get(Adventure, adventure_id)
    if not adventure:
        return None
    scenario = SCENARIOS.get(adventure.scenario_id)
    if scenario and scenario.get("tone_prompt"):
        return (
            f"{scenario['tone_prompt']} "
            f"A moeda desta aventura é '{adventure.currency_label}'."
        )
    return (
        f"Cenário ativo: {adventure.setting}. "
        f"Tom desejado: {adventure.tone}. "
        f"A moeda desta aventura é '{adventure.currency_label}'. "
        "Mantenha vocabulário, tecnologia e atmosfera estritamente coerentes com este cenário."
    )


def _format_party_text(characters: list[AdventureCharacter]) -> str:
    human_characters = [c for c in characters if c.is_human]
    ai_characters = [c for c in characters if not c.is_human]
    party: list[str] = []
    if human_characters:
        party.append("Jogador Humano:")
        for char in human_characters:
            party.append(
                f"- {char.name}, {char.ancestry} {char.character_class} "
                f"(HP {char.hp}/{char.max_hp}, Nível {char.level}): {char.backstory}"
            )
    if ai_characters:
        party.append("Companheiros de Grupo controlados por você (IA):")
        for char in ai_characters:
            party.append(
                f"- {char.name}, {char.ancestry} {char.character_class} "
                f"(HP {char.hp}/{char.max_hp}, Nível {char.level}): {char.backstory}"
            )
    return "\n".join(party)


async def generate_adventure_intro(session: Session, adventure_id: int) -> tuple[str, str]:
    adventure = session.get(Adventure, adventure_id)
    if not adventure:
        return "", "lexical_fallback"
    characters = get_characters(session, adventure_id)
    party_text = _format_party_text(characters)
    doc_ids = get_adventure_lore_ids(session, adventure_id)
    lore, rag_mode = await rag_store.search_with_mode(
        f"{adventure.title}\n{adventure.setting}",
        limit=4,
        scenario_id=adventure.scenario_id,
        document_ids=doc_ids or None,
    )
    lore_text = "\n".join(
        f"[{item['filename']}#{item['chunk_index']}] {item['text']}" for item in lore
    )
    scenario_prompt = get_dm_system_prompt(session, adventure_id) or ""
    system = (
        f"{scenario_prompt}\n\n"
        "Você é o Mestre de um RPG de mesa narrativo. Crie a cena de abertura com base no briefing. "
        "Escreva sua narração e diálogos exclusivamente em português do Brasil. "
        "Gere apenas a mensagem do Mestre que o jogador verá, sem metatexto, cabeçalhos markdown "
        "nem resultados de dados. Se houver companheiros de IA, separe falas usando "
        '[Nome do Companheiro]: "Fala...". Termine com exatamente uma seção Escolhas: contendo '
        "de 2 a 4 opções numeradas."
    ).strip()
    user = f"""
Título da aventura: {adventure.title}
Cenário: {adventure.setting}
Tom: {adventure.tone}

Grupo:
{party_text or "Nenhum herói selecionado."}

Histórico (Lore) relevante:
{lore_text or "Nenhum histórico disponível."}

Escreva a primeira cena da aventura estabelecendo o local, a tensão imediata e o que o grupo pode fazer agora.
Limites estritos: menos de {MAX_DM_CHARS} caracteres e menos de {MAX_DM_WORDS} palavras.
Escreva tudo exclusivamente em português do Brasil.
""".strip()
    intro = await ollama_service.chat_text(
        system,
        user,
        model=ollama_service.chat_model,
        temperature=0.8,
        num_predict=480,
    )
    return trim_dm_text(intro), rag_mode


async def create_adventure(
    session: Session,
    *,
    scenario_id: str = "medieval",
    title: str | None = None,
    setting: str | None = None,
    tone: str | None = None,
    hero_ids: list[int] | None = None,
    lore_document_ids: list[int] | None = None,
    quick_start: bool = False,
    ai_companions_count: int = 0,
    ai_companions_archetypes: list[str] | None = None,
) -> tuple[Adventure, str]:
    scenario = SCENARIOS.get(scenario_id) or SCENARIOS["medieval"]
    resolved_scenario_id = scenario["id"]
    resolved_title = (title or "").strip() or scenario["name"]
    resolved_setting = (setting or "").strip() or scenario["description"]
    resolved_tone = (tone or "").strip() or scenario["subtitle"]

    adventure = Adventure(
        title=resolved_title,
        scenario_id=resolved_scenario_id,
        setting=resolved_setting,
        tone=resolved_tone,
        currency_label=scenario["currency_label"],
        current_location=scenario["name"],
        active_objective="Estabelecer a primeira cena.",
        scene_summary=resolved_setting[:260],
        choices_json=json.dumps(DEFAULT_OPENING_CHOICES, ensure_ascii=False),
    )
    session.add(adventure)
    session.commit()
    session.refresh(adventure)

    add_message(
        session,
        adventure.id,
        "System",
        f"Aventura criada em {scenario['name']}. Tom: {resolved_tone}.",
        commit=False,
    )
    add_event(
        session,
        adventure.id,
        "adventure_created",
        {
            "title": resolved_title,
            "scenario_id": resolved_scenario_id,
            "quick_start": quick_start,
        },
    )

    cloned_any = False
    if hero_ids and not quick_start:
        for hero_id in hero_ids:
            hero = session.get(Hero, hero_id)
            if hero:
                clone_hero_to_adventure(session, adventure.id, hero)
                cloned_any = True

    if quick_start or not cloned_any:
        template = scenario["quick_start_hero"]
        add_character(
            session,
            adventure.id,
            hero_id=None,
            name=template["name"],
            ancestry=template["ancestry"],
            character_class=template["character_class"],
            backstory=template["backstory"],
            inventory=template["inventory"],
            is_human=True,
            hp=10,
            max_hp=10,
            level=1,
            xp=0,
            currency=15,
        )

    if ai_companions_count > 0:
        await generate_ai_companions(
            session,
            adventure.id,
            resolved_scenario_id,
            ai_companions_count,
            ai_companions_archetypes,
        )

    if lore_document_ids:
        set_adventure_lore(session, adventure.id, lore_document_ids)

    rag_mode = await ensure_lore_pack_indexed(resolved_scenario_id)

    try:
        intro, intro_rag_mode = await generate_adventure_intro(session, adventure.id)
        rag_mode = intro_rag_mode
        if intro:
            add_message(session, adventure.id, "DM", intro)
            adventure, _ = await analyze_dm_turn(session, adventure.id, intro)
            add_event(
                session,
                adventure.id,
                "adventure_intro_generated",
                {
                    "location": adventure.current_location,
                    "objective": adventure.active_objective,
                    "choices": choices_from_state(adventure),
                },
            )
            return adventure, rag_mode
    except Exception as exc:
        add_event(
            session,
            adventure.id,
            "adventure_intro_fallback",
            {"error": ollama_service.error_message(exc)},
        )

    opening_hook = trim_dm_text(str(scenario.get("opening_hook") or ""))
    if opening_hook:
        add_message(session, adventure.id, "DM", opening_hook)
        hook_choices = extract_choices(opening_hook) or DEFAULT_OPENING_CHOICES
        adventure.choices_json = json.dumps(hook_choices, ensure_ascii=False)
        adventure.scene_summary = " ".join(format_summary_source(opening_hook).split()[:36])[:260]
        adventure.updated_at = now_utc()
        session.add(adventure)
        session.commit()
        session.refresh(adventure)
    return adventure, rag_mode


def rename_adventure(session: Session, adventure_id: int, title: str) -> Adventure:
    adventure = session.get(Adventure, adventure_id)
    if not adventure:
        raise LookupError("Aventura não encontrada.")
    cleaned = title.strip()
    if not cleaned:
        raise ValueError("O título da aventura não pode ser vazio.")
    adventure.title = cleaned[:120]
    adventure.updated_at = now_utc()
    session.add(adventure)
    session.commit()
    session.refresh(adventure)
    return adventure


def create_checkpoint(
    session: Session,
    adventure_id: int,
    title: str | None = None,
) -> Adventure:
    source = session.get(Adventure, adventure_id)
    if not source:
        raise LookupError("Aventura não encontrada.")

    checkpoint_title = (title or "").strip() or f"{source.title} (Checkpoint)"
    cloned = Adventure(
        title=checkpoint_title[:120],
        scenario_id=source.scenario_id,
        setting=source.setting,
        tone=source.tone,
        currency_label=source.currency_label,
        current_location=source.current_location,
        active_objective=source.active_objective,
        scene_summary=source.scene_summary,
        choices_json=source.choices_json,
        parent_adventure_id=source.id,
    )
    session.add(cloned)
    session.commit()
    session.refresh(cloned)

    for char in get_characters(session, source.id):
        session.add(
            AdventureCharacter(
                adventure_id=cloned.id,
                hero_id=char.hero_id,
                name=char.name,
                ancestry=char.ancestry,
                character_class=char.character_class,
                backstory=char.backstory,
                inventory_json=json.dumps(normalize_inventory(char.inventory_json), ensure_ascii=False),
                is_human=char.is_human,
                hp=char.hp,
                max_hp=char.max_hp,
                level=char.level,
                xp=char.xp,
                currency=char.currency,
            )
        )

    for msg in get_messages(session, source.id):
        session.add(
            AdventureMessage(
                adventure_id=cloned.id,
                speaker=msg.speaker,
                content=msg.content,
                created_at=msg.created_at,
            )
        )

    for doc_id in get_adventure_lore_ids(session, source.id):
        session.add(AdventureLore(adventure_id=cloned.id, lore_document_id=doc_id))

    add_event(
        session,
        cloned.id,
        "checkpoint_created",
        {"source_adventure_id": source.id, "title": cloned.title},
        commit=False,
    )
    session.commit()
    session.refresh(cloned)
    return cloned


def delete_adventure(session: Session, adventure_id: int) -> None:
    adventure = session.get(Adventure, adventure_id)
    if not adventure:
        raise LookupError("Aventura não encontrada.")

    children = session.exec(
        select(Adventure).where(Adventure.parent_adventure_id == adventure_id)
    ).all()
    for child in children:
        child.parent_adventure_id = None
        session.add(child)

    for roll in session.exec(select(DiceRoll).where(DiceRoll.adventure_id == adventure_id)).all():
        session.delete(roll)
    for pending in session.exec(
        select(PendingRoll).where(PendingRoll.adventure_id == adventure_id)
    ).all():
        session.delete(pending)
    for event in session.exec(
        select(AdventureEvent).where(AdventureEvent.adventure_id == adventure_id)
    ).all():
        session.delete(event)
    for link in session.exec(
        select(AdventureLore).where(AdventureLore.adventure_id == adventure_id)
    ).all():
        session.delete(link)
    for message in session.exec(
        select(AdventureMessage).where(AdventureMessage.adventure_id == adventure_id)
    ).all():
        session.delete(message)
    for character in session.exec(
        select(AdventureCharacter).where(AdventureCharacter.adventure_id == adventure_id)
    ).all():
        session.delete(character)

    session.delete(adventure)
    session.commit()


def choices_from_state(state: Adventure) -> list[str]:
    try:
        value = json.loads(state.choices_json)
        if isinstance(value, list):
            return clean_choice_list(value)
    except (TypeError, ValueError, json.JSONDecodeError):
        return []
    return []


def clean_choice_value(value: Any) -> str:
    if isinstance(value, dict):
        for key in ("action", "choice", "text", "label", "description"):
            if key in value:
                return clean_choice_value(value[key])
        return ""
    text = str(value or "").strip()
    object_match = re.search(
        r"""["']?(?:action|choice|text|label)["']?\s*:\s*["'](?P<value>.+?)["']\s*[},]?$""",
        text,
        flags=re.IGNORECASE,
    )
    if object_match:
        text = object_match.group("value")
    text = re.sub(r"^\s*(?:\d+[\).\:]|-|\*)\s+", "", text).strip()
    text = re.sub(r"^\{+|\}+$", "", text).strip()
    text = re.sub(r"^['\"]+|['\"]+$", "", text).strip()
    text = re.sub(r"\s+", " ", text)
    return text


def clean_choice_list(value: Any) -> list[str]:
    if isinstance(value, dict):
        value = value.get("choices") or value.get("actions") or value.get("options") or []
    if not isinstance(value, list):
        return []
    choices = [clean_choice_value(item) for item in value]
    return [choice for choice in choices if choice and not is_placeholder_choice(choice)]


def extract_choices(text: str) -> list[str]:
    cleaned = text.replace("\r\n", "\n")
    choices_section = CHOICES_HEADER_RE.search(cleaned)
    if choices_section:
        cleaned = choices_section.group("body")
    patterns = [
        r"^\s*(?:\d+[\).\:]|-|\*)\s+(?:\*\*)?(.*?)(?:\*\*)?\s*$",
        r"^\s*(?:Op[cç][aã]o|Escolha|Option)\s+\d+[\:\).-]\s*(.*?)\s*$",
    ]
    choices: list[str] = []
    for line in cleaned.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        for pattern in patterns:
            match = re.match(pattern, stripped, flags=re.IGNORECASE)
            if match:
                choice = clean_choice_value(match.group(1))
                choice = re.sub(r"^\*\*|\*\*$", "", choice).strip()
                choice = re.sub(r"^\*+|\*+$", "", choice).strip()
                choice = re.sub(r"\*\*", "", choice).strip()
                choice = re.sub(r"^\s*[-–—]\s*", "", choice).strip()
                if 4 <= len(choice) <= 220 and not is_placeholder_choice(choice):
                    choices.append(choice)
                break
    deduped: list[str] = []
    for choice in choices:
        normalized = choice.lower()
        if normalized not in {item.lower() for item in deduped}:
            deduped.append(choice)
    return deduped[:4]


def is_placeholder_choice(choice: str) -> bool:
    normalized = choice.lower()
    blocked = [
        "a concise action",
        "another concise action",
        "specific playable action",
        "the player can take",
        "option ",
        "ação concisa",
        "ação específica jogável",
        "uma ação do jogador",
        "opção ",
        "escolha ",
        "descreva uma ação",
    ]
    return any(text in normalized for text in blocked)


def is_placeholder_text(value: str) -> bool:
    blocked = [
        "short current location",
        "current immediate objective",
        "one sentence scene summary",
        "scene summary",
        "current location",
        "localização atual curta",
        "local atual concreto",
        "objetivo ativo imediato",
        "objetivo imediato ativo",
        "resumo de uma frase",
        "resumo curto da cena",
        "2 a 6 palavras",
        "4 a 14 palavras",
    ]
    normalized = value.lower()
    return any(item in normalized for item in blocked)


def clean_extracted_text(value: Any, fallback: str, limit: int, default: str) -> str:
    text = str(value or "").strip()
    if not text or is_placeholder_text(text):
        text = fallback
    if not text or is_placeholder_text(text):
        text = default
    return text[:limit]


def format_summary_source(text: str) -> str:
    return re.sub(r"(\*\*|#{1,6}\s|---+)", "", text).strip()


def _context_block(session: Session, adventure_id: int) -> str:
    adventure = session.get(Adventure, adventure_id)
    if not adventure:
        return ""
    messages = get_messages(session, adventure_id)[-12:]
    characters = get_characters(session, adventure_id)
    party = "\n".join(
        f"- {char.name}: {char.ancestry} {char.character_class}. {char.backstory}"
        for char in characters
    )
    recent = "\n".join(f"{msg.speaker}: {msg.content}" for msg in messages)
    return f"""
Aventura: {adventure.title}
Cenário: {adventure.setting}
Tom: {adventure.tone}
Moeda: {adventure.currency_label}
Local atual: {adventure.current_location}
Objetivo: {adventure.active_objective}
Resumo da cena: {adventure.scene_summary}
Referências selecionadas: {available_lore_documents(session, adventure_id) or "Nenhuma"}

Grupo:
{party or "Nenhum membro no grupo."}

Turnos recentes:
{recent or "Nenhum turno registrado ainda."}
""".strip()


async def build_dm_prompt_with_meta(
    session: Session,
    adventure_id: int,
    action: str,
) -> tuple[str, str]:
    adventure = session.get(Adventure, adventure_id)
    if not adventure:
        raise LookupError("Aventura não encontrada.")
    messages = get_messages(session, adventure_id)[-10:]
    recent = "\n".join(f"{msg.speaker}: {msg.content}" for msg in messages)
    characters = get_characters(session, adventure_id)
    party_text = _format_party_text(characters)

    doc_ids = get_adventure_lore_ids(session, adventure_id)
    lore, rag_mode = await rag_store.search_with_mode(
        action + "\n" + recent,
        limit=4,
        scenario_id=adventure.scenario_id,
        document_ids=doc_ids or None,
    )
    lore_text = "\n".join(
        f"[{item['filename']}#{item['chunk_index']}] {item['text']}" for item in lore
    )

    prompt = f"""
Aventura: {adventure.title}
Cenário: {adventure.setting}
Tom: {adventure.tone}
Moeda: {adventure.currency_label}

Grupo:
{party_text or "Nenhum membro do grupo foi adicionado ainda."}

Turnos recentes:
{recent}

Histórico local relevante:
{lore_text or "Nenhum histórico recuperado."}

Referências selecionadas:
{available_lore_documents(session, adventure_id) or "Nenhuma referência externa selecionada. Use o tom do cenário ativo e regras d20 narrativas."}

Ação do jogador:
{action}

Continue a cena em português do Brasil. Inclua qualquer teste de atributo ou consequência necessária.
Se houver companheiros de grupo da IA listados, você controla as ações e diálogos deles. Separe claramente a narrativa do Mestre das falas e ações desses companheiros (ex: [Nome do Companheiro]: "Fala...").
Escreva entre 140 e 260 palavras e mantenha-se abaixo de {MAX_DM_CHARS} caracteres. Evite cabeçalhos markdown, marcadores em negrito e separadores.
Retorne apenas a narração do Mestre (e falas/ações dos companheiros) e a seção Escolhas:. Não explique o que sua resposta faz.
Escreva tudo exclusivamente em português do Brasil.
Termine com uma seção Escolhas: contendo de 2 a 4 opções numeradas que sejam específicas para a cena atual, NPCs nomeados, ameaças ou pistas. Cada escolha deve ser uma ação jogável escrita em uma única frase. Não copie instruções ou use termos genéricos.
""".strip()
    return prompt, rag_mode


async def build_roll_resolution_prompt_with_meta(
    session: Session,
    adventure_id: int,
    pending: PendingRoll,
    roll: DiceRoll,
) -> tuple[str, str]:
    adventure = session.get(Adventure, adventure_id)
    if not adventure:
        raise LookupError("Aventura não encontrada.")
    doc_ids = get_adventure_lore_ids(session, adventure_id)
    lore, rag_mode = await rag_store.search_with_mode(
        pending.action_text,
        limit=4,
        scenario_id=adventure.scenario_id,
        document_ids=doc_ids or None,
    )
    lore_text = "\n".join(
        f"[{item['filename']}#{item['chunk_index']}] {item['text']}" for item in lore
    )
    party_text = _format_party_text(get_characters(session, adventure_id))

    prompt = f"""
{_context_block(session, adventure_id)}

Ação do jogador:
{pending.action_text}

Teste necessário:
{pending.ability}{f" ({pending.skill})" if pending.skill else ""}, CD {pending.dc}
Motivo: {pending.reason}

Resultado do dado:
Fórmula: {roll.formula}
Dados rolados: {roll.rolls_json}
Total: {roll.total}
Resultado: {roll.outcome}

Lore relevante:
{lore_text or "Nenhum histórico recuperado."}

Grupo:
{party_text or "Nenhum membro do grupo."}

Resolva a ação como o Mestre em português do Brasil. Reflita o resultado do dado diretamente na história.
Em caso de sucesso, recompense o progresso. Em caso de falha, adicione uma complicação sem bloquear o jogo.
Se houver companheiros de grupo da IA, você também controla as ações e diálogos deles. Separe claramente a narrativa do Mestre das falas e ações dos companheiros (ex: [Nome do Companheiro]: "Fala...").
Escreva entre 140 e 260 palavras e mantenha-se abaixo de {MAX_DM_CHARS} caracteres. Evite cabeçalhos markdown, marcadores em negrito e separadores.
Retorne apenas a narração do Mestre (e falas/ações dos companheiros) e a seção Escolhas:. Não explique o que sua resposta faz.
Escreva tudo exclusivamente em português do Brasil.
Termine com uma seção Escolhas: contendo de 2 a 4 opções numeradas que sejam específicas para a cena atual, NPCs nomeados, ameaças ou pistas. Cada escolha deve ser uma ação jogável escrita em uma única frase. Não copie instruções ou use termos genéricos.
""".strip()
    return prompt, rag_mode


def apply_character_updates(
    session: Session,
    characters: list[AdventureCharacter],
    updates: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    applied_updates: list[dict[str, Any]] = []
    if not characters or not isinstance(updates, list):
        return applied_updates

    for up in updates:
        if not isinstance(up, dict):
            continue
        name = str(up.get("name") or "").strip()
        if not name:
            continue
        char = None
        name_lower = name.lower()
        for candidate in characters:
            cand_lower = candidate.name.lower()
            if cand_lower in name_lower or name_lower in cand_lower:
                char = candidate
                break
        if not char:
            continue

        previous_level = char.level
        hp_change = _safe_int(up.get("hp_change", 0))
        if hp_change != 0:
            char.hp = max(0, min(char.max_hp, char.hp + hp_change))

        xp_gained = _safe_int(up.get("xp_gained", 0))
        if xp_gained > 0:
            char.xp += xp_gained
            while char.xp >= char.level * 100:
                next_level_xp = char.level * 100
                char.level += 1
                char.xp -= next_level_xp
                char.max_hp += 5
                char.hp = char.max_hp

        raw_currency = up.get("currency_gained")
        if raw_currency is None:
            raw_currency = up.get("gold_gained", 0)
        currency_gained = _safe_int(raw_currency)
        if currency_gained != 0:
            char.currency = max(0, char.currency + currency_gained)

        current_inv = normalize_inventory(char.inventory_json)

        items_added = up.get("items_added", [])
        added_to_alert: list[dict[str, str]] = []
        if isinstance(items_added, list):
            used_ids = {item["id"] for item in current_inv}
            for raw_item in items_added:
                normalized_list = normalize_inventory([raw_item])
                if not normalized_list:
                    continue
                new_item = normalized_list[0]
                while new_item["id"] in used_ids:
                    new_item["id"] = uuid.uuid4().hex[:8]
                used_ids.add(new_item["id"])
                current_inv.append(new_item)
                added_to_alert.append(new_item)

        items_removed = up.get("items_removed", [])
        removed_to_alert: list[dict[str, str]] = []
        if isinstance(items_removed, list):
            for item_name in items_removed:
                needle = str(item_name or "").strip().lower()
                if not needle:
                    continue
                for idx, existing in enumerate(current_inv):
                    existing_name = existing["name"].lower()
                    if needle in existing_name or existing_name in needle:
                        removed_to_alert.append(current_inv.pop(idx))
                        break

        has_change = bool(
            hp_change != 0
            or xp_gained > 0
            or currency_gained != 0
            or added_to_alert
            or removed_to_alert
            or char.level > previous_level
        )
        if not has_change:
            continue

        char.inventory_json = json.dumps(current_inv, ensure_ascii=False)
        session.add(char)
        applied_updates.append(
            {
                "character_id": char.id,
                "name": char.name,
                "xp_gained": xp_gained,
                "currency_gained": currency_gained,
                "hp_change": hp_change,
                "level_up": char.level > previous_level,
                "level": char.level,
                "items_added": added_to_alert,
                "items_removed": removed_to_alert,
            }
        )

    return applied_updates


async def analyze_dm_turn(
    session: Session,
    adventure_id: int,
    dm_text: str,
) -> tuple[Adventure, list[dict[str, Any]]]:
    adventure = session.get(Adventure, adventure_id)
    if not adventure:
        raise LookupError("Aventura não encontrada.")
    characters = get_characters(session, adventure_id)

    parsed_choices = extract_choices(dm_text)
    fallback_choices = parsed_choices or choices_from_state(adventure) or DEFAULT_OPENING_CHOICES
    fallback = {
        "location": adventure.current_location,
        "objective": adventure.active_objective,
        "summary": adventure.scene_summary,
        "choices": fallback_choices,
        "character_updates": [],
    }
    char_names = ", ".join(c.name for c in characters) if characters else "Nenhum"
    system = (
        "Você é o analisador utilitário de turnos para um RPG de mesa narrativo em português do Brasil. "
        "Converta a narração do Mestre em estado de cena compacto, escolhas dinâmicas e mudanças reais "
        "de status/inventário do grupo. Retorne apenas JSON válido e não continue a história."
    )
    user = f"""
Narração do Mestre:
{dm_text}

Moeda do cenário: {adventure.currency_label}
Personagens no grupo (para character_updates): {char_names}

Retorne exclusivamente um objeto JSON válido em português do Brasil com este formato:
{{
  "location": "local atual concreto (2 a 6 palavras)",
  "objective": "objetivo ativo imediato (4 a 14 palavras)",
  "summary": "resumo curto da cena em uma frase",
  "choices": ["2 a 4 strings concisas de ações jogáveis (< 90 chars)"],
  "character_updates": [
    {{
      "name": "Nome do Personagem",
      "xp_gained": 0,
      "currency_gained": 0,
      "hp_change": 0,
      "items_added": [
        {{
          "name": "Nome do Item",
          "type": "consumable | weapon | armor | utility",
          "effect": "Descrição curta do efeito"
        }}
      ],
      "items_removed": ["Nome do Item removido"]
    }}
  ]
}}

Regras:
- Não invente recompensas, dano ou itens que não estejam explícitos na narração.
- Se não houver mudanças nos personagens, retorne "character_updates": [].
- As escolhas devem ser strings simples (não objetos), sem pedir rolagens de dados.
- Escreva todos os campos de texto em português do Brasil.
""".strip()

    extracted = await ollama_service.chat_json(system, user, fallback, num_predict=800)
    utility_choices = clean_choice_list(extracted.get("choices", []))
    choices = utility_choices or parsed_choices
    choices = [choice[:140] for choice in choices][:4]
    adventure.current_location = clean_extracted_text(
        extracted.get("location"),
        adventure.current_location,
        120,
        "Local desconhecido",
    )
    adventure.active_objective = clean_extracted_text(
        extracted.get("objective"),
        adventure.active_objective,
        180,
        "Escolha o próximo movimento.",
    )
    fallback_summary = " ".join(format_summary_source(dm_text).split()[:42])
    summary = extracted.get("summary") or fallback_summary or adventure.scene_summary
    adventure.scene_summary = clean_extracted_text(
        summary,
        fallback_summary or adventure.scene_summary,
        260,
        "A cena está se desenrolando.",
    )
    if choices:
        adventure.choices_json = json.dumps(choices, ensure_ascii=False)
    adventure.updated_at = now_utc()
    session.add(adventure)

    applied_updates: list[dict[str, Any]] = []
    raw_updates = extracted.get("character_updates", [])
    if characters and isinstance(raw_updates, list) and raw_updates:
        applied_updates = apply_character_updates(session, characters, raw_updates)

    add_event(
        session,
        adventure_id,
        "choices_updated",
        {
            "choices": choices_from_state(adventure),
            "location": adventure.current_location,
            "objective": adventure.active_objective,
            "summary": adventure.scene_summary,
        },
        commit=False,
    )
    session.commit()
    session.refresh(adventure)
    return adventure, applied_updates


def concise_roll_reason(action: str, skill: str | None) -> str:
    label = skill or "teste"
    clean_action = clean_choice_value(action).rstrip(".")
    if len(clean_action) > 90:
        clean_action = clean_action[:90].rsplit(" ", 1)[0]
    return f"{label}: {clean_action}"


def clean_roll_text(value: Any, fallback: str) -> str:
    text = clean_choice_value(value).strip()
    bad_fragments = [
        "you have three options",
        "you have 3 options",
        "option 1",
        "option 2",
        "option 3",
        "this message establishes",
        "opção 1",
        "opção 2",
    ]
    if not text or any(fragment in text.lower() for fragment in bad_fragments):
        text = fallback
    return text[:180]


def _fallback_roll_decision(action: str) -> dict[str, Any]:
    lower = action.lower()
    checks = [
        (("esconder", "furtiv", "esgueirar", "invadir", "sneak", "stealth"), "Destreza", "Furtividade", 13),
        (("persuadir", "convencer", "mentir", "enganar", "blefar", "negociar"), "Carisma", "Persuasão", 12),
        (("procurar", "inspecionar", "investigar", "estudar", "examinar", "decifrar"), "Inteligência", "Investigação", 12),
        (("ouvir", "notar", "observar", "perceber", "rastrear"), "Sabedoria", "Percepção", 12),
        (("escalar", "forçar", "quebrar", "levantar", "empurrar"), "Força", "Atletismo", 13),
        (("atacar", "golpear", "atirar", "esfaquear", "disparar"), "Força ou Destreza", "Ataque", 12),
    ]
    for words, ability, skill, dc in checks:
        if any(word in lower for word in words):
            return {
                "requires_roll": True,
                "narration": action[:120],
                "formula": "1d20+2",
                "ability": ability,
                "skill": skill,
                "dc": dc,
                "reason": concise_roll_reason(action, skill),
            }
    return {
        "requires_roll": False,
        "narration": "",
        "formula": "1d20",
        "ability": "Atributo",
        "skill": None,
        "dc": 10,
        "reason": "",
    }


async def decide_roll(session: Session, adventure_id: int, action: str) -> dict[str, Any]:
    fallback = _fallback_roll_decision(action)
    system = (
        "Você é o árbitro de regras utilitário para um RPG de mesa narrativo em português do Brasil. "
        "O Mestre principal narra; seu trabalho é decidir se a ação do jogador precisa de um teste d20. "
        "Retorne apenas JSON."
    )
    user = f"""
{_context_block(session, adventure_id)}

Ação do jogador:
{action}

Retorne um JSON com os seguintes campos (textos em português do Brasil):
requires_roll: boolean
narration: texto curto opcional de preparação antes da rolagem
formula: fórmula do dado, geralmente 1d20 mais um modificador pequeno como 1d20+2
ability: nome do atributo (Força, Destreza, Constituição, Inteligência, Sabedoria ou Carisma)
skill: perícia correspondente (ou null)
dc: número inteiro de 5 a 25 (Classe de Dificuldade)
reason: justificativa curta de por que a rolagem é necessária

Exija uma rolagem apenas quando a falha criar uma consequência interessante.
Não exija rolagem para navegação simples, conversas comuns ou ações seguras.
Escreva todos os campos de texto (narration, reason, ability, skill) em português do Brasil.
""".strip()
    decision = await ollama_service.chat_json(system, user, fallback)
    merged = {**fallback, **decision}
    try:
        merged["formula"] = normalize_formula(str(merged.get("formula") or "1d20"))
    except ValueError:
        merged["formula"] = fallback["formula"]
    try:
        merged["dc"] = max(5, min(25, int(merged.get("dc") or 10)))
    except (TypeError, ValueError):
        merged["dc"] = fallback["dc"]
    merged["requires_roll"] = bool(merged.get("requires_roll"))
    merged["reason"] = clean_roll_text(
        merged.get("reason"),
        concise_roll_reason(action, str(merged.get("skill") or merged.get("ability") or "teste")),
    )
    merged["narration"] = clean_roll_text(merged.get("narration"), action[:140])
    return merged


def create_pending_roll(
    session: Session,
    adventure_id: int,
    action: str,
    decision: dict[str, Any],
) -> PendingRoll:
    pending = PendingRoll(
        adventure_id=adventure_id,
        action_text=action,
        formula=str(decision["formula"]),
        ability=str(decision.get("ability") or "Atributo"),
        skill=decision.get("skill"),
        dc=int(decision["dc"]),
        reason=str(decision.get("reason") or "Resolver desfecho incerto."),
        narration=str(decision.get("narration") or ""),
    )
    session.add(pending)
    session.commit()
    session.refresh(pending)
    add_event(
        session,
        adventure_id,
        "roll_required",
        pending_roll_payload(pending),
    )
    return pending


def perform_pending_roll(
    session: Session,
    adventure_id: int,
    pending_roll_id: int,
) -> DiceRoll:
    pending = session.get(PendingRoll, pending_roll_id)
    if not pending or pending.adventure_id != adventure_id:
        raise LookupError("Rolagem pendente não encontrada nesta aventura.")
    if pending.status != "pending":
        raise ValueError("Este teste de dados já foi resolvido.")
    result = roll_formula(pending.formula)
    outcome = outcome_for(result.total, pending.dc)
    roll = DiceRoll(
        adventure_id=adventure_id,
        pending_roll_id=pending.id,
        formula=result.formula,
        rolls_json=json.dumps(result.rolls),
        modifier=result.modifier,
        total=result.total,
        dc=pending.dc,
        outcome=outcome,
        reason=pending.reason,
    )
    pending.status = "resolved"
    pending.resolved_at = now_utc()
    session.add(roll)
    session.add(pending)
    add_event(
        session,
        adventure_id,
        "dice_rolled",
        {
            "pending_roll_id": pending.id,
            "formula": result.formula,
            "rolls": result.rolls,
            "modifier": result.modifier,
            "total": result.total,
            "dc": pending.dc,
            "outcome": outcome,
            "reason": pending.reason,
        },
        commit=False,
    )
    session.commit()
    session.refresh(roll)
    return roll


def use_adventure_item(
    session: Session,
    adventure_id: int,
    character_id: int,
    item_id: str,
) -> dict[str, Any]:
    adventure = session.get(Adventure, adventure_id)
    if not adventure:
        raise LookupError("Aventura não encontrada.")

    char = session.exec(
        select(AdventureCharacter)
        .where(AdventureCharacter.adventure_id == adventure_id)
        .where(AdventureCharacter.id == character_id)
    ).first()
    if not char:
        raise LookupError("Personagem não encontrado nesta aventura.")

    inventory = normalize_inventory(char.inventory_json)
    item_idx = next((idx for idx, item in enumerate(inventory) if item["id"] == item_id), -1)
    if item_idx == -1:
        raise LookupError("Item não encontrado no inventário.")

    used_item = inventory.pop(item_idx)
    char.inventory_json = json.dumps(inventory, ensure_ascii=False)

    effect = used_item["effect"].lower()
    healing = 0
    if "hp" in effect or "cura" in effect:
        digits = re.findall(r"\d+", effect)
        if digits:
            healing = int(digits[0])
            char.hp = min(char.max_hp, char.hp + healing)

    session.add(char)
    message_text = f"{char.name} usou {used_item['name']}"
    if healing > 0:
        message_text += f" (recuperando {healing} HP)."
    else:
        message_text += "."
    add_message(session, adventure_id, "System", message_text, commit=False)
    add_event(
        session,
        adventure_id,
        "item_used",
        {
            "character_id": char.id,
            "character_name": char.name,
            "item": used_item,
            "healing_applied": healing,
        },
        commit=False,
    )
    session.commit()
    session.refresh(char)
    return {
        "status": "success",
        "used_item": used_item,
        "healing_applied": healing,
        "character": serialize_character(char),
    }
