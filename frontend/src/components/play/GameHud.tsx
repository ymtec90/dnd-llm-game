import { TRANSLATIONS, translateOutcome, translatePhase } from "../../lib/i18n";
import type { RollResultEvent, TurnPhase } from "../../types/game";

type GameHudProps = {
  phase: TurnPhase;
  turnCount: number;
  partyCount: number;
  location: string;
  lastRoll: RollResultEvent | null;
};

export function GameHud({ phase, turnCount, partyCount, location, lastRoll }: GameHudProps) {
  const lastRollLabel = lastRoll
    ? `${lastRoll.total} vs ${TRANSLATIONS.difficultyClass} ${lastRoll.dc} (${translateOutcome(lastRoll.outcome)})`
    : "—";

  return (
    <section className="game-hud" aria-label="Indicadores da partida">
      <div className="hud-item">
        <div className="hud-label">{TRANSLATIONS.phaseLabel}</div>
        <div className="hud-value">{translatePhase(phase)}</div>
      </div>
      <div className="hud-item">
        <div className="hud-label">{TRANSLATIONS.turns}</div>
        <div className="hud-value">{turnCount}</div>
      </div>
      <div className="hud-item">
        <div className="hud-label">{TRANSLATIONS.party}</div>
        <div className="hud-value">{partyCount}</div>
      </div>
      <div className="hud-item">
        <div className="hud-label">{TRANSLATIONS.location}</div>
        <div className="hud-value" title={location}>
          {location || "Local inicial"}
        </div>
      </div>
      <div className="hud-item">
        <div className="hud-label">{TRANSLATIONS.lastRoll}</div>
        <div className="hud-value" title={lastRollLabel}>
          {lastRollLabel}
        </div>
      </div>
    </section>
  );
}
