# AGENTS.md — `dnd-llm-game` (`dndllm26`)

Guia raiz de regras e arquitetura do repositório. A especificação completa de produto, contratos REST/SSE, modelo de dados e critérios de aceite vive em [`docs/PRD.md`](docs/PRD.md).

## Stack Técnica
- **Backend:** Python 3.11+, FastAPI, SQLModel/SQLAlchemy (SQLite), LanceDB, `pypdf`, `ollama`, `uv`.
- **Frontend:** React 19, Vite 8, TypeScript 6, Bun, `lucide-react`, CSS modular com variáveis de tema.
- **IA Local:** Ollama rodando nativamente em `http://127.0.0.1:11434` (`nomic-embed-text` opcional para RAG vetorial).

## Regras Globais Invioláveis
1. **Idioma PT-BR exclusivo:** interface, prompts de sistema, seeds iniciais, nomes/arquétipos de cenários, mensagens de erro, resultados de dados (`sucesso`, `falha`, `rolado`) e parsers de escolhas (`Escolhas:`) devem ser exclusivamente em Português do Brasil. Não introduzir strings ou regex apenas em inglês.
2. **Execução estritamente local nativa (`localhost`):** **proibido reintroduzir Docker**, `Dockerfile`, `docker-compose.yml`, Nginx ou referências operacionais a `host.docker.internal`. A aplicação roda em modo dev via proxy `/api` no Vite ou em servidor único FastAPI servindo `frontend/dist`.
3. **Preservação completa das funcionalidades:** manter upload de PDF/TXT + LanceDB RAG (com fallback léxico quando `nomic-embed-text` estiver ausente), CRUD de Heróis, Companheiros de IA (0–3), testes de dados d20, HP/XP/Level Up, moeda temática e inventário estruturado.
4. **Domínio unificado `Adventure`:** não recriar a dualidade legada `Campaign` vs. `GameSession`. Toda partida é uma `Adventure` com auto-save contínuo e suporte a checkpoint/ramificação.
5. **Catálogo de 5 cenários versionados no git:** destaques `medieval`, `cyberpunk` e `grimdark_fantasy`; extras `grimdark_scifi` e `historico_brasil`. Lore packs ficam em `backend/dndllm26/rag/lore_packs/` (nunca em `data/`, que está no `.gitignore`).
6. **Escopo mínimo e rastreabilidade:** siga as regras específicas de [`backend/AGENTS.md`](backend/AGENTS.md) e [`frontend/AGENTS.md`](frontend/AGENTS.md) ao editar cada camada.

## Mapa de Workspace Skills e Ordem de Execução
Execute a refatoração seguindo esta sequência de dependências:

1. [`ollama-orchestration`](.agents/skills/ollama-orchestration/SKILL.md) — `AppConfig`, endpoints `/api/models/*` + pull SSE, matching de tags `:latest`, `utility_model == chat_model` por padrão, `analyze_dm_turn` consolidado, prompts e parser PT-BR.
2. [`lore-packs-and-rag`](.agents/skills/lore-packs-and-rag/SKILL.md) — 5 Lore Packs versionados, catálogo `/api/scenarios`, LanceDB segmentado e fallback léxico automático.
3. [`unified-adventure-backend`](.agents/skills/unified-adventure-backend/SKILL.md) — schema `Adventure`, `normalize_inventory()`, `PendingRoll` por aventura, rotas `/api/adventures/*`, companheiros IA temáticos e testes `pytest`.
4. [`web-ui-redesign`](.agents/skills/web-ui-redesign/SKILL.md) — decomposição de `App.tsx`, 2 telas (Hub + Mesa de Jogo em abas), painel/pull Ollama, 5 temas `data-theme` e testes Vitest.
5. [`local-server-and-verification`](.agents/skills/local-server-and-verification/SKILL.md) — remoção definitiva dos arquivos Docker, proxy Vite + static mount SPA no FastAPI, `scripts/start-dev.ts`, `README.md` e verificação ponta a ponta.

## Comandos Oficiais de Verificação
```bash
# Backend
.venv/bin/pytest backend/tests/
.venv/bin/ruff check backend/

# Frontend
bun run --cwd frontend build
cd frontend && bun x vitest run

# Auditoria anti-Docker (após Fase 5)
git grep -iE 'docker|nginx|host\.docker\.internal' -- ':!uv.lock' ':!frontend/bun.lock' ':!docs/PRD.md' ':!AGENTS.md' ':!.agents/*'
```
