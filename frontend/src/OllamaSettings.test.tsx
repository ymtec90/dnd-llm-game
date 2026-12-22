import { afterEach, expect, test, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { OllamaSettingsModal } from "./components/ollama/OllamaSettingsModal";
import { formatSceneText, parseInventory, parseSceneBlocks } from "./lib/format";
import type { HealthResponse } from "./types/game";

afterEach(cleanup);

const baseHealth: HealthResponse = {
  status: "ok",
  ollama: "ok",
  ollama_host: "http://127.0.0.1:11434",
  chat_model: "llama3.2:3b",
  utility_model: "llama3.2:3b",
  effective_utility_model: "llama3.2:3b",
  use_separate_utility_model: false,
  embed_model: "nomic-embed-text",
  models: ["llama3.2:3b", "qwen2.5:7b"],
  chat_model_available: true,
  embed_model_available: false,
  rag_mode: "lexical_fallback"
};

test("OllamaSettingsModal shows 1-click nomic-embed-text pull, progress bar, and config save", () => {
  const onSaveConfig = vi.fn().mockResolvedValue(true);
  const onPullModel = vi.fn().mockResolvedValue(true);

  render(
    <OllamaSettingsModal
      open={true}
      health={baseHealth}
      modelsDetailed={[
        { name: "llama3.2:3b", size: 2000000000, modified_at: null, digest: null },
        { name: "qwen2.5:7b", size: 4700000000, modified_at: null, digest: null }
      ]}
      savingConfig={false}
      pullingModel="nomic-embed-text"
      pullProgress={{
        model: "nomic-embed-text",
        status: "Baixando camadas",
        completed: 50,
        total: 100,
        percent: 50
      }}
      pullError={null}
      onClose={vi.fn()}
      onRefresh={vi.fn()}
      onSaveConfig={onSaveConfig}
      onPullModel={onPullModel}
    />
  );

  expect(screen.getByText("50%")).toBeTruthy();
  expect(screen.getByText(/Baixando camadas/)).toBeTruthy();

  const toggle = screen.getByLabelText("Usar modelo utilitário separado");
  fireEvent.click(toggle);

  const utilityInput = screen.getByLabelText("Modelo Utilitário");
  fireEvent.change(utilityInput, { target: { value: "qwen2.5:7b" } });

  fireEvent.click(screen.getByRole("button", { name: "Salvar Configuração" }));

  expect(onSaveConfig).toHaveBeenCalledWith({
    ollama_host: "http://127.0.0.1:11434",
    chat_model: "llama3.2:3b",
    embed_model: "nomic-embed-text",
    use_separate_utility_model: true,
    utility_model: "qwen2.5:7b"
  });
});

test("OllamaSettingsModal triggers 1-click nomic-embed-text download when missing", () => {
  const onPullModel = vi.fn().mockResolvedValue(true);

  render(
    <OllamaSettingsModal
      open={true}
      health={baseHealth}
      modelsDetailed={[]}
      savingConfig={false}
      pullingModel={null}
      pullProgress={null}
      pullError={null}
      onClose={vi.fn()}
      onRefresh={vi.fn()}
      onSaveConfig={vi.fn().mockResolvedValue(true)}
      onPullModel={onPullModel}
    />
  );

  fireEvent.click(screen.getByRole("button", { name: "Baixar nomic-embed-text" }));
  expect(onPullModel).toHaveBeenCalledWith("nomic-embed-text");
});

test("format helpers strip PT-BR choices, parse companion speech, and normalize inventory", () => {
  const rawScene = [
    "A chuva cai sobre o beco iluminado.",
    '[Kira]: "Ouvi um drone atrás da porta."',
    "",
    "Escolhas:",
    "1. Esconder-se atrás da lixeira.",
    "2. Sacar a pistola."
  ].join("\n");

  expect(formatSceneText(rawScene)).toBe(
    'A chuva cai sobre o beco iluminado.\n[Kira]: "Ouvi um drone atrás da porta."'
  );

  expect(parseSceneBlocks(rawScene)).toEqual([
    { kind: "narration", text: "A chuva cai sobre o beco iluminado." },
    { kind: "companion", speaker: "Kira", text: '"Ouvi um drone atrás da porta."' }
  ]);

  const inv = parseInventory("Poção de Cura Menor, Espada Curta, Tocha");
  expect(inv.map((i) => i.type)).toEqual(["consumable", "weapon", "utility"]);
});
