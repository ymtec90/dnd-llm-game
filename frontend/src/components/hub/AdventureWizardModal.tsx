import { useEffect, useMemo, useState } from "react";
import { Loader2, Sparkles, X } from "lucide-react";
import { TRANSLATIONS, translateLoreStatus } from "../../lib/i18n";
import type {
  AdventureCreatePayload,
  Hero,
  LoreDocument,
  Scenario
} from "../../types/game";

type AdventureWizardModalProps = {
  open: boolean;
  scenarios: Scenario[];
  initialScenarioId: string;
  heroes: Hero[];
  loreDocuments: LoreDocument[];
  creating: boolean;
  onClose: () => void;
  onCreate: (payload: AdventureCreatePayload) => Promise<void>;
};

export function AdventureWizardModal({
  open,
  scenarios,
  initialScenarioId,
  heroes,
  loreDocuments,
  creating,
  onClose,
  onCreate
}: AdventureWizardModalProps) {
  const [scenarioId, setScenarioId] = useState(initialScenarioId);
  const [title, setTitle] = useState("");
  const [mode, setMode] = useState<"quick" | "custom">("quick");
  const [selectedHeroIds, setSelectedHeroIds] = useState<number[]>([]);
  const [companionsCount, setCompanionsCount] = useState(1);
  const [companionArchetypes, setCompanionArchetypes] = useState<string[]>([]);
  const [selectedLoreIds, setSelectedLoreIds] = useState<number[]>([]);

  useEffect(() => {
    if (!open) return;
    setScenarioId(initialScenarioId || scenarios[0]?.id || "medieval");
    setTitle("");
    setMode("quick");
    setSelectedHeroIds([]);
    setCompanionsCount(1);
    setSelectedLoreIds([]);
  }, [open, initialScenarioId, scenarios]);

  const activeScenario = useMemo(
    () => scenarios.find((item) => item.id === scenarioId) ?? scenarios[0],
    [scenarios, scenarioId]
  );

  useEffect(() => {
    if (!activeScenario) return;
    setCompanionArchetypes((prev) => {
      const next: string[] = [];
      for (let idx = 0; idx < 3; idx += 1) {
        const current = prev[idx];
        next.push(
          current && activeScenario.archetypes.includes(current)
            ? current
            : activeScenario.archetypes[idx % activeScenario.archetypes.length] ?? ""
        );
      }
      return next;
    });
  }, [activeScenario]);

  if (!open || !activeScenario) return null;

  function toggleHero(heroId: number) {
    setSelectedHeroIds((prev) =>
      prev.includes(heroId) ? prev.filter((id) => id !== heroId) : [...prev, heroId]
    );
  }

  function toggleLore(docId: number) {
    setSelectedLoreIds((prev) =>
      prev.includes(docId) ? prev.filter((id) => id !== docId) : [...prev, docId]
    );
  }

  function handleArchetypeChange(index: number, value: string) {
    setCompanionArchetypes((prev) => {
      const next = [...prev];
      next[index] = value;
      return next;
    });
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    const payload: AdventureCreatePayload = {
      scenario_id: activeScenario.id,
      title: title.trim() || undefined,
      quick_start: mode === "quick",
      hero_ids: mode === "custom" ? selectedHeroIds : [],
      ai_companions_count: companionsCount,
      ai_companions_archetypes: companionArchetypes.slice(0, companionsCount).filter(Boolean),
      lore_document_ids: selectedLoreIds
    };
    await onCreate(payload);
  }

  const canSubmit = !creating && (mode === "quick" || selectedHeroIds.length > 0 || companionsCount > 0);

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="wizard-modal-title">
      <div className="modal-panel wide">
        <div className="modal-header">
          <h3 id="wizard-modal-title" className="modal-title">
            <Sparkles size={20} />
            Criar Nova Aventura
          </h3>
          <button
            type="button"
            className="btn btn-ghost btn-icon btn-sm"
            onClick={onClose}
            aria-label={TRANSLATIONS.close}
          >
            <X size={18} />
          </button>
        </div>

        <form id="adventure-wizard-form" onSubmit={(e) => void handleSubmit(e)} className="modal-body">
          <div className="form-grid-2">
            <label className="field">
              <span className="field-label">{TRANSLATIONS.selectScenario}</span>
              <select
                className="select"
                value={activeScenario.id}
                onChange={(e) => setScenarioId(e.target.value)}
              >
                {scenarios.map((scenario) => (
                  <option key={scenario.id} value={scenario.id}>
                    {scenario.name} — {scenario.subtitle}
                  </option>
                ))}
              </select>
            </label>

            <label className="field">
              <span className="field-label">{TRANSLATIONS.adventureTitle}</span>
              <input
                className="input"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder={TRANSLATIONS.adventureTitlePlaceholder}
              />
            </label>
          </div>

          <div className="info-card">
            <div className="info-card-label">
              {activeScenario.subtitle} · Moeda: {activeScenario.currency_label}
            </div>
            <p className="info-card-value">{activeScenario.description}</p>
          </div>

          <div className="field">
            <span className="field-label">Formação do Grupo</span>
            <div className="tabs" role="tablist">
              <button
                type="button"
                role="tab"
                aria-selected={mode === "quick"}
                className={`tab-btn ${mode === "quick" ? "active" : ""}`}
                onClick={() => setMode("quick")}
              >
                {TRANSLATIONS.quickStart}
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={mode === "custom"}
                className={`tab-btn ${mode === "custom" ? "active" : ""}`}
                onClick={() => setMode("custom")}
              >
                {TRANSLATIONS.libraryParty}
              </button>
            </div>
          </div>

          {mode === "quick" ? (
            <div className="info-card">
              <div className="info-card-label">Herói Pronto do Cenário</div>
              <p className="info-card-value">
                <strong>{activeScenario.quick_start_hero.name}</strong> —{" "}
                {activeScenario.quick_start_hero.ancestry}{" "}
                {activeScenario.quick_start_hero.character_class}
              </p>
              <span className="muted" style={{ fontSize: "0.82rem" }}>
                {activeScenario.quick_start_hero.backstory}
              </span>
            </div>
          ) : (
            <div className="field">
              <span className="field-label">{TRANSLATIONS.selectHeroes}</span>
              {heroes.length === 0 ? (
                <div className="empty-card">{TRANSLATIONS.noHeroesHint}</div>
              ) : (
                <div className="selection-list">
                  {heroes.map((hero) => (
                    <label key={hero.id} className="selection-item">
                      <input
                        type="checkbox"
                        checked={selectedHeroIds.includes(hero.id)}
                        onChange={() => toggleHero(hero.id)}
                      />
                      <div className="selection-item-content">
                        <div className="selection-item-title">{hero.name}</div>
                        <div className="selection-item-sub">
                          {hero.ancestry} {hero.character_class}
                        </div>
                      </div>
                    </label>
                  ))}
                </div>
              )}
            </div>
          )}

          <div className="field">
            <label className="field-label" htmlFor="ai-companions-count">
              {TRANSLATIONS.aiCompanions}: <strong>{companionsCount}</strong>
            </label>
            <select
              id="ai-companions-count"
              className="select"
              value={companionsCount}
              onChange={(e) => setCompanionsCount(Number(e.target.value))}
            >
              <option value={0}>0 companheiros (solo)</option>
              <option value={1}>1 companheiro de IA</option>
              <option value={2}>2 companheiros de IA</option>
              <option value={3}>3 companheiros de IA</option>
            </select>
            <span className="muted" style={{ fontSize: "0.76rem" }}>
              {TRANSLATIONS.aiCompanionsHint}
            </span>

            {companionsCount > 0 ? (
              <div className="companion-grid">
                {Array.from({ length: companionsCount }).map((_, idx) => (
                  <label key={idx} className="field">
                    <span className="field-label">Arquétipo do Companheiro {idx + 1}</span>
                    <select
                      className="select"
                      value={companionArchetypes[idx] ?? ""}
                      onChange={(e) => handleArchetypeChange(idx, e.target.value)}
                    >
                      {activeScenario.archetypes.map((arch) => (
                        <option key={arch} value={arch}>
                          {arch}
                        </option>
                      ))}
                    </select>
                  </label>
                ))}
              </div>
            ) : null}
          </div>

          <div className="field">
            <span className="field-label">{TRANSLATIONS.customLore}</span>
            {loreDocuments.length === 0 ? (
              <div className="empty-card">{TRANSLATIONS.noLoresHint}</div>
            ) : (
              <div className="selection-list">
                {loreDocuments.map((doc) => {
                  const selectable = doc.status === "ready" || doc.status === "lexical_only";
                  return (
                    <label
                      key={doc.id}
                      className={`selection-item ${selectable ? "" : "disabled"}`}
                    >
                      <input
                        type="checkbox"
                        disabled={!selectable}
                        checked={selectedLoreIds.includes(doc.id)}
                        onChange={() => toggleLore(doc.id)}
                      />
                      <div className="selection-item-content">
                        <div className="selection-item-title">{doc.filename}</div>
                        <div className="selection-item-sub">
                          {translateLoreStatus(doc.status)} · {doc.chunks} trechos
                          {!selectable ? ` — ${TRANSLATIONS.refreshIndexingHint}` : ""}
                        </div>
                      </div>
                    </label>
                  );
                })}
              </div>
            )}
          </div>
        </form>

        <div className="modal-footer">
          <button type="button" className="btn" onClick={onClose} disabled={creating}>
            {TRANSLATIONS.cancel}
          </button>
          <button
            type="submit"
            form="adventure-wizard-form"
            className="btn btn-primary"
            disabled={!canSubmit}
          >
            {creating ? <Loader2 size={15} className="spin" /> : null}
            {creating ? TRANSLATIONS.creatingAdventure : TRANSLATIONS.startAdventure}
          </button>
        </div>
      </div>
    </div>
  );
}
