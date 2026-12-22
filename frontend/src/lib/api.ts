import type {
  AdventureCreatePayload,
  AdventureDetail,
  AdventureSummary,
  HealthResponse,
  Hero,
  HeroCreatePayload,
  HeroUpdatePayload,
  ItemUseResponse,
  LoreDocument,
  ModelsResponse,
  OllamaConfig,
  OllamaConfigUpdatePayload,
  Scenario,
  SseEventHandler
} from "../types/game";

export const API_BASE = import.meta.env.VITE_API_BASE ?? "/api";

async function extractApiError(response: Response): Promise<string> {
  const fallback = `Falha na requisição (HTTP ${response.status}).`;
  try {
    const raw = await response.text();
    if (!raw) return fallback;
    try {
      const parsed = JSON.parse(raw) as { detail?: unknown; message?: unknown };
      if (typeof parsed.detail === "string" && parsed.detail.trim()) {
        return parsed.detail.trim();
      }
      if (typeof parsed.message === "string" && parsed.message.trim()) {
        return parsed.message.trim();
      }
    } catch {
      return raw.trim();
    }
    return raw.trim();
  } catch {
    return fallback;
  }
}

export async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`);
  if (!response.ok) {
    throw new Error(await extractApiError(response));
  }
  return response.json() as Promise<T>;
}

export async function postJson<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: body !== undefined ? { "Content-Type": "application/json" } : undefined,
    body: body !== undefined ? JSON.stringify(body) : undefined
  });
  if (!response.ok) {
    throw new Error(await extractApiError(response));
  }
  return response.json() as Promise<T>;
}

export async function putJson<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body)
  });
  if (!response.ok) {
    throw new Error(await extractApiError(response));
  }
  return response.json() as Promise<T>;
}

export async function patchJson<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body)
  });
  if (!response.ok) {
    throw new Error(await extractApiError(response));
  }
  return response.json() as Promise<T>;
}

export async function deleteJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: "DELETE"
  });
  if (!response.ok) {
    throw new Error(await extractApiError(response));
  }
  return response.json() as Promise<T>;
}

function dispatchSseBlock(rawBlock: string, onEvent: SseEventHandler): void {
  const lines: string[] = [];
  let eventName = "message";

  for (const line of rawBlock.split(/\r?\n/)) {
    if (line.startsWith("event:")) {
      eventName = line.slice(6).trim();
    } else if (line.startsWith("data:")) {
      lines.push(line.slice(5).replace(/^ /, ""));
    }
  }

  if (!lines.length) return;

  const data = lines.join("\n");
  try {
    onEvent(eventName, JSON.parse(data));
  } catch {
    onEvent(eventName, data);
  }
}

export async function streamSse(
  path: string,
  body: unknown | undefined,
  onEvent: SseEventHandler,
  signal?: AbortSignal
): Promise<void> {
  const response = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: body !== undefined ? { "Content-Type": "application/json" } : undefined,
    body: body !== undefined ? JSON.stringify(body) : undefined,
    signal
  });

  if (!response.ok || !response.body) {
    throw new Error(await extractApiError(response));
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const blocks = buffer.split(/\r?\n\r?\n/);
    buffer = blocks.pop() ?? "";

    for (const block of blocks) {
      if (block.trim()) {
        dispatchSseBlock(block, onEvent);
      }
    }
  }

  buffer += decoder.decode();
  if (buffer.trim()) {
    for (const block of buffer.split(/\r?\n\r?\n/)) {
      if (block.trim()) {
        dispatchSseBlock(block, onEvent);
      }
    }
  }
}

// --- Sistema / Ollama ---
export function fetchHealth(): Promise<HealthResponse> {
  return getJson<HealthResponse>("/health");
}

export function fetchModels(): Promise<ModelsResponse> {
  return getJson<ModelsResponse>("/models");
}

export function updateOllamaConfig(payload: OllamaConfigUpdatePayload): Promise<OllamaConfig> {
  return putJson<OllamaConfig>("/models/config", payload);
}

export function pullOllamaModel(
  model: string,
  onEvent: SseEventHandler,
  signal?: AbortSignal
): Promise<void> {
  return streamSse("/models/pull/stream", { model }, onEvent, signal);
}

// --- Cenários ---
export function fetchScenarios(): Promise<Scenario[]> {
  return getJson<Scenario[]>("/scenarios");
}

// --- Aventuras ---
export function fetchAdventures(): Promise<AdventureSummary[]> {
  return getJson<AdventureSummary[]>("/adventures");
}

export function createAdventure(payload: AdventureCreatePayload): Promise<AdventureDetail> {
  return postJson<AdventureDetail>("/adventures", payload);
}

export function fetchAdventureDetail(adventureId: number): Promise<AdventureDetail> {
  return getJson<AdventureDetail>(`/adventures/${adventureId}`);
}

export function renameAdventure(adventureId: number, title: string): Promise<AdventureSummary> {
  return patchJson<AdventureSummary>(`/adventures/${adventureId}`, { title });
}

export function deleteAdventure(adventureId: number): Promise<{ status: string; id: number }> {
  return deleteJson<{ status: string; id: number }>(`/adventures/${adventureId}`);
}

export function createCheckpoint(adventureId: number, title?: string): Promise<AdventureDetail> {
  return postJson<AdventureDetail>(`/adventures/${adventureId}/checkpoint`, title ? { title } : {});
}

// --- Gameplay SSE e Itens ---
export function streamAdventureAction(
  adventureId: number,
  content: string,
  onEvent: SseEventHandler,
  signal?: AbortSignal
): Promise<void> {
  return streamSse(`/adventures/${adventureId}/actions/stream`, { content }, onEvent, signal);
}

export function resolveAdventureRoll(
  adventureId: number,
  pendingRollId: number,
  onEvent: SseEventHandler,
  signal?: AbortSignal
): Promise<void> {
  return streamSse(
    `/adventures/${adventureId}/rolls/${pendingRollId}/resolve/stream`,
    undefined,
    onEvent,
    signal
  );
}

export function useAdventureItem(
  adventureId: number,
  characterId: number,
  itemId: string
): Promise<ItemUseResponse> {
  return postJson<ItemUseResponse>(`/adventures/${adventureId}/items/use`, {
    character_id: characterId,
    item_id: itemId
  });
}

// --- Heróis ---
export function fetchHeroes(): Promise<Hero[]> {
  return getJson<Hero[]>("/heroes");
}

export function createHero(payload: HeroCreatePayload): Promise<Hero> {
  return postJson<Hero>("/heroes", payload);
}

export function updateHero(heroId: number, payload: HeroUpdatePayload): Promise<Hero> {
  return patchJson<Hero>(`/heroes/${heroId}`, payload);
}

export function deleteHero(heroId: number): Promise<{ status: string; id: number }> {
  return deleteJson<{ status: string; id: number }>(`/heroes/${heroId}`);
}

// --- Lore Customizado ---
export function fetchLore(): Promise<LoreDocument[]> {
  return getJson<LoreDocument[]>("/lore");
}

export async function uploadLoreFile(file: File): Promise<LoreDocument> {
  const formData = new FormData();
  formData.append("file", file);
  const response = await fetch(`${API_BASE}/lore/upload`, {
    method: "POST",
    body: formData
  });
  if (!response.ok) {
    throw new Error(await extractApiError(response));
  }
  return response.json() as Promise<LoreDocument>;
}

export function refreshLoreIndex(): Promise<{
  status: string;
  queued: number[];
  documents: LoreDocument[];
}> {
  return postJson("/lore/refresh-index");
}

export function deleteLoreDocument(documentId: number): Promise<{ status: string; id: number }> {
  return deleteJson<{ status: string; id: number }>(`/lore/${documentId}`);
}
