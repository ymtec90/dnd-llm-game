import { useState } from "react";
import { Pencil, Plus, Trash2, User } from "lucide-react";
import { parseInventory } from "../../lib/format";
import { TRANSLATIONS } from "../../lib/i18n";
import type { Hero, HeroCreatePayload, HeroUpdatePayload, Scenario } from "../../types/game";

type HeroManagerProps = {
  heroes: Hero[];
  scenarios: Scenario[];
  onCreateHero: (payload: HeroCreatePayload) => Promise<boolean>;
  onUpdateHero: (heroId: number, payload: HeroUpdatePayload) => Promise<boolean>;
  onDeleteHero: (heroId: number) => Promise<boolean>;
};

export function HeroManager({
  heroes,
  scenarios,
  onCreateHero,
  onUpdateHero,
  onDeleteHero
}: HeroManagerProps) {
  const [editingId, setEditingId] = useState<number | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState("");
  const [ancestry, setAncestry] = useState("Humano");
  const [characterClass, setCharacterClass] = useState("Guerreiro");
  const [backstory, setBackstory] = useState("");
  const [inventoryText, setInventoryText] = useState("Poção de Cura Menor, Espada Curta, Tocha");
  const [preferredScenarioId, setPreferredScenarioId] = useState("");
  const [isHuman, setIsHuman] = useState(true);
  const [saving, setSaving] = useState(false);

  function resetForm() {
    setEditingId(null);
    setName("");
    setAncestry("Humano");
    setCharacterClass("Guerreiro");
    setBackstory("");
    setInventoryText("Poção de Cura Menor, Espada Curta, Tocha");
    setPreferredScenarioId("");
    setIsHuman(true);
    setShowForm(false);
  }

  function startEdit(hero: Hero) {
    setEditingId(hero.id);
    setName(hero.name);
    setAncestry(hero.ancestry);
    setCharacterClass(hero.character_class);
    setBackstory(hero.backstory);
    const items = parseInventory(hero.inventory ?? hero.inventory_json);
    setInventoryText(items.map((item) => item.name).join(", "));
    setPreferredScenarioId(hero.preferred_scenario_id ?? "");
    setIsHuman(hero.is_human);
    setShowForm(true);
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    if (!name.trim()) return;
    setSaving(true);
    const inventory = inventoryText
      .split(",")
      .map((item) => item.trim())
      .filter(Boolean);

    const payload: HeroCreatePayload = {
      name: name.trim(),
      ancestry: ancestry.trim() || "Humano",
      character_class: characterClass.trim() || "Guerreiro",
      backstory: backstory.trim() || "Um aventureiro pronto para a próxima jornada.",
      inventory,
      is_human: isHuman,
      preferred_scenario_id: preferredScenarioId || null
    };

    const ok =
      editingId !== null
        ? await onUpdateHero(editingId, payload)
        : await onCreateHero(payload);

    setSaving(false);
    if (ok) {
      resetForm();
    }
  }

  return (
    <div className="hub-section">
      <div className="lore-toolbar">
        <span className="muted" style={{ fontSize: "0.82rem" }}>
          {heroes.length} herói(s) na biblioteca
        </span>
        <button
          type="button"
          className="btn btn-primary btn-sm"
          onClick={() => {
            if (showForm && editingId === null) {
              resetForm();
            } else {
              resetForm();
              setShowForm(true);
            }
          }}
        >
          <Plus size={14} />
          {TRANSLATIONS.addHero}
        </button>
      </div>

      {showForm ? (
        <form onSubmit={(e) => void handleSubmit(e)} className="hero-card">
          <div className="info-card-label">
            {editingId !== null ? TRANSLATIONS.editHero : TRANSLATIONS.addHero}
          </div>

          <label className="field">
            <span className="field-label">{TRANSLATIONS.heroName}</span>
            <input
              className="input"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Ex.: Alaric Montemor"
              required
            />
          </label>

          <div className="form-grid-2">
            <label className="field">
              <span className="field-label">{TRANSLATIONS.ancestry}</span>
              <input
                className="input"
                value={ancestry}
                onChange={(e) => setAncestry(e.target.value)}
              />
            </label>
            <label className="field">
              <span className="field-label">{TRANSLATIONS.characterClass}</span>
              <input
                className="input"
                value={characterClass}
                onChange={(e) => setCharacterClass(e.target.value)}
              />
            </label>
          </div>

          <label className="field">
            <span className="field-label">{TRANSLATIONS.preferredScenario}</span>
            <select
              className="select"
              value={preferredScenarioId}
              onChange={(e) => setPreferredScenarioId(e.target.value)}
            >
              <option value="">{TRANSLATIONS.noPreference}</option>
              {scenarios.map((scenario) => (
                <option key={scenario.id} value={scenario.id}>
                  {scenario.name}
                </option>
              ))}
            </select>
          </label>

          <label className="field">
            <span className="field-label">{TRANSLATIONS.backstory}</span>
            <textarea
              className="textarea"
              value={backstory}
              onChange={(e) => setBackstory(e.target.value)}
              placeholder="Conte brevemente a origem e motivação do personagem..."
            />
          </label>

          <label className="field">
            <span className="field-label">Inventário</span>
            <input
              className="input"
              value={inventoryText}
              onChange={(e) => setInventoryText(e.target.value)}
              placeholder={TRANSLATIONS.inventoryPlaceholder}
            />
          </label>

          <label className="toggle-row">
            <span>{TRANSLATIONS.human}</span>
            <input
              type="checkbox"
              checked={isHuman}
              onChange={(e) => setIsHuman(e.target.checked)}
            />
          </label>

          <div className="banner-actions" style={{ justifyContent: "flex-end" }}>
            <button type="button" className="btn btn-sm" onClick={resetForm}>
              {TRANSLATIONS.cancel}
            </button>
            <button type="submit" className="btn btn-primary btn-sm" disabled={saving || !name.trim()}>
              {TRANSLATIONS.saveHero}
            </button>
          </div>
        </form>
      ) : null}

      {heroes.length === 0 ? (
        <div className="empty-card">Nenhum herói cadastrado ainda.</div>
      ) : (
        heroes.map((hero) => {
          const items = parseInventory(hero.inventory ?? hero.inventory_json);
          const scenarioName = scenarios.find((s) => s.id === hero.preferred_scenario_id)?.name;
          return (
            <article key={hero.id} className="hero-card">
              <div className="hero-card-header">
                <div>
                  <div className="selection-item-title">
                    <User size={13} /> {hero.name}
                  </div>
                  <div className="selection-item-sub">
                    {hero.ancestry} {hero.character_class}
                    {scenarioName ? ` · ${scenarioName}` : ""}
                  </div>
                </div>
                <div className="banner-actions">
                  <button
                    type="button"
                    className="btn btn-icon btn-sm"
                    onClick={() => startEdit(hero)}
                    title={TRANSLATIONS.editHero}
                    aria-label={`Editar ${hero.name}`}
                  >
                    <Pencil size={13} />
                  </button>
                  <button
                    type="button"
                    className="btn btn-danger btn-icon btn-sm"
                    onClick={() => void onDeleteHero(hero.id)}
                    title={TRANSLATIONS.delete}
                    aria-label={`Excluir ${hero.name}`}
                  >
                    <Trash2 size={13} />
                  </button>
                </div>
              </div>
              <p className="scenario-card-desc">{hero.backstory}</p>
              {items.length > 0 ? (
                <div className="scenario-archetypes">
                  {items.map((item) => (
                    <span key={item.id} className="chip">
                      {item.name}
                    </span>
                  ))}
                </div>
              ) : null}
            </article>
          );
        })
      )}
    </div>
  );
}
