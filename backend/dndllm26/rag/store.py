from collections import Counter
import math
from pathlib import Path
import re
from typing import Any
import unicodedata

from pypdf import PdfReader

from dndllm26.core.settings import get_settings
from dndllm26.llm.ollama_client import ollama_service

LORE_PACKS_DIR = Path(__file__).resolve().parent / "lore_packs"
SAFE_SCENARIO_RE = re.compile(r"^[a-z0-9_]+$")

PTBR_STOPWORDS: frozenset[str] = frozenset(
    {
        "a",
        "ao",
        "aos",
        "aquela",
        "aquele",
        "as",
        "ate",
        "com",
        "como",
        "da",
        "das",
        "de",
        "do",
        "dos",
        "e",
        "ela",
        "elas",
        "ele",
        "eles",
        "em",
        "entre",
        "era",
        "essa",
        "esse",
        "esta",
        "este",
        "eu",
        "foi",
        "for",
        "ha",
        "isso",
        "isto",
        "ja",
        "la",
        "mais",
        "mas",
        "me",
        "mesmo",
        "meu",
        "minha",
        "muito",
        "na",
        "nao",
        "nas",
        "nem",
        "no",
        "nos",
        "nossa",
        "nosso",
        "num",
        "numa",
        "o",
        "os",
        "ou",
        "para",
        "pela",
        "pelas",
        "pelo",
        "pelos",
        "por",
        "qual",
        "quando",
        "que",
        "quem",
        "se",
        "sem",
        "ser",
        "seu",
        "sua",
        "suas",
        "seus",
        "so",
        "sobre",
        "somos",
        "sao",
        "tambem",
        "te",
        "tem",
        "tendo",
        "ter",
        "teu",
        "tinha",
        "todo",
        "todos",
        "tu",
        "um",
        "uma",
        "umas",
        "uns",
        "voce",
        "voces",
    }
)


def _strip_accents(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _tokenize_ptbr(text: str) -> list[str]:
    normalized = _strip_accents(text or "").lower()
    raw_tokens = re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", normalized)
    tokens: list[str] = []
    for tok in raw_tokens:
        parts = [tok]
        if "-" in tok:
            parts.extend(part for part in tok.split("-") if part)
        for part in parts:
            if part in PTBR_STOPWORDS:
                continue
            if len(part) == 1 and not part.isdigit():
                continue
            tokens.append(part)
    return tokens


def chunk_text(text: str, size: int = 220, overlap: int = 40) -> list[str]:
    words = text.split()
    chunks: list[str] = []
    start = 0
    while start < len(words):
        end = min(start + size, len(words))
        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start = max(0, end - overlap)
    return [chunk for chunk in chunks if chunk.strip()]


def extract_pdf_text(path: Path) -> str:
    reader = PdfReader(str(path))
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def extract_text_from_file(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return extract_pdf_text(path)
    if suffix in {".txt", ".md"}:
        try:
            return path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return path.read_text(encoding="latin-1")
    raise ValueError(f"Formato de arquivo não suportado: {suffix}. Use PDF, TXT ou MD.")


def lexical_search(
    query: str,
    chunks: list[dict[str, Any]],
    limit: int = 4,
) -> list[dict[str, Any]]:
    if not chunks or limit <= 0:
        return []

    query_tokens = _tokenize_ptbr(query)
    if not query_tokens:
        return [
            {
                "document_id": item.get("document_id"),
                "filename": item.get("filename"),
                "chunk_index": item.get("chunk_index"),
                "text": item.get("text"),
                "score": 0.05,
            }
            for item in chunks[: min(limit, 2)]
        ]

    query_token_set = set(query_tokens)
    query_bigrams = {
        f"{query_tokens[i]} {query_tokens[i + 1]}" for i in range(len(query_tokens) - 1)
    }

    tokenized_docs: list[list[str]] = [_tokenize_ptbr(str(c.get("text") or "")) for c in chunks]
    num_docs = len(tokenized_docs)
    doc_freq: Counter[str] = Counter()
    for doc_tokens in tokenized_docs:
        for tok in set(doc_tokens):
            doc_freq[tok] += 1

    scored: list[tuple[float, int, dict[str, Any]]] = []
    for idx, (chunk, doc_tokens) in enumerate(zip(chunks, tokenized_docs)):
        if not doc_tokens:
            continue
        tf = Counter(doc_tokens)
        score = 0.0
        for tok in query_token_set:
            freq = tf.get(tok, 0)
            if freq > 0:
                idf = math.log((num_docs + 1.0) / (doc_freq[tok] + 1.0)) + 1.0
                score += (1.0 + math.log(1.0 + freq)) * idf
        if query_bigrams:
            doc_bigrams = {
                f"{doc_tokens[i]} {doc_tokens[i + 1]}" for i in range(len(doc_tokens) - 1)
            }
            score += 1.5 * len(query_bigrams & doc_bigrams)
        if score > 0:
            norm_score = score / (1.0 + math.log(1.0 + len(doc_tokens) / 80.0))
            scored.append((round(norm_score, 4), idx, chunk))

    if not scored:
        return [
            {
                "document_id": item.get("document_id"),
                "filename": item.get("filename"),
                "chunk_index": item.get("chunk_index"),
                "text": item.get("text"),
                "score": 0.05,
            }
            for item in chunks[: min(limit, 2)]
        ]

    scored.sort(key=lambda entry: (-entry[0], entry[1]))
    return [
        {
            "document_id": chunk.get("document_id"),
            "filename": chunk.get("filename"),
            "chunk_index": chunk.get("chunk_index"),
            "text": chunk.get("text"),
            "score": score,
        }
        for score, _, chunk in scored[:limit]
    ]


class RagStore:
    def __init__(self) -> None:
        settings = get_settings()
        self.db_path = settings.lancedb_dir
        self.db = None
        self.table_name = "lore_chunks"

    def _db(self):
        if self.db is None:
            import lancedb

            self.db = lancedb.connect(self.db_path)
        return self.db

    def _list_table_names(self) -> list[str]:
        db = self._db()
        if hasattr(db, "list_tables"):
            response = db.list_tables()
            tables = getattr(response, "tables", None)
            if tables is not None:
                return list(tables)
            if isinstance(response, (list, tuple)):
                return list(response)
        return list(db.table_names())

    def _table(self):
        db = self._db()
        if self.table_name in self._list_table_names():
            table = db.open_table(self.table_name)
            try:
                if "scenario_id" not in table.schema.names:
                    db.drop_table(self.table_name)
                    return None
            except Exception:
                pass
            return table
        return None

    @staticmethod
    def _validate_scenario_id(scenario_id: str | None) -> str | None:
        if not scenario_id:
            return None
        cleaned = scenario_id.strip().lower()
        if SAFE_SCENARIO_RE.match(cleaned):
            return cleaned
        return None

    def has_scenario_chunks(self, scenario_id: str) -> bool:
        safe_id = self._validate_scenario_id(scenario_id)
        if not safe_id:
            return False
        table = self._table()
        if table is None:
            return False
        try:
            return table.count_rows(f"scenario_id = '{safe_id}'") > 0
        except Exception:
            return False

    def delete_document_chunks(self, document_id: int) -> None:
        table = self._table()
        if table is None:
            return
        try:
            table.delete(f"document_id = {int(document_id)}")
        except Exception:
            pass

    def delete_scenario_chunks(self, scenario_id: str) -> None:
        safe_id = self._validate_scenario_id(scenario_id)
        if not safe_id:
            return
        table = self._table()
        if table is None:
            return
        try:
            table.delete(f"scenario_id = '{safe_id}'")
        except Exception:
            pass

    async def index_pdf(self, path: Path, document_id: int) -> int:
        return await self.index_document(path, document_id)

    async def index_document_with_mode(
        self,
        path: Path,
        document_id: int,
        lore_pack: str | None = None,
        scenario_id: str | None = None,
    ) -> tuple[int, str]:
        active_scenario = self._validate_scenario_id(scenario_id or lore_pack) or ""
        text = extract_text_from_file(path)
        chunks = chunk_text(text)
        if not chunks:
            return 0, "ready"

        rows: list[dict[str, Any]] = []
        for idx, chunk in enumerate(chunks):
            try:
                vector = await ollama_service.embed(chunk)
            except Exception:
                if idx == 0:
                    return len(chunks), "lexical_only"
                break
            if not vector:
                if idx == 0:
                    return len(chunks), "lexical_only"
                continue
            rows.append(
                {
                    "vector": vector,
                    "document_id": int(document_id),
                    "filename": path.name,
                    "chunk_index": idx,
                    "text": chunk,
                    "scenario_id": active_scenario,
                    "lore_pack": active_scenario,
                }
            )

        if not rows:
            return len(chunks), "lexical_only"

        table = self._table()
        if table is None:
            self._db().create_table(self.table_name, rows)
        else:
            if document_id > 0:
                self.delete_document_chunks(document_id)
            table.add(rows)
        return len(rows), "ready"

    async def index_document(
        self,
        path: Path,
        document_id: int,
        lore_pack: str | None = None,
        scenario_id: str | None = None,
    ) -> int:
        count, _ = await self.index_document_with_mode(
            path,
            document_id,
            lore_pack=lore_pack,
            scenario_id=scenario_id,
        )
        return count

    def _collect_lexical_chunks(
        self,
        scenario_id: str | None = None,
        document_ids: list[int] | None = None,
    ) -> list[dict[str, Any]]:
        collected: list[dict[str, Any]] = []

        if scenario_id:
            dir_path = LORE_PACKS_DIR / scenario_id
            if dir_path.exists():
                files = sorted(
                    [*dir_path.glob("*.txt"), *dir_path.glob("*.md")],
                    key=lambda p: p.name,
                )
                for path in files:
                    try:
                        text = extract_text_from_file(path)
                    except Exception:
                        continue
                    for idx, chunk in enumerate(chunk_text(text)):
                        collected.append(
                            {
                                "document_id": -99,
                                "filename": path.name,
                                "chunk_index": idx,
                                "text": chunk,
                            }
                        )

        if document_ids:
            from sqlmodel import Session, select

            from dndllm26.db import session as db_session
            from dndllm26.db.models import LoreDocument

            settings = get_settings()
            upload_root = settings.upload_dir.resolve()
            with Session(db_session.engine) as session:
                docs = session.exec(
                    select(LoreDocument).where(LoreDocument.id.in_(document_ids))
                ).all()
            for doc in docs:
                safe_name = Path(doc.filename).name
                candidate_path = (upload_root / safe_name).resolve()
                if not candidate_path.is_relative_to(upload_root) or not candidate_path.exists():
                    continue
                try:
                    text = extract_text_from_file(candidate_path)
                except Exception:
                    continue
                for idx, chunk in enumerate(chunk_text(text)):
                    collected.append(
                        {
                            "document_id": doc.id,
                            "filename": safe_name,
                            "chunk_index": idx,
                            "text": chunk,
                        }
                    )

        return collected

    async def search_with_mode(
        self,
        query: str,
        limit: int = 4,
        document_ids: list[int] | None = None,
        lore_pack: str | None = None,
        scenario_id: str | None = None,
    ) -> tuple[list[dict[str, Any]], str]:
        active_scenario = self._validate_scenario_id(scenario_id or lore_pack)
        if not active_scenario and document_ids is not None and len(document_ids) == 0:
            return [], "vector"

        table = self._table()
        if table is not None:
            try:
                vector = await ollama_service.embed(query)
            except Exception:
                vector = []
            if vector:
                try:
                    clauses: list[str] = []
                    if active_scenario:
                        clauses.append(f"scenario_id = '{active_scenario}'")
                    if document_ids:
                        ids_str = ", ".join(str(int(i)) for i in document_ids)
                        clauses.append(f"document_id IN ({ids_str})")
                    query_builder = table.search(vector)
                    if clauses:
                        query_builder = query_builder.where(" OR ".join(clauses))
                    result = query_builder.limit(limit).to_list()
                    if result:
                        return (
                            [
                                {
                                    "document_id": row.get("document_id"),
                                    "filename": row.get("filename"),
                                    "chunk_index": row.get("chunk_index"),
                                    "text": row.get("text"),
                                    "score": row.get("_distance"),
                                }
                                for row in result
                            ],
                            "vector",
                        )
                except Exception:
                    pass

        candidate_chunks = self._collect_lexical_chunks(
            scenario_id=active_scenario,
            document_ids=document_ids,
        )
        return lexical_search(query, candidate_chunks, limit=limit), "lexical_fallback"

    async def search(
        self,
        query: str,
        limit: int = 4,
        document_ids: list[int] | None = None,
        lore_pack: str | None = None,
        scenario_id: str | None = None,
    ) -> list[dict[str, Any]]:
        results, _ = await self.search_with_mode(
            query,
            limit=limit,
            document_ids=document_ids,
            lore_pack=lore_pack,
            scenario_id=scenario_id,
        )
        return results


rag_store = RagStore()
