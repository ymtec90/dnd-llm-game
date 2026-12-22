import { Bot, Coins, Heart, Shield, Sparkles, Sword, User } from "lucide-react";
import { parseInventory } from "../../lib/format";
import { TRANSLATIONS, translateItemType } from "../../lib/i18n";
import type { AdventureCharacter } from "../../types/game";

type PartyStatusTabProps = {
  characters: AdventureCharacter[];
  currencyLabel: string;
  usingItemKey?: string | null;
  onUseItem: (characterId: number, itemId: string, itemName: string) => void;
};

function ItemIcon({ type }: { type: string }) {
  switch (type) {
    case "weapon":
      return <Sword size={12} />;
    case "armor":
      return <Shield size={12} />;
    case "consumable":
      return <Sparkles size={12} />;
    default:
      return null;
  }
}

export function PartyStatusTab({
  characters,
  currencyLabel,
  usingItemKey = null,
  onUseItem
}: PartyStatusTabProps) {
  if (!characters.length) {
    return <div className="empty-card">Nenhum personagem ativo nesta aventura.</div>;
  }

  return (
    <div className="sidebar-scroll">
      {characters.map((character) => {
        const hp = character.hp ?? 10;
        const maxHp = Math.max(1, character.max_hp ?? 10);
        const hpPercent = Math.min(100, Math.max(0, Math.round((hp / maxHp) * 100)));
        const level = character.level ?? 1;
        const xp = character.xp ?? 0;
        const nextLevelXp = level * 100;
        const xpPercent = Math.min(100, Math.max(0, Math.round((xp / Math.max(1, nextLevelXp)) * 100)));
        const items = parseInventory(character.inventory ?? character.inventory_json);

        return (
          <article key={character.id} className="party-card">
            <div className="party-card-header">
              <div>
                <h4 className="party-name">{character.name}</h4>
                <div className="party-sub">
                  {character.ancestry} {character.character_class}
                </div>
              </div>
              <span className={`badge ${character.is_human ? "badge-accent" : "badge-muted"}`}>
                {character.is_human ? <User size={11} /> : <Bot size={11} />}
                {character.is_human ? "Jogador" : "IA"}
              </span>
            </div>

            <div className="banner-actions">
              <span className="badge">Nível {level}</span>
              <span className="badge badge-accent">
                <Coins size={12} />
                {character.currency} {currencyLabel}
              </span>
            </div>

            <div className="stat-row">
              <div className="stat-labels">
                <span>
                  <Heart size={11} /> HP
                </span>
                <span>
                  {hp}/{maxHp}
                </span>
              </div>
              <div className="progress-track">
                <div
                  className={`progress-fill ${hpPercent <= 30 ? "hp-low" : "hp"}`}
                  style={{ width: `${hpPercent}%` }}
                />
              </div>
            </div>

            <div className="stat-row">
              <div className="stat-labels">
                <span>XP</span>
                <span>
                  {xp}/{nextLevelXp} XP
                </span>
              </div>
              <div className="progress-track">
                <div className="progress-fill xp" style={{ width: `${xpPercent}%` }} />
              </div>
            </div>

            <div className="field">
              <span className="field-label">Inventário</span>
              {items.length === 0 ? (
                <span className="muted" style={{ fontSize: "0.78rem" }}>
                  {TRANSLATIONS.emptyInventory}
                </span>
              ) : (
                <div className="inventory-list">
                  {items.map((item) => {
                    const isConsumable = item.type === "consumable";
                    const busy = usingItemKey === `${character.id}:${item.id}`;
                    return (
                      <div key={item.id} className="inventory-item">
                        <div className="inventory-item-info">
                          <div className="inventory-item-name">
                            <ItemIcon type={item.type} /> {item.name}
                          </div>
                          <div className="inventory-item-effect">
                            {translateItemType(item.type)} · {item.effect}
                          </div>
                        </div>
                        {isConsumable ? (
                          <button
                            type="button"
                            className="btn btn-primary btn-sm"
                            disabled={busy}
                            onClick={() => onUseItem(character.id, item.id, item.name)}
                          >
                            {TRANSLATIONS.useItem}
                          </button>
                        ) : null}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </article>
        );
      })}
    </div>
  );
}
