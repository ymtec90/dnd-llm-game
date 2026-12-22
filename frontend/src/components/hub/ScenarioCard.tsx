import { Coins, Play, SlidersHorizontal, Sparkles } from "lucide-react";
import { TRANSLATIONS, translateThemeLabel } from "../../lib/i18n";
import type { Scenario, ThemeId } from "../../types/game";

type ScenarioCardProps = {
  scenario: Scenario;
  variant?: "featured" | "compact";
  busy?: boolean;
  onQuickStart: (scenario: Scenario) => void;
  onCustomize: (scenario: Scenario) => void;
  onPreviewTheme: (theme: ThemeId) => void;
};

export function ScenarioCard({
  scenario,
  variant = "featured",
  busy = false,
  onQuickStart,
  onCustomize,
  onPreviewTheme
}: ScenarioCardProps) {
  const archetypes = variant === "featured" ? scenario.archetypes.slice(0, 5) : scenario.archetypes.slice(0, 3);

  return (
    <article
      className={`scenario-card ${variant === "compact" ? "compact" : ""}`}
      data-theme={scenario.theme}
      onMouseEnter={() => onPreviewTheme(scenario.theme)}
      onFocus={() => onPreviewTheme(scenario.theme)}
    >
      <div className="scenario-card-top">
        <span className={`badge ${scenario.featured ? "badge-accent" : "badge-muted"}`}>
          {scenario.featured ? <Sparkles size={12} /> : null}
          {translateThemeLabel(scenario.theme)}
        </span>
        <span className="badge badge-muted">
          <Coins size={12} />
          {scenario.currency_label}
        </span>
      </div>

      <div>
        <div className="scenario-card-subtitle">{scenario.subtitle}</div>
        <h3 className="scenario-card-title">{scenario.name}</h3>
      </div>

      <p className="scenario-card-desc">{scenario.description}</p>

      <div className="scenario-archetypes">
        {archetypes.map((archetype) => (
          <span key={archetype} className="chip">
            {archetype}
          </span>
        ))}
      </div>

      {variant === "featured" ? (
        <div className="scenario-hero-hint">
          <strong>{TRANSLATIONS.quickStart}:</strong> {scenario.quick_start_hero.name} (
          {scenario.quick_start_hero.character_class})
        </div>
      ) : null}

      <div className="scenario-card-actions">
        <button
          type="button"
          className="btn btn-primary btn-sm"
          onClick={() => onQuickStart(scenario)}
          disabled={busy}
        >
          <Play size={14} />
          {TRANSLATIONS.playNow}
        </button>
        <button
          type="button"
          className="btn btn-sm"
          onClick={() => onCustomize(scenario)}
          disabled={busy}
        >
          <SlidersHorizontal size={14} />
          {TRANSLATIONS.customize}
        </button>
      </div>
    </article>
  );
}
