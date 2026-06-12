import { AnimatePresence, motion } from "framer-motion";
import { isTauri } from "@tauri-apps/api/core";
import { useCallback, useEffect, useMemo, useState } from "react";
import { CommandInput } from "../components/CommandInput";
import { OnboardingWizard } from "../components/OnboardingWizard";
import { PageTransition } from "../components/PageTransition";
import { Sidebar } from "../components/Sidebar";
import { TopBar } from "../components/TopBar";
import { useReducedMotionFlag } from "../hooks/useReducedMotionFlag";
import { testBackendConnection, type BackendSnapshot, type BridgeConnectionStatus } from "../lib/backendBridge";
import { buildDesktopStatus } from "../lib/statusModel";
import { loadSetupPreferences, resetSetupPreferences, saveSetupPreferences, type SetupPreferences } from "../lib/setupStorage";
import { appEntrance } from "../motion/variants";
import { DashboardPage } from "../pages/DashboardPage";
import { FeaturePage } from "../pages/FeaturePage";
import { SettingsPage } from "../pages/SettingsPage";
import { StatusPage } from "../pages/StatusPage";

export function AppShell() {
  const [page, setPage] = useState("Dashboard");
  const [preferences, setPreferences] = useState(loadSetupPreferences);
  const [connection, setConnection] = useState<BridgeConnectionStatus>("NOT_CONNECTED");
  const [snapshot, setSnapshot] = useState<BackendSnapshot | null>(null);
  const reducedMotion = useReducedMotionFlag();
  const refresh = useCallback(async (backendUrl = preferences.backendUrl) => {
    const result = await testBackendConnection(backendUrl);
    setConnection(result.connection);
    setSnapshot(result.data);
  }, [preferences.backendUrl]);
  useEffect(() => { if (preferences.completed) void refresh(); }, [preferences.completed, refresh]);
  const status = useMemo(() => buildDesktopStatus(connection, snapshot, isTauri()), [connection, snapshot]);
  function savePreferences(value: SetupPreferences) {
    saveSetupPreferences(value);
    setPreferences(value);
    void refresh(value.backendUrl);
  }
  function resetPreferences() {
    setPreferences(resetSetupPreferences());
    setConnection("NOT_CONNECTED");
    setSnapshot(null);
    setPage("Dashboard");
  }
  function renderPage() {
    if (page === "Dashboard") return <DashboardPage status={status} displayName={preferences.displayName} onRetry={() => void refresh()} onOpenSetup={() => setPage("Settings")} />;
    if (page === "Status") return <StatusPage status={status} onRetry={() => void refresh()} onOpenSetup={() => setPage("Settings")} />;
    if (page === "Settings") return <SettingsPage preferences={preferences} status={status} onSave={savePreferences} onReset={resetPreferences} onRetry={() => void refresh()} />;
    return <FeaturePage page={page} status={status} onOpenSetup={() => setPage("Settings")} />;
  }
  return <><motion.div className="app-frame" variants={appEntrance} initial={reducedMotion ? false : "hidden"} animate="show"><Sidebar page={page} onPage={setPage} displayName={preferences.displayName} /><main className="main-shell"><TopBar connection={connection} /><div className="page-viewport"><AnimatePresence mode="wait"><PageTransition key={page}>{renderPage()}</PageTransition></AnimatePresence></div><CommandInput backendUrl={preferences.backendUrl} connected={connection === "CONNECTED"} onOpenSetup={() => setPage("Settings")} /></main></motion.div>{!preferences.completed && <OnboardingWizard initial={preferences} onComplete={savePreferences} />}</>;
}
