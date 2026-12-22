import { useState } from "react";
import { BookOpen, FileText, Users, X } from "lucide-react";
import { TRANSLATIONS } from "../../lib/i18n";
import type {
  Hero,
  HeroCreatePayload,
  HeroUpdatePayload,
  LoreDocument,
  Scenario
} from "../../types/game";
import { HeroManager } from "./HeroManager";
import { LorePanel } from "./LorePanel";

type LibraryDrawerProps = {
  open: boolean;
  heroes: Hero[];
  scenarios: Scenario[];
  lore: LoreDocument[];
  onClose: () => void;
  onCreateHero: (payload: HeroCreatePayload) => Promise<boolean>;
  onUpdateHero: (heroId: number, payload: HeroUpdatePayload) => Promise<boolean>;
  onDeleteHero: (heroId: number) => Promise<boolean>;
  onUploadLore: (file: File) => Promise<unknown>;
  onRefreshLoreIndex: () => Promise<unknown>;
  onDeleteLore: (documentId: number) => Promise<unknown>;
};

export function LibraryDrawer({
  open,
  heroes,
  scenarios,
  lore,
  onClose,
  onCreateHero,
  onUpdateHero,
  onDeleteHero,
  onUploadLore,
  onRefreshLoreIndex,
  onDeleteLore
}: LibraryDrawerProps) {
  const [tab, setTab] = useState<"heroes" | "lore">("heroes");

  if (!open) return null;

  return (
    <div
      className="drawer-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="library-drawer-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <aside className="drawer-panel">
        <div className="modal-header">
          <h3 id="library-drawer-title" className="modal-title">
            <BookOpen size={20} />
            {TRANSLATIONS.library}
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

        <div className="library-body">
          <div className="tabs" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={tab === "heroes"}
              className={`tab-btn ${tab === "heroes" ? "active" : ""}`}
              onClick={() => setTab("heroes")}
            >
              <Users size={14} />
              {TRANSLATIONS.heroes}
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={tab === "lore"}
              className={`tab-btn ${tab === "lore" ? "active" : ""}`}
              onClick={() => setTab("lore")}
            >
              <FileText size={14} />
              {TRANSLATIONS.loreTabTitle}
            </button>
          </div>

          {tab === "heroes" ? (
            <HeroManager
              heroes={heroes}
              scenarios={scenarios}
              onCreateHero={onCreateHero}
              onUpdateHero={onUpdateHero}
              onDeleteHero={onDeleteHero}
            />
          ) : (
            <LorePanel
              lore={lore}
              onUploadLore={onUploadLore}
              onRefreshLoreIndex={onRefreshLoreIndex}
              onDeleteLore={onDeleteLore}
            />
          )}
        </div>
      </aside>
    </div>
  );
}
