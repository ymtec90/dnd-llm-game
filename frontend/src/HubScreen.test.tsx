import { afterEach, expect, test, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { AdventureWizardModal } from "./components/hub/AdventureWizardModal";
import { HubScreen } from "./components/hub/HubScreen";
import type { AdventureSummary, HealthResponse, Hero, LoreDocument, Scenario } from "./types/game";

afterEach(cleanup);

const mockScenarios: Scenario[] = [
  {
    id: "medieval",
    featured: true,
    name: "As Fronteiras de Valdris",
    subtitle: "Fantasia Medieval Clássica",
    description: "Ruínas seladas e guildas rivais.",
    theme: "medieval",
    currency_label: "PO",
    archetypes: ["Guerreiro", "Mago", "Ladino"],
    starter_items: [],
    quick_start_hero: {
      name: "Alaric Montemor",
      ancestry: "Humano",
      character_class: "Patrulheiro",
      backstory: "Batedor experiente.",
      inventory: []
    },
    opening_hook: "A garoa escorre sobre o Portão."
  },
  {
    id: "cyberpunk",
    featured: true,
    name: "Neo-Veridian 2099",
    subtitle: "Distopia Cyberpunk Neon",
    description: "Chuva ácida e megacorporações.",
    theme: "cyberpunk",
    currency_label: "Créditos (₡)",
    archetypes: ["Netrunner", "Solo", "Técnico"],
    starter_items: [],
    quick_start_hero: {
      name: 'Kira "Glitch" Vale',
      ancestry: "Humana",
      character_class: "Netrunner",
      backstory: "Ex-analista de segurança.",
      inventory: []
    },
    opening_hook: "O néon ciano reflete nas poças."
  },
  {
    id: "grimdark_fantasy",
    featured: true,
    name: "Cinzas da Coroa Quebrada",
    subtitle: "Grimdark Fantasy",
    description: "Mundo brutal e moralmente cinzento.",
    theme: "grimdark_fantasy",
    currency_label: "Coroas de Ferro",
    archetypes: ["Inquisidor", "Mercenário Quebrado", "Ocultista"],
    starter_items: [],
    quick_start_hero: {
      name: "Varek de Cinzaval",
      ancestry: "Humano",
      character_class: "Caçador de Bruxas",
      backstory: "Sobrevivente da peste.",
      inventory: []
    },
    opening_hook: "As sinetas dobram sob a névoa."
  },
  {
    id: "grimdark_scifi",
    featured: false,
    name: "Aegis-9: Deriva no Vazio",
    subtitle: "Grimdark Sci-Fi",
    description: "Nave em deriva com oxigênio escasso.",
    theme: "grimdark_scifi",
    currency_label: "Créditos de Bordo",
    archetypes: ["Engenheiro de Casco", "Fuzileiro Naval"],
    starter_items: [],
    quick_start_hero: {
      name: "Rhea Vex",
      ancestry: "Humana",
      character_class: "Engenheira de Casco",
      backstory: "Técnica de manutenção.",
      inventory: []
    },
    opening_hook: "O alarme de despressurização soa."
  },
  {
    id: "historico_brasil",
    featured: false,
    name: "Vila Rica 1789",
    subtitle: "Brasil Colonial",
    description: "Conspirações da Inconfidência Mineira.",
    theme: "historico_brasil",
    currency_label: "Réis",
    archetypes: ["Alferes", "Boticário", "Tropeiro"],
    starter_items: [],
    quick_start_hero: {
      name: "Tomás de Albuquerque",
      ancestry: "Humano",
      character_class: "Escrevente Inconfidente",
      backstory: "Mensageiro discreto.",
      inventory: []
    },
    opening_hook: "Os sinos de Vila Rica tocam ao entardecer."
  }
];

const mockHealth: HealthResponse = {
  status: "ok",
  ollama: "ok",
  ollama_host: "http://127.0.0.1:11434",
  chat_model: "llama3.2:3b",
  utility_model: "llama3.2:3b",
  effective_utility_model: "llama3.2:3b",
  use_separate_utility_model: false,
  embed_model: "nomic-embed-text",
  models: ["llama3.2:3b", "nomic-embed-text"],
  chat_model_available: true,
  embed_model_available: true,
  rag_mode: "vector"
};

const mockAdventures: AdventureSummary[] = [
  {
    id: 42,
    title: "Eco no Subnível Zero",
    scenario_id: "cyberpunk",
    scenario_name: "Neo-Veridian 2099",
    theme: "cyberpunk",
    setting: "Neo-Veridian 2099",
    tone: "Noir urbano",
    currency_label: "Créditos (₡)",
    current_location: "Boate Pulso Ácido",
    active_objective: "Encontrar o mensageiro",
    scene_summary: "Chuva ácida na entrada.",
    choices_json: "[]",
    choices: [],
    parent_adventure_id: 10,
    turn_count: 6,
    character_count: 2,
    created_at: "2026-12-21T10:00:00Z",
    updated_at: "2026-12-21T12:00:00Z"
  }
];

test("renders 3 featured worlds, 2 other worlds, quick-start, and saved adventure actions", async () => {
  const onQuickStart = vi.fn();
  const onCustomize = vi.fn();
  const onResume = vi.fn();
  const onCheckpoint = vi.fn();
  const onDelete = vi.fn().mockResolvedValue(true);

  render(
    <HubScreen
      scenarios={mockScenarios}
      adventures={mockAdventures}
      health={mockHealth}
      healthLoading={false}
      adventuresLoading={false}
      creatingAdventure={false}
      onQuickStart={onQuickStart}
      onCustomize={onCustomize}
      onPreviewTheme={vi.fn()}
      onOpenLibrary={vi.fn()}
      onOpenOllamaSettings={vi.fn()}
      onResumeAdventure={onResume}
      onCheckpointAdventure={onCheckpoint}
      onRenameAdventure={vi.fn().mockResolvedValue(true)}
      onDeleteAdventure={onDelete}
    />
  );

  const featuredSection = screen.getByRole("region", { name: "Mundos em Destaque" });
  expect(within(featuredSection).getByText("As Fronteiras de Valdris")).toBeTruthy();
  expect(within(featuredSection).getByText("Neo-Veridian 2099")).toBeTruthy();
  expect(within(featuredSection).getByText("Cinzas da Coroa Quebrada")).toBeTruthy();

  const otherSection = screen.getByRole("region", { name: "Outros Mundos" });
  expect(within(otherSection).getByText("Aegis-9: Deriva no Vazio")).toBeTruthy();
  expect(within(otherSection).getByText("Vila Rica 1789")).toBeTruthy();

  const quickButtons = within(featuredSection).getAllByRole("button", { name: "Jogar Agora" });
  fireEvent.click(quickButtons[1]);
  expect(onQuickStart).toHaveBeenCalledWith(mockScenarios[1]);

  const customizeButtons = within(featuredSection).getAllByRole("button", { name: "Personalizar" });
  fireEvent.click(customizeButtons[0]);
  expect(onCustomize).toHaveBeenCalledWith(mockScenarios[0]);

  const savedSection = screen.getByRole("region", { name: "Minhas Aventuras Salvas" });
  expect(within(savedSection).getByText("Eco no Subnível Zero")).toBeTruthy();

  fireEvent.click(within(savedSection).getByRole("button", { name: "Retomar" }));
  expect(onResume).toHaveBeenCalledWith(42);

  fireEvent.click(within(savedSection).getByRole("button", { name: "Checkpoint" }));
  expect(onCheckpoint).toHaveBeenCalledWith(42);

  fireEvent.click(within(savedSection).getByRole("button", { name: "Excluir" }));
  fireEvent.click(within(savedSection).getByRole("button", { name: "Confirmar" }));
  await waitFor(() => {
    expect(onDelete).toHaveBeenCalledWith(42);
  });
});

test("AdventureWizardModal creates adventure with scenario archetypes and custom lore", () => {
  const onCreate = vi.fn().mockResolvedValue(undefined);
  const heroes: Hero[] = [
    {
      id: 1,
      name: "Kira",
      ancestry: "Humana",
      character_class: "Netrunner",
      backstory: "Hacker",
      inventory_json: "[]",
      inventory: [],
      is_human: true
    }
  ];
  const loreDocs: LoreDocument[] = [
    { id: 7, filename: "neo_veridian_extra.txt", status: "lexical_only", chunks: 4 },
    { id: 8, filename: "pendente.pdf", status: "indexing", chunks: 0 }
  ];

  render(
    <AdventureWizardModal
      open={true}
      scenarios={mockScenarios}
      initialScenarioId="cyberpunk"
      heroes={heroes}
      loreDocuments={loreDocs}
      creating={false}
      onClose={vi.fn()}
      onCreate={onCreate}
    />
  );

  fireEvent.change(screen.getByPlaceholderText("Ex.: Sombras sobre o Portão"), {
    target: { value: "Corrida Noturna" }
  });

  fireEvent.change(screen.getByLabelText(/Companheiros de IA/i), {
    target: { value: "2" }
  });

  expect(screen.getByLabelText("Arquétipo do Companheiro 1")).toBeTruthy();
  expect(screen.getByLabelText("Arquétipo do Companheiro 2")).toBeTruthy();

  const lexicalCheckbox = screen.getByLabelText(/neo_veridian_extra\.txt/i) as HTMLInputElement;
  const indexingCheckbox = screen.getByLabelText(/pendente\.pdf/i) as HTMLInputElement;
  expect(lexicalCheckbox.disabled).toBe(false);
  expect(indexingCheckbox.disabled).toBe(true);

  fireEvent.click(lexicalCheckbox);
  fireEvent.click(screen.getByRole("button", { name: "Iniciar Aventura" }));

  expect(onCreate).toHaveBeenCalledWith({
    scenario_id: "cyberpunk",
    title: "Corrida Noturna",
    quick_start: true,
    hero_ids: [],
    ai_companions_count: 2,
    ai_companions_archetypes: ["Netrunner", "Solo"],
    lore_document_ids: [7]
  });
});
