import { useCallback, useEffect, useRef, useState } from "react";
import {
  fetchAdventureDetail,
  resolveAdventureRoll,
  streamAdventureAction,
  useAdventureItem
} from "../lib/api";
import { parseInventory } from "../lib/format";
import type {
  AdventureDetail,
  ChoicesUpdatedEvent,
  PendingRoll,
  RagNotice,
  RollResultEvent,
  StatusUpdateItem,
  ToastTone,
  TurnPhase
} from "../types/game";

type UseAdventureOptions = {
  onNotify?: (message: string, tone: ToastTone, title?: string) => void;
  onAdventureUpdated?: () => void | Promise<void>;
};

function summarizeStatusUpdates(updates: StatusUpdateItem[], currencyLabel: string): string[] {
  const lines: string[] = [];
  for (const item of updates) {
    const changes: string[] = [];
    if (item.xp_gained && item.xp_gained > 0) {
      changes.push(`+${item.xp_gained} XP`);
    }
    if (item.currency_gained && item.currency_gained !== 0) {
      const sign = item.currency_gained > 0 ? "+" : "";
      changes.push(`${sign}${item.currency_gained} ${currencyLabel}`);
    }
    if (item.hp_change && item.hp_change !== 0) {
      const sign = item.hp_change > 0 ? "+" : "";
      changes.push(`${sign}${item.hp_change} HP`);
    }
    if (item.level_up) {
      changes.push(`subiu para o nível ${item.level ?? ""}`.trim());
    }
    if (item.items_added?.length) {
      changes.push(`recebeu ${item.items_added.length} item(ns)`);
    }
    if (item.items_removed?.length) {
      changes.push(`perdeu ${item.items_removed.length} item(ns)`);
    }
    if (changes.length) {
      lines.push(`${item.name}: ${changes.join(" · ")}`);
    }
  }
  return lines;
}

export function useAdventure(options: UseAdventureOptions = {}) {
  const { onNotify, onAdventureUpdated } = options;
  const [detail, setDetail] = useState<AdventureDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [phase, setPhase] = useState<TurnPhase>("idle");
  const [streamingText, setStreamingText] = useState("");
  const [awaitingFirstToken, setAwaitingFirstToken] = useState(false);
  const [lastRoll, setLastRoll] = useState<RollResultEvent | null>(null);
  const [ragNotice, setRagNotice] = useState<RagNotice | null>(null);
  const [usingItemKey, setUsingItemKey] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  const loadDetail = useCallback((next: AdventureDetail) => {
    setDetail({
      ...next,
      characters: next.characters.map((char) => ({
        ...char,
        inventory: parseInventory(char.inventory ?? char.inventory_json)
      }))
    });
    setPhase(next.pending_roll ? "roll_required" : "idle");
    setStreamingText("");
    setAwaitingFirstToken(false);
    setLastRoll(null);
    if (next.rag_mode === "lexical_fallback") {
      setRagNotice({
        mode: "lexical_fallback",
        message: "Modelo de embeddings indisponível. Usando busca textual local no lore."
      });
    } else {
      setRagNotice(null);
    }
  }, []);

  const openAdventure = useCallback(
    async (adventureId: number) => {
      abortRef.current?.abort();
      setLoading(true);
      try {
        const fetched = await fetchAdventureDetail(adventureId);
        loadDetail(fetched);
        return fetched;
      } catch (error) {
        const message =
          error instanceof Error ? error.message : "Não foi possível carregar a aventura.";
        onNotify?.(message, "error", "Erro ao abrir aventura");
        return null;
      } finally {
        setLoading(false);
      }
    },
    [loadDetail, onNotify]
  );

  const closeAdventure = useCallback(() => {
    abortRef.current?.abort();
    setDetail(null);
    setPhase("idle");
    setStreamingText("");
    setAwaitingFirstToken(false);
    setLastRoll(null);
    setRagNotice(null);
  }, []);

  const refreshActive = useCallback(async (adventureId: number) => {
    try {
      const updated = await fetchAdventureDetail(adventureId);
      setDetail({
        ...updated,
        characters: updated.characters.map((char) => ({
          ...char,
          inventory: parseInventory(char.inventory ?? char.inventory_json)
        }))
      });
      setPhase(updated.pending_roll ? "roll_required" : "idle");
      await onAdventureUpdated?.();
    } catch {
      setPhase("idle");
    }
  }, [onAdventureUpdated]);

  const handleStreamEvent = useCallback(
    (event: string, payload: unknown, currencyLabel: string) => {
      if (event === "phase" && payload && typeof payload === "object") {
        const status = (payload as { status?: string }).status;
        if (status === "dm_streaming" || status === "utility_analyzing" || status === "checking" || status === "rolling") {
          setPhase(status);
        }
        return;
      }

      if (event === "rag_notice" && payload && typeof payload === "object") {
        const notice = payload as RagNotice;
        if (notice.mode && notice.message) {
          setRagNotice(notice);
        }
        return;
      }

      if (event === "narration" && payload && typeof payload === "object") {
        const content = String((payload as { content?: unknown }).content ?? "");
        if (content) {
          setAwaitingFirstToken(false);
          setStreamingText(content);
        }
        return;
      }

      if (event === "narration_delta" && payload && typeof payload === "object") {
        const delta = String((payload as { content?: unknown }).content ?? "");
        if (delta) {
          setAwaitingFirstToken(false);
          setStreamingText((prev) => prev + delta);
        }
        return;
      }

      if (event === "roll_required" && payload && typeof payload === "object") {
        const pending = payload as PendingRoll;
        setAwaitingFirstToken(false);
        setPhase("roll_required");
        setDetail((prev) => (prev ? { ...prev, pending_roll: pending } : prev));
        return;
      }

      if (event === "roll_result" && payload && typeof payload === "object") {
        const roll = payload as RollResultEvent;
        setLastRoll(roll);
        setDetail((prev) => (prev ? { ...prev, pending_roll: null } : prev));
        return;
      }

      if (event === "choices_updated" && payload && typeof payload === "object") {
        const updated = payload as ChoicesUpdatedEvent;
        setDetail((prev) =>
          prev
            ? {
                ...prev,
                choices: updated.choices ?? prev.choices,
                adventure: {
                  ...prev.adventure,
                  current_location: updated.location ?? prev.adventure.current_location,
                  active_objective: updated.objective ?? prev.adventure.active_objective,
                  scene_summary: updated.summary ?? prev.adventure.scene_summary,
                  choices: updated.choices ?? prev.adventure.choices
                }
              }
            : prev
        );
        return;
      }

      if (event === "status_updates" && payload && typeof payload === "object") {
        const updates = (payload as { updates?: StatusUpdateItem[] }).updates ?? [];
        const messages = summarizeStatusUpdates(updates, currencyLabel);
        for (const msg of messages) {
          onNotify?.(msg, "success", "Evolução do Grupo");
        }
        return;
      }

      if (event === "error" && payload && typeof payload === "object") {
        const message = String(
          (payload as { message?: unknown }).message ?? "Ocorreu um erro durante o turno."
        );
        onNotify?.(message, "error", "Erro na narração");
      }
    },
    [onNotify]
  );

  const sendAction = useCallback(
    async (rawContent: string) => {
      if (!detail || phase !== "idle") return false;
      const content = rawContent.trim();
      if (!content) return false;

      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;

      const adventureId = detail.adventure.id;
      const currencyLabel = detail.adventure.currency_label;

      setPhase("checking");
      setStreamingText("");
      setAwaitingFirstToken(true);

      // Mostra imediatamente a ação do jogador no histórico enquanto o servidor responde
      const optimisticId = -Date.now();
      setDetail((prev) =>
        prev
          ? {
              ...prev,
              messages: [
                ...prev.messages,
                {
                  id: optimisticId,
                  adventure_id: adventureId,
                  speaker: "Player",
                  content,
                  created_at: new Date().toISOString()
                }
              ]
            }
          : prev
      );

      try {
        await streamAdventureAction(
          adventureId,
          content,
          (event, payload) => handleStreamEvent(event, payload, currencyLabel),
          controller.signal
        );
        setStreamingText("");
        setAwaitingFirstToken(false);
        await refreshActive(adventureId);
        return true;
      } catch (error) {
        if ((error as { name?: string }).name === "AbortError") {
          return false;
        }
        const message =
          error instanceof Error ? error.message : "Falha ao enviar ação para o Mestre.";
        onNotify?.(message, "error", "Erro no turno");
        setStreamingText("");
        setAwaitingFirstToken(false);
        await refreshActive(adventureId);
        return false;
      }
    },
    [detail, handleStreamEvent, onNotify, phase, refreshActive]
  );

  const resolveRoll = useCallback(async () => {
    if (!detail?.pending_roll) return false;

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    const adventureId = detail.adventure.id;
    const pendingRollId = detail.pending_roll.id;
    const currencyLabel = detail.adventure.currency_label;

    setPhase("rolling");
    setStreamingText("");
    setAwaitingFirstToken(true);

    try {
      await resolveAdventureRoll(
        adventureId,
        pendingRollId,
        (event, payload) => handleStreamEvent(event, payload, currencyLabel),
        controller.signal
      );
      setStreamingText("");
      setAwaitingFirstToken(false);
      await refreshActive(adventureId);
      return true;
    } catch (error) {
      if ((error as { name?: string }).name === "AbortError") {
        return false;
      }
      const message =
        error instanceof Error ? error.message : "Falha ao resolver teste de dados.";
      onNotify?.(message, "error", "Erro na rolagem");
      setStreamingText("");
      setAwaitingFirstToken(false);
      await refreshActive(adventureId);
      return false;
    }
  }, [detail, handleStreamEvent, onNotify, refreshActive]);

  const useItem = useCallback(
    async (characterId: number, itemId: string, itemName: string) => {
      if (!detail) return false;
      const adventureId = detail.adventure.id;
      const key = `${characterId}:${itemId}`;
      setUsingItemKey(key);
      try {
        const res = await useAdventureItem(adventureId, characterId, itemId);
        const normalizedChar = {
          ...res.character,
          inventory: parseInventory(res.character.inventory ?? res.character.inventory_json)
        };
        setDetail((prev) =>
          prev
            ? {
                ...prev,
                characters: prev.characters.map((char) =>
                  char.id === normalizedChar.id ? normalizedChar : char
                )
              }
            : prev
        );
        const healText =
          res.healing_applied > 0 ? ` (+${res.healing_applied} HP recuperados)` : "";
        onNotify?.(`${normalizedChar.name} usou ${itemName}${healText}.`, "success", "Item usado");
        await refreshActive(adventureId);
        return true;
      } catch (error) {
        const message = error instanceof Error ? error.message : "Não foi possível usar o item.";
        onNotify?.(message, "error", "Erro ao usar item");
        return false;
      } finally {
        setUsingItemKey(null);
      }
    },
    [detail, onNotify, refreshActive]
  );

  const dismissRagNotice = useCallback(() => {
    setRagNotice(null);
  }, []);

  return {
    detail,
    loading,
    phase,
    streamingText,
    awaitingFirstToken,
    lastRoll,
    ragNotice,
    usingItemKey,
    openAdventure,
    loadDetail,
    closeAdventure,
    sendAction,
    resolveRoll,
    useItem,
    dismissRagNotice
  };
}
