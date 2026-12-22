---
name: lore-packs-and-rag
description: >-
  Authors and registers the 5 git-versioned scenario lore packs (medieval, cyberpunk,
  grimdark_fantasy, grimdark_scifi, historico_brasil), exposes /api/scenarios endpoints,
  and upgrades LanceDB RAG with automatic local lexical fallback when nomic-embed-text
  is unavailable. Use when modifying scenarios, lore packs, RAG indexing, or document search.
---

# Lore Packs and RAG (`lore-packs-and-rag`)

Implementa a Fase 2 de [`docs/PRD.md`](../../../docs/PRD.md) (requisitos `RF-03`, `RF-08` parte de lore e `RF-09`).

## Escopo e Pré-requisitos
- **Depende de:** `ollama-orchestration` (para verificar disponibilidade de `embed_model` e `rag_mode`).
- **Desbloqueia:** `unified-adventure-backend` e `web-ui-redesign`.
- **Regras aplicáveis:** [`AGENTS.md`](../../../AGENTS.md) e [`backend/AGENTS.md`](../../../backend/AGENTS.md).

## Arquivos-Alvo
- `[NEW]` `backend/dndllm26/rag/lore_packs/medieval/lore.txt`
- `[NEW]` `backend/dndllm26/rag/lore_packs/cyberpunk/lore.txt`
- `[NEW]` `backend/dndllm26/rag/lore_packs/grimdark_fantasy/lore.txt`
- `[NEW]` `backend/dndllm26/rag/lore_packs/grimdark_scifi/lore.txt`
- `[NEW]` `backend/dndllm26/rag/lore_packs/historico_brasil/lore.txt`
- `[MODIFY]` `backend/dndllm26/rag/lore_manager.py` — registro completo dos 5 cenários, metadados temáticos, heróis Quick-Start e leitura via `Path(__file__).parent / "lore_packs"`.
- `[MODIFY]` `backend/dndllm26/rag/store.py` — suporte a `scenario_id` (além de compatibilidade limpa), método `search_with_mode()` e fallback léxico local sem embeddings.
- `[MODIFY]` `backend/dndllm26/api/routes.py` — endpoints `GET /api/scenarios`, `GET /api/scenarios/{scenario_id}` e `DELETE /api/lore/{id}` (mais status `lexical_only` em uploads quando não houver embed model).
- `[NEW]` `backend/tests/test_lore_packs_and_rag.py` — testes dos 5 cenários, isolamento RAG e fallback léxico sem Ollama.

## Passo a Passo Técnico

1. **Criar os 5 Lore Packs versionados no git (PT-BR):**
   - Armazenar **dentro do pacote Python** em `backend/dndllm26/rag/lore_packs/<scenario_id>/lore.txt` (nunca em `data/`, que está no `.gitignore`).
   - Cada arquivo deve conter 400–900 palavras organizadas em seções claras (Mundo e História, Facções, Locais-chave, Ameaças/Conflitos, Atmosfera e Ganchos) para render bons chunks tanto em busca vetorial quanto em busca léxica:
     - `medieval`: *As Fronteiras de Valdris* — reinos fronteiriços, ruínas seladas, guildas, magias arcanas, dragões e monstros clássicos.
     - `cyberpunk`: *Neo-Veridian 2099* — megacorporações, chuva ácida, néon, netrunning, implantes cibernéticos, mercado negro e gangues cromadas.
     - `grimdark_fantasy`: *Cinzas da Coroa Quebrada* — mundo brutal pós-cisma, inquisição corrupta, pestes, mercenários morais cinzentos e cultos antigos.
     - `grimdark_scifi`: *Aegis-9: Deriva no Vazio* — nave-arca degradada em 4192, IAs rebeldes, escassez de oxigênio, radiação e ciborgues corrompidos.
     - `historico_brasil`: *Vila Rica 1789* — Ouro Preto colonial, Inconfidência Mineira, derrama, dragões portugueses da rainha, boticas e conspirações políticas.

2. **Expandir o registro `SCENARIOS` em `lore_manager.py`:**
   - Ordem canônica: destaques primeiro (`featured: True`): `medieval`, `cyberpunk`, `grimdark_fantasy`; extras (`featured: False`): `grimdark_scifi`, `historico_brasil`.
   - Campos obrigatórios por cenário:
     - `id`, `featured`, `name`, `subtitle`, `description`, `theme` (mesmo valor do `id`).
     - `currency_label`: `PO` (`medieval`), `Créditos (₡)` (`cyberpunk`), `Coroas de Ferro` (`grimdark_fantasy`), `Créditos de Bordo` (`grimdark_scifi`), `Réis` (`historico_brasil`).
     - `archetypes`: lista de 5–7 classes/arquétipos em PT-BR compatíveis com o cenário.
     - `names_pool` e `ancestries_pool`: pools em PT-BR usados na geração de companheiros IA.
     - `starter_items`: lista de objetos `{id, name, type, effect}` (mínimo 1 `consumable` com efeito de cura em HP + 1 `weapon` + 1 `utility`).
     - `quick_start_hero`: `{name, ancestry, character_class, backstory, inventory}` (pronto para criar aventura em 1 clique).
     - `tone_prompt`: prompt de sistema rico em PT-BR com regras de vocabulário e proibições (ex: sem magia em `historico_brasil`, sem espadas medievais em `cyberpunk`).
     - `opening_hook`: gancho narrativo curto usado caso a geração inicial precise de fallback.
   - Resolver diretório base sempre via `LORE_PACKS_DIR = Path(__file__).resolve().parent / "lore_packs"` (independente do diretório de trabalho `cwd`).

3. **Implementar RAG híbrido com fallback léxico em `store.py`:**
   - Atualizar schema da tabela LanceDB (`lore_chunks`) para segmentar por `scenario_id` (ou manter coluna `lore_pack` mapeada consistentemente) e `document_id`.
   - Criar helper de busca léxica local `lexical_search(query, chunks, limit)`:
     - Normalizar acentos (`unicodedata.normalize("NFKD", ...)`), lowercase e remover stopwords PT-BR comuns.
     - Pontuar chunks por sobreposição de tokens, frequência ponderada e presença de bigramas/termos raros.
     - Fonte dos chunks no fallback: arquivos em `lore_packs/<scenario_id>/*.txt` (para cenários) e textos extraídos dos `LoreDocument` vinculados (`settings.upload_dir`).
   - Expor `async def search_with_mode(query, limit=4, document_ids=None, scenario_id=None) -> tuple[list[dict], str]`:
     - Se o modelo de embeddings estiver disponível e retornar vetor, busca no LanceDB e retorna `(resultados, "vector")`.
     - Se não houver tabela indexada, `embed()` lançar exceção, ou o modelo não estiver instalado, **executa fallback léxico** e retorna `(resultados, "lexical_fallback")`.
   - Adicionar `delete_document_chunks(document_id: int)` para suportar `DELETE /api/lore/{id}`.
   - Em `index_document()`, se o Ollama não possuir o modelo de embeddings, retornar status sinalizando modo `lexical_only` (sem derrubar o upload).

4. **Atualizar endpoints REST em `routes.py`:**
   - `GET /api/scenarios` — retorna metadados públicos dos 5 cenários (destaques primeiro).
   - `GET /api/scenarios/{scenario_id}` — retorna cenário completo ou HTTP 404 em PT-BR.
   - `DELETE /api/lore/{id}` — remove registro no SQLite, arquivo físico em `settings.upload_dir` e vetores no LanceDB.
   - Reprocessar documentos `lexical_only` quando o usuário acionar `POST /api/lore/refresh-index` após baixar `nomic-embed-text`.

## Armadilhas Conhecidas
- O código antigo usa `Path("data/lore") / lore_pack_id` — isso falha tanto em clone limpo quanto quando o processo é iniciado fora da raiz do repo. Usar `Path(__file__).resolve().parent / "lore_packs"`.
- Não quebrar a busca quando o LanceDB ainda não tiver tabela criada ou quando `embed()` falhar com `model 'nomic-embed-text' not found`.
- Garantir que `DELETE /api/lore/{id}` proteja contra path traversal (usar apenas `Path(record.filename).name` dentro de `settings.upload_dir`).
- Assegurar que `starter_items` e `quick_start_hero.inventory` já nasçam no formato estruturado `{id, name, type, effect}`.

## Checklist de Verificação
- [ ] Todos os 5 arquivos `lore.txt` existem dentro de `backend/dndllm26/rag/lore_packs/` e serão rastreados pelo git (não estão em `data/`).
- [ ] `GET /api/scenarios` retorna os 5 cenários com `medieval`, `cyberpunk` e `grimdark_fantasy` marcados como `featured: true`.
- [ ] Busca por "Neo-Veridian" ou "netrunner" em `cyberpunk` retorna apenas conteúdo cyberpunk (isolamento entre cenários).
- [ ] Quando `ollama_service.embed` lança erro, `search_with_mode()` retorna resultados relevantes e `mode == "lexical_fallback"`.
- [ ] Upload `.png` retorna HTTP 400 em PT-BR; upload `.pdf`/`.txt` aceita e `DELETE /api/lore/{id}` limpa disco + banco.
- [ ] Executar:
  ```bash
  .venv/bin/pytest backend/tests/test_lore_packs_and_rag.py
  .venv/bin/ruff check backend/dndllm26/rag/
  ```
