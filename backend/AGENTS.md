# backend/AGENTS.md — Regras do Backend FastAPI (`dndllm26`)

Complementa o [`AGENTS.md`](../AGENTS.md) raiz e implementa os requisitos de [`docs/PRD.md`](../docs/PRD.md) (seções 4, 6, 7, 8 e 9).

## Estrutura do Pacote `backend/dndllm26/`
- `core/`: configuração base (`settings.py`, defaults locais `http://127.0.0.1:11434`).
- `db/`: `session.py` e `models.py` (SQLModel/SQLite).
- `llm/`: `ollama_client.py` (cliente assíncrono, matching de tags, streaming, pull SSE, `AppConfig`).
- `rag/`: `store.py` (LanceDB + fallback léxico), `lore_manager.py` (registro dos 5 cenários) e `lore_packs/<scenario_id>/` (textos versionados no git).
- `game/`: `dice.py` (fórmulas d20 e resultados PT-BR) e `service.py` (serviços de aventura, prompts, parser, normalização de inventário e companheiros IA).
- `api/`: `routes.py` (ou submódulos coesos) com contratos REST/SSE.
- `main.py`: criação do app FastAPI e mount opcional de `frontend/dist` com fallback SPA.

## Convenções Obrigatórias
1. **Domínio unificado `Adventure`:**
   - Entidades canônicas: `AppConfig`, `Adventure`, `AdventureCharacter`, `AdventureMessage`, `PendingRoll`, `DiceRoll`, `AdventureEvent`, `Hero`, `LoreDocument`, `AdventureLore`.
   - `PendingRoll` e `DiceRoll` devem sempre referenciar `adventure_id` (evitando colisão entre saves).
   - Exclusão de aventura (`DELETE /api/adventures/{id}`) deve remover registros dependentes em cascata.
2. **Inventário estruturado (invariante crítica):**
   - Sempre armazenar e retornar itens como `list[{"id": str, "name": str, "type": "consumable"|"weapon"|"armor"|"utility", "effect": str}]`.
   - Passar qualquer entrada externa ou legada (incluindo `string[]`) pelo helper `normalize_inventory()` antes de persistir em `Hero` ou `AdventureCharacter`.
3. **Orquestração Ollama:**
   - Ler sempre a configuração ativa via `AppConfig` no SQLite (com fallback para `.env`), permitindo troca em runtime via `PUT /api/models/config`.
   - Normalizar tags de modelo (`llama3.2` ↔ `llama3.2:latest`) antes de comparar disponibilidade.
   - Manter `utility_model == chat_model` por padrão (`use_separate_utility_model=False`) para evitar swap de VRAM.
   - Consolidar o pós-turno (`location`, `objective`, `summary`, `choices`, `character_updates`) em **1 única chamada JSON** (`analyze_dm_turn`), sempre com fallback determinístico caso o JSON venha inválido.
   - Nunca vazar instruções de "D&D" medieval em cenários não-medievais (`cyberpunk`, `grimdark_scifi`, `historico_brasil`).
4. **Lore Packs e RAG:**
   - Nunca armazenar arquivos base de cenário em `data/` (ignorado pelo git). Usar exclusivamente `backend/dndllm26/rag/lore_packs/<id>/`.
   - Se `nomic-embed-text` não estiver disponível ou `embed()` falhar, degradar automaticamente para busca léxica local e sinalizar `rag_mode = "lexical_fallback"` (sem lançar exceção não tratada).
   - Rejeitar uploads que não sejam `.pdf` ou `.txt` com HTTP 400 em PT-BR.
5. **Idioma e dados:**
   - `outcome_for()` e `DiceRoll.outcome` usam exclusivamente `"sucesso"`, `"falha"` e `"rolado"`.
   - Seed inicial de heróis e companheiros IA exclusivamente em PT-BR.
   - Regex de extração de escolhas deve priorizar `Escolhas:` e variações em PT-BR (`Opções:`, `O que você faz:`).
6. **Testes isolados:**
   - Todos os testes em `backend/tests/` devem usar SQLite isolado (tmp/memória) e mocks de `ollama_service` — **nenhum teste pode exigir Ollama em execução** para passar.
