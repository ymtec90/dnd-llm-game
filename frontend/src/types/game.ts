export type ThemeId =
  | "medieval"
  | "cyberpunk"
  | "grimdark_fantasy"
  | "grimdark_scifi"
  | "historico_brasil";

export type RagMode = "vector" | "lexical_fallback";

export type ItemType = "consumable" | "weapon" | "armor" | "utility";

export type InventoryItem = {
  id: string;
  name: string;
  type: ItemType;
  effect: string;
};

export type ScenarioQuickStartHero = {
  name: string;
  ancestry: string;
  character_class: string;
  backstory: string;
  inventory: InventoryItem[];
};

export type Scenario = {
  id: string;
  featured: boolean;
  name: string;
  subtitle: string;
  description: string;
  theme: ThemeId;
  currency_label: string;
  archetypes: string[];
  starter_items: InventoryItem[];
  quick_start_hero: ScenarioQuickStartHero;
  opening_hook: string;
};

export type ModelDetailed = {
  name: string;
  size: number | null;
  modified_at: string | null;
  digest: string | null;
};

export type OllamaConfig = {
  ollama_host: string;
  chat_model: string;
  utility_model: string;
  effective_utility_model: string;
  use_separate_utility_model: boolean;
  embed_model: string;
};

export type HealthResponse = OllamaConfig & {
  status: string;
  ollama: string;
  models: string[];
  chat_model_available: boolean;
  embed_model_available: boolean;
  rag_mode: RagMode;
};

export type ModelsResponse = OllamaConfig & {
  ollama: string;
  models: string[];
  models_detailed: ModelDetailed[];
  chat_model_available: boolean;
  embed_model_available: boolean;
};

export type OllamaConfigUpdatePayload = {
  ollama_host?: string;
  chat_model?: string;
  utility_model?: string;
  embed_model?: string;
  use_separate_utility_model?: boolean;
};

export type PullProgressEvent = {
  model: string;
  status: string;
  completed: number;
  total: number;
  percent: number;
};

export type Hero = {
  id: number;
  name: string;
  ancestry: string;
  character_class: string;
  backstory: string;
  inventory_json: string;
  inventory: InventoryItem[];
  is_human: boolean;
  preferred_scenario_id?: string | null;
  created_at?: string;
  updated_at?: string;
};

export type HeroCreatePayload = {
  name: string;
  ancestry: string;
  character_class: string;
  backstory: string;
  inventory: Array<InventoryItem | string>;
  is_human: boolean;
  preferred_scenario_id?: string | null;
};

export type HeroUpdatePayload = Partial<HeroCreatePayload>;

export type LoreDocumentStatus =
  | "queued"
  | "indexing"
  | "ready"
  | "lexical_only"
  | "error";

export type LoreDocument = {
  id: number;
  filename: string;
  status: LoreDocumentStatus | string;
  chunks: number;
  created_at?: string;
  error?: string | null;
};

export type AdventureSummary = {
  id: number;
  title: string;
  scenario_id: string;
  scenario_name: string;
  theme: ThemeId;
  setting: string;
  tone: string;
  currency_label: string;
  current_location: string;
  active_objective: string;
  scene_summary: string;
  choices_json: string;
  choices: string[];
  parent_adventure_id: number | null;
  turn_count: number;
  character_count: number;
  created_at: string;
  updated_at: string;
};

export type AdventureCharacter = {
  id: number;
  adventure_id: number;
  hero_id: number | null;
  name: string;
  ancestry: string;
  character_class: string;
  backstory: string;
  inventory_json: string;
  inventory: InventoryItem[];
  is_human: boolean;
  hp: number;
  max_hp: number;
  level: number;
  xp: number;
  currency: number;
};

export type AdventureMessage = {
  id: number;
  adventure_id: number;
  speaker: "DM" | "Player" | "Roll" | "System" | string;
  content: string;
  created_at: string;
};

export type PendingRoll = {
  id: number;
  adventure_id: number;
  action_text: string;
  formula: string;
  ability: string;
  skill?: string | null;
  dc: number;
  reason: string;
  narration: string;
  status: string;
};

export type RollResultEvent = {
  pending_roll_id: number;
  formula: string;
  rolls: number[];
  modifier: number;
  total: number;
  dc: number;
  outcome: "sucesso" | "falha" | "rolado" | string;
  reason: string;
};

export type AdventureDetail = {
  adventure: AdventureSummary;
  characters: AdventureCharacter[];
  messages: AdventureMessage[];
  choices: string[];
  pending_roll: PendingRoll | null;
  lore_documents: LoreDocument[];
  rag_mode?: RagMode;
};

export type AdventureCreatePayload = {
  scenario_id?: string;
  title?: string;
  setting?: string;
  tone?: string;
  hero_ids?: number[];
  lore_document_ids?: number[];
  quick_start?: boolean;
  ai_companions_count?: number;
  ai_companions_archetypes?: string[];
};

export type ChoicesUpdatedEvent = {
  choices: string[];
  location: string;
  objective: string;
  summary: string;
};

export type StatusUpdateItem = {
  character_id: number;
  name: string;
  xp_gained?: number;
  currency_gained?: number;
  hp_change?: number;
  level_up?: boolean;
  level?: number;
  items_added?: Array<InventoryItem | string>;
  items_removed?: Array<InventoryItem | string>;
};

export type ItemUseResponse = {
  status: string;
  used_item: InventoryItem;
  healing_applied: number;
  character: AdventureCharacter;
};

export type RagNotice = {
  mode: RagMode;
  message: string;
};

export type TurnPhase =
  | "idle"
  | "checking"
  | "dm_streaming"
  | "utility_analyzing"
  | "rolling"
  | "roll_required";

export type ToastTone = "info" | "success" | "warning" | "error";

export type ToastMessage = {
  id: string;
  tone: ToastTone;
  title?: string;
  message: string;
};

export type SseEventHandler = (event: string, payload: unknown) => void;
