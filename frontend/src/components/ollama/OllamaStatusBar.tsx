import { AlertTriangle, Cpu, Database, Settings2, Wifi, WifiOff } from "lucide-react";
import { TRANSLATIONS, translateRagMode } from "../../lib/i18n";
import type { HealthResponse } from "../../types/game";

type OllamaStatusBarProps = {
  health: HealthResponse | null;
  loading?: boolean;
  onOpenSettings: () => void;
};

export function OllamaStatusBar({ health, loading = false, onOpenSettings }: OllamaStatusBarProps) {
  const connected = health?.ollama === "ok";
  const ragMode = health?.rag_mode ?? "lexical_fallback";
  const missingChat = Boolean(connected && health && !health.chat_model_available);

  return (
    <div className="ollama-bar">
      <span
        className={`badge ${
          loading ? "badge-muted" : connected ? "badge-success" : "badge-danger"
        }`}
      >
        {connected ? <Wifi size={12} /> : <WifiOff size={12} />}
        {loading
          ? "Verificando..."
          : connected
            ? TRANSLATIONS.connected
            : TRANSLATIONS.disconnected}
      </span>

      {health?.chat_model ? (
        <span
          className={`badge ${missingChat ? "badge-warning" : "badge-muted"}`}
          title={
            missingChat
              ? TRANSLATIONS.modelUnavailableHint
              : `Modelo de chat ativo: ${health.chat_model}`
          }
        >
          {missingChat ? <AlertTriangle size={12} /> : <Cpu size={12} />}
          <span className="ollama-bar-model">{health.chat_model}</span>
        </span>
      ) : null}

      <span
        className={`badge ${ragMode === "vector" ? "badge-accent" : "badge-muted"}`}
        title={
          ragMode === "vector"
            ? "Busca vetorial ativa com embeddings."
            : TRANSLATIONS.embedUnavailableHint
        }
      >
        <Database size={12} />
        {translateRagMode(ragMode)}
      </span>

      <button type="button" className="btn btn-sm" onClick={onOpenSettings}>
        <Settings2 size={14} />
        {TRANSLATIONS.configure}
      </button>
    </div>
  );
}
