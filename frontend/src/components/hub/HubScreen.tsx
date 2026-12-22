import { AlertTriangle, BookOpen, Compass, Globe2, History, Sparkles } from "lucide-react";
import { TRANSLATIONS } from "../../lib/i18n";
import type {
  AdventureSummary,
  HealthResponse,
  Scenario,
  ThemeId
} from "../../types/game";
import { OllamaStatusBar } from "../ollama/OllamaStatusBar";
import { SavedAdventuresList } from "./SavedAdventuresList";
import { ScenarioCard } from "./ScenarioCard";

type HubScreenProps = {
  scenarios: Scenario[];
  adventures: AdventureSummary[];
  health: HealthResponse | null;
  healthLoading: boolean;
  adventuresLoading: boolean;
  creatingAdventure: boolean;
  onQuickStart: (scenario: Scenario) => void;
  onCustomize: (scenario: Scenario) => void;
  onPreviewTheme: (theme: ThemeId) => void;
  onOpenLibrary: () => void;
  onOpenOllamaSettings: () => void;
  onResumeAdventure: (adventureId: number) => void;
  onCheckpointAdventure: (adventureId: number) => void;
  onRenameAdventure: (adventureId: number, title: string) => Promise<boolean>;
  onDeleteAdventure: (adventureId: number) => Promise<boolean>;
};

export function HubScreen({
  scenarios,
  adventures,
  health,
  healthLoading,
  adventuresLoading,
  creatingAdventure,
  onQuickStart,
  onCustomize,
  onPreviewTheme,
  onOpenLibrary,
  onOpenOllamaSettings,
  onResumeAdventure,
  onCheckpointAdventure,
  onRenameAdventure,
  onDeleteAdventure
}: HubScreenProps) {
  const featured = scenarios.filter((item) => item.featured);
  const others = scenarios.filter((item) => !item.featured);
  const isOffline = Boolean(!healthLoading && health && health.ollama !== "ok");
  const missingChat = Boolean(
    !healthLoading && health && health.ollama === "ok" && !health.chat_model_available
  );

  return (
    <div className="hub-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark" aria-hidden="true">
            <Compass size={20} />
          </div>
          <div>
            <h1 className="brand-title">{TRANSLATIONS.appName}</h1>
            <div className="brand-subtitle">{TRANSLATIONS.appSubtitle}</div>
          </div>
        </div>

        <div className="topbar-actions">
          <button type="button" className="btn btn-sm" onClick={onOpenLibrary}>
            <BookOpen size={15} />
            {TRANSLATIONS.library}
          </button>
          <OllamaStatusBar
            health={health}
            loading={healthLoading}
            onOpenSettings={onOpenOllamaSettings}
          />
        </div>
      </header>

      {isOffline ? (
        <div className="banner banner-danger">
          <div className="banner-body">
            <AlertTriangle size={17} />
            <span>{TRANSLATIONS.ollamaOfflineHint}</span>
          </div>
          <button type="button" className="btn btn-sm" onClick={onOpenOllamaSettings}>
            {TRANSLATIONS.configure}
          </button>
        </div>
      ) : missingChat ? (
        <div className="banner banner-warning">
          <div className="banner-body">
            <AlertTriangle size={17} />
            <span>{TRANSLATIONS.modelUnavailableHint}</span>
          </div>
          <button type="button" className="btn btn-primary btn-sm" onClick={onOpenOllamaSettings}>
            Baixar ou escolher modelo
          </button>
        </div>
      ) : null}

      <section className="hub-intro">
        <h2>Escolha um mundo e comece a jogar</h2>
        <p>
          O Mestre roda localmente via Ollama, com dados d20, companheiros de IA, inventário
          interativo e busca em documentos PDF/TXT. Passe o mouse sobre um cenário para testar o
          tema visual da mesa.
        </p>
      </section>

      <section className="hub-section" aria-labelledby="featured-worlds-heading">
        <div className="section-header">
          <h2 id="featured-worlds-heading" className="section-title">
            <Sparkles size={19} />
            {TRANSLATIONS.featuredWorlds}
          </h2>
        </div>
        <div className="scenario-grid-featured">
          {featured.map((scenario) => (
            <ScenarioCard
              key={scenario.id}
              scenario={scenario}
              variant="featured"
              busy={creatingAdventure}
              onQuickStart={onQuickStart}
              onCustomize={onCustomize}
              onPreviewTheme={onPreviewTheme}
            />
          ))}
        </div>
      </section>

      {others.length > 0 ? (
        <section className="hub-section" aria-labelledby="other-worlds-heading">
          <div className="section-header">
            <h2 id="other-worlds-heading" className="section-title">
              <Globe2 size={19} />
              {TRANSLATIONS.otherWorlds}
            </h2>
          </div>
          <div className="scenario-grid-other">
            {others.map((scenario) => (
              <ScenarioCard
                key={scenario.id}
                scenario={scenario}
                variant="compact"
                busy={creatingAdventure}
                onQuickStart={onQuickStart}
                onCustomize={onCustomize}
                onPreviewTheme={onPreviewTheme}
              />
            ))}
          </div>
        </section>
      ) : null}

      <section className="hub-section" aria-labelledby="saved-adventures-heading">
        <div className="section-header">
          <h2 id="saved-adventures-heading" className="section-title">
            <History size={19} />
            {TRANSLATIONS.savedAdventures}
          </h2>
          <span className="badge badge-muted">{adventures.length}</span>
        </div>
        <SavedAdventuresList
          adventures={adventures}
          loading={adventuresLoading}
          onResume={onResumeAdventure}
          onCheckpoint={onCheckpointAdventure}
          onRename={onRenameAdventure}
          onDelete={onDeleteAdventure}
        />
      </section>
    </div>
  );
}
