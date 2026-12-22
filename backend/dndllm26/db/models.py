from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Field, SQLModel


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


class AppConfig(SQLModel, table=True):
    id: Optional[int] = Field(default=1, primary_key=True)
    ollama_host: str = "http://127.0.0.1:11434"
    chat_model: str = "llama3.2"
    utility_model: str = ""
    embed_model: str = "nomic-embed-text"
    use_separate_utility_model: bool = False
    updated_at: datetime = Field(default_factory=now_utc)


class Hero(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    ancestry: str = "Humano"
    character_class: str = "Guerreiro"
    backstory: str = "Um aventureiro em busca de um motivo para arriscar tudo."
    inventory_json: str = "[]"
    is_human: bool = True
    preferred_scenario_id: Optional[str] = Field(default=None, index=True)
    created_at: datetime = Field(default_factory=now_utc)
    updated_at: datetime = Field(default_factory=now_utc)


class Adventure(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    title: str
    scenario_id: str = Field(default="medieval", index=True)
    setting: str = "Uma região de fronteira marcada por ruínas, facções e segredos."
    tone: str = "fantasia heroica tensa"
    currency_label: str = "PO"
    current_location: str = "Abertura da aventura"
    active_objective: str = "Estabelecer a primeira cena."
    scene_summary: str = ""
    choices_json: str = "[]"
    parent_adventure_id: Optional[int] = Field(
        default=None,
        index=True,
        foreign_key="adventure.id",
    )
    created_at: datetime = Field(default_factory=now_utc)
    updated_at: datetime = Field(default_factory=now_utc)


class AdventureCharacter(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    adventure_id: int = Field(index=True, foreign_key="adventure.id")
    hero_id: Optional[int] = Field(default=None, index=True, foreign_key="hero.id")
    name: str
    ancestry: str
    character_class: str
    backstory: str
    inventory_json: str = "[]"
    is_human: bool = False
    hp: int = 10
    max_hp: int = 10
    level: int = 1
    xp: int = 0
    currency: int = 15


class AdventureMessage(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    adventure_id: int = Field(index=True, foreign_key="adventure.id")
    speaker: str
    content: str
    created_at: datetime = Field(default_factory=now_utc)


class PendingRoll(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    adventure_id: int = Field(index=True, foreign_key="adventure.id")
    action_text: str
    formula: str = "1d20"
    ability: str = "Atributo"
    skill: Optional[str] = None
    dc: int = 10
    reason: str
    narration: str = ""
    status: str = Field(default="pending", index=True)
    created_at: datetime = Field(default_factory=now_utc)
    resolved_at: Optional[datetime] = None


class DiceRoll(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    adventure_id: int = Field(index=True, foreign_key="adventure.id")
    pending_roll_id: Optional[int] = Field(default=None, index=True, foreign_key="pendingroll.id")
    formula: str
    rolls_json: str
    modifier: int = 0
    total: int
    dc: Optional[int] = None
    outcome: str = "rolado"
    reason: str = ""
    created_at: datetime = Field(default_factory=now_utc)


class AdventureEvent(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    adventure_id: int = Field(index=True, foreign_key="adventure.id")
    event_type: str = Field(index=True)
    payload_json: str = "{}"
    created_at: datetime = Field(default_factory=now_utc)


class LoreDocument(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    filename: str
    status: str = "queued"
    chunks: int = 0
    created_at: datetime = Field(default_factory=now_utc)
    error: Optional[str] = None


class AdventureLore(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    adventure_id: int = Field(index=True, foreign_key="adventure.id")
    lore_document_id: int = Field(index=True, foreign_key="loredocument.id")
