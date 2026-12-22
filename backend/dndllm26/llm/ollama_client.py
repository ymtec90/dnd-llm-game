from collections.abc import AsyncIterator
import json
import re
from typing import Any

from dndllm26.core.settings import get_settings

DEFAULT_DM_SYSTEM_PROMPT = (
    "Você é um Mestre rigoroso e cinematográfico de um RPG de mesa narrativo. "
    "Narre e gerencie a cena exclusivamente em português do Brasil, respeitando o cenário, "
    "o tom e o vocabulário definidos sem misturar gêneros ou referências deslocadas. "
    "Mantenha as cenas jogáveis, concretas, concisas e reativas, respeitando a agência do jogador. "
    "Não invente resultados de dados; o aplicativo resolve todas as rolagens. "
    "Evite cabeçalhos markdown, separadores e metatexto (nunca diga 'aqui está' ou explique sua escrita). "
    "Quando houver companheiros de grupo controlados pela IA, separe claramente a narração das falas e "
    "ações deles no formato [Nome do Companheiro]: \"Fala...\". "
    "Mantenha a resposta entre 140 e 260 palavras e abaixo de 1800 caracteres. "
    "Termine sempre com exatamente uma seção Escolhas: contendo de 2 a 4 opções numeradas jogáveis."
)


def _read_attr(value: Any, *names: str) -> Any:
    current = value
    for name in names:
        if isinstance(current, dict):
            current = current.get(name)
        else:
            current = getattr(current, name, None)
        if current is None:
            return None
    return current


def normalize_model_tag(name: str) -> str:
    cleaned = (name or "").strip()
    if not cleaned:
        return ""
    last_segment = cleaned.rsplit("/", 1)[-1]
    if ":" not in last_segment:
        return f"{cleaned}:latest"
    return cleaned


def model_is_available(target: str, installed: list[str]) -> bool:
    normalized_target = normalize_model_tag(target).lower()
    if not normalized_target or not installed:
        return False
    installed_normalized = {normalize_model_tag(item).lower() for item in installed if item}
    return normalized_target in installed_normalized


class OllamaService:
    def __init__(self) -> None:
        settings = get_settings()
        self.host = settings.ollama_host
        self.chat_model = settings.ollama_chat_model
        self.utility_model = settings.ollama_utility_model
        self.embed_model = settings.ollama_embed_model
        self.use_separate_utility_model = bool(
            settings.ollama_utility_model and settings.ollama_utility_model != settings.ollama_chat_model
        )
        self.client = None

    @property
    def effective_utility_model(self) -> str:
        utility = (self.utility_model or "").strip()
        if self.use_separate_utility_model and utility:
            return utility
        return self.chat_model

    def apply_config(self, config: Any) -> None:
        new_host = _read_attr(config, "ollama_host")
        if new_host is not None:
            cleaned_host = str(new_host).strip().rstrip("/")
            if cleaned_host and cleaned_host != self.host:
                self.host = cleaned_host
                self.client = None

        chat_model = _read_attr(config, "chat_model")
        if chat_model is not None and str(chat_model).strip():
            self.chat_model = str(chat_model).strip()

        utility_model = _read_attr(config, "utility_model")
        if utility_model is not None:
            self.utility_model = str(utility_model).strip()

        embed_model = _read_attr(config, "embed_model")
        if embed_model is not None and str(embed_model).strip():
            self.embed_model = str(embed_model).strip()

        use_separate = _read_attr(config, "use_separate_utility_model")
        if use_separate is not None:
            self.use_separate_utility_model = bool(use_separate)

    def _client(self):
        if self.client is None:
            import ollama

            self.client = ollama.AsyncClient(host=self.host, timeout=120)
        return self.client

    @staticmethod
    def error_message(exc: Exception) -> str:
        import httpx

        if isinstance(exc, httpx.TimeoutException):
            return (
                "A requisição para a API do Ollama expirou (timeout). "
                "O modelo pode estar carregando na memória ou o servidor local está sobrecarregado."
            )
        if isinstance(exc, httpx.ConnectError):
            return (
                "Não foi possível conectar ao Ollama local. "
                "Certifique-se de que o Ollama está em execução (ex: 'ollama serve') "
                "e de que o endereço configurado está correto."
            )

        error = getattr(exc, "error", None)
        status = getattr(exc, "status_code", None)
        if error and status:
            lower_error = str(error).lower()
            if status == 404 or "not found" in lower_error or "not loaded" in lower_error:
                return (
                    f"O modelo do Ollama não foi encontrado ou não pôde ser carregado: {error}. "
                    "Baixe ou selecione um modelo instalado pela interface Web."
                )
            return f"{error} (código de status: {status})"
        if error:
            return str(error)

        exc_str = str(exc)
        lower_exc = exc_str.lower()
        if "connect" in lower_exc:
            return (
                "Não foi possível conectar ao Ollama local. "
                "Certifique-se de que o Ollama está em execução (ex: 'ollama serve')."
            )
        if "timeout" in lower_exc:
            return "A requisição para a API do Ollama expirou. O modelo pode estar sendo carregado."
        if "not found" in lower_exc or "not loaded" in lower_exc:
            return (
                f"O modelo do Ollama não foi encontrado: {exc_str}. "
                "Baixe ou selecione um modelo instalado pela interface Web."
            )

        if exc_str:
            return exc_str
        return exc.__class__.__name__

    async def health(self) -> dict:
        return await self._client().list()

    async def list_models_detailed(self) -> list[dict[str, Any]]:
        response = await self._client().list()
        models = _read_attr(response, "models") or []
        items: list[dict[str, Any]] = []
        for model in models:
            name = _read_attr(model, "model") or _read_attr(model, "name")
            if not name:
                continue
            modified = _read_attr(model, "modified_at")
            if hasattr(modified, "isoformat"):
                modified_str = modified.isoformat()
            elif modified is not None:
                modified_str = str(modified)
            else:
                modified_str = None
            size = _read_attr(model, "size")
            digest = _read_attr(model, "digest")
            items.append(
                {
                    "name": str(name),
                    "size": int(size) if isinstance(size, (int, float)) else None,
                    "modified_at": modified_str,
                    "digest": str(digest) if digest is not None else None,
                }
            )
        return items

    async def list_models(self) -> list[str]:
        detailed = await self.list_models_detailed()
        return [item["name"] for item in detailed if item.get("name")]

    async def pull_model_stream(self, model: str) -> AsyncIterator[dict[str, Any]]:
        stream = await self._client().pull(model=model, stream=True)
        async for chunk in stream:
            status = str(_read_attr(chunk, "status") or "baixando")
            raw_completed = _read_attr(chunk, "completed")
            raw_total = _read_attr(chunk, "total")
            completed = int(raw_completed) if isinstance(raw_completed, (int, float)) else 0
            total = int(raw_total) if isinstance(raw_total, (int, float)) else 0
            if total > 0:
                percent = round(min(100.0, (completed / total) * 100.0), 1)
            elif status.lower() == "success":
                percent = 100.0
            else:
                percent = 0.0
            yield {
                "model": model,
                "status": status,
                "completed": completed,
                "total": total,
                "percent": percent,
            }

    async def pull_model(self, model: str) -> None:
        async for _ in self.pull_model_stream(model):
            pass

    async def embed(self, text: str) -> list[float]:
        response = await self._client().embed(model=self.embed_model, input=text)
        embeddings = _read_attr(response, "embeddings") or []
        return embeddings[0] if embeddings else []

    async def stream_dm(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
    ) -> AsyncIterator[str]:
        system_content = (
            f"{system_prompt.strip()}\n\n{DEFAULT_DM_SYSTEM_PROMPT}"
            if system_prompt and system_prompt.strip()
            else DEFAULT_DM_SYSTEM_PROMPT
        )
        messages = [
            {"role": "system", "content": system_content},
            {"role": "user", "content": prompt},
        ]
        stream = await self._client().chat(
            model=self.chat_model,
            messages=messages,
            stream=True,
            options={
                "temperature": 0.85,
                "num_predict": 480,
                "top_p": 0.92,
            },
            keep_alive="10m",
        )
        async for chunk in stream:
            content = _read_attr(chunk, "message", "content") or ""
            if content:
                yield content

    async def chat_text(
        self,
        system: str,
        user: str,
        *,
        model: str | None = None,
        temperature: float = 0.2,
        num_predict: int = 600,
        json_format: bool = False,
    ) -> str:
        kwargs: dict[str, Any] = {
            "model": model or self.effective_utility_model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "options": {"temperature": temperature, "num_predict": num_predict},
            "keep_alive": "10m",
        }
        if json_format:
            kwargs["format"] = "json"
        response = await self._client().chat(**kwargs)
        return str(_read_attr(response, "message", "content") or "").strip()

    @staticmethod
    def _parse_json_object(raw: str) -> dict[str, Any] | None:
        if not raw:
            return None
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return parsed
        except (TypeError, ValueError, json.JSONDecodeError):
            pass
        match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
        if match:
            try:
                parsed = json.loads(match.group(0))
                if isinstance(parsed, dict):
                    return parsed
            except (TypeError, ValueError, json.JSONDecodeError):
                pass
        return None

    async def chat_json(
        self,
        system: str,
        user: str,
        fallback: dict[str, Any],
        *,
        model: str | None = None,
        num_predict: int = 600,
    ) -> dict[str, Any]:
        try:
            raw = await self.chat_text(
                system,
                user,
                model=model,
                num_predict=num_predict,
                json_format=True,
            )
            parsed = self._parse_json_object(raw)
            if parsed is not None:
                return parsed
        except Exception:
            pass

        try:
            raw = await self.chat_text(
                system,
                user,
                model=model,
                num_predict=num_predict,
                json_format=False,
            )
            parsed = self._parse_json_object(raw)
            if parsed is not None:
                return parsed
        except Exception:
            pass
        return fallback


ollama_service = OllamaService()
