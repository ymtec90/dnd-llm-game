import { BookMarked, FileText } from "lucide-react";
import { TRANSLATIONS, translateLoreStatus } from "../../lib/i18n";
import type { AdventureSummary, LoreDocument } from "../../types/game";

type WorldLoreTabProps = {
  adventure: AdventureSummary;
  loreDocuments: LoreDocument[];
};

export function WorldLoreTab({ adventure, loreDocuments }: WorldLoreTabProps) {
  return (
    <div className="sidebar-scroll">
      <div className="info-card">
        <div className="info-card-label">{TRANSLATIONS.location}</div>
        <p className="info-card-value">{adventure.current_location || "Local inicial"}</p>
      </div>

      <div className="info-card">
        <div className="info-card-label">{TRANSLATIONS.objective}</div>
        <p className="info-card-value">{adventure.active_objective || "Explorar o cenário"}</p>
      </div>

      <div className="info-card">
        <div className="info-card-label">{TRANSLATIONS.sceneSummary}</div>
        <p className="info-card-value">
          {adventure.scene_summary || "A narrativa ainda está sendo construída."}
        </p>
      </div>

      <div className="info-card">
        <div className="info-card-label">
          <BookMarked size={12} /> {TRANSLATIONS.scenarioLorePack}
        </div>
        <p className="info-card-value">
          <strong>{adventure.scenario_name}</strong>
        </p>
        <span className="muted" style={{ fontSize: "0.78rem" }}>
          Moeda da mesa: {adventure.currency_label}
        </span>
      </div>

      <div className="info-card">
        <div className="info-card-label">{TRANSLATIONS.linkedDocuments}</div>
        {loreDocuments.length === 0 ? (
          <p className="muted" style={{ fontSize: "0.8rem", margin: 0 }}>
            {TRANSLATIONS.noLinkedDocuments}
          </p>
        ) : (
          <div className="inventory-list">
            {loreDocuments.map((doc) => (
              <div key={doc.id} className="inventory-item">
                <div className="inventory-item-info">
                  <div className="inventory-item-name">
                    <FileText size={12} /> {doc.filename}
                  </div>
                  <div className="inventory-item-effect">
                    {translateLoreStatus(doc.status)} · {doc.chunks} trechos
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
