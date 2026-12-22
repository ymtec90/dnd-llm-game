import { useCallback, useEffect, useRef, useState } from "react";
import { fetchHealth, fetchModels, pullOllamaModel, updateOllamaConfig } from "../lib/api";
import type {
  HealthResponse,
  ModelDetailed,
  OllamaConfigUpdatePayload,
  PullProgressEvent
} from "../types/game";

type UseOllamaHealthOptions = {
  onNotify?: (message: string, tone: "info" | "success" | "warning" | "error", title?: string) => void;
};

export function useOllamaHealth(options: UseOllamaHealthOptions = {}) {
  const { onNotify } = options;
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [modelsDetailed, setModelsDetailed] = useState<ModelDetailed[]>([]);
  const [loading, setLoading] = useState(true);
  const [savingConfig, setSavingConfig] = useState(false);
  const [pullingModel, setPullingModel] = useState<string | null>(null);
  const [pullProgress, setPullProgress] = useState<PullProgressEvent | null>(null);
  const [pullError, setPullError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const refreshHealth = useCallback(async () => {
    setLoading(true);
    try {
      const [healthRes, modelsRes] = await Promise.all([fetchHealth(), fetchModels()]);
      setHealth(healthRes);
      setModelsDetailed(modelsRes.models_detailed ?? []);
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "Não foi possível consultar o backend local.";
      setHealth((prev) =>
        prev
          ? {
              ...prev,
              ollama: `error: ${message}`,
              chat_model_available: false,
              embed_model_available: false,
              rag_mode: "lexical_fallback"
            }
          : null
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshHealth();
    return () => {
      abortRef.current?.abort();
    };
  }, [refreshHealth]);

  const saveConfig = useCallback(
    async (payload: OllamaConfigUpdatePayload) => {
      setSavingConfig(true);
      try {
        await updateOllamaConfig(payload);
        await refreshHealth();
        onNotify?.("Configuração do Ollama salva com sucesso.", "success");
        return true;
      } catch (error) {
        const message =
          error instanceof Error ? error.message : "Falha ao salvar configuração do Ollama.";
        onNotify?.(message, "error", "Erro ao configurar Ollama");
        return false;
      } finally {
        setSavingConfig(false);
      }
    },
    [onNotify, refreshHealth]
  );

  const pullModel = useCallback(
    async (rawModel: string, onSuccess?: (model: string) => void | Promise<void>) => {
      const model = rawModel.trim();
      if (!model) {
        setPullError("Informe o nome do modelo do Ollama para download.");
        return false;
      }

      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;

      setPullingModel(model);
      setPullError(null);
      setPullProgress({ model, status: "Iniciando download...", completed: 0, total: 0, percent: 0 });

      let succeeded = false;
      let streamError: string | null = null;

      try {
        await pullOllamaModel(
          model,
          (event, payload) => {
            if (event === "pull_progress" && payload && typeof payload === "object") {
              setPullProgress(payload as PullProgressEvent);
            } else if (event === "error" && payload && typeof payload === "object") {
              const msg = String((payload as { message?: unknown }).message ?? "Falha no download.");
              streamError = msg;
              setPullError(msg);
            } else if (event === "done" && payload && typeof payload === "object") {
              const status = (payload as { status?: string }).status;
              if (status === "pulled") {
                succeeded = true;
              }
            }
          },
          controller.signal
        );

        if (succeeded) {
          setPullProgress({ model, status: "Concluído!", completed: 1, total: 1, percent: 100 });
          await refreshHealth();
          onNotify?.(`Modelo "${model}" baixado e pronto para uso.`, "success", "Download concluído");
          await onSuccess?.(model);
          return true;
        }
        if (streamError) {
          onNotify?.(streamError, "error", "Erro ao baixar modelo");
        }
        return false;
      } catch (error) {
        if ((error as { name?: string }).name === "AbortError") {
          return false;
        }
        const message =
          error instanceof Error ? error.message : "Falha ao baixar o modelo no Ollama.";
        setPullError(message);
        onNotify?.(message, "error", "Erro ao baixar modelo");
        return false;
      } finally {
        setPullingModel(null);
      }
    },
    [onNotify, refreshHealth]
  );

  const isConnected = health?.ollama === "ok";

  return {
    health,
    modelsDetailed,
    loading,
    isConnected,
    savingConfig,
    pullingModel,
    pullProgress,
    pullError,
    refreshHealth,
    saveConfig,
    pullModel
  };
}
