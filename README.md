# DNDLLM26 — Mestre de RPG Local com Ollama

Aplicação Web 100% em Português do Brasil para mestrar aventuras de RPG de mesa com IA local via **Ollama**, execução nativa em `localhost` (sem contêineres) e interface moderna em 2 telas (**Hub de Aventuras** e **Mesa de Jogo**).

---

## Principais Recursos

- **Execução local nativa em 1 comando:** modo desenvolvimento com proxy `/api` no Vite ou modo servidor único FastAPI servindo a interface compilada (`frontend/dist`).
- **Hub de Aventuras com 5 cenários pré-definidos:** 3 mundos em destaque (**Medieval**, **Cyberpunk** e **Grimdark Fantasy**) e 2 mundos extras (**Grimdark Sci-Fi** e **Brasil Colonial**), com modo **Início Rápido** (1 clique) e **Assistente de Criação**.
- **5 temas visuais adaptativos (`data-theme`):** paleta, contraste e atmosfera se ajustam automaticamente ao cenário pré-visualizado ou jogado.
- **Gestão dinâmica do Ollama na Web UI:** status de conexão, troca de modelo de chat e embeddings, toggle opcional para modelo utilitário separado e download (pull SSE) com barra de progresso em tempo real — incluindo botão de 1 clique para baixar `nomic-embed-text`.
- **Domínio unificado `Adventure`:** auto-save contínuo, **Checkpoints** (clonagem/ramificação de saves), renomear e excluir partidas.
- **Mesa de Jogo completa:** streaming SSE em tempo real, destaque visual para falas `[Companheiro]: ...`, árbitro de dados **d20** (`sucesso`, `falha`, `rolado`), painel lateral em 3 abas (**Grupo & Inventário**, **Mundo & Lore**, **Linha do Tempo**), HP/XP/Level Up, moeda temática e uso de itens consumíveis.
- **Companheiros de IA (0–3):** aliados gerados conforme os arquétipos, nomes e itens iniciais de cada cenário.
- **Biblioteca de Heróis e Lore (PDF/TXT) com RAG:** indexação segmentada no **LanceDB** com **fallback textual local automático** quando `nomic-embed-text` não estiver instalado.

---

## Catálogo de 5 Cenários Pré-Definidos

Todos os pacotes de lore ficam versionados no repositório em `backend/dndllm26/rag/lore_packs/`.

| ID | Destaque | Título | Estilo | Moeda |
| :--- | :---: | :--- | :--- | :--- |
| `medieval` | Sim | **As Fronteiras de Valdris** | Fantasia Medieval Clássica | PO |
| `cyberpunk` | Sim | **Neo-Veridian 2099** | Distopia Cyberpunk Neon | Créditos (₡) |
| `grimdark_fantasy` | Sim | **Cinzas da Coroa Quebrada** | Grimdark Fantasy | Coroas de Ferro |
| `grimdark_scifi` | Extra | **Aegis-9: Deriva no Vazio** | Grimdark Sci-Fi | Créditos de Bordo |
| `historico_brasil` | Extra | **Vila Rica 1789** | Brasil Colonial | Réis |

---

## Arquitetura Local

```mermaid
flowchart LR
    Browser["Navegador (React 19 + 5 Temas)"] --> DevProxy["Vite Dev Server (:5173, proxy /api)"]
    Browser --> Single["FastAPI Servidor Único (:8765)"]
    DevProxy --> Single
    Single --> DB["SQLite (SQLModel)"]
    Single --> RAG["LanceDB Vetorial / Fallback Léxico"]
    Single --> Ollama["Ollama Local (127.0.0.1:11434)"]
```

- **Backend:** Python 3.11+, FastAPI, SQLModel/SQLAlchemy (SQLite), LanceDB, `pypdf`, `ollama`, `uv`.
- **Frontend:** React 19, Vite 8, TypeScript 6, Bun, `lucide-react`, CSS modular com variáveis de tema.
- **IA Local:** Ollama nativo em `http://127.0.0.1:11434`.

---

## Pré-requisitos

1. **Python 3.11+** (o `uv` é usado automaticamente para criar e sincronizar `.venv/`).
2. **Bun** ([bun.sh](https://bun.sh)).
3. **Ollama** ([ollama.com](https://ollama.com)) instalado e em execução na máquina local:
   ```bash
   ollama serve
   ollama pull llama3.2:3b
   ```

> **Sobre `nomic-embed-text` (opcional):** se você tiver `nomic-embed-text` baixado, o RAG usa busca vetorial no LanceDB. Sem ele, o sistema ativa **busca textual local automática** e exibe um aviso com botão de 1 clique na interface para baixar o modelo quando desejar.

---

## Como Executar (100% Local Nativo)

Clone o repositório e acesse a pasta:

```bash
git clone https://github.com/ymtec90/dnd-llm-game.git
cd dnd-llm-game
```

Opcionalmente copie `.env.example` para `.env` para customizar portas ou modelos padrão:

```bash
cp .env.example .env
```

### Modo 1 — Desenvolvimento (`bun run dev`)

Sincroniza `.venv` e `frontend/node_modules`, verifica o Ollama, sobe o FastAPI com reload em `http://127.0.0.1:8765` e inicia o Vite com proxy `/api` em `http://localhost:5173`:

```bash
bun run dev
```

### Modo 2 — Servidor Único (`bun run build && bun run start`)

Compila a interface React em `frontend/dist` e inicia um único processo FastAPI servindo a aplicação e a API em `http://127.0.0.1:8765`:

```bash
bun run build && bun run start
```

> **Migração de banco legado:** se você já possuía um arquivo `data/dndllm26.db` de uma versão anterior do repositório, apague-o antes de iniciar para que o novo schema unificado `Adventure` seja criado do zero.

---

## Testes e Verificação

```bash
# Backend (Pytest e Ruff)
.venv/bin/pytest backend/tests/
.venv/bin/ruff check backend/

# Frontend (Build TypeScript/Vite e Vitest)
bun run --cwd frontend build
cd frontend && bun x vitest run
```

---

## Licença

Este projeto é distribuído sob a Licença MIT. Veja o arquivo [LICENSE](LICENSE) para mais detalhes.
