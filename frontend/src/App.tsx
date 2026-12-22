import { useCallback, useEffect, useState } from "react";
import { AdventureWizardModal } from "./components/hub/AdventureWizardModal";
import { HubScreen } from "./components/hub/HubScreen";
import { LibraryDrawer } from "./components/library/LibraryDrawer";
import { OllamaSettingsModal } from "./components/ollama/OllamaSettingsModal";
import { PlayScreen } from "./components/play/PlayScreen";
import { ToastContainer } from "./components/ui/ToastContainer";
import { useAdventure } from "./hooks/useAdventure";
import { useOllamaHealth } from "./hooks/useOllamaHealth";
import { useToasts } from "./hooks/useToasts";
import {
  createAdventure,
  createCheckpoint,
  createHero,
  deleteAdventure,
  deleteHero,
  deleteLoreDocument,
  fetchAdventures,
  fetchHeroes,
  fetchLore,
  fetchScenarios,
  refreshLoreIndex,
  renameAdventure,
  updateHero,
  uploadLoreFile
} from "./lib/api";
import type {
  AdventureCreatePayload,
  AdventureSummary,
  Hero,
  HeroCreatePayload,
  HeroUpdatePayload,
  LoreDocument,
  Scenario,
  ThemeId
} from "./types/game";

export default function App() {
  const { toasts, pushToast, dismissToast } = useToasts();
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [adventures, setAdventures] = useState<AdventureSummary[]>([]);
  const [heroes, setHeroes] = useState<Hero[]>([]);
  const [lore, setLore] = useState<LoreDocument[]>([]);
  const [adventuresLoading, setAdventuresLoading] = useState(true);
  const [creatingAdventure, setCreatingAdventure] = useState(false);

  const [previewTheme, setPreviewTheme] = useState<ThemeId>("medieval");
  const [wizardOpen, setWizardOpen] = useState(false);
  const [wizardScenarioId, setWizardScenarioId] = useState("medieval");
  const [libraryOpen, setLibraryOpen] = useState(false);
  const [ollamaModalOpen, setOllamaModalOpen] = useState(false);

  const reloadAdventures = useCallback(async () => {
    try {
      const list = await fetchAdventures();
      setAdventures(list);
    } catch {
      // Mantém lista atual se a consulta falhar momentaneamente
    } finally {
      setAdventuresLoading(false);
    }
  }, []);

  const reloadHeroes = useCallback(async () => {
    try {
      setHeroes(await fetchHeroes());
    } catch {
      // Ignora erro transitório no carregamento inicial
    }
  }, []);

  const reloadLore = useCallback(async () => {
    try {
      setLore(await fetchLore());
    } catch {
      // Ignora erro transitório no carregamento inicial
    }
  }, []);

  const ollama = useOllamaHealth({ onNotify: pushToast });
  const adventure = useAdventure({
    onNotify: pushToast,
    onAdventureUpdated: reloadAdventures
  });

  useEffect(() => {
    async function bootstrap() {
      const [scenariosRes, adventuresRes, heroesRes, loreRes] = await Promise.allSettled([
        fetchScenarios(),
        fetchAdventures(),
        fetchHeroes(),
        fetchLore()
      ]);

      if (scenariosRes.status === "fulfilled") {
        setScenarios(scenariosRes.value);
        const firstFeatured = scenariosRes.value.find((s) => s.featured);
        if (firstFeatured) {
          setPreviewTheme(firstFeatured.theme);
          setWizardScenarioId(firstFeatured.id);
        }
      } else {
        pushToast("Não foi possível carregar o catálogo de cenários.", "error");
      }

      if (adventuresRes.status === "fulfilled") {
        setAdventures(adventuresRes.value);
      }
      setAdventuresLoading(false);

      if (heroesRes.status === "fulfilled") {
        setHeroes(heroesRes.value);
      }
      if (loreRes.status === "fulfilled") {
        setLore(loreRes.value);
      }
    }

    void bootstrap();
  }, [pushToast]);

  const activeTheme: ThemeId = adventure.detail?.adventure.theme ?? previewTheme;

  useEffect(() => {
    document.documentElement.dataset.theme = activeTheme;
  }, [activeTheme]);

  async function handleCreateAdventure(payload: AdventureCreatePayload) {
    setCreatingAdventure(true);
    try {
      const created = await createAdventure(payload);
      adventure.loadDetail(created);
      setWizardOpen(false);
      await reloadAdventures();
      pushToast(`Aventura "${created.adventure.title}" iniciada.`, "success");
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "Não foi possível criar a aventura.";
      pushToast(message, "error", "Erro ao iniciar aventura");
    } finally {
      setCreatingAdventure(false);
    }
  }

  async function handleQuickStart(scenario: Scenario) {
    setPreviewTheme(scenario.theme);
    await handleCreateAdventure({
      scenario_id: scenario.id,
      quick_start: true,
      ai_companions_count: 1
    });
  }

  function handleCustomize(scenario: Scenario) {
    setPreviewTheme(scenario.theme);
    setWizardScenarioId(scenario.id);
    setWizardOpen(true);
  }

  async function handleCheckpoint(adventureId: number) {
    try {
      const cloned = await createCheckpoint(adventureId);
      await reloadAdventures();
      pushToast(`Checkpoint "${cloned.adventure.title}" criado.`, "success");
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "Não foi possível criar checkpoint.";
      pushToast(message, "error");
    }
  }

  async function handleRename(adventureId: number, title: string): Promise<boolean> {
    try {
      await renameAdventure(adventureId, title);
      await reloadAdventures();
      pushToast("Aventura renomeada.", "success");
      return true;
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "Não foi possível renomear a aventura.";
      pushToast(message, "error");
      return false;
    }
  }

  async function handleDelete(adventureId: number): Promise<boolean> {
    try {
      await deleteAdventure(adventureId);
      await reloadAdventures();
      pushToast("Aventura excluída.", "info");
      return true;
    } catch (error) {
      const message =
        error instanceof Error ? error.message : "Não foi possível excluir a aventura.";
      pushToast(message, "error");
      return false;
    }
  }

  async function handleCreateHero(payload: HeroCreatePayload): Promise<boolean> {
    try {
      await createHero(payload);
      await reloadHeroes();
      pushToast(`Herói "${payload.name}" salvo na biblioteca.`, "success");
      return true;
    } catch (error) {
      const message = error instanceof Error ? error.message : "Erro ao salvar herói.";
      pushToast(message, "error");
      return false;
    }
  }

  async function handleUpdateHero(heroId: number, payload: HeroUpdatePayload): Promise<boolean> {
    try {
      await updateHero(heroId, payload);
      await reloadHeroes();
      pushToast("Herói atualizado.", "success");
      return true;
    } catch (error) {
      const message = error instanceof Error ? error.message : "Erro ao atualizar herói.";
      pushToast(message, "error");
      return false;
    }
  }

  async function handleDeleteHero(heroId: number): Promise<boolean> {
    try {
      await deleteHero(heroId);
      await reloadHeroes();
      pushToast("Herói removido da biblioteca.", "info");
      return true;
    } catch (error) {
      const message = error instanceof Error ? error.message : "Erro ao excluir herói.";
      pushToast(message, "error");
      return false;
    }
  }

  async function handleUploadLore(file: File) {
    try {
      const doc = await uploadLoreFile(file);
      pushToast(`"${doc.filename}" enviado e enfileirado para indexação.`, "success");
      await reloadLore();
    } catch (error) {
      const message = error instanceof Error ? error.message : "Erro ao enviar documento.";
      pushToast(message, "error");
    }
  }

  async function handleRefreshLoreIndex() {
    try {
      const res = await refreshLoreIndex();
      setLore(res.documents);
      pushToast("Reindexação solicitada para documentos pendentes.", "info");
    } catch (error) {
      const message = error instanceof Error ? error.message : "Erro ao atualizar índice.";
      pushToast(message, "error");
    }
  }

  async function handleDeleteLore(documentId: number) {
    try {
      await deleteLoreDocument(documentId);
      await reloadLore();
      pushToast("Documento removido.", "info");
    } catch (error) {
      const message = error instanceof Error ? error.message : "Erro ao excluir documento.";
      pushToast(message, "error");
    }
  }

  async function handlePullModel(model: string): Promise<boolean> {
    return ollama.pullModel(model, async (pulled) => {
      if (pulled.includes("nomic-embed-text")) {
        adventure.dismissRagNotice();
        await handleRefreshLoreIndex();
      }
    });
  }

  function handleQuickPullNomic() {
    setOllamaModalOpen(true);
    void handlePullModel("nomic-embed-text");
  }

  return (
    <div className="app-root" data-theme={activeTheme}>
      {adventure.detail ? (
        <PlayScreen
          detail={adventure.detail}
          health={ollama.health}
          healthLoading={ollama.loading}
          phase={adventure.phase}
          streamingText={adventure.streamingText}
          awaitingFirstToken={adventure.awaitingFirstToken}
          lastRoll={adventure.lastRoll}
          ragNotice={adventure.ragNotice}
          usingItemKey={adventure.usingItemKey}
          onBackToHub={() => {
            adventure.closeAdventure();
            void reloadAdventures();
          }}
          onCheckpoint={() => {
            if (adventure.detail) {
              void handleCheckpoint(adventure.detail.adventure.id);
            }
          }}
          onOpenOllamaSettings={() => setOllamaModalOpen(true)}
          onQuickPullNomic={handleQuickPullNomic}
          onDismissRagNotice={adventure.dismissRagNotice}
          onSendAction={adventure.sendAction}
          onResolveRoll={adventure.resolveRoll}
          onUseItem={(charId, itemId, itemName) => {
            void adventure.useItem(charId, itemId, itemName);
          }}
        />
      ) : (
        <HubScreen
          scenarios={scenarios}
          adventures={adventures}
          health={ollama.health}
          healthLoading={ollama.loading}
          adventuresLoading={adventuresLoading}
          creatingAdventure={creatingAdventure}
          onQuickStart={(scenario) => void handleQuickStart(scenario)}
          onCustomize={handleCustomize}
          onPreviewTheme={setPreviewTheme}
          onOpenLibrary={() => setLibraryOpen(true)}
          onOpenOllamaSettings={() => setOllamaModalOpen(true)}
          onResumeAdventure={(id) => void adventure.openAdventure(id)}
          onCheckpointAdventure={(id) => void handleCheckpoint(id)}
          onRenameAdventure={handleRename}
          onDeleteAdventure={handleDelete}
        />
      )}

      <AdventureWizardModal
        open={wizardOpen}
        scenarios={scenarios}
        initialScenarioId={wizardScenarioId}
        heroes={heroes}
        loreDocuments={lore}
        creating={creatingAdventure}
        onClose={() => setWizardOpen(false)}
        onCreate={handleCreateAdventure}
      />

      <LibraryDrawer
        open={libraryOpen}
        heroes={heroes}
        scenarios={scenarios}
        lore={lore}
        onClose={() => setLibraryOpen(false)}
        onCreateHero={handleCreateHero}
        onUpdateHero={handleUpdateHero}
        onDeleteHero={handleDeleteHero}
        onUploadLore={handleUploadLore}
        onRefreshLoreIndex={handleRefreshLoreIndex}
        onDeleteLore={handleDeleteLore}
      />

      <OllamaSettingsModal
        open={ollamaModalOpen}
        health={ollama.health}
        modelsDetailed={ollama.modelsDetailed}
        savingConfig={ollama.savingConfig}
        pullingModel={ollama.pullingModel}
        pullProgress={ollama.pullProgress}
        pullError={ollama.pullError}
        onClose={() => setOllamaModalOpen(false)}
        onRefresh={ollama.refreshHealth}
        onSaveConfig={ollama.saveConfig}
        onPullModel={handlePullModel}
      />

      <ToastContainer toasts={toasts} onDismiss={dismissToast} />
    </div>
  );
}
