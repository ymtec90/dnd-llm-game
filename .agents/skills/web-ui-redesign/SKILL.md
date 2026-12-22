---
name: web-ui-redesign
description: >-
  Decomposes the monolithic frontend/src/App.tsx into a modular 2-screen React/Vite Web UI
  (Hub de Aventuras and Mesa de Jogo with 3 sidebar tabs), 5 adaptive CSS themes via
  data-theme, Ollama management and SSE model pull modal, unified /api SSE client, 100% PT-BR
  copy, and Vitest coverage. Use when building or refactoring frontend components, styles,
  hooks, API client, or frontend tests.
---

# Web UI Redesign (`web-ui-redesign`)

Implementa a Fase 4 de [`docs/PRD.md`](../../../docs/PRD.md) (requisito `RF-10`, além da UI de `RF-02`, `RF-04`, `RF-06`, `RF-08` e `RF-09`).

## Escopo e Pré-requisitos
- **Depende de:** `ollama-orchestration`, `lore-packs-and-rag` e `unified-adventure-backend`.
- **Desbloqueia:** `local-server-and-verification`.
- **Regras aplicáveis:** [`AGENTS.md`](../../../AGENTS.md) e [`frontend/AGENTS.md`](../../../frontend/AGENTS.md).

## Arquivos-Alvo
- `[NEW]` `frontend/src/types/game.ts`
- `[MODIFY]` `frontend/src/lib/api.ts` — base `/api` relativa + helper `streamSse()` único.
- `[MODIFY]` `frontend/src/lib/i18n.ts` — 100% PT-BR.
- `[NEW]` `frontend/src/lib/format.ts` — `formatSceneText()` PT-BR, extração de falas `[Companheiro]: ...`, limpeza de escolhas e parse seguro de inventário.
- `[NEW]` `frontend/src/hooks/useOllamaHealth.ts`
- `[NEW]` `frontend/src/hooks/useAdventure.ts`
- `[NEW]` `frontend/src/hooks/useToasts.ts`
- `[NEW]` `frontend/src/components/ollama/` (`OllamaStatusBar.tsx`, `OllamaSettingsModal.tsx`)
- `[NEW]` `frontend/src/components/hub/` (`HubScreen.tsx`, `ScenarioCard.tsx`, `AdventureWizardModal.tsx`, `SavedAdventuresList.tsx`)
- `[NEW]` `frontend/src/components/library/` (`LibraryDrawer.tsx`, `HeroManager.tsx`, `LorePanel.tsx`)
- `[NEW]` `frontend/src/components/play/` (`PlayScreen.tsx`, `GameHud.tsx`, `SceneViewport.tsx`, `RollPrompt.tsx`, `QuickActions.tsx`, `ActionComposer.tsx`, `PartyStatusTab.tsx`, `WorldLoreTab.tsx`, `TimelineTab.tsx`)
- `[NEW]` `frontend/src/components/ui/ToastContainer.tsx`
- `[NEW]` `frontend/src/styles/` (`base.css`, `themes.css`, `hub.css`, `play.css`)
- `[MODIFY]` `frontend/src/App.tsx` — orquestrador enxuto entre Hub e Mesa de Jogo + `data-theme`.
- `[DELETE]` `frontend/src/styles/app.css` (após migração completa para `base.css`/`themes.css`/`hub.css`/`play.css`).
- `[MODIFY]`/`[NEW]` `frontend/src/*.test.tsx` — testes atualizados (`HubScreen.test.tsx`, `Inventory.test.tsx`, `Upload.test.tsx`, `OllamaSettings.test.tsx`).

## Passo a Passo Técnico

1. **Unificar tipos e cliente HTTP/SSE (`types/game.ts`, `lib/api.ts`):**
   - Definir `API_BASE = import.meta.env.VITE_API_BASE ?? "/api"`.
   - Extrair uma única função `streamSse(path, body, onEvent)` reutilizada por:
     - `streamAdventureAction(adventureId, content, onEvent)`
     - `resolveAdventureRoll(adventureId, pendingRollId, onEvent)`
     - `pullOllamaModel(model, onEvent)`
   - Espelhar todos os contratos da seção 8 de `docs/PRD.md` (`Scenario`, `Adventure`, `AdventureCharacter`, `AdventureMessage`, `PendingRoll`, `Health`, `LoreDocument`, `ModelInfo`, `RagMode`).

2. **Centralizar idioma PT-BR e formatação (`lib/i18n.ts`, `lib/format.ts`):**
   - Garantir 100% PT-BR em rótulos, tooltips, status de lore (`na fila`, `indexando`, `pronto`, `somente lexical`, `erro`), fases de turno e `RollPrompt` (usar `Teste de ...` e `CD`, nunca `check` / `DC`).
   - Em `formatSceneText(content)`: remover seções iniciadas por `Escolhas:`, `Opções:`, `O que você faz:` (e também `Choices:`/`What do you do:` apenas como defesa defensiva invisível ao usuário).
   - Criar helper para identificar e renderizar falas de companheiros no padrão `[Nome]: "Fala..."` com destaque visual próprio no `SceneViewport`.

3. **Implementar 5 temas adaptativos (`styles/themes.css`):**
   - Definir variáveis CSS (`--bg-canvas`, `--bg-surface`, `--bg-elevated`, `--border`, `--text-primary`, `--text-muted`, `--accent`, `--accent-soft`, `--danger`, `--success`, `--warning`, `--font-display`) para:
     - `[data-theme="medieval"]` (pergaminho, âmbar, obsidiana)
     - `[data-theme="cyberpunk"]` (ciano neon, magenta, grafite)
     - `[data-theme="grimdark_fantasy"]` (carmesim escuro, cinza cinza, ferro)
     - `[data-theme="grimdark_scifi"]` (verde terminal, aço frio, ferrugem)
     - `[data-theme="historico_brasil"]` (ouro velho, azul colonial, pedra sabão)
   - Aplicar `data-theme={activeTheme}` no contêiner raiz em `App.tsx` (ao pré-visualizar no Hub ou jogar na Mesa).

4. **Construir Gestão do Ollama (`components/ollama/`):**
   - `OllamaStatusBar`: exibe badge de conexão (`Conectado` / `Desconectado`), modelo ativo (`chat_model`), status RAG (`Vetorial` / `Busca textual`) e botão `Configurar`.
   - `OllamaSettingsModal`:
     - Seleção de `ollama_host`, `chat_model`, `embed_model`, toggle `Usar modelo utilitário separado` e `utility_model`.
     - Campo para baixar novo modelo (`POST /api/models/pull/stream`) com barra de progresso em tempo real e atalho de 1 clique **"Baixar nomic-embed-text"** quando `embed_model_available === false`.
     - Exibição de mensagens de erro amigáveis em PT-BR e botão `Salvar Configuração` (`PUT /api/models/config`).

5. **Construir Hub de Aventuras (`components/hub/`):**
   - **Grade principal (destaques):** cards visuais amplos para `medieval`, `cyberpunk` e `grimdark_fantasy`, cada um com badge, resumo, arquétipos, moeda e dois CTAs: **Jogar Agora (Quick-Start)** e **Personalizar**.
   - **Seção *Outros Mundos*:** cards compactos para `grimdark_scifi` e `historico_brasil`.
   - **Wizard (`AdventureWizardModal`):** nome da aventura, seleção de heróis (ou uso do `quick_start_hero`), companheiros IA (0–3 com arquétipos do cenário), lore customizado vinculado e botão `Iniciar Aventura`.
   - **Aventuras Salvas (`SavedAdventuresList`):** cards com cenário, local, turnos, indicador de checkpoint e botões: `Retomar`, `Checkpoint`, `Renomear` e `Excluir`.

6. **Construir Biblioteca (`components/library/`):**
   - Drawer ou modal acessível pelo Hub com duas abas:
     - **Heróis:** CRUD completo em PT-BR (`HeroManager`) usando inventário estruturado e cenário preferido opcional.
     - **Lore (PDF/TXT):** upload drag-and-drop/input (`LorePanel`), status traduzido, número de chunks, botão `Reindexar` e botão `Excluir`.

7. **Construir Mesa de Jogo (`components/play/`):**
   - `PlayScreen`: cabeçalho compacto (`Voltar ao Hub`, título, selo do cenário, botão `Checkpoint`, status Ollama/RAG).
   - `GameHud`: fase atual, contagem de turnos, grupo, local e último resultado de dado (`sucesso` / `falha` / `rolado`).
   - `SceneViewport`: streaming em tempo real, indicador *"O Mestre está pensando..."* antes do 1º token e destaque visual para `[Companheiro]: ...`.
   - `RollPrompt`: cartão com atributo, perícia, motivo, fórmula, `CD` e botão `Rolar Dados`.
   - `QuickActions` + `ActionComposer`: envio por `Enter` ou clique na sugestão.
   - Coluna lateral com **3 abas**:
     - `Grupo & Inventário` (`PartyStatusTab`): barra de HP, barra de XP/Nível, moeda com `currency_label` do cenário, inventário com botão `Usar` para itens `consumable`.
     - `Mundo & Lore` (`WorldLoreTab`): local, objetivo, resumo da cena e documentos vinculados.
     - `Linha do Tempo` (`TimelineTab`): histórico recente expansível.
   - Exibir banner/aviso discreto com botão para baixar `nomic-embed-text` quando receber evento SSE `rag_notice`.

8. **Atualizar testes Vitest:**
   - Garantir cobertura de: renderização dos 5 cenários (3 destaques + 2 extras), Quick-Start e wizard, `PartyStatusTab` (HP/XP/moeda temática/uso de consumível), `LorePanel` (upload/reindex/delete em PT-BR) e `OllamaSettingsModal` (seleção + pull SSE).

## Armadilhas Conhecidas
- Não manter estilos inline pesados como no `App.tsx` legado; usar classes CSS organizadas em `styles/*.css`.
- Não chamar `http://127.0.0.1:8765/api` diretamente — usar sempre `/api` relativo para funcionar tanto com o proxy do Vite em dev quanto com o static mount do FastAPI no servidor único.
- Atualizar `frontend/index.html` (`lang="pt-BR"`, `<title>`) se ainda estiver em inglês ou com nome legado.
- Verificar responsividade em telas menores (mobile/tablet: empilhar painel lateral em abas abaixo da cena).

## Checklist de Verificação
- [ ] `frontend/src/App.tsx` atua apenas como orquestrador fino (sem componentes massivos inline).
- [ ] Os 5 temas aplicam `data-theme` e mudam claramente a identidade visual da UI.
- [ ] Zero strings de UI legadas em inglês (`check`, `DC`, `ready`, `indexing`).
- [ ] `useOllamaHealth` usa `chat_model_available` e `embed_model_available` do backend (sem falso aviso com `:latest`).
- [ ] Executar:
  ```bash
  bun run --cwd frontend build
  cd frontend && bun x vitest run
  ```
