import { useEffect, useState } from "react";
import { AlertTriangle, Download, Loader2, RefreshCw, Server, X } from "lucide-react";
import { formatBytes } from "../../lib/format";
import { TRANSLATIONS } from "../../lib/i18n";
import type {
  HealthResponse,
  ModelDetailed,
  OllamaConfigUpdatePayload,
  PullProgressEvent
} from "../../types/game";

const SUGGESTED_CHAT_MODELS = ["llama3.2:3b", "qwen2.5:7b"];

type OllamaSettingsModalProps = {
  open: boolean;
  health: HealthResponse | null;
  modelsDetailed: ModelDetailed[];
  savingConfig: boolean;
  pullingModel: string | null;
  pullProgress: PullProgressEvent | null;
  pullError: string | null;
  onClose: () => void;
  onRefresh: () => void | Promise<void>;
  onSaveConfig: (payload: OllamaConfigUpdatePayload) => Promise<boolean>;
  onPullModel: (model: string) => Promise<boolean>;
};

export function OllamaSettingsModal({
  open,
  health,
  modelsDetailed,
  savingConfig,
  pullingModel,
  pullProgress,
  pullError,
  onClose,
  onRefresh,
  onSaveConfig,
  onPullModel
}: OllamaSettingsModalProps) {
  const [ollamaHost, setOllamaHost] = useState("http://127.0.0.1:11434");
  const [chatModel, setChatModel] = useState("");
  const [embedModel, setEmbedModel] = useState("nomic-embed-text");
  const [useSeparateUtility, setUseSeparateUtility] = useState(false);
  const [utilityModel, setUtilityModel] = useState("");
  const [modelToPull, setModelToPull] = useState("");

  useEffect(() => {
    if (!open || !health) return;
    setOllamaHost(health.ollama_host);
    setChatModel(health.chat_model);
    setEmbedModel(health.embed_model);
    setUseSeparateUtility(Boolean(health.use_separate_utility_model));
    setUtilityModel(health.utility_model || health.chat_model);
  }, [open, health]);

  if (!open) return null;

  const isConnected = health?.ollama === "ok";
  const modelNames = modelsDetailed.length
    ? modelsDetailed.map((item) => item.name)
    : health?.models ?? [];
  const embedAvailable = Boolean(health?.embed_model_available);

  async function handleSave(event: React.FormEvent) {
    event.preventDefault();
    const ok = await onSaveConfig({
      ollama_host: ollamaHost.trim(),
      chat_model: chatModel.trim(),
      embed_model: embedModel.trim(),
      use_separate_utility_model: useSeparateUtility,
      utility_model: useSeparateUtility ? utilityModel.trim() : chatModel.trim()
    });
    if (ok) {
      onClose();
    }
  }

  async function handlePullSubmit(event: React.FormEvent) {
    event.preventDefault();
    if (!modelToPull.trim() || pullingModel) return;
    await onPullModel(modelToPull.trim());
  }

  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="ollama-modal-title">
      <div className="modal-panel wide">
        <div className="modal-header">
          <h3 id="ollama-modal-title" className="modal-title">
            <Server size={20} />
            {TRANSLATIONS.ollamaSettingsTitle}
          </h3>
          <div className="banner-actions">
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => void onRefresh()}
              disabled={savingConfig}
              title="Atualizar status"
            >
              <RefreshCw size={14} />
              Atualizar
            </button>
            <button
              type="button"
              className="btn btn-ghost btn-icon btn-sm"
              onClick={onClose}
              aria-label={TRANSLATIONS.close}
            >
              <X size={18} />
            </button>
          </div>
        </div>

        <div className="modal-body">
          {!isConnected ? (
            <div className="banner banner-danger">
              <div className="banner-body">
                <AlertTriangle size={16} />
                <span>{health?.ollama?.startsWith("error:") ? health.ollama.slice(6).trim() : TRANSLATIONS.ollamaOfflineHint}</span>
              </div>
            </div>
          ) : null}

          {isConnected && health && !health.chat_model_available ? (
            <div className="banner banner-warning">
              <div className="banner-body">
                <AlertTriangle size={16} />
                <span>{TRANSLATIONS.modelUnavailableHint}</span>
              </div>
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => void onPullModel(chatModel || health.chat_model)}
                disabled={Boolean(pullingModel)}
              >
                <Download size={14} />
                Baixar {chatModel || health.chat_model}
              </button>
            </div>
          ) : null}

          {!embedAvailable ? (
            <div className="banner banner-warning">
              <div className="banner-body">
                <AlertTriangle size={16} />
                <span>{TRANSLATIONS.embedUnavailableHint}</span>
              </div>
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={() => void onPullModel("nomic-embed-text")}
                disabled={Boolean(pullingModel)}
              >
                <Download size={14} />
                {TRANSLATIONS.downloadNomicCta}
              </button>
            </div>
          ) : null}

          <form id="ollama-config-form" onSubmit={(e) => void handleSave(e)} className="modal-body" style={{ padding: 0 }}>
            <div className="form-grid-2">
              <label className="field">
                <span className="field-label">{TRANSLATIONS.ollamaHost}</span>
                <input
                  className="input mono"
                  value={ollamaHost}
                  onChange={(e) => setOllamaHost(e.target.value)}
                  placeholder="http://127.0.0.1:11434"
                />
              </label>

              <label className="field">
                <span className="field-label">{TRANSLATIONS.embedModel}</span>
                <input
                  className="input mono"
                  list="ollama-models-list"
                  value={embedModel}
                  onChange={(e) => setEmbedModel(e.target.value)}
                  placeholder="nomic-embed-text"
                />
              </label>
            </div>

            <label className="field">
              <span className="field-label">{TRANSLATIONS.chatModel}</span>
              <input
                className="input mono"
                list="ollama-models-list"
                value={chatModel}
                onChange={(e) => setChatModel(e.target.value)}
                placeholder="Ex.: llama3.2:3b"
              />
              <datalist id="ollama-models-list">
                {modelNames.map((name) => (
                  <option key={name} value={name} />
                ))}
              </datalist>
            </label>

            <label className="toggle-row">
              <span>{TRANSLATIONS.separateUtilityToggle}</span>
              <input
                type="checkbox"
                checked={useSeparateUtility}
                onChange={(e) => setUseSeparateUtility(e.target.checked)}
              />
            </label>

            {useSeparateUtility ? (
              <label className="field">
                <span className="field-label">{TRANSLATIONS.utilityModel}</span>
                <input
                  className="input mono"
                  list="ollama-models-list"
                  value={utilityModel}
                  onChange={(e) => setUtilityModel(e.target.value)}
                  placeholder="Ex.: qwen2.5:3b"
                />
              </label>
            ) : null}
          </form>

          {modelsDetailed.length > 0 ? (
            <div className="field">
              <span className="field-label">Modelos instalados localmente ({modelsDetailed.length})</span>
              <div className="model-list">
                {modelsDetailed.map((model) => (
                  <button
                    key={model.name}
                    type="button"
                    className={`btn btn-sm ${model.name === chatModel ? "btn-primary" : ""}`}
                    onClick={() => setChatModel(model.name)}
                    title="Selecionar como modelo de chat"
                  >
                    <span className="mono">{model.name}</span>
                    {model.size ? <span className="muted">{formatBytes(model.size)}</span> : null}
                  </button>
                ))}
              </div>
            </div>
          ) : null}

          <div className="pull-box">
            <div className="field-label">{TRANSLATIONS.downloadModelTitle}</div>
            <form onSubmit={(e) => void handlePullSubmit(e)} className="pull-input-row">
              <input
                className="input mono"
                value={modelToPull}
                onChange={(e) => setModelToPull(e.target.value)}
                placeholder={TRANSLATIONS.downloadModelPlaceholder}
                disabled={Boolean(pullingModel)}
              />
              <button
                type="submit"
                className="btn btn-primary"
                disabled={Boolean(pullingModel) || !modelToPull.trim()}
              >
                {pullingModel ? <Loader2 size={15} className="spin" /> : <Download size={15} />}
                {TRANSLATIONS.downloadModel}
              </button>
            </form>

            <div className="quick-model-row">
              <span className="muted" style={{ fontSize: "0.75rem" }}>Sugestões:</span>
              {SUGGESTED_CHAT_MODELS.map((suggested) => (
                <button
                  key={suggested}
                  type="button"
                  className="btn btn-sm"
                  onClick={() => setModelToPull(suggested)}
                  disabled={Boolean(pullingModel)}
                >
                  {suggested}
                </button>
              ))}
            </div>

            {pullProgress ? (
              <div className="field" role="status" aria-live="polite">
                <div className="pull-progress-meta">
                  <span>
                    <strong className="mono">{pullProgress.model}</strong> — {pullProgress.status}
                  </span>
                  <span>{Math.round(pullProgress.percent)}%</span>
                </div>
                <div className="progress-track">
                  <div
                    className="progress-fill"
                    style={{ width: `${Math.min(100, Math.max(0, pullProgress.percent))}%` }}
                  />
                </div>
              </div>
            ) : null}

            {pullError ? (
              <div className="banner banner-danger">
                <div className="banner-body">
                  <AlertTriangle size={15} />
                  <span>{pullError}</span>
                </div>
              </div>
            ) : null}
          </div>
        </div>

        <div className="modal-footer">
          <button type="button" className="btn" onClick={onClose}>
            {TRANSLATIONS.cancel}
          </button>
          <button
            type="submit"
            form="ollama-config-form"
            className="btn btn-primary"
            disabled={savingConfig}
          >
            {savingConfig ? <Loader2 size={15} className="spin" /> : null}
            {TRANSLATIONS.saveConfig}
          </button>
        </div>
      </div>
    </div>
  );
}
