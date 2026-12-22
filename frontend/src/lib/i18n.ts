import type { ItemType, RagMode, ThemeId, TurnPhase } from "../types/game";

export const TRANSLATIONS = {
  appName: "DNDLLM26",
  appSubtitle: "Mestre de RPG Local com Ollama",
  library: "Biblioteca",
  configure: "Configurar",
  backToHub: "Voltar ao Hub",
  close: "Fechar",
  save: "Salvar",
  cancel: "Cancelar",
  delete: "Excluir",
  confirmDelete: "Confirmar",
  rename: "Renomear",
  resume: "Retomar",
  checkpoint: "Checkpoint",
  playNow: "Jogar Agora",
  customize: "Personalizar",
  startAdventure: "Iniciar Aventura",
  creatingAdventure: "Preparando aventura...",
  featuredWorlds: "Mundos em Destaque",
  otherWorlds: "Outros Mundos",
  savedAdventures: "Minhas Aventuras Salvas",
  noSavedAdventures: "Nenhuma aventura salva ainda. Escolha um mundo acima para começar.",
  quickStart: "Início Rápido",
  libraryParty: "Grupo da Biblioteca",
  adventureTitle: "Nome da Aventura (opcional)",
  adventureTitlePlaceholder: "Ex.: Sombras sobre o Portão",
  selectScenario: "Cenário",
  selectHeroes: "Selecionar Heróis",
  aiCompanions: "Companheiros de IA",
  aiCompanionsHint: "Escolha de 0 a 3 aliados gerados no estilo do cenário.",
  customLore: "Lore Customizado (opcional)",
  noHeroesHint: "Crie um herói na Biblioteca para montar um grupo personalizado.",
  noLoresHint: "Envie arquivos PDF ou TXT na aba Lore da Biblioteca.",
  refreshIndexingHint: "Aguarde a indexação ou clique em Atualizar índice na Biblioteca.",
  heroes: "Heróis",
  lore: "Lore",
  loreTabTitle: "Lore (PDF/TXT)",
  heroName: "Nome do Herói",
  ancestry: "Origem / Raça",
  characterClass: "Classe / Arquétipo",
  backstory: "Histórico",
  inventoryPlaceholder: "Itens separados por vírgula (ex.: Poção de Cura, Espada Curta, Tocha)",
  preferredScenario: "Cenário Preferido (opcional)",
  noPreference: "Sem preferência",
  human: "Controlado pelo Jogador",
  addHero: "Novo Herói",
  editHero: "Editar Herói",
  saveHero: "Salvar Herói",
  uploadLore: "Fazer upload de Lore (PDF/TXT)",
  uploadHint: "Arraste um arquivo .pdf ou .txt aqui, ou clique para selecionar.",
  noLores: "Nenhum documento enviado ainda.",
  refreshIndex: "Atualizar índice",
  deleteLore: "Excluir documento",
  connected: "Conectado",
  disconnected: "Desconectado",
  ragVector: "RAG Vetorial",
  ragLexical: "Busca textual",
  ollamaSettingsTitle: "Configuração do Ollama",
  ollamaHost: "Endereço do Ollama",
  chatModel: "Modelo de Chat (Mestre)",
  embedModel: "Modelo de Embeddings (RAG)",
  separateUtilityToggle: "Usar modelo utilitário separado",
  utilityModel: "Modelo Utilitário",
  saveConfig: "Salvar Configuração",
  downloadModelTitle: "Baixar Modelo no Ollama",
  downloadModelPlaceholder: "Ex.: llama3.2:3b ou qwen2.5:7b",
  downloadModel: "Baixar Modelo",
  downloadNomicCta: "Baixar nomic-embed-text",
  modelUnavailableHint: "O modelo de chat configurado não foi encontrado no Ollama local.",
  embedUnavailableHint: "Sem nomic-embed-text, o lore usa busca textual local automaticamente.",
  ollamaOfflineHint: "Não foi possível conectar ao Ollama local. Verifique se o serviço está em execução.",
  masterThinking: "O Mestre está pensando...",
  diceTest: "Teste de Dados",
  difficultyClass: "CD",
  rollDice: "Rolar Dados",
  suggestedActions: "Ações Sugeridas",
  describeAction: "Descreva o que seu personagem faz...",
  resolvePendingRoll: "Resolva o teste de dados pendente para continuar...",
  sendAction: "Enviar",
  tabParty: "Grupo & Inventário",
  tabWorld: "Mundo & Lore",
  tabTimeline: "Linha do Tempo",
  location: "Localização",
  objective: "Objetivo",
  sceneSummary: "Resumo da Cena",
  scenarioLorePack: "Pacote de Lore do Cenário",
  linkedDocuments: "Documentos Vinculados",
  noLinkedDocuments: "Nenhum documento customizado vinculado. Usando apenas o lore do cenário.",
  noMessages: "A aventura ainda não começou.",
  useItem: "Usar",
  emptyInventory: "Inventário vazio.",
  turns: "turnos",
  party: "grupo",
  lastRoll: "último dado",
  phaseLabel: "fase"
};

export function translateLoreStatus(status: string): string {
  switch (status) {
    case "queued":
      return "na fila";
    case "indexing":
      return "indexando";
    case "ready":
      return "pronto";
    case "lexical_only":
      return "somente lexical";
    case "error":
      return "erro";
    default:
      return status;
  }
}

export function translateItemType(type: ItemType | string): string {
  switch (type) {
    case "consumable":
      return "Consumível";
    case "weapon":
      return "Arma";
    case "armor":
      return "Armadura";
    case "utility":
    default:
      return "Utilidade";
  }
}

export function translateSpeaker(speaker: string): string {
  switch (speaker) {
    case "DM":
      return "Mestre";
    case "Player":
      return "Jogador";
    case "Roll":
      return "Dado";
    case "System":
      return "Sistema";
    default:
      return speaker;
  }
}

export function translatePhase(phase: TurnPhase): string {
  switch (phase) {
    case "checking":
      return "Avaliando ação...";
    case "dm_streaming":
      return "Mestre narrando...";
    case "utility_analyzing":
      return "Atualizando cena e escolhas...";
    case "rolling":
      return "Resolvendo rolagem...";
    case "roll_required":
      return "Teste de dados pendente";
    case "idle":
    default:
      return "Pronto";
  }
}

export function translateOutcome(outcome: string): string {
  switch (outcome.toLowerCase()) {
    case "sucesso":
      return "Sucesso";
    case "falha":
      return "Falha";
    case "rolado":
    default:
      return "Rolado";
  }
}

export function translateRagMode(mode: RagMode): string {
  return mode === "vector" ? TRANSLATIONS.ragVector : TRANSLATIONS.ragLexical;
}

export function translateThemeLabel(theme: ThemeId): string {
  switch (theme) {
    case "medieval":
      return "Medieval";
    case "cyberpunk":
      return "Cyberpunk";
    case "grimdark_fantasy":
      return "Grimdark";
    case "grimdark_scifi":
      return "Sci-Fi Sombrio";
    case "historico_brasil":
      return "Brasil 1789";
  }
}
