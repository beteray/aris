import { isTauri } from "@tauri-apps/api/core";
import { AnimatePresence, motion } from "framer-motion";
import { useCallback, useEffect, useMemo, useState } from "react";
import { CommandInput } from "../components/CommandInput";
import { OnboardingWizard } from "../components/OnboardingWizard";
import { PageTransition } from "../components/PageTransition";
import { PendingActionModal } from "../components/PendingActionModal";
import { Sidebar } from "../components/Sidebar";
import { TopBar } from "../components/TopBar";
import { useReducedMotionFlag } from "../hooks/useReducedMotionFlag";
import { approvePendingAction, extractPendingAction, rejectPendingAction, testBackendConnection, type BackendSnapshot, type BridgeConnectionStatus, type BridgeResult, type CoreResponse, type PendingAction } from "../lib/arisApi";
import { loadSetupPreferences, resetSetupPreferences, saveSetupPreferences, type SetupPreferences } from "../lib/setupStorage";
import { buildDesktopStatus } from "../lib/statusModel";
import { appEntrance } from "../motion/variants";
import { CapabilitiesPage } from "../pages/CapabilitiesPage";
import { DashboardPage } from "../pages/DashboardPage";
import { FeaturePage } from "../pages/FeaturePage";
import { SettingsPage } from "../pages/SettingsPage";
import { StatusPage } from "../pages/StatusPage";

export function AppShell() {
  const [page, setPage] = useState("Dashboard");
  const [preferences, setPreferences] = useState(loadSetupPreferences);
  const [connection, setConnection] = useState<BridgeConnectionStatus>("NOT_CONNECTED");
  const [snapshot, setSnapshot] = useState<BackendSnapshot | null>(null);
  const [lastResponse, setLastResponse] = useState<CoreResponse | null>(null);
  const [lastError, setLastError] = useState("");
  const [pendingAction, setPendingAction] = useState<PendingAction | null>(null);
  const [confirming, setConfirming] = useState(false);
  const reducedMotion = useReducedMotionFlag();

  const refresh = useCallback(async (backendUrl = preferences.backendUrl) => {
    const result = await testBackendConnection(backendUrl);
    setConnection(result.connection);
    setSnapshot(result.data);
    setLastError(result.connection === "CONNECTED" || result.connection === "PARTIAL" ? "" : result.message);
  }, [preferences.backendUrl]);

  useEffect(() => { if (preferences.completed) void refresh(); }, [preferences.completed, refresh]);
  const status = useMemo(() => buildDesktopStatus(connection, snapshot, isTauri()), [connection, snapshot]);
  const backendReachable = connection === "CONNECTED" || connection === "PARTIAL";

  function savePreferences(value: SetupPreferences) {
    saveSetupPreferences(value);
    setPreferences(value);
    void refresh(value.backendUrl);
  }
  function resetPreferences() {
    setPreferences(resetSetupPreferences());
    setConnection("NOT_CONNECTED");
    setSnapshot(null);
    setLastResponse(null);
    setLastError("");
    setPendingAction(null);
    setPage("Dashboard");
  }
  function handleCoreResult(result: BridgeResult<CoreResponse>) {
    setConnection(result.connection);
    if (result.connection !== "CONNECTED" && result.connection !== "PARTIAL") setSnapshot(null);
    setLastResponse(result.data);
    setLastError(result.data ? "" : result.message);
    setPendingAction(extractPendingAction(result.data));
    setPage("Dashboard");
  }
  async function confirmPending(confirmationKind: "popup" | "typed") {
    if (!pendingAction?.id) return;
    setConfirming(true);
    handleCoreResult(await approvePendingAction(preferences.backendUrl, pendingAction.id, confirmationKind));
    setConfirming(false);
  }
  async function rejectPending() {
    if (!pendingAction?.id) return;
    setConfirming(true);
    handleCoreResult(await rejectPendingAction(preferences.backendUrl, pendingAction.id));
    setConfirming(false);
  }
  function renderPage() {
    if (page === "Dashboard") return <DashboardPage status={status} displayName={preferences.displayName} response={lastResponse} pendingAction={pendingAction} lastError={lastError} onRetry={() => void refresh()} onOpenSetup={() => setPage("Settings")} />;
    if (page === "Status") return <StatusPage status={status} onRetry={() => void refresh()} onOpenSetup={() => setPage("Settings")} />;
    if (page === "Settings") return <SettingsPage preferences={preferences} status={status} onSave={savePreferences} onReset={resetPreferences} onRetry={() => void refresh()} />;
    if (page === "Tools") return <CapabilitiesPage capabilities={snapshot?.capabilities ?? []} status={status} onOpenSetup={() => setPage("Settings")} />;
    return <FeaturePage page={page} status={status} onOpenSetup={() => setPage("Settings")} />;
  }
  return <><motion.div className="app-frame" variants={appEntrance} initial={reducedMotion ? false : "hidden"} animate="show"><Sidebar page={page} onPage={setPage} displayName={preferences.displayName} /><main className="main-shell"><TopBar connection={connection} capabilityCount={status.capabilityCount} mockMode={status.mockMode} /><div className="page-viewport"><AnimatePresence mode="wait"><PageTransition key={page}>{renderPage()}</PageTransition></AnimatePresence></div><CommandInput backendUrl={preferences.backendUrl} connected={backendReachable} externalMessage={lastResponse?.message ?? lastError} onResult={handleCoreResult} onOpenSetup={() => setPage("Settings")} /></main></motion.div><PendingActionModal action={pendingAction} busy={confirming} onReject={() => void rejectPending()} onApprove={(kind) => void confirmPending(kind)} />{!preferences.completed && <OnboardingWizard initial={preferences} onComplete={savePreferences} />}</>;
}
