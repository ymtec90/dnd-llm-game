---
name: local-server-and-verification
description: >-
  Removes all Docker support from the repository, configures native 1-command local server
  execution (Vite /api proxy in dev mode and FastAPI static SPA serving in single-server
  mode), updates .env.example and README.md in PT-BR, and runs the full automated and manual
  verification suite. Use when finalizing infrastructure, removing Docker, configuring local
  startup scripts, updating documentation, or running end-to-end verification.
---

# Local Server and Verification (`local-server-and-verification`)

Implementa a Fase 5 de [`docs/PRD.md`](../../../docs/PRD.md) (requisito `RF-01`, seção 2.2 Descomissionamento do Docker e `RNF-05`/`RNF-06`).

## Escopo e Pré-requisitos
- **Depende de:** `ollama-orchestration`, `lore-packs-and-rag`, `unified-adventure-backend` e `web-ui-redesign`.
- **Regras aplicáveis:** [`AGENTS.md`](../../../AGENTS.md).

## Arquivos-Alvo
- `[DELETE]` `docker-compose.yml`
- `[DELETE]` `backend/Dockerfile`
- `[DELETE]` `frontend/Dockerfile`
- `[MODIFY]` `frontend/vite.config.ts` — adicionar proxy `/api` → `http://127.0.0.1:8765`.
- `[MODIFY]` `backend/dndllm26/main.py` — servir `frontend/dist` com fallback SPA quando o build existir; manter CORS limpo para dev local.
- `[MODIFY]` `scripts/start-dev.ts` — iniciar FastAPI + Vite com proxy `/api` (sem passar `VITE_API_BASE` absoluto), checar se Ollama está acessível e imprimir aviso útil em PT-BR se não estiver.
- `[MODIFY]` `package.json` — scripts claros: `dev`, `build`, `start` (servidor único FastAPI servindo `frontend/dist`).
- `[MODIFY]` `.env.example` — alinhar `OLLAMA_HOST=http://127.0.0.1:11434` e `OLLAMA_UTILITY_MODEL=` (vazio = usa `OLLAMA_CHAT_MODEL`).
- `[MODIFY]` `README.md` — reescrever em PT-BR sem Docker/Nginx/`host.docker.internal`.

## Passo a Passo Técnico

### Etapa 1 — Remover Suporte ao Docker
1. Excluir definitivamente os 3 arquivos de containerização:
   - `docker-compose.yml`
   - `backend/Dockerfile`
   - `frontend/Dockerfile`
2. Garantir que nenhuma configuração nova ou documentação operacional mencione `docker`, `docker-compose`, `nginx` ou `host.docker.internal`.
3. Validar com o comando de auditoria:
   ```bash
   git grep -iE 'docker|nginx|host\.docker\.internal' -- ':!uv.lock' ':!frontend/bun.lock' ':!docs/PRD.md' ':!AGENTS.md' ':!.agents/*'
   ```
   A saída deve ser **vazia** (zero ocorrências).

### Etapa 2 — Configurar Servidor Local Nativo em 1 Comando
1. **Proxy de desenvolvimento (`frontend/vite.config.ts`):**
   - Configurar `server.proxy["/api"] = { target: "http://127.0.0.1:8765", changeOrigin: true }`.
   - Dessa forma o frontend acessa `/api` na mesma origem em dev (suportando SSE sem dor de cabeça com CORS).
2. **Modo servidor único (`backend/dndllm26/main.py`):**
   - Resolver `dist_dir = Path(__file__).resolve().parents[2] / "frontend" / "dist"`.
   - Após registrar `app.include_router(router, prefix="/api")`, se `dist_dir.exists()`:
     - Montar `/assets` via `StaticFiles(directory=dist_dir / "assets")` (se existir).
     - Adicionar rota catch-all `GET /{full_path:path}` servindo arquivos reais existentes dentro de `dist_dir` (evitando path traversal) ou `dist_dir / "index.html"` como fallback SPA, sem interceptar `/api/*`.
   - Em `CORSMiddleware`, manter apenas origens locais de dev (`http://localhost:5173`, `http://127.0.0.1:5173`).
3. **Scripts de inicialização (`scripts/start-dev.ts` e `package.json`):**
   - `bun run dev`: sincroniza `.venv` via `uv sync --extra dev`, instala deps frontend com `bun install`, verifica `http://127.0.0.1:11434/api/tags` (exibindo dica amigável se Ollama estiver offline, sem abortar), sobe backend em `127.0.0.1:8765` e Vite em `127.0.0.1:5173`.
   - `bun run build`: executa `bun run --cwd frontend build`.
   - `bun run start`: inicia diretamente o servidor único FastAPI (`.venv/bin/python -m dndllm26.main`) servindo API + `frontend/dist` em `http://127.0.0.1:8765` (criando/instruindo build se `frontend/dist` não existir).
   - Em `backend/dndllm26/main.py`, suportar execução com e sem `reload` via variável de ambiente (ex: `API_RELOAD=true` em dev, `false` em `start`).
4. **Configuração de exemplo (`.env.example`):**
   - Definir:
     ```env
     APP_NAME=DNDLLM26
     DATABASE_URL=sqlite:///data/dndllm26.db
     DATA_DIR=data
     UPLOAD_DIR=data/uploads
     LANCEDB_DIR=data/lancedb
     OLLAMA_HOST=http://127.0.0.1:11434
     OLLAMA_CHAT_MODEL=llama3.2:3b
     OLLAMA_UTILITY_MODEL=
     OLLAMA_EMBED_MODEL=nomic-embed-text
     API_HOST=127.0.0.1
     API_PORT=8765
     FRONTEND_PORT=5173
     ```

### Etapa 3 — Atualizar Documentação de Portfólio (`README.md`)
Reescrever `README.md` em PT-BR destacando:
- Visão geral do projeto, principais recursos e os 5 cenários pré-definidos (**Medieval**, **Cyberpunk**, **Grimdark Fantasy**, **Grimdark Sci-Fi** e **Brasil Colonial**).
- Pré-requisitos locais (`Python 3.11+`, `Bun`, `Ollama`).
- **Como executar (100% local nativo, sem Docker):**
  - Modo Desenvolvimento: `bun run dev` (`http://localhost:5173`)
  - Modo Servidor Único: `bun run build && bun run start` (`http://127.0.0.1:8765`)
- Nota sobre banco legado: se existir `data/dndllm26.db` de versão anterior, apagá-lo para inicializar o schema unificado `Adventure`.
- Nota sobre `nomic-embed-text` opcional (RAG vetorial vs. fallback léxico automático e botão 1-clique na UI).
- Arquitetura atualizada (diagrama Mermaid) e comandos de teste.

### Etapa 4 — Runbook Completo de Verificação
1. **Verificações automatizadas:**
   ```bash
   .venv/bin/pytest backend/tests/
   .venv/bin/ruff check backend/
   bun run --cwd frontend build
   cd frontend && bun x vitest run
   git grep -iE 'docker|nginx|host\.docker\.internal' -- ':!uv.lock' ':!frontend/bun.lock' ':!docs/PRD.md' ':!AGENTS.md' ':!.agents/*'
   ```
2. **Smoke test do servidor único (sem Ollama e com Ollama):**
   - Subir `bun run build && bun run start`.
   - Validar `GET http://127.0.0.1:8765/` retorna `index.html` (HTTP 200).
   - Validar `GET http://127.0.0.1:8765/api/health` e `GET http://127.0.0.1:8765/api/scenarios` retornam JSON válido com os 5 cenários.
3. **Checklist manual com Ollama local:**
   - Abrir Hub de Aventuras, verificar indicador do Ollama e trocar modelo pela UI.
   - Iniciar aventura Quick-Start em `medieval`, `cyberpunk` e `grimdark_fantasy` e validar troca de tema visual (`data-theme`).
   - Testar turno com rolagem d20 (`sucesso`/`falha`), verificar ausência de truncamento em `Escolhas:`, confirmar atualização de HP/XP/moeda temática/inventário em 1 chamada pós-turno e usar item consumível.
   - Criar checkpoint, retomar save, testar upload de `.txt`/`.pdf` e validar fallback léxico com `nomic-embed-text` ausente (verificando aviso `rag_notice` e botão de pull 1-clique).

## Armadilhas Conhecidas
- No catch-all SPA do FastAPI, nunca sombrear rotas `/api/...` — retornar HTTP 404 JSON real para endpoints de API inexistentes.
- Garantir que `scripts/start-dev.ts` encerre ambos os processos filhos (`api` e `web`) em `SIGINT`/`SIGTERM` sem deixar portas presas.
- Não usar `host.docker.internal` em nenhum arquivo após esta fase — sempre `127.0.0.1:11434`.

## Checklist de Verificação
- [ ] `docker-compose.yml`, `backend/Dockerfile` e `frontend/Dockerfile` removidos do repositório.
- [ ] `git grep` anti-Docker retorna zero resultados nos arquivos operacionais.
- [ ] `bun run dev` sobe API + Vite com proxy `/api` funcional.
- [ ] `bun run build && bun run start` serve frontend e `/api` na mesma porta `127.0.0.1:8765`.
- [ ] `README.md` e `.env.example` atualizados em PT-BR sem referências a Docker.
- [ ] `pytest`, `ruff check`, `tsc && vite build` e `vitest run` todos verdes.
