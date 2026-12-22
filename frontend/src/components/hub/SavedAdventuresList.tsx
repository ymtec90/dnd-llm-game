import { useState } from "react";
import {
  Check,
  Clock,
  Copy,
  MapPin,
  MessageSquare,
  Pencil,
  Play,
  Trash2,
  Users,
  X
} from "lucide-react";
import { formatDatePtBr } from "../../lib/format";
import { TRANSLATIONS, translateThemeLabel } from "../../lib/i18n";
import type { AdventureSummary } from "../../types/game";

type SavedAdventuresListProps = {
  adventures: AdventureSummary[];
  loading?: boolean;
  onResume: (adventureId: number) => void;
  onCheckpoint: (adventureId: number) => void;
  onRename: (adventureId: number, title: string) => Promise<boolean>;
  onDelete: (adventureId: number) => Promise<boolean>;
};

export function SavedAdventuresList({
  adventures,
  loading = false,
  onResume,
  onCheckpoint,
  onRename,
  onDelete
}: SavedAdventuresListProps) {
  const [editingId, setEditingId] = useState<number | null>(null);
  const [draftTitle, setDraftTitle] = useState("");
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);

  if (loading && adventures.length === 0) {
    return <div className="empty-card">Carregando aventuras salvas...</div>;
  }

  if (adventures.length === 0) {
    return <div className="empty-card">{TRANSLATIONS.noSavedAdventures}</div>;
  }

  function startRename(adventure: AdventureSummary) {
    setEditingId(adventure.id);
    setDraftTitle(adventure.title);
    setConfirmDeleteId(null);
  }

  async function saveRename(adventureId: number) {
    const trimmed = draftTitle.trim();
    if (!trimmed) return;
    const ok = await onRename(adventureId, trimmed);
    if (ok) {
      setEditingId(null);
      setDraftTitle("");
    }
  }

  async function handleDelete(adventureId: number) {
    const ok = await onDelete(adventureId);
    if (ok) {
      setConfirmDeleteId(null);
    }
  }

  return (
    <div className="saved-grid">
      {adventures.map((adventure) => {
        const isEditing = editingId === adventure.id;
        const isConfirmingDelete = confirmDeleteId === adventure.id;

        return (
          <article key={adventure.id} className="saved-card">
            <div className="saved-card-header">
              <span className="badge badge-accent">{translateThemeLabel(adventure.theme)}</span>
              {adventure.parent_adventure_id ? (
                <span className="badge badge-muted">
                  <Copy size={11} />
                  {TRANSLATIONS.checkpoint}
                </span>
              ) : null}
            </div>

            {isEditing ? (
              <div className="saved-rename-row">
                <input
                  className="input"
                  value={draftTitle}
                  onChange={(e) => setDraftTitle(e.target.value)}
                  aria-label="Novo nome da aventura"
                  autoFocus
                  onKeyDown={(e) => {
                    if (e.key === "Enter") void saveRename(adventure.id);
                    if (e.key === "Escape") setEditingId(null);
                  }}
                />
                <button
                  type="button"
                  className="btn btn-primary btn-icon btn-sm"
                  onClick={() => void saveRename(adventure.id)}
                  aria-label={TRANSLATIONS.save}
                >
                  <Check size={14} />
                </button>
                <button
                  type="button"
                  className="btn btn-icon btn-sm"
                  onClick={() => setEditingId(null)}
                  aria-label={TRANSLATIONS.cancel}
                >
                  <X size={14} />
                </button>
              </div>
            ) : (
              <div>
                <h3 className="saved-card-title">{adventure.title}</h3>
                <div className="muted" style={{ fontSize: "0.78rem" }}>
                  {adventure.scenario_name}
                </div>
              </div>
            )}

            <div className="saved-meta">
              <span>
                <MapPin size={12} />
                {adventure.current_location || "Local inicial"}
              </span>
              <span>
                <MessageSquare size={12} />
                {adventure.turn_count} {TRANSLATIONS.turns}
              </span>
              <span>
                <Users size={12} />
                {adventure.character_count}
              </span>
              {adventure.updated_at ? (
                <span>
                  <Clock size={12} />
                  {formatDatePtBr(adventure.updated_at)}
                </span>
              ) : null}
            </div>

            <div className="saved-actions">
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() => onResume(adventure.id)}
              >
                <Play size={13} />
                {TRANSLATIONS.resume}
              </button>
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => onCheckpoint(adventure.id)}
                title="Criar um ponto de salvamento independente"
              >
                <Copy size={13} />
                {TRANSLATIONS.checkpoint}
              </button>
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => startRename(adventure)}
                title={TRANSLATIONS.rename}
              >
                <Pencil size={13} />
                {TRANSLATIONS.rename}
              </button>

              {isConfirmingDelete ? (
                <>
                  <button
                    type="button"
                    className="btn btn-danger btn-sm"
                    onClick={() => void handleDelete(adventure.id)}
                  >
                    {TRANSLATIONS.confirmDelete}
                  </button>
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    onClick={() => setConfirmDeleteId(null)}
                  >
                    {TRANSLATIONS.cancel}
                  </button>
                </>
              ) : (
                <button
                  type="button"
                  className="btn btn-danger btn-sm"
                  onClick={() => setConfirmDeleteId(adventure.id)}
                  title={TRANSLATIONS.delete}
                >
                  <Trash2 size={13} />
                  {TRANSLATIONS.delete}
                </button>
              )}
            </div>
          </article>
        );
      })}
    </div>
  );
}
