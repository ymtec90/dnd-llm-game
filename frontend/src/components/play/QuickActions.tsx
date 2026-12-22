import { cleanChoice } from "../../lib/format";
import { TRANSLATIONS } from "../../lib/i18n";

type QuickActionsProps = {
  choices: string[];
  disabled: boolean;
  onSelect: (choice: string) => void;
};

export function QuickActions({ choices, disabled, onSelect }: QuickActionsProps) {
  const cleaned = choices.map(cleanChoice).filter(Boolean).slice(0, 4);
  if (!cleaned.length) return null;

  return (
    <section className="quick-actions" aria-label={TRANSLATIONS.suggestedActions}>
      <div className="quick-actions-label">{TRANSLATIONS.suggestedActions}</div>
      <div className="quick-actions-grid">
        {cleaned.map((choice, idx) => (
          <button
            key={`${idx}-${choice}`}
            type="button"
            className="btn quick-action-btn"
            disabled={disabled}
            onClick={() => onSelect(choice)}
          >
            {choice}
          </button>
        ))}
      </div>
    </section>
  );
}
