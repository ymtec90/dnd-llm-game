---
name: ollama-orchestration
description: >-
  Implements dynamic Ollama model management, tag normalization, SSE model pulls,
  single-call post-turn JSON analysis, PT-BR scenario-aware prompts, and PT-BR choice
  parsing for the dnd-llm-game backend. Use when refactoring Ollama integration,
  model configuration endpoints, prompts, or turn post-processing.
---

# Ollama Orchestration (`ollama-orchestration`)

Implementa a Fase 1 de [`docs/PRD.md`](../../../docs/PRD.md) (requisitos `RF-02`, `RF-05` parcial e `RNF-01`/`RNF-02`/`RNF-03`).

## Escopo e Pré-requisitos
- **Depende de:** nenhuma skill anterior (é a base do motor LLM).
- **Desbloqueia:** `unified-adventure-backend` e `web-ui-redesign`.
- **Regras aplicáveis:** [`AGENTS.md`](../../../AGENTS.md) e [`backend/AGENTS.md`](../../../backend/AGENTS.md).

## Arquivos-Alvo
- `[MODIFY]` `backend/dndllm26/core/settings.py` — defaults locais (`ollama_host = "http://127.0.0.1:11434"`, `ollama_utility_model = ""`).
- `[MODIFY]` `backend/dndllm26/db/models.py` — adicionar modelo singleton `AppConfig`.
- `[MODIFY]` `backend/dndllm26/llm/ollama_client.py` — configuração dinâmica, matching tolerante de tags, `pull_model_stream`, `stream_dm` com system prompt por cenário e `chat_json` resiliente.
- `[MODIFY]` `backend/dndllm26/game/service.py` — consolidar pós-turno em `analyze_dm_turn()`, ajustar `trim_dm_text()` (~1.800 chars sem cortar frases/escolhas) e `extract_choices()` em PT-BR.
- `[MODIFY]` `backend/dndllm26/api/routes.py` — atualizar `GET /api/health` e `GET /api/models`; criar `PUT /api/models/config` e `POST /api/models/pull/stream`.
- `[NEW]` `backend/tests/test_ollama_orchestration.py` — testes unitários e de integração com mocks (sem Ollama ativo).

## Passo a Passo Técnico

1. **Criar tabela singleton `AppConfig` (`backend/dndllm26/db/models.py`):**
   - Campos: `id: int = 1` (PK), `ollama_host: str`, `chat_model: str`, `utility_model: str`, `embed_model: str`, `use_separate_utility_model: bool = False`, `updated_at: datetime`.
   - Ao carregar na inicialização ou no primeiro acesso, criar a linha `id=1` usando valores de `get_settings()` (`.env`).
   - Sempre que `use_separate_utility_model` for `False`, resolver `effective_utility_model = chat_model` (evita swap de VRAM).

2. **Implementar normalização tolerante de tags em `ollama_client.py`:**
   - Criar helper `normalize_model_tag(name: str) -> str` (ex: `llama3.2` → `llama3.2:latest`) e `model_is_available(target: str, installed: list[str]) -> bool`.
   - Retornar metadados ricos em `list_models_detailed()` (`name`, `size`, `modified_at`).
   - Garantir que `ollama_service.apply_config(config)` recrie/atualize `self.client` se `ollama_host` mudar, sem reiniciar o servidor.

3. **Implementar `pull_model_stream` via SSE:**
   - Adicionar `async def pull_model_stream(self, model: str) -> AsyncIterator[dict]` usando `self._client().pull(model=model, stream=True)`.
   - Expor `POST /api/models/pull/stream` (body `{ "model": "llama3.2:3b" }`) emitindo:
     - `pull_progress`: `{ "model", "status", "completed", "total", "percent" }`
     - `error`: `{ "message": "..." }` (em PT-BR)
     - `done`: `{ "status": "pulled", "model": "..." }`
   - Expor `PUT /api/models/config` validando payload, persistindo em `AppConfig` e chamando `ollama_service.apply_config()`.
   - Enriquecer `GET /api/health` com: `ollama`, `ollama_host`, `chat_model`, `utility_model`, `effective_utility_model`, `use_separate_utility_model`, `embed_model`, `models`, `chat_model_available`, `embed_model_available` e `rag_mode` (`"vector"` | `"lexical_fallback"`).

4. **Otimizar prompts em PT-BR por cenário e limite de narração:**
   - Em `stream_dm(prompt, *, system_prompt: str | None = None)`, aceitar system prompt específico do cenário (incluindo `medieval`, `cyberpunk`, `grimdark_fantasy`, `grimdark_scifi`, `historico_brasil`).
   - Remover referências genéricas a "D&D" do prompt global de sistema; adaptar terminologia para "RPG de mesa narrativo" para não vazar fantasia medieval em cenários como `cyberpunk` ou `historico_brasil`.
   - Aumentar limite de resposta de `1000` para **`1800` caracteres** (`MAX_DM_CHARS = 1800`, `MAX_DM_WORDS = 300`, `num_predict = 480`).
   - Atualizar `trim_dm_text()` para cortar apenas em fronteira de parágrafo ou frase (`.`, `!`, `?`), preservando integralmente a seção `Escolhas:` quando presente.

5. **Corrigir parser de escolhas para PT-BR (`extract_choices`):**
   - Atualizar regex para reconhecer `Escolhas:`, `Opções:`, `O que você faz:`, `O que faz:`, mantendo apenas fallbacks seguros caso o modelo desvie.
   - Rejeitar placeholders tanto em PT-BR quanto legados em inglês.

6. **Consolidar pós-turno em 1 chamada JSON (`analyze_dm_turn`):**
   - Substituir as duas chamadas sequenciais (`update_world_from_dm_response` + `extract_status_updates`) por uma única função assíncrona `analyze_dm_turn()` que solicita:
     ```json
     {
       "location": "2 a 6 palavras",
       "objective": "4 a 14 palavras",
       "summary": "resumo curto da cena",
       "choices": ["2 a 4 ações jogáveis em PT-BR"],
       "character_updates": [
         {
           "name": "Nome do personagem",
           "xp_gained": 0,
           "currency_gained": 0,
           "hp_change": 0,
           "items_added": [{ "name": "...", "type": "consumable|weapon|armor|utility", "effect": "..." }],
           "items_removed": ["Nome do item"]
         }
       ]
     }
     ```
   - Sempre aplicar fallback determinístico (mantendo `location`/`objective` anteriores e usando `extract_choices(dm_text)` + `character_updates: []`) se o JSON vier malformado.
   - Manter `chat_json()` tentando `format="json"` primeiro, depois extração por regex `\{.*\}`, e só então fallback.

7. **Mensagens de erro e timeout em PT-BR:**
   - Garantir `error_message()` claro para `httpx.ConnectError`, `httpx.TimeoutException` e `404 model not found`, orientando o usuário a iniciar o Ollama ou baixar o modelo pela interface.

## Armadilhas Conhecidas
- `frontend/src/App.tsx` hoje faz comparação estrita `health.models.includes(health.chat_model)` — o backend já deve devolver `chat_model_available` e `embed_model_available` normalizados para `:latest`.
- `ollama_service` atual lê `get_settings()` apenas no `__init__` — mudanças em `AppConfig` exigem método explícito `apply_config()`.
- Não cortar a resposta do DM exatamente no caractere 1000 dentro do loop SSE (`stream_turn` / `stream_action`), pois isso decepa a lista `Escolhas:` antes do parser rodar.

## Checklist de Verificação
- [ ] `AppConfig` persiste alterações de `PUT /api/models/config` e sobrevive a novo carregamento da sessão.
- [ ] `model_is_available("llama3.2", ["llama3.2:latest"])` retorna `True`.
- [ ] `use_separate_utility_model=False` resolve `effective_utility_model == chat_model`.
- [ ] `POST /api/models/pull/stream` emite eventos `pull_progress` e `done` (mockados no teste).
- [ ] `analyze_dm_turn()` executa **1 única chamada** a `chat_json()` para atualizar mundo, escolhas e status.
- [ ] `extract_choices()` extrai opções de uma resposta com `Escolhas:` em PT-BR.
- [ ] Executar:
  ```bash
  .venv/bin/pytest backend/tests/test_ollama_orchestration.py
  .venv/bin/ruff check backend/dndllm26/llm/ backend/dndllm26/core/
  ```
