import { useState } from "react";
import { FileText, RefreshCw, Trash2, UploadCloud } from "lucide-react";
import { TRANSLATIONS, translateLoreStatus } from "../../lib/i18n";
import type { LoreDocument } from "../../types/game";

type LorePanelProps = {
  lore: LoreDocument[];
  onUploadLore: (file: File) => void | Promise<unknown>;
  onRefreshLoreIndex: () => void | Promise<unknown>;
  onDeleteLore?: (documentId: number) => void | Promise<unknown>;
};

function statusBadgeClass(status: string): string {
  switch (status) {
    case "ready":
      return "badge-success";
    case "lexical_only":
    case "indexing":
    case "queued":
      return "badge-warning";
    case "error":
      return "badge-danger";
    default:
      return "badge-muted";
  }
}

export function LorePanel({
  lore,
  onUploadLore,
  onRefreshLoreIndex,
  onDeleteLore
}: LorePanelProps) {
  const [dragging, setDragging] = useState(false);

  function handleFileChange(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (file) {
      void onUploadLore(file);
    }
    event.target.value = "";
  }

  function handleDrop(event: React.DragEvent<HTMLLabelElement>) {
    event.preventDefault();
    setDragging(false);
    const file = event.dataTransfer.files?.[0];
    if (file) {
      void onUploadLore(file);
    }
  }

  return (
    <div className="hub-section">
      <label
        className={`lore-dropzone ${dragging ? "dragging" : ""}`}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
      >
        <UploadCloud size={24} />
        <strong>{TRANSLATIONS.uploadLore}</strong>
        <span className="muted" style={{ fontSize: "0.78rem" }}>
          {TRANSLATIONS.uploadHint}
        </span>
        <input
          type="file"
          accept=".pdf,.txt,application/pdf,text/plain"
          onChange={handleFileChange}
        />
      </label>

      <div className="lore-toolbar">
        <span className="muted" style={{ fontSize: "0.82rem" }}>
          {lore.length} documento(s)
        </span>
        <button
          type="button"
          className="btn btn-sm"
          onClick={() => void onRefreshLoreIndex()}
          title={TRANSLATIONS.refreshIndex}
        >
          <RefreshCw size={14} />
          {TRANSLATIONS.refreshIndex}
        </button>
      </div>

      {lore.length === 0 ? (
        <div className="empty-card">{TRANSLATIONS.noLores}</div>
      ) : (
        lore.map((doc) => (
          <article key={doc.id} className="lore-item">
            <div className="lore-item-header">
              <div>
                <div className="selection-item-title">
                  <FileText size={13} /> {doc.filename}
                </div>
                <div className="banner-actions" style={{ marginTop: "0.3rem" }}>
                  <span className={`badge ${statusBadgeClass(doc.status)}`}>
                    {translateLoreStatus(doc.status)} · {doc.chunks} trechos
                  </span>
                </div>
              </div>
              {onDeleteLore ? (
                <button
                  type="button"
                  className="btn btn-danger btn-icon btn-sm"
                  onClick={() => void onDeleteLore(doc.id)}
                  title={TRANSLATIONS.deleteLore}
                  aria-label={`Excluir ${doc.filename}`}
                >
                  <Trash2 size={13} />
                </button>
              ) : null}
            </div>
            {doc.error ? (
              <div className="muted" style={{ fontSize: "0.76rem" }}>
                {doc.error}
              </div>
            ) : null}
          </article>
        ))
      )}
    </div>
  );
}
