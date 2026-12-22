import { afterEach, expect, test, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { LorePanel } from "./components/library/LorePanel";
import { TRANSLATIONS } from "./lib/i18n";

afterEach(cleanup);

test("renders LorePanel with PT-BR status badges and delete button", () => {
  const onDeleteLore = vi.fn();
  const mockLore = [
    { id: 1, filename: "aventura1.txt", status: "ready", chunks: 5 },
    { id: 2, filename: "aventura2.pdf", status: "indexing", chunks: 0 },
    { id: 3, filename: "notas.txt", status: "lexical_only", chunks: 3 },
    { id: 4, filename: "quebrado.pdf", status: "error", chunks: 0, error: "Falha ao ler PDF." }
  ];

  render(
    <LorePanel
      lore={mockLore}
      onUploadLore={vi.fn()}
      onRefreshLoreIndex={vi.fn()}
      onDeleteLore={onDeleteLore}
    />
  );

  expect(screen.getByText(TRANSLATIONS.uploadLore)).toBeTruthy();
  expect(screen.getByText("pronto · 5 trechos")).toBeTruthy();
  expect(screen.getByText("indexando · 0 trechos")).toBeTruthy();
  expect(screen.getByText("somente lexical · 3 trechos")).toBeTruthy();
  expect(screen.getByText("erro · 0 trechos")).toBeTruthy();
  expect(screen.queryByText(/ready ·/i)).toBeNull();
  expect(screen.queryByText(/indexing ·/i)).toBeNull();

  fireEvent.click(screen.getByRole("button", { name: "Excluir aventura1.txt" }));
  expect(onDeleteLore).toHaveBeenCalledWith(1);
});

test("triggers onUploadLore when a file is selected", () => {
  const onUploadLore = vi.fn();

  render(
    <LorePanel
      lore={[]}
      onUploadLore={onUploadLore}
      onRefreshLoreIndex={vi.fn()}
    />
  );

  const fileInput = screen
    .getByText(TRANSLATIONS.uploadLore)
    .parentElement?.querySelector("input[type='file']");
  expect(fileInput).toBeTruthy();
  if (fileInput) {
    const file = new File(["conteúdo"], "my_adventure.txt", { type: "text/plain" });
    fireEvent.change(fileInput, { target: { files: [file] } });
    expect(onUploadLore).toHaveBeenCalledWith(file);
  }
});

test("triggers onRefreshLoreIndex when refresh button is clicked", () => {
  const onRefreshLoreIndex = vi.fn();

  render(
    <LorePanel
      lore={[]}
      onUploadLore={vi.fn()}
      onRefreshLoreIndex={onRefreshLoreIndex}
    />
  );

  fireEvent.click(screen.getByTitle("Atualizar índice"));
  expect(onRefreshLoreIndex).toHaveBeenCalled();
});
