---
name: unified-adventure-backend
description: >-
  Refactors the backend domain from duplicated Campaign/GameSession models into a unified
  Adventure architecture with normalized structured inventory, isolated PendingRoll per
  adventure, checkpoint cloning, themed AI companions, PT-BR dice outcomes, and REST/SSE
  endpoints. Use when refactoring database models, game services, routes, or backend tests.
---

# Unified Adventure Backend (`unified-adventure-backend`)

Implementa a Fase 3 de [`docs/PRD.md`](../../../docs/PRD.md) (requisitos `RF-04`, `RF-05`, `RF-06`, `RF-07`, `RF-08` e `RNF-03`/`RNF-05`).

## Escopo e Pré-requisitos
- **Depende de:** `ollama-orchestration` e `lore-packs-and-rag`.
- **Desbloqueia:** `web-ui-redesign` e `local-server-and-verification`.
- **Regras aplicáveis:** [`AGENTS.md`](../../../AGENTS.md) e [`backend/AGENTS.md`](../../../backend/AGENTS.md).

## Arquivos-Alvo
- `[MODIFY]` `backend/dndllm26/db/models.py` — substituir `Campaign`, `Character`, `Turn`, `WorldState`, `CampaignLore`, `GameSession`, `CharacterStatus`, `CampaignMessage` pelo schema unificado `Adventure`, `AdventureCharacter`, `AdventureMessage`, `AdventureLore`, `AdventureEvent`, mantendo `Hero`, `LoreDocument`, `AppConfig`, e migrando `PendingRoll`/`DiceRoll` para `adventure_id`.
- `[MODIFY]` `backend/dndllm26/game/dice.py` — alterar `outcome_for()` para retornar `"sucesso"`, `"falha"` e `"rolado"`.
- `[MODIFY]` `backend/dndllm26/game/service.py` — `normalize_inventory()`, CRUD e checkpoint de aventuras, introdução automática via Ollama com fallback no `opening_hook`, companheiros IA temáticos, `decide_roll()` PT-BR, aplicação de `analyze_dm_turn()`, Level Up e seed de herói PT-BR.
- `[MODIFY]` `backend/dndllm26/api/routes.py` — expor contratos REST/SSE `/api/adventures/*`, `/api/heroes/*`, `/api/lore/*`, `/api/scenarios/*`, `/api/models/*`, `/api/health`.
- `[MODIFY]`/`[NEW]` `backend/tests/` — atualizar e consolidar testes (`test_dice.py`, `test_inventory.py`, `test_adventures.py`, `test_save_load.py`, `test_llm_integration.py`, `test_upload.py`) para o novo domínio unificado sem depender de Ollama ativo.

## Passo a Passo Técnico

1. **Definir o schema unificado em `backend/dndllm26/db/models.py`:**
   - Implementar exatamente as tabelas especificadas na seção 7.2 de `docs/PRD.md`:
     - `AppConfig`, `Adventure`, `AdventureCharacter`, `AdventureMessage`, `PendingRoll` (FK `adventure_id`), `DiceRoll` (FK `adventure_id`), `AdventureEvent` (FK `adventure_id`), `Hero`, `LoreDocument`, `AdventureLore`.
   - Em `Adventure`, incluir `scenario_id`, `currency_label`, `parent_adventure_id: int | None = None`, `current_location`, `active_objective`, `scene_summary`, `choices_json`.
   - Em `AdventureCharacter`, incluir `hp`, `max_hp`, `level`, `xp`, `currency`, `inventory_json`.
   - `AdventureMessage.speaker` usa `"System" | "DM" | "Player" | "Roll"`.

2. **Implementar normalização defensiva de inventário (`normalize_inventory`):**
   - Criar em `service.py` função `normalize_inventory(raw: Any) -> list[dict[str, str]]`:
     - Aceita `list[dict]`, `list[str]`, string JSON ou `None`.
     - Converte qualquer string simples (ex: `"tocha"`) em `{"id": uuid8, "name": "tocha", "type": "utility", "effect": "Item de utilidade"}` (inferindo `"consumable"` se contiver `"poção"`, `"tônico"`, `"kit"`, `"estimulante"`, `"infusão"` ou `"cura"`).
     - Garante sempre `id` não vazio, `name`, `type` válido (`consumable | weapon | armor | utility`) e `effect`.
   - Aplicar `normalize_inventory()` em `POST /api/heroes`, `PATCH /api/heroes/{id}`, clonagem de herói para `AdventureCharacter`, Quick-Start, `analyze_dm_turn()` e `use_adventure_item()`.

3. **Atualizar `dice.py` para PT-BR exclusivo:**
   - `outcome_for(total: int, dc: int | None) -> str` deve retornar:
     - `"rolado"` quando `dc is None`
     - `"sucesso"` quando `total >= dc`
     - `"falha"` quando `total < dc`
   - Mensagens de validação (`ValueError`) de `normalize_formula()` e `roll_formula()` em PT-BR.

4. **Implementar ciclo de vida completo de `Adventure`:**
   - `create_adventure(session, payload)`:
     - Resolve cenário em `SCENARIOS` (ou permite cenário customizado usando defaults de `medieval`).
     - Cria `Adventure` com `currency_label` do cenário.
     - Se `quick_start=True` e `hero_ids` vazio, instancia `quick_start_hero` do cenário.
     - Clona heróis selecionados em `AdventureCharacter` (com `hp=10`, `max_hp=10`, `level=1`, `xp=0`, `currency=15`, inventário normalizado).
     - Gera `ai_companions_count` (0–3) usando `names_pool`, `ancestries_pool`, `archetypes` e `starter_items` do cenário.
     - Vincula documentos em `AdventureLore`.
     - Gera introdução via Ollama (`generate_adventure_intro`), salvando `AdventureMessage(speaker="DM")` e atualizando estado/escolhas via `analyze_dm_turn()` (ou usando `opening_hook` do cenário em caso de falha).
   - `create_checkpoint(session, adventure_id, name=None)`:
     - Clona `Adventure` (com `parent_adventure_id=adventure_id`), todos `AdventureCharacter`, `AdventureMessage` e `AdventureLore`. Não clona `PendingRoll` antigo resolvido.
   - `delete_adventure(session, adventure_id)`:
     - Remove em cascata `AdventureCharacter`, `AdventureMessage`, `PendingRoll`, `DiceRoll`, `AdventureEvent`, `AdventureLore` e `Adventure`.

5. **Implementar endpoints REST e SSE de gameplay (`/api/adventures/*`):**
   - `GET /api/adventures`, `POST /api/adventures`, `GET /api/adventures/{id}`, `PATCH /api/adventures/{id}`, `DELETE /api/adventures/{id}`, `POST /api/adventures/{id}/checkpoint`.
   - `POST /api/adventures/{id}/actions/stream`:
     - Bloqueia com HTTP 409 em PT-BR se houver `PendingRoll` pendente **para esta `adventure_id`**.
     - Executa `decide_roll()`; se precisar de dado, cria `PendingRoll` e emite `roll_required` + `done`.
     - Caso contrário, busca lore com `rag_store.search_with_mode()` (se `mode == "lexical_fallback"`, emite evento `rag_notice`), executa `stream_dm()` com `tone_prompt` do cenário, emite `narration_delta`, salva mensagem do DM com `trim_dm_text()`, chama `analyze_dm_turn()` (1 única chamada JSON), aplica HP/XP/Level Up/moeda/itens e emite `choices_updated`, `status_updates` (se houver mudanças) e `done`.
   - `POST /api/adventures/{id}/rolls/{pending_roll_id}/resolve/stream`:
     - Executa o dado, salva `DiceRoll` (com `outcome` PT-BR) e `AdventureMessage(speaker="Roll")`, emite `roll_result`, busca RAG (emitindo `rag_notice` se necessário), faz streaming da narração, executa `analyze_dm_turn()` e emite `choices_updated`, `status_updates`, `done`.
   - `POST /api/adventures/{id}/items/use`:
     - Localiza item por `id` no inventário normalizado, remove do inventário, aplica cura de HP (parseando dígitos quando efeito mencionar `"hp"` ou `"cura"`), grava mensagem de `System` em PT-BR e retorna personagem atualizado.

6. **Seed inicial de Heróis em PT-BR:**
   - Substituir `Mira Voss` (`Human`, `Rogue`, `["shortbow", ...]`) por um herói inicial em PT-BR com inventário estruturado (ex: *Alaric Montemor — Humano Patrulheiro*).

7. **Atualizar a suíte de testes (`backend/tests/`):**
   - Garantir fixture compartilhada usando SQLite em arquivo temporário (ou in-memory `StaticPool`) para nunca poluir `data/dndllm26.db`.
   - Cobrir: criação Quick-Start, isolamento de `PendingRoll` entre 2 aventuras simultâneas, normalização de inventário legado (`string[]` → objetos), uso de consumível, Level Up, checkpoint/clone, cascade delete, companheiros IA temáticos e streaming SSE com `rag_notice` e `choices_updated`.

## Armadilhas Conhecidas
- No código antigo, `use_session_item` quebrava se o item não fosse `dict` (inventário clonado como `string[]`) e `PendingRoll` vazava entre sessões da mesma campanha. Ambos são eliminados pela unificação + `normalize_inventory()`.
- Ao abrir `Session(engine)` dentro de um generator `StreamingResponse`, usar uma nova sessão de escrita (`with Session(engine) as write_session:`), pois a sessão injetada por `Depends(get_session)` pode já estar fechada durante o streaming.
- Caso o usuário já tenha um `data/dndllm26.db` legado localmente, registrar no `README.md` (na Fase 5) a instrução simples de remover o arquivo antigo caso queira recriar o banco limpo no novo schema.

## Checklist de Verificação
- [ ] Não restam referências operacionais a `Campaign`, `GameSession`, `CharacterStatus` ou `CampaignMessage` nas rotas ativas.
- [ ] `POST /api/adventures` com `quick_start=true` cria aventura jogável com HP/XP/moeda/inventário estruturado desde o turno 1.
- [ ] `PendingRoll` em uma aventura não bloqueia ações em outra aventura.
- [ ] `outcome_for()` retorna apenas `"sucesso"`, `"falha"` ou `"rolado"`.
- [ ] Checkpoint clona mensagens, personagens, inventário e lore vinculados corretamente.
- [ ] `DELETE /api/adventures/{id}` remove todos os registros filhos sem erro de FK.
- [ ] Executar:
  ```bash
  .venv/bin/pytest backend/tests/
  .venv/bin/ruff check backend/
  ```
