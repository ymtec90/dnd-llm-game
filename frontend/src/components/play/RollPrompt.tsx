import { Dices, Loader2 } from "lucide-react";
import { TRANSLATIONS } from "../../lib/i18n";
import type { PendingRoll } from "../../types/game";

type RollPromptProps = {
  pendingRoll: PendingRoll;
  rolling: boolean;
  onRoll: () => void;
};

export function RollPrompt({ pendingRoll, rolling, onRoll }: RollPromptProps) {
  const skillSuffix = pendingRoll.skill ? ` (${pendingRoll.skill})` : "";

  return (
    <section className="roll-prompt" role="region" aria-label={TRANSLATIONS.diceTest}>
      <div className="roll-prompt-header">
        <h3 className="roll-prompt-title">
          <Dices size={18} />
          Teste de {pendingRoll.ability}
          {skillSuffix}
        </h3>
        <button type="button" className="btn btn-primary" onClick={onRoll} disabled={rolling}>
          {rolling ? <Loader2 size={15} className="spin" /> : <Dices size={15} />}
          {TRANSLATIONS.rollDice}
        </button>
      </div>

      <div className="roll-prompt-meta">
        <span className="badge badge-accent">
          {TRANSLATIONS.difficultyClass} {pendingRoll.dc}
        </span>
        <span className="badge mono">{pendingRoll.formula}</span>
      </div>

      {pendingRoll.narration ? <p className="info-card-value">{pendingRoll.narration}</p> : null}
      {pendingRoll.reason ? <p className="roll-prompt-reason">{pendingRoll.reason}</p> : null}
    </section>
  );
}
