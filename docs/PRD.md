# PRD — Refatoração do `dnd-llm-game` para Execução Local com Ollama

**Versão:** 1.0  
**Data:** 2026-12-21  
**Idioma do Produto:** Português do Brasil (`pt-BR`) exclusivo  
**Repositório:** `dnd-llm-game` (`dndllm26`)

---

## 1. Visão do Produto e Objetivos de Portfólio

### 1.1 Problema
O `dnd-llm-game` (v1.0.0) já comprova a ideia central de um RPG de mesa conduzido por IA local com Ollama, rolagem de dados, persistência SQLite e RAG vetorial em LanceDB. Porém, em sua forma atual, quem clona o repositório enfrenta bloqueios graves ao tentar iniciar o jogo localmente: arquivos de lore ausentes, fluxo de domínio dividido entre `Campaign` e `GameSession`, incompatibilidade de schema de inventário, múltiplas chamadas sequenciais lentas ao Ollama por turno, vazamentos de inglês que quebram o parser de escolhas, interface monolítica (`frontend/src/App.tsx` com 1.931 linhas) e arquivos Docker quebrados que adicionam complexidade desnecessária.

### 1.2 Objetivo
Refatorar o portfólio `dnd-llm-game` para que qualquer pessoa que clone o repositório consiga **iniciar o Dungeon Master localmente em 1 comando** por meio de um **servidor nativo em `localhost`**, interagir através de uma **interface Web modular em PT-BR** com **Ollama como backend local**, e jogar aventuras geradas por IA a partir de um **catálogo pré-definido de cenários** — com destaque principal para **Medieval**, **Cyberpunk** e **Grimdark Fantasy**, preservando **Grimdark Sci-Fi** e **Brasil Colonial**.

### 1.3 Público-Alvo
- **Avaliadores técnicos e recrutadores de portfólio:** avaliam arquitetura limpa, integração real com LLMs locais, resiliência a falhas, cobertura de testes e acabamento visual/UX.
- **Desenvolvedores locais:** desejam clonar, rodar 1 comando nativo e testar imediatamente com seus modelos Ollama já instalados.
- **Jogadores solo de RPG:** querem iniciar uma partida em poucos cliques, manter saves/ramificações, rolar dados d20, acompanhar ficha/inventário e enriquecer aventuras com PDFs/TXTs próprios.

### 1.4 Métricas de Sucesso
- Clone limpo + `bun run dev` (ou modo servidor único `bun run start` após `bun run build`) sobe backend e frontend funcionalmente sem erros e sem exigir Docker.
- Jogador inicia uma aventura em um dos 5 cenários pré-definidos em ≤ 2 cliques (modo Quick-Start).
- Redução do pós-processamento por turno de 2–3 chamadas LLM separadas para **1 chamada JSON consolidada**, usando o mesmo modelo para chat e utilitário por padrão (zero swap de VRAM).
- Degradação graciosa do RAG quando `nomic-embed-text` não estiver instalado (zero travamento ou resposta vazia no lore).
- 100% da interface, prompts, seeds, resultados de dados e parsers em PT-BR.
- Suítes automatizadas (`pytest`, `ruff`, `vitest`, `tsc`, `vite build`) verdes sem depender de Ollama ativo.

---

## 2. Não-Objetivos e Descomissionamento do Docker

### 2.1 Não-Objetivos (Fora de Escopo)
- **Execução em nuvem / VPS público:** não haverá hospedagem remota, balanceamento ou suporte a exposição pública na internet.
- **Autenticação multi-usuário / contas:** uso estritamente individual em `localhost`.
- **Rate-limiting distribuído ou fila multi-tenant para Ollama.**
- **Internacionalização multilíngue:** o idioma do produto é exclusivamente Português do Brasil (`pt-BR`).
- **Containerização via Docker.**

### 2.2 Descomissionamento Explícito do Suporte ao Docker
A execução local nativa elimina a necessidade de pontes de rede (`host.docker.internal`), proxy reverso Nginx e problemas de CORS entre containers, reduzindo drasticamente o custo de manutenção do portfólio e o atrito para conectar ao Ollama do host.

Na fase de infraestrutura (`local-server-and-verification`), os seguintes artefatos e referências devem ser **completamente removidos**:

| Artefato | Ação | Motivo |
| :--- | :--- | :--- |
| `docker-compose.yml` | Excluir | Substituído por inicialização nativa em 1 comando (`bun run dev` / `bun run start`). |
| `backend/Dockerfile` | Excluir | Quebrado (`pip install .` antes do `COPY backend/dndllm26`) e fora da arquitetura alvo. |
| `frontend/Dockerfile` | Excluir | Nginx desnecessário e `VITE_API_BASE` fixo em `http://localhost:8765/api`. |
| `README.md` (linhas 54–71 e menções correlatas) | Limpar/reescrever | Remover a seção "Método 1: Containerização Completa (Docker Compose - Recomendado)" e qualquer menção operacional a Docker, Nginx ou `host.docker.internal`. |

**Critério de aceite de higiene:** executar `git grep -iE 'docker|nginx|host\.docker\.internal' -- ':!uv.lock' ':!frontend/bun.lock' ':!docs/PRD.md' ':!AGENTS.md' ':!.agents/*'` deve retornar **zero ocorrências**.

---

## 3. Diagnóstico Técnico do Estado Atual

Auditoria direta do código-fonte atual (`v1.0.0`):

| Área | Evidência no Código Atual | Impacto |
| :--- | :--- | :--- |
| **Dualidade de domínio** | `Campaign` (`Turn`, `WorldState`, `Character`) coexiste com `GameSession` (`CampaignMessage`, `CharacterStatus`) em `backend/dndllm26/db/models.py` e `backend/dndllm26/api/routes.py`. | HP, XP, ouro, inventário e Lore Packs só funcionam dentro de `GameSession`, enquanto `PendingRoll` fica preso a `campaign_id`, gerando colisão entre sessões. |
| **Bug de inventário** | `Character.inventory_json` grava `string[]` (ex: `["torch", "rations"]`), mas `CharacterStatus.inventory` espera objetos `{id, name, type, effect}`. `routes.py` (`use_session_item`) e `service.py` (`extract_status_updates`) acessam `item.get("id")` / `item["name"]`. | Lança `TypeError` ou `AttributeError` ao usar ou remover itens iniciais em uma sessão. |
| **Lore Packs inexistentes em clone limpo** | `backend/dndllm26/rag/lore_manager.py` lê arquivos em `data/lore/<id>/*.txt`, mas `data/` está listado no `.gitignore` e não existe no repositório. | Nenhum Lore Pack carrega após clonar o repositório; `backend/tests/test_lore_manager.py` falha. |
| **Orquestração Ollama ineficiente** | Até 4–5 chamadas sequenciais por turno (`decide_roll`, `embed`, `stream_dm`, `update_world_from_dm_response`, `extract_status_updates`); swap de VRAM quando `chat_model != utility_model`; `frontend/src/App.tsx` faz `health.models.includes(health.chat_model)` sem normalizar tags (`llama3.2` vs `llama3.2:latest`); não existe UI de seleção ou pull de modelos. | Latência alta, alertas falsos de modelo ausente e ausência de fallback quando `nomic-embed-text` não está baixado. |
| **Vazamentos de inglês e truncamento** | `extract_choices` (`backend/dndllm26/game/service.py`) e `formatSceneText` (`frontend/src/App.tsx`) filtram `choices|what do you do` enquanto o prompt exige `Escolhas:`; corte rígido de `1000` chars (`MAX_DM_CHARS`) corta falas no meio; `outcome_for` retorna `success`/`failure`/`rolled`; seed cria `Mira Voss` (`Human`, `Rogue`, `["shortbow", ...]`); `RollPrompt` exibe `check`. | Botões de escolha falham em extrair as opções do DM, narração é truncada e interface mistura inglês e português. |
| **Frontend monolítico** | `frontend/src/App.tsx` concentra 1.931 linhas, estilos inline extensos e 6 painéis empilhados em uma barra lateral de 320px. | Baixa manutenibilidade e experiência inicial pouco intuitiva para apresentação de portfólio. |
| **Infraestrutura Docker quebrada** | `backend/Dockerfile` roda `pip install .` antes do `COPY backend/dndllm26`; `backend/dndllm26/main.py` restringe CORS a `localhost:5173`/`127.0.0.1:5173`; `frontend/Dockerfile` fixa `VITE_API_BASE=http://localhost:8765/api`. | Build Docker falha e frontend servido na porta 80 não se integra via proxy reverso `/api`. |

---

## 4. Requisitos Funcionais

### `RF-01` — Servidor Local Nativo em 1 Comando & Retirada do Docker
- **Modo desenvolvimento (`bun run dev`):** inicia FastAPI em `http://127.0.0.1:8765` e Vite em `http://localhost:5173`, com **proxy `/api` → `http://127.0.0.1:8765`** configurado em `frontend/vite.config.ts`. Elimina CORS em dev e URLs hardcoded no frontend.
- **Modo servidor único (`bun run build && bun run start`):** o FastAPI (`backend/dndllm26/main.py`) monta e serve os assets estáticos de `frontend/dist` com fallback SPA para `index.html`, expondo UI e `/api` na mesma origem (`http://127.0.0.1:8765`).
- **Conexão direta ao Ollama:** `OLLAMA_HOST=http://127.0.0.1:11434` por padrão em `.env.example` e `settings.py`.
- **Remoção do Docker:** excluir `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile` e limpar menções no `README.md`.

### `RF-02` — Gestão, Diagnóstico e Orquestração do Ollama na Web UI
- Endpoints: `GET /api/health`, `GET /api/models`, `PUT /api/models/config` e `POST /api/models/pull/stream` (progresso real via SSE).
- Persistência em tabela `AppConfig` no SQLite com fallback inicial para variáveis de ambiente (`.env`).
- **Zero swap de VRAM por padrão:** `utility_model` assume o mesmo valor de `chat_model` quando `use_separate_utility_model` é `false`, permitindo ativar um modelo utilitário separado opcionalmente pela UI.
- **Matching tolerante de tags:** considerar equivalentes `llama3.2` e `llama3.2:latest` tanto no backend quanto no frontend.
- **Consolidação pós-turno:** substituir as duas chamadas separadas (`update_world_from_dm_response` + `extract_status_updates`) por **1 única chamada JSON estruturada** (`analyze_dm_turn`).
- Painel/modal na UI para inspecionar saúde do Ollama, selecionar modelos instalados (`chat_model`, `embed_model` e `utility_model` opcional) e baixar modelos via `pull` com barra de progresso SSE (incluindo atalho de 1 clique para `nomic-embed-text`).

### `RF-03` — Catálogo de 5 Cenários Pré-Definidos Versionados no Git
- Armazenar todos os arquivos de lore dentro do código versionado em `backend/dndllm26/rag/lore_packs/<scenario_id>/` (nunca em `data/`).
- **Destaques principais (`featured: true`):**
  1. `medieval` — *As Fronteiras de Valdris* (Fantasia Medieval Clássica)
  2. `cyberpunk` — *Neo-Veridian 2099* (Distopia Cyberpunk Neon)
  3. `grimdark_fantasy` — *Cinzas da Coroa Quebrada* (Grimdark Fantasy)
- **Extras preservados (`featured: false`):**
  4. `grimdark_scifi` — *Aegis-9: Deriva no Vazio* (Grimdark Sci-Fi)
  5. `historico_brasil` — *Vila Rica 1789* (Brasil Colonial / Inconfidência Mineira)
- Cada cenário expõe via `GET /api/scenarios` e `GET /api/scenarios/{scenario_id}`: `id`, `featured`, `name`, `subtitle`, `description`, `theme`, `currency_label`, `archetypes`, `starter_items` (estruturados), `quick_start_hero`, `tone_prompt` e `opening_hook`.

### `RF-04` — Fluxo Unificado de Aventura & Auto-Save
- Unificar `Campaign` e `GameSession` em **`Adventure`** como entidade central única.
- Ao criar uma aventura (`POST /api/adventures`), o backend vincula cenário, heróis selecionados (ou Quick-Start), companheiros de IA e documentos de lore customizados; já cria `AdventureCharacter` com HP/XP/nível/moeda/inventário estruturado; e gera a abertura narrativa inicial via Ollama.
- **Auto-save contínuo** a cada ação, rolagem, uso de item e resposta do DM.
- **Checkpoints / ramificações:** `POST /api/adventures/{id}/checkpoint` clona o estado atual (personagens, inventário, mensagens, mundo) em uma nova `Adventure` com `parent_adventure_id`.
- **Renomeação e exclusão:** `PATCH /api/adventures/{id}` e `DELETE /api/adventures/{id}` (exclusão em cascata de personagens, mensagens, rolagens, eventos e vínculos de lore).

### `RF-05` — Loop de Turno em Streaming SSE & Árbitro de Dados d20
- Endpoint `POST /api/adventures/{id}/actions/stream` em SSE:
  1. Registra ação do jogador em `AdventureMessage`.
  2. Consulta o árbitro de regras (`decide_roll`) adaptado ao cenário para decidir se exige teste d20.
  3. Se exigir rolagem: cria `PendingRoll` vinculado a **`adventure_id`** (eliminando colisão entre aventuras) e emite `roll_required`.
  4. Se não exigir rolagem: executa busca RAG (com fallback léxico), faz streaming da narração via `stream_dm` (`narration_delta`), aplica corte inteligente (limite ~`1800` caracteres respeitando fim de frase/parágrafo sem decepar a seção `Escolhas:`), salva mensagem do DM e executa a análise JSON consolidada (`choices_updated` + `status_updates`).
- Endpoint `POST /api/adventures/{id}/rolls/{pending_roll_id}/resolve/stream` resolve o dado d20 no backend, persiste `DiceRoll` com resultado em PT-BR (**`sucesso`**, **`falha`**, **`rolado`**), emite `roll_result` e faz streaming da consequência narrativa.
- Parser de escolhas (backend e frontend) reconhece `Escolhas:` e variações em PT-BR (ex: `Opções:`, `O que você faz:`).

### `RF-06` — Ficha de Grupo, Progressão e Inventário Estruturado
- Cada `AdventureCharacter` possui `hp`, `max_hp`, `level`, `xp`, `currency` (rotulada com `currency_label` do cenário) e `inventory_json` **sempre normalizado** como lista de objetos:
  ```json
  { "id": "a1b2c3d4", "name": "Poção de Cura Menor", "type": "consumable", "effect": "Cura 6 HP" }
  ```
- Tipos válidos: `consumable`, `weapon`, `armor`, `utility`.
- Helper central `normalize_inventory()` converte strings legadas em objetos estruturados válidos na criação, clonagem de herói, seed e leitura defensiva.
- Level Up automático quando `xp >= level * 100`: `level += 1`, `xp -= custo`, `max_hp += 5`, `hp = max_hp`.
- Uso de consumíveis via `POST /api/adventures/{id}/items/use` aplica cura/efeito, remove o item, grava mensagem de `System` e retorna o personagem atualizado.

### `RF-07` — Companheiros de IA Temáticos
- Durante a criação da aventura, o jogador pode adicionar de **0 a 3 companheiros de IA**, escolhendo arquétipos compatíveis com o cenário ativo.
- O gerador usa pool de nomes, origens e itens iniciais do cenário (`starter_items` estruturados) e pede ao Ollama (com fallback seguro) nome, origem e motivação de 1 frase em PT-BR.
- Nas respostas do DM, ações/falas de companheiros vêm claramente demarcadas (`[Nome do Companheiro]: "Fala..."`).

### `RF-08` — Biblioteca de Heróis e Biblioteca de Lore Customizado
- **CRUD de Heróis** (`/api/heroes`): listar, criar, editar e excluir heróis reutilizáveis entre aventuras, com `preferred_scenario_id` opcional e seed inicial em PT-BR.
- **Lore Customizado** (`/api/lore`): upload de arquivos `.pdf` e `.txt`, indexação assíncrona no LanceDB, reindexação manual (`/api/lore/refresh-index`), exclusão (`/api/lore/{id}`) e vínculo por aventura através de `AdventureLore`.

### `RF-09` — Motor RAG Híbrido com Degradação Graciosa
- **Modo vetorial (`vector`):** usa LanceDB + modelo de embeddings configurado (`nomic-embed-text` por padrão), segmentado por `scenario_id` (Lore Packs) e `document_id` (uploads customizados).
- **Modo fallback léxico (`lexical_fallback`):** se `nomic-embed-text` não estiver instalado no Ollama ou a chamada de embedding falhar, o `RagStore` realiza busca textual local (tokenização em PT-BR, pontuação por frequência/sobreposição de termos nos chunks dos arquivos do Lore Pack e dos uploads vinculados), **sem bloquear a partida nem retornar vazio**.
- Durante o streaming, quando operar em fallback, o backend emite o evento SSE `rag_notice` (`{ mode: "lexical_fallback", message: "..." }`) e a UI exibe um badge discreto com botão para baixar `nomic-embed-text` em 1 clique.

### `RF-10` — Interface Web Modular em 2 Telas, Temas Adaptativos e PT-BR Exclusivo
- **Tela 1 — Hub de Aventuras:** status/gestão do Ollama no topo, grade de cards em destaque para **Medieval**, **Cyberpunk** e **Grimdark Fantasy**, seção secundária *Outros Mundos* (**Grimdark Sci-Fi** e **Brasil Colonial**), wizard rápido de criação (Quick-Start em 1 clique ou personalização com heróis, companheiros IA e lore), lista de aventuras salvas (retomar, checkpoint, renomear, excluir) e modal/aba de Biblioteca (Heróis + Lore).
- **Tela 2 — Mesa de Jogo:** cabeçalho compacto com troca de cenário/retorno ao Hub, HUD de status (turno, grupo, local, último dado, indicador RAG), viewport de cena com streaming limpo e separação visual de falas `[Companheiro]: ...`, cartão interativo de rolagem d20, ações rápidas sugeridas, compositor de ação e coluna lateral organizada em **3 abas**: `Grupo & Inventário`, `Mundo & Lore` e `Linha do Tempo`.
- **Temas adaptativos:** atributo `data-theme` (`medieval`, `cyberpunk`, `grimdark_fantasy`, `grimdark_scifi`, `historico_brasil`) controlado por CSS custom properties em `frontend/src/styles/themes.css`.
- **Decomposição modular:** substituir o monolito `frontend/src/App.tsx` (1.931 linhas) por módulos coesos em `types/`, `lib/`, `hooks/`, `components/` e `styles/`.

---

## 5. Requisitos Não-Funcionais

| ID | Categoria | Requisito |
| :--- | :--- | :--- |
| `RNF-01` | Latência e Eficiência Local | No modo padrão (`utility_model == chat_model`), executar no máximo 3 chamadas ao Ollama em um turno completo sem rolagem (ou 2 sem necessidade de árbitro LLM) e zero swap de VRAM; pós-turno sempre consolidado em 1 chamada JSON; `keep_alive` configurado para manter o modelo residente. |
| `RNF-02` | Resiliência a Falhas Locais | Tratamento amigável em PT-BR para Ollama offline, timeout, modelo ausente, JSON malformado (com retry regex e fallback determinístico) e ausência de `nomic-embed-text` (fallback léxico). |
| `RNF-03` | Idioma PT-BR Exclusivo | Zero strings de UI, seeds, resultados de dados, prompts ou regex exclusivas em inglês em toda a aplicação. |
| `RNF-04` | Manutenibilidade e Modularidade | Componentes React curtos e especializados; zero blocos extensos de estilos inline; separação clara no backend entre `core/`, `db/`, `llm/`, `rag/`, `game/` e `api/`. |
| `RNF-05` | Qualidade e Testes | Testes `pytest` isolados (SQLite temporário/memória + mocks de Ollama) e testes `vitest` + `@testing-library/react`; `ruff check`, `tsc` e `vite build` passando sem erros. |
| `RNF-06` | Higiene do Repositório | Zero arquivos ou referências operacionais a Docker, Nginx ou `host.docker.internal`; todos os Lore Packs versionados fora de `data/`. |

---

## 6. Arquitetura Técnica

### 6.1 Arquitetura Local Nativa

```mermaid
flowchart LR
    User["Navegador (localhost)"] --> Web["React 19 + Vite (2 Telas + 5 Temas)"]
    Web -->|"HTTP / SSE em /api (Proxy Vite dev ou Static Mount)"| API["FastAPI Backend (dndllm26)"]
    API --> DB["SQLite / SQLModel (Adventure + AppConfig)"]
    API --> RAG["RagStore Híbrido (LanceDB + Fallback Léxico)"]
    API --> Packs["5 Lore Packs Versionados (backend/dndllm26/rag/lore_packs)"]
    API -->|"Chat SSE + JSON Consolidado + Pull SSE"| Ollama["Ollama Local (127.0.0.1:11434)"]
    RAG -->|"Embeddings (nomic-embed-text)"| Ollama
```

### 6.2 Fluxo de um Turno de Jogo (Orquestração Otimizada)

```mermaid
sequenceDiagram
    actor Player as Jogador (Web UI)
    participant API as FastAPI
    participant DB as SQLite
    participant RAG as RagStore (LanceDB / Léxico)
    participant Ollama as Ollama Local

    Player->>API: POST /api/adventures/{id}/actions/stream
    API->>DB: Salva AdventureMessage (Player)
    API->>Ollama: decide_roll (JSON, mesmo modelo padrão)
    alt Requer teste d20
        API->>DB: Cria PendingRoll (adventure_id)
        API-->>Player: SSE roll_required + done
        Player->>API: POST /api/adventures/{id}/rolls/{roll_id}/resolve/stream
        API->>DB: Rola d20, salva DiceRoll (sucesso/falha) e AdventureMessage (Roll)
        API-->>Player: SSE roll_result
    end
    API->>RAG: search(query, scenario_id, document_ids)
    alt Embedding indisponível
        RAG-->>API: Chunks via busca léxica local
        API-->>Player: SSE rag_notice (lexical_fallback)
    else Embedding disponível
        RAG-->>API: Chunks vetoriais LanceDB
    end
    API->>Ollama: stream_dm (system prompt do cenário + contexto)
    Ollama-->>API: tokens SSE
    API-->>Player: SSE narration_delta (streaming em tempo real)
    API->>DB: Salva AdventureMessage (DM) com corte em fim de frase
    API->>Ollama: analyze_dm_turn (1 JSON consolidado: mundo + escolhas + status)
    API->>DB: Atualiza Adventure e AdventureCharacter (HP/XP/Level/Moeda/Itens)
    API-->>Player: SSE choices_updated + status_updates + done
```

---

## 7. Modelo de Dados Unificado (`SQLModel` / `SQLite`)

### 7.1 Estratégia de Migração
Como a dualidade `Campaign` / `GameSession` impede o isolamento correto de `PendingRoll` e inventário, a refatoração adota o schema unificado abaixo como modelo canônico (gerado via `SQLModel.metadata.create_all`). Para bancos locais legados existentes em `data/dndllm26.db`, documentar aviso de reset limpo ou migração opcional documentada na Skill `unified-adventure-backend`.

### 7.2 Especificação das Tabelas

| Tabela | Colunas Principais | Observações |
| :--- | :--- | :--- |
| **`AppConfig`** | `id` (PK, singleton=1), `ollama_host`, `chat_model`, `utility_model`, `embed_model`, `use_separate_utility_model` (bool), `updated_at` | Sobrescreve `.env` em runtime após alterações feitas na Web UI. |
| **`Adventure`** | `id`, `title`, `scenario_id`, `setting`, `tone`, `currency_label`, `current_location`, `active_objective`, `scene_summary`, `choices_json`, `parent_adventure_id` (nullable FK), `created_at`, `updated_at` | Substitui `Campaign`, `WorldState` e `GameSession`. `parent_adventure_id` rastreia checkpoints/ramificações. |
| **`AdventureCharacter`** | `id`, `adventure_id` (FK), `hero_id` (nullable FK), `name`, `ancestry`, `character_class`, `backstory`, `inventory_json` (`list[{id, name, type, effect}]`), `is_human`, `hp`, `max_hp`, `level`, `xp`, `currency` | Substitui `Character` e `CharacterStatus`. Inventário sempre normalizado. |
| **`AdventureMessage`** | `id`, `adventure_id` (FK), `speaker` (`System` \| `DM` \| `Player` \| `Roll`), `content`, `created_at` | Substitui `Turn` e `CampaignMessage`. |
| **`PendingRoll`** | `id`, `adventure_id` (FK), `action_text`, `formula`, `ability`, `skill` (nullable), `dc`, `reason`, `narration`, `status` (`pending` \| `resolved`), `created_at`, `resolved_at` | Passa a vincular-se diretamente a `adventure_id`. |
| **`DiceRoll`** | `id`, `adventure_id` (FK), `pending_roll_id` (nullable FK), `formula`, `rolls_json`, `modifier`, `total`, `dc` (nullable), `outcome` (`sucesso` \| `falha` \| `rolado`), `reason`, `created_at` | Valores de `outcome` 100% em PT-BR. |
| **`AdventureEvent`** | `id`, `adventure_id` (FK), `event_type`, `payload_json`, `created_at` | Trilha de auditoria e telemetria local da aventura. |
| **`Hero`** | `id`, `name`, `ancestry`, `character_class`, `backstory`, `inventory_json` (normalizado), `is_human`, `preferred_scenario_id` (nullable), `created_at`, `updated_at` | Biblioteca global de heróis reutilizáveis; seed inicial em PT-BR. |
| **`LoreDocument`** | `id`, `filename`, `status` (`queued` \| `indexing` \| `ready` \| `lexical_only` \| `error`), `chunks`, `error` (nullable), `created_at` | Documentos PDF/TXT enviados pelo usuário. |
| **`AdventureLore`** | `id`, `adventure_id` (FK), `lore_document_id` (FK) | Associação N:N entre aventuras e documentos de lore customizados. |

---

## 8. Contratos de API REST e Eventos SSE

### 8.1 Endpoints REST

| Domínio | Método e Rota | Descrição |
| :--- | :--- | :--- |
| **Sistema / Ollama** | `GET /api/health` | Status do servidor, conectividade Ollama, config ativa, lista de modelos, status de matching de tags (`chat_model_available`, `embed_model_available`) e `rag_mode` (`vector` \| `lexical_fallback`). |
| | `GET /api/models` | Lista modelos instalados no Ollama com metadados (nome, tamanho, modificado) e config ativa. |
| | `PUT /api/models/config` | Atualiza `AppConfig` (`ollama_host`, `chat_model`, `utility_model`, `embed_model`, `use_separate_utility_model`) e aplica no serviço Ollama sem reiniciar o servidor. |
| | `POST /api/models/pull/stream` | Faz download de um modelo Ollama transmitindo progresso real via SSE (`pull_progress`, `done`, `error`). |
| **Cenários** | `GET /api/scenarios` | Lista os 5 cenários ordenados (destaques primeiro) com metadados visuais, moeda, arquétipos e herói Quick-Start. |
| | `GET /api/scenarios/{scenario_id}` | Retorna detalhes completos de um cenário (sem expor textos brutos desnecessários, mas incluindo itens iniciais e gancho de abertura). |
| **Aventuras** | `GET /api/adventures` | Lista aventuras salvas ordenadas por `updated_at` desc (com `scenario_id`, contagem de turnos e `parent_adventure_id`). |
| | `POST /api/adventures` | Cria uma nova aventura unificada (Quick-Start ou customizada), instancia personagens/companheiros IA, vincula lore customizado e gera introdução do DM. |
| | `GET /api/adventures/{id}` | Retorna detalhe completo: aventura, personagens (inventário parseado/normalizado), mensagens, escolhas atuais, `pending_roll` e documentos de lore vinculados. |
| | `PATCH /api/adventures/{id}` | Renomeia a aventura. |
| | `DELETE /api/adventures/{id}` | Exclui a aventura e registros filhos em cascata. |
| | `POST /api/adventures/{id}/checkpoint` | Clona o estado atual da aventura em um novo save/ramificação. |
| **Gameplay** | `POST /api/adventures/{id}/actions/stream` | Processa ação do jogador em SSE (árbitro d20 ou streaming da cena + análise pós-turno). |
| | `POST /api/adventures/{id}/rolls/{pending_roll_id}/resolve/stream` | Executa a rolagem pendente e narra o resultado em SSE + análise pós-turno. |
| | `POST /api/adventures/{id}/items/use` | Usa item consumível de um personagem na aventura e registra efeito no log. |
| **Heróis** | `GET /api/heroes` | Lista biblioteca de heróis (executa seed PT-BR se vazia). |
| | `POST /api/heroes` | Cria herói (normaliza inventário). |
| | `PATCH /api/heroes/{id}` | Atualiza herói. |
| | `DELETE /api/heroes/{id}` | Exclui herói. |
| **Lore Customizado** | `GET /api/lore` | Lista documentos PDF/TXT e enfileira indexação pendente. |
| | `POST /api/lore/upload` | Upload de `.pdf` ou `.txt` (rejeita outros formatos com HTTP 400 em PT-BR). |
| | `POST /api/lore/refresh-index` | Reprocessa documentos pendentes ou em modo `lexical_only` / `error`. |
| | `DELETE /api/lore/{id}` | Remove arquivo em disco, registros no SQLite e chunks no LanceDB. |

### 8.2 Eventos SSE do Gameplay e Pull

| Evento SSE | Payload JSON | Quando é emitido |
| :--- | :--- | :--- |
| `phase` | `{ "status": "checking" \| "dm_streaming" \| "utility_analyzing" \| "rolling" }` | Mudança de etapa no processamento do turno. |
| `rag_notice` | `{ "mode": "lexical_fallback", "message": "..." }` | Quando o RAG opera sem embeddings vetoriais. |
| `narration` | `{ "content": "..." }` | Texto curto de preparação antes de uma rolagem pendente. |
| `narration_delta` | `{ "content": "..." }` | Token/trecho em tempo real da resposta do DM. |
| `roll_required` | `{ "id", "adventure_id", "action_text", "formula", "ability", "skill", "dc", "reason", "narration", "status" }` | Quando o árbitro exige teste d20. |
| `roll_result` | `{ "pending_roll_id", "formula", "rolls", "modifier", "total", "dc", "outcome", "reason" }` | Imediatamente após rolar o dado (`outcome` em PT-BR). |
| `choices_updated` | `{ "choices": string[], "location": string, "objective": string, "summary": string }` | Após a análise consolidada pós-turno. |
| `status_updates` | `{ "updates": [{ "character_id", "name", "xp_gained", "currency_gained", "hp_change", "level_up", "level", "items_added", "items_removed" }] }` | Quando há alterações de status ou inventário. |
| `pull_progress` | `{ "model": string, "status": string, "completed": number, "total": number, "percent": number }` | Durante `POST /api/models/pull/stream`. |
| `error` | `{ "message": "..." }` | Falha recuperável ou erro de LLM/pull em PT-BR. |
| `done` | `{ "status": "complete" \| "roll_required" \| "pulled" }` | Encerramento do stream. |

---

## 9. Especificação dos 5 Cenários Pré-Definidos

Todos os cenários usam o **motor unificado d20 com adaptação temática** e têm seus textos de lore versionados em `backend/dndllm26/rag/lore_packs/<scenario_id>/`.

| ID | Destaque | Título | Tema (`data-theme`) | Moeda | Arquétipos Sugeridos | Herói Quick-Start | Itens Iniciais Estruturados (exemplos) |
| :--- | :---: | :--- | :--- | :--- | :--- | :--- | :--- |
| `medieval` | Sim | **As Fronteiras de Valdris** (Fantasia Medieval Clássica) | `medieval` (pergaminho `#f3e6cc`, âmbar `#d7a64d`, obsidiana `#181411`) | `PO` | Guerreiro, Mago, Clérigo, Ladino, Patrulheiro, Paladino, Bardo | *Alaric Montemor* — Humano Patrulheiro | Poção de Cura Menor (`consumable`, cura 6 HP), Espada Curta de Ferro (`weapon`), Tocha & Corda (`utility`) |
| `cyberpunk` | Sim | **Neo-Veridian 2099** (Distopia Cyberpunk Neon) | `cyberpunk` (ciano `#22d3ee`, magenta `#e879f9`, grafite `#0b0f19`) | `Créditos (₡)` | Netrunner, Solo, Técnico, Fixer, Nômade, Médico de Rua | *Kira "Glitch" Vale* — Humana Netrunner | Estimulante Bio-Sintético (`consumable`, cura 6 HP), Deck Neural Mk-II (`utility`), Pistola de Pulso Compacta (`weapon`) |
| `grimdark_fantasy` | Sim | **Cinzas da Coroa Quebrada** (Grimdark Fantasy) | `grimdark_fantasy` (carmesim `#b91c1c`, cinza `#a1a1aa`, ferro `#141213`) | `Coroas de Ferro` | Inquisidor, Mercenário Quebrado, Ocultista, Flagelante, Caçador de Bruxas, Ladrão de Túmulos | *Varek de Cinzaval* — Humano Caçador de Bruxas | Tônico de Ervas Amargas (`consumable`, cura 5 HP), Besteira de Aço Negro (`weapon`), Lamparina de Óleo Sombrio (`utility`) |
| `grimdark_scifi` | Extra | **Aegis-9: Deriva no Vazio** (Grimdark Sci-Fi) | `grimdark_scifi` (verde terminal `#4ade80`, aço `#94a3b8`, ferrugem `#111618`) | `Créditos de Bordo` | Engenheiro de Casco, Fuzileiro Naval, Tecno-Sacerdote, Cirurgião Cibernético, Contrabandista | *Rhea Vex* — Humana Engenheira de Casco | Kit Medigel de Emergência (`consumable`, cura 6 HP), Cortador de Plasma (`weapon`), Dosímetro de Radiação (`utility`) |
| `historico_brasil` | Extra | **Vila Rica 1789** (Brasil Colonial) | `historico_brasil` (ouro velho `#d4af37`, azul colonial `#3b82f6`, pedra `#1b1916`) | `Réis` | Alferes, Boticário, Tropeiro, Escrevente Inconfidente, Garimpeiro, Poeta Conspirador | *Tomás de Albuquerque* — Humano Escrevente Inconfidente | Infusão de Quina do Mato (`consumable`, cura 5 HP), Pistola de Pederneira (`weapon`), Carta Cifrada (`utility`) |

### Diretrizes de Tom do DM por Cenário
- **`medieval`:** fantasia heroica tática com tavernas, guildas, ruínas antigas, magia e monstros clássicos.
- **`cyberpunk`:** chuva ácida, néon, megacorporações, cromo, intriga urbana, netrunning e vocabulário tecnológico realista (nunca citar espadas medievais ou D&D clássico).
- **`grimdark_fantasy`:** mundo brutal, moralmente cinzento, lama, pestes, cultos e vitórias com custo alto (evitar heroísmo leve).
- **`grimdark_scifi`:** claustrofóbico e decadente a bordo da Aegis-9, oxigênio escasso, radiação, cibernética corrompida e IAs hostis.
- **`historico_brasil`:** realismo histórico de 1789 em Vila Rica (Ouro Preto), vocabulário de época, derrama, dragões da rainha e conspirações da Inconfidência (sem magia ou sci-fi).

---

## 10. Experiência Web (UX/UI) e Arquitetura Frontend

### 10.1 Fluxo de 2 Telas
1. **Hub de Aventuras (`HubScreen`):**
   - Barra superior compacta com marca, indicador do **Ollama** (clique abre drawer/modal de configuração e pull SSE de modelos) e acesso à **Biblioteca** (Heróis & Lore PDF/TXT).
   - Seção principal com 3 cards amplos e visuais dos cenários em destaque (**Medieval**, **Cyberpunk**, **Grimdark Fantasy**) e botão Quick-Start / Criar Aventura.
   - Seção secundária *Outros Mundos* com **Grimdark Sci-Fi** e **Brasil Colonial**.
   - Seção *Minhas Aventuras Salvas* com cards exibindo cenário, local atual, contagem de turnos, selo de checkpoint e ações (Retomar, Criar Checkpoint, Renomear, Excluir).
   - Modal/Wizard de criação com escolha de cenário, nome da aventura, modo Quick-Start em 1 clique ou seleção de heróis + companheiros IA (0–3) + lore customizado.
2. **Mesa de Jogo (`PlayScreen`):**
   - Cabeçalho com botão de retorno ao Hub, título/cenário da aventura, botão de Checkpoint e status do Ollama/RAG.
   - HUD compacto (fase atual, turnos, grupo, local e último dado).
   - Coluna principal: cartão interativo `RollPrompt` (quando pendente), `SceneViewport` com streaming suave e destaque tipográfico para falas `[Companheiro]: ...`, `QuickActions` (2–4 opções clicáveis) e `ActionComposer`.
   - Coluna lateral organizada em **3 abas**: `Grupo & Inventário` (HP, XP/Nível, moeda temática, itens e botão Usar), `Mundo & Lore` (local, objetivo, resumo e documentos vinculados) e `Linha do Tempo` (turnos expansíveis).

### 10.2 Estrutura Modular Alvo em `frontend/src/`
```text
frontend/src/
├── main.tsx
├── App.tsx                       # Orquestrador fino (Hub ↔ Mesa de Jogo + tema + modais)
├── types/
│   └── game.ts                   # Tipos TS espelhando os contratos REST/SSE
├── lib/
│   ├── api.ts                    # Cliente HTTP (base /api relativa) e parser SSE unificado
│   ├── i18n.ts                   # Textos 100% PT-BR
│   └── format.ts                 # Normalização de cenas PT-BR, escolhas e inventário
├── hooks/
│   ├── useOllamaHealth.ts
│   ├── useAdventure.ts
│   └── useToasts.ts
├── components/
│   ├── ollama/                   # OllamaStatusBar, OllamaSettingsModal
│   ├── hub/                      # HubScreen, ScenarioCard, AdventureWizardModal, SavedAdventuresList
│   ├── library/                  # LibraryDrawer, HeroManager, LorePanel
│   ├── play/                     # PlayScreen, GameHud, SceneViewport, RollPrompt,
│   │                             # QuickActions, ActionComposer, PartyStatusTab, WorldLoreTab, TimelineTab
│   └── ui/                       # ToastContainer e primitivas reutilizáveis
└── styles/
    ├── base.css
    ├── themes.css                # Variáveis CSS para os 5 data-theme
    ├── hub.css
    └── play.css
```

---

## 11. Roadmap de Implementação por Fases e Critérios de Aceite

Cada fase do PRD corresponde diretamente a uma Workspace Skill em `.agents/skills/`:

| Fase | Skill Correspondente | Principais Entregáveis | Critério de Aceite |
| :---: | :--- | :--- | :--- |
| **1** | `ollama-orchestration` | `AppConfig`, endpoints `/api/models/config` e `/api/models/pull/stream`, matching `:latest`, `utility_model == chat_model`, `analyze_dm_turn` consolidado, prompts PT-BR por cenário, parser PT-BR de `Escolhas:`. | Matching de tags funciona, pull SSE emite progresso, pós-turno faz 1 única chamada JSON e parser extrai `Escolhas:`. |
| **2** | `lore-packs-and-rag` | 5 diretórios versionados em `backend/dndllm26/rag/lore_packs/`, catálogo rico (`GET /api/scenarios`), LanceDB segmentado + fallback léxico com `rag_mode`. | Todos os 5 cenários carregam em clone limpo e a busca funciona tanto com `nomic-embed-text` quanto sem ele. |
| **3** | `unified-adventure-backend` | Schema `Adventure` unificado, `normalize_inventory()`, `PendingRoll` por aventura, `/api/adventures/*` (incluindo checkpoint e item use), companheiros IA temáticos, dados PT-BR, CRUD de Heróis e testes `pytest`. | Zero `TypeError` no inventário, rolagem isolada por aventura, checkpoint funcional e `pytest` 100% verde sem Ollama ativo. |
| **4** | `web-ui-redesign` | Decomposição de `App.tsx`, Hub + Mesa de Jogo em abas, painel/pull Ollama, 5 temas adaptativos (`data-theme`), cliente SSE unificado, PT-BR exclusivo e testes Vitest. | Build `tsc && vite build` limpo, Vitest verde, zero vazamentos de inglês e UI navegável em desktop/mobile. |
| **5** | `local-server-and-verification` | Exclusão de `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, proxy Vite `/api`, static mount SPA no FastAPI, atualização de `.env.example`, `scripts/start-dev.ts`, `package.json`, `README.md` e runbook completo. | `git grep` anti-Docker limpo, servidor sobe em 1 comando nos dois modos (`dev` e servidor único) e smoke test com Ollama aprovado. |
