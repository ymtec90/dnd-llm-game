import type { InventoryItem, ItemType } from "../types/game";

const VALID_ITEM_TYPES = new Set<ItemType>(["consumable", "weapon", "armor", "utility"]);

const CHOICES_BLOCK_RE =
  /(?:^|\n)\s*\*{0,2}(?:escolhas|op[cç][oõ]es|o que voc[eê] faz|o que faz|pr[oó]ximas a[cç][oõ]es|choices|what do you do)\*{0,2}\s*[?:]?\s*(?:\n[\s\S]*)?$/i;

const COMPANION_LINE_RE = /^\[([^\]]{1,48})\]\s*:\s*(.+)$/;

export type SceneBlock =
  | { kind: "companion"; speaker: string; text: string }
  | { kind: "narration"; text: string };

export function formatSceneText(content: string): string {
  if (!content) return "";
  const stripped = content.replace(CHOICES_BLOCK_RE, "").trim();
  return stripped.replace(/\n{3,}/g, "\n\n");
}

export function parseSceneBlocks(content: string): SceneBlock[] {
  const cleaned = formatSceneText(content);
  if (!cleaned) return [];

  const blocks: SceneBlock[] = [];
  const paragraphs = cleaned.split(/\n{1,}/);

  for (const rawLine of paragraphs) {
    const line = rawLine.trim();
    if (!line) continue;

    const companionMatch = line.match(COMPANION_LINE_RE);
    if (companionMatch) {
      const speaker = companionMatch[1].trim();
      const text = companionMatch[2].trim();
      blocks.push({ kind: "companion", speaker, text });
    } else {
      blocks.push({ kind: "narration", text: line });
    }
  }

  return blocks;
}

export function cleanChoice(choice: string): string {
  return choice
    .trim()
    .replace(/^\s*(?:\d+[.)\-:]|[-*•–—])\s+/, "")
    .replace(/^\*{1,2}(.*)\*{1,2}$/, "$1")
    .replace(/^["“](.*)["”]$/, "$1")
    .trim();
}

function inferItemType(name: string): ItemType {
  const lower = name.toLowerCase();
  if (
    /po[cç][aã]o|t[oô]nico|kit|estimulante|infus[aã]o|medigel|cura|elixir|ra[cç][aã]o|ra[cç][oõ]es/.test(
      lower
    )
  ) {
    return "consumable";
  }
  if (/espada|adaga|arco|pistola|besta|cortador|machado|lan[cç]a|cajado|sabre|rifle/.test(lower)) {
    return "weapon";
  }
  if (/armadura|escudo|colete|elmo|coura[cç]a/.test(lower)) {
    return "armor";
  }
  return "utility";
}

function defaultEffectForType(type: ItemType): string {
  switch (type) {
    case "consumable":
      return "Item consumível";
    case "weapon":
      return "Arma equipada";
    case "armor":
      return "Proteção equipada";
    case "utility":
    default:
      return "Item de utilidade";
  }
}

export function parseInventory(raw: unknown): InventoryItem[] {
  if (!raw) return [];

  let parsed: unknown = raw;
  if (typeof raw === "string") {
    const trimmed = raw.trim();
    if (!trimmed) return [];
    try {
      parsed = JSON.parse(trimmed);
    } catch {
      parsed = trimmed
        .split(",")
        .map((part) => part.trim())
        .filter(Boolean);
    }
  }

  if (!Array.isArray(parsed)) return [];

  const result: InventoryItem[] = [];
  const usedIds = new Set<string>();

  parsed.forEach((entry, index) => {
    let name = "";
    let itemType: ItemType = "utility";
    let effect = "";
    let rawId = "";

    if (entry && typeof entry === "object") {
      const record = entry as Record<string, unknown>;
      name = String(record.name ?? record.nome ?? "").trim();
      if (!name) return;
      const candidateType = String(record.type ?? record.tipo ?? "")
        .trim()
        .toLowerCase() as ItemType;
      itemType = VALID_ITEM_TYPES.has(candidateType) ? candidateType : inferItemType(name);
      effect = String(record.effect ?? record.efeito ?? defaultEffectForType(itemType)).trim();
      rawId = String(record.id ?? "").trim();
    } else {
      name = String(entry ?? "").trim();
      if (!name) return;
      itemType = inferItemType(name);
      effect = defaultEffectForType(itemType);
    }

    let id = rawId || `item-${index + 1}`;
    let suffix = 1;
    while (usedIds.has(id)) {
      suffix += 1;
      id = `${rawId || `item-${index + 1}`}-${suffix}`;
    }
    usedIds.add(id);

    result.push({
      id,
      name,
      type: itemType,
      effect: effect || defaultEffectForType(itemType)
    });
  });

  return result;
}

export function formatBytes(bytes: number | null | undefined): string {
  if (typeof bytes !== "number" || !Number.isFinite(bytes) || bytes <= 0) {
    return "—";
  }
  const units = ["B", "KB", "MB", "GB", "TB"];
  let value = bytes;
  let unitIdx = 0;
  while (value >= 1024 && unitIdx < units.length - 1) {
    value /= 1024;
    unitIdx += 1;
  }
  const formatted = value.toLocaleString("pt-BR", {
    maximumFractionDigits: unitIdx >= 3 ? 1 : 0
  });
  return `${formatted} ${units[unitIdx]}`;
}

export function formatDatePtBr(iso: string | null | undefined): string {
  if (!iso) return "";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleString("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit"
  });
}

export function summarizeTurn(content: string, maxLen = 120): string {
  const cleaned = formatSceneText(content).replace(/\s+/g, " ").trim();
  if (cleaned.length <= maxLen) return cleaned;
  return `${cleaned.slice(0, maxLen).trimEnd()}…`;
}
