# frontend/AGENTS.md — Regras do Frontend React/Vite

Complementa o [`AGENTS.md`](../AGENTS.md) raiz e implementa os requisitos de [`docs/PRD.md`](../docs/PRD.md) (seções 4, 8, 9 e 10).

## Stack e Arquitetura Alvo
- React 19 + TypeScript 6 + Vite 8 + Bun + `lucide-react` + Vitest (`happy-dom`) + `@testing-library/react`.
- **Modularidade obrigatória:** não concentrar telas, modais, hooks e parsers dentro de `src/App.tsx`. Distribuir responsabilidades em:
  - `src/types/game.ts` — contratos TypeScript alinhados aos endpoints `/api/*`.
  - `src/lib/api.ts` — cliente HTTP e leitor SSE reutilizável.
  - `src/lib/i18n.ts` — todos os textos visíveis (100% PT-BR).
  - `src/lib/format.ts` — limpeza de texto de cena, escolhas PT-BR e parse defensivo de inventário.
  - `src/hooks/` — `useOllamaHealth`, `useAdventure`, `useToasts`.
  - `src/components/ollama/` — status e modal/drawer de configuração e pull SSE de modelos.
  - `src/components/hub/` — Hub de Aventuras, cards dos 5 cenários, wizard de criação e lista de saves.
  - `src/components/library/` — Biblioteca de Heróis (CRUD) e Upload/Índice de Lore PDF/TXT.
  - `src/components/play/` — Mesa de Jogo, HUD, `SceneViewport`, `RollPrompt`, `QuickActions`, `ActionComposer` e abas laterais (`Grupo & Inventário`, `Mundo & Lore`, `Linha do Tempo`).
  - `src/components/ui/` — primitivas e toasts.
  - `src/styles/` — `base.css`, `themes.css`, `hub.css`, `play.css`.

## Convenções Obrigatórias
1. **API relativa `/api`:** usar `import.meta.env.VITE_API_BASE ?? "/api"` como padrão. Em desenvolvimento, o proxy do `vite.config.ts` encaminha `/api` para `http://127.0.0.1:8765`; em modo servidor único, o FastAPI serve o build e `/api` na mesma origem.
2. **Temas adaptativos via CSS variables:** aplicar `data-theme` (`medieval`, `cyberpunk`, `grimdark_fantasy`, `grimdark_scifi`, `historico_brasil`) no elemento raiz da aplicação/mesa, usando tokens definidos em `src/styles/themes.css`. Evitar blocos extensos de estilos `style={{ ... }}` inline.
3. **Experiência em 2 telas:**
   - **Hub de Aventuras:** destaques para `medieval`, `cyberpunk` e `grimdark_fantasy`; seção secundária *Outros Mundos* para `grimdark_scifi` e `historico_brasil`; aventuras salvas (retomar, checkpoint, renomear, excluir); acesso fácil ao Ollama e à Biblioteca.
   - **Mesa de Jogo:** painel lateral organizado em **3 abas** (`Grupo & Inventário`, `Mundo & Lore`, `Linha do Tempo`).
4. **PT-BR exclusivo:** eliminar qualquer texto legado em inglês (ex: `check`, `ready`, `indexing`, `DC` quando exibido sem contexto — preferir `CD` para Classe de Dificuldade). O limpador de cena (`formatSceneText`) deve filtrar seções `Escolhas:`/`Opções:` em PT-BR e destacar falas `[Companheiro]: ...`.
5. **Streaming SSE resiliente:** tratar todos os eventos (`phase`, `rag_notice`, `narration`, `narration_delta`, `roll_required`, `roll_result`, `choices_updated`, `status_updates`, `pull_progress`, `error`, `done`) em uma função única compartilhada de leitura SSE em `src/lib/api.ts`.
6. **Testes Vitest:** testar componentes isolados (cards de cenário, wizard/Quick-Start, inventário/uso de consumíveis, upload de lore, modal Ollama) mockando `src/lib/api.ts` — sem exigir backend ou Ollama rodando.
