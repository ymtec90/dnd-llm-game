import { afterEach, expect, test, vi } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { PartyStatusTab } from "./components/play/PartyStatusTab";
import type { AdventureCharacter } from "./types/game";

afterEach(cleanup);

test("renders PartyStatusTab with themed currency, HP/XP bars, and consumable use button", () => {
  const onUseItem = vi.fn();
  const mockCharacters: AdventureCharacter[] = [
    {
      id: 201,
      adventure_id: 5,
      hero_id: 1,
      name: "Kira Vale",
      ancestry: "Humana",
      character_class: "Netrunner",
      backstory: "Invasora do Subnível Zero",
      inventory_json: "[]",
      is_human: true,
      hp: 8,
      max_hp: 12,
      level: 2,
      xp: 50,
      currency: 150,
      inventory: [
        {
          id: "stim1",
          name: "Estimulante Bio-Sintético",
          type: "consumable",
          effect: "Cura 6 HP"
        },
        {
          id: "gun1",
          name: "Pistola de Pulso Compacta",
          type: "weapon",
          effect: "Arma leve (1d6)"
        }
      ]
    }
  ];

  render(
    <PartyStatusTab
      characters={mockCharacters}
      currencyLabel="Créditos (₡)"
      onUseItem={onUseItem}
    />
  );

  expect(screen.getByText("Kira Vale")).toBeTruthy();
  expect(screen.getByText("Humana Netrunner")).toBeTruthy();
  expect(screen.getByText("8/12")).toBeTruthy();
  expect(screen.getByText("Nível 2")).toBeTruthy();
  expect(screen.getByText("50/200 XP")).toBeTruthy();
  expect(screen.getByText("150 Créditos (₡)")).toBeTruthy();

  expect(screen.getByText("Estimulante Bio-Sintético")).toBeTruthy();
  expect(screen.getByText("Consumível · Cura 6 HP")).toBeTruthy();
  expect(screen.getByText("Pistola de Pulso Compacta")).toBeTruthy();
  expect(screen.getByText("Arma · Arma leve (1d6)")).toBeTruthy();

  const useButtons = screen.getAllByRole("button", { name: "Usar" });
  expect(useButtons.length).toBe(1);

  fireEvent.click(useButtons[0]);
  expect(onUseItem).toHaveBeenCalledWith(201, "stim1", "Estimulante Bio-Sintético");
});
