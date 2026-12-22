import { useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  BookOpen,
  Clock,
  Copy,
  Download,
  Users,
  X
} from "lucide-react";
import { TRANSLATIONS, translateThemeLabel } from "../../lib/i18n";
import type {
  AdventureDetail,
  HealthResponse,
  RagNotice,
  RollResultEvent,
  TurnPhase
} from "../../types/game";
import { OllamaStatusBar } from "../ollama/OllamaStatusBar";
import { ActionComposer } from "./ActionComposer";
import { GameHud } from "./GameHud";
import { PartyStatusTab } from "./PartyStatusTab";
import { QuickActions } from "./QuickActions";
import { RollPrompt } from "./RollPrompt";
import { SceneViewport } from "./SceneViewport";
import { TimelineTab } from "./TimelineTab";
import { WorldLoreTab } from "./WorldLoreTab";

type PlayScreenProps = {
  detail: AdventureDetail;
  health: HealthResponse | null;
  healthLoading: boolean;
  phase: TurnPhase;
  streamingText: string;
  awaitingFirstToken: boolean;
  lastRoll: RollResultEvent | null;
  ragNotice: RagNotice | null;
  usingItemKey: string | null;
  onBackToHub: () => void;
  onCheckpoint: () => void;
  onOpenOllamaSettings: () => void;
  onQuickPullNomic: () => void;
  onDismissRagNotice: () => void;
  onSendAction: (content: string) => Promise<boolean>;
  onResolveRoll: () => Promise<boolean>;
  onUseItem: (characterId: number, itemId: string, itemName: string) => void;
};

export function PlayScreen({
  detail,
  health,
  healthLoading,
  phase,
  streamingText,
  awaitingFirstToken,
  lastRoll,
  ragNotice,
  usingItemKey,
  onBackToHub,
  onCheckpoint,
  onOpenOllamaSettings,
  onQuickPullNomic,
  onDismissRagNotice,
  onSendAction,
  onResolveRoll,
  onUseItem
}: PlayScreenProps) {
  const [sidebarTab, setSidebarTab] = useState<"party" | "world" | "timeline">("party");
  const isBusy = phase !== "idle" && phase !== "roll_required";
  const hasPendingRoll = Boolean(detail.pending_roll);
  const turnCount = detail.messages.filter((msg) => msg.speaker !== "System").length;

  return (
    <div className="play-shell">
      <header className="play-topbar">
        <div className="play-title-group">
          <button type="button" className="btn btn-sm" onClick={onBackToHub}>
            <ArrowLeft size={14} />
            {TRANSLATIONS.backToHub}
          </button>
          <h1 className="play-title" title={detail.adventure.title}>
            {detail.adventure.title}
          </h1>
          <span className="badge badge-accent">{translateThemeLabel(detail.adventure.theme)}</span>
        </div>

        <div className="play-actions">
          <button
            type="button"
            className="btn btn-sm"
            onClick={onCheckpoint}
            disabled={isBusy}
            title="Clonar estado atual em um novo save"
          >
            <Copy size={14} />
            {TRANSLATIONS.checkpoint}
          </button>
          <OllamaStatusBar
            health={health}
            loading={healthLoading}
            onOpenSettings={onOpenOllamaSettings}
          />
        </div>
      </header>

      <GameHud
        phase={phase}
        turnCount={turnCount}
        partyCount={detail.characters.length}
        location={detail.adventure.current_location}
        lastRoll={lastRoll}
      />

      {ragNotice ? (
        <div className="banner banner-warning" role="status">
          <div className="banner-body">
            <AlertTriangle size={16} />
            <span>{ragNotice.message}</span>
          </div>
          <div className="banner-actions">
            {health && !health.embed_model_available ? (
              <button type="button" className="btn btn-primary btn-sm" onClick={onQuickPullNomic}>
                <Download size={13} />
                {TRANSLATIONS.downloadNomicCta}
              </button>
            ) : null}
            <button
              type="button"
              className="btn btn-ghost btn-icon btn-sm"
              onClick={onDismissRagNotice}
              aria-label="Dispensar aviso"
            >
              <X size={14} />
            </button>
          </div>
        </div>
      ) : null}

      <div className="play-grid">
        <main className="play-main">
          <SceneViewport
            messages={detail.messages}
            streamingText={streamingText}
            awaitingFirstToken={awaitingFirstToken}
          />

          {detail.pending_roll ? (
            <RollPrompt
              pendingRoll={detail.pending_roll}
              rolling={phase === "rolling"}
              onRoll={() => void onResolveRoll()}
            />
          ) : (
            <QuickActions
              choices={detail.choices}
              disabled={isBusy}
              onSelect={(choice) => void onSendAction(choice)}
            />
          )}

          <ActionComposer
            disabled={isBusy || hasPendingRoll}
            pendingRoll={hasPendingRoll}
            onSubmit={onSendAction}
          />
        </main>

        <aside className="play-sidebar" aria-label="Painel lateral da mesa">
          <div className="tabs" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={sidebarTab === "party"}
              className={`tab-btn ${sidebarTab === "party" ? "active" : ""}`}
              onClick={() => setSidebarTab("party")}
            >
              <Users size={13} />
              {TRANSLATIONS.tabParty}
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={sidebarTab === "world"}
              className={`tab-btn ${sidebarTab === "world" ? "active" : ""}`}
              onClick={() => setSidebarTab("world")}
            >
              <BookOpen size={13} />
              {TRANSLATIONS.tabWorld}
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={sidebarTab === "timeline"}
              className={`tab-btn ${sidebarTab === "timeline" ? "active" : ""}`}
              onClick={() => setSidebarTab("timeline")}
            >
              <Clock size={13} />
              {TRANSLATIONS.tabTimeline}
            </button>
          </div>

          {sidebarTab === "party" ? (
            <PartyStatusTab
              characters={detail.characters}
              currencyLabel={detail.adventure.currency_label}
              usingItemKey={usingItemKey}
              onUseItem={onUseItem}
            />
          ) : sidebarTab === "world" ? (
            <WorldLoreTab
              adventure={detail.adventure}
              loreDocuments={detail.lore_documents}
            />
          ) : (
            <TimelineTab messages={detail.messages} />
          )}
        </aside>
      </div>
    </div>
  );
}
