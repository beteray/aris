import { isTauri } from "@tauri-apps/api/core";
import { AnimatePresence, motion } from "framer-motion";
import { useCallback, useEffect, useMemo, useState } from "react";
import { CommandInput } from "../components/CommandInput";
import type { AssistantExchange } from "../components/AssistantConversation";
import { OnboardingWizard } from "../components/OnboardingWizard";
import { PageTransition } from "../components/PageTransition";
import { PendingActionModal } from "../components/PendingActionModal";
import { Sidebar } from "../components/Sidebar";
import { TopBar } from "../components/TopBar";
import { useReducedMotionFlag } from "../hooks/useReducedMotionFlag";
import { approvePendingAction, cancelJob, extractMissingCapabilities, extractPendingAction, extractToolBuildPlans, getJob, getJobs, rejectPendingAction, testBackendConnection, type BackendSnapshot, type BridgeConnectionStatus, type BridgeResult, type CoreResponse, type JobRecord, type PendingAction } from "../lib/arisApi";
import { loadSetupPreferences, resetSetupPreferences, saveSetupPreferences, type SetupPreferences } from "../lib/setupStorage";
import { buildDesktopStatus } from "../lib/statusModel";
import { appEntrance } from "../motion/variants";
import { CapabilitiesPage } from "../pages/CapabilitiesPage";
import { DashboardPage } from "../pages/DashboardPage";
import { FeaturePage } from "../pages/FeaturePage";
import { SettingsPage } from "../pages/SettingsPage";
import { StatusPage } from "../pages/StatusPage";
import { TasksPage } from "../pages/TasksPage";
import { ToolBuilderPage } from "../pages/ToolBuilderPage";

export function AppShell() {
  const [page, setPage] = useState("Assistant");
  const [preferences, setPreferences] = useState(loadSetupPreferences);
  const [connection, setConnection] = useState<BridgeConnectionStatus>("NOT_CONNECTED");
  const [snapshot, setSnapshot] = useState<BackendSnapshot | null>(null);
  const [lastResponse, setLastResponse] = useState<CoreResponse | null>(null);
  const [exchanges, setExchanges] = useState<AssistantExchange[]>([]);
  const [lastError, setLastError] = useState("");
  const [pendingAction, setPendingAction] = useState<PendingAction | null>(null);
  const [jobs, setJobs] = useState<JobRecord[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [suggestedPrompt, setSuggestedPrompt] = useState("");
  const reducedMotion = useReducedMotionFlag();

  const refresh = useCallback(async (backendUrl = preferences.backendUrl) => {
    const result = await testBackendConnection(backendUrl);
    setConnection(result.connection);
    setSnapshot(result.data);
    setLastError(result.connection === "CONNECTED" || result.connection === "PARTIAL" ? "" : result.message);
    if (result.connection !== "CONNECTED" && result.connection !== "PARTIAL") {
      setJobs([]);
      setSelectedJobId(null);
    }
  }, [preferences.backendUrl]);

  useEffect(() => { if (preferences.completed) void refresh(); }, [preferences.completed, refresh]);
  const status = useMemo(() => buildDesktopStatus(connection, snapshot, isTauri()), [connection, snapshot]);
  const buildPlans = useMemo(() => {
    const byId = new Map(exchanges.flatMap((exchange) => extractToolBuildPlans(exchange.response)).map((plan) => [plan.plan_id, plan]));
    return [...byId.values()];
  }, [exchanges]);
  const missingCapabilities = useMemo(() => {
    const byId = new Map(exchanges.flatMap((exchange) => extractMissingCapabilities(exchange.response)).map((request) => [request.request_id, request]));
    return [...byId.values()];
  }, [exchanges]);
  const backendReachable = connection === "CONNECTED" || connection === "PARTIAL";
  const refreshJobs = useCallback(async (backendUrl = preferences.backendUrl, preferredJobId?: string) => {
    const result = await getJobs(backendUrl);
    if (result.connection !== "CONNECTED") {
      setConnection(result.connection);
      setSnapshot(null);
      setLastError(result.message);
      setJobs([]);
      setSelectedJobId(null);
      return;
    }
    const nextId = preferredJobId ?? selectedJobId ?? result.data[0]?.id ?? null;
    let nextJobs = result.data;
    if (nextId) {
      const detail = await getJob(backendUrl, nextId);
      if (detail.data) nextJobs = nextJobs.map((job) => job.id === nextId ? detail.data as JobRecord : job);
    }
    setSelectedJobId(nextId);
    setJobs(nextJobs);
  }, [preferences.backendUrl, selectedJobId]);
  useEffect(() => {
    if (!preferences.completed || !backendReachable) return;
    void refreshJobs();
    const timer = window.setInterval(() => void refreshJobs(), 1500);
    return () => window.clearInterval(timer);
  }, [backendReachable, preferences.completed, refreshJobs]);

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
    setExchanges([]);
    setLastError("");
    setPendingAction(null);
    setJobs([]);
    setSelectedJobId(null);
    setPage("Assistant");
  }
  function handleCoreResult(result: BridgeResult<CoreResponse>, prompt: string | null = null) {
    setConnection(result.connection);
    if (result.connection !== "CONNECTED" && result.connection !== "PARTIAL") setSnapshot(null);
    if (result.connection !== "CONNECTED" && result.connection !== "PARTIAL") {
      setJobs([]);
      setSelectedJobId(null);
    }
    setLastResponse(result.data);
    setLastError(result.data ? "" : result.message);
    setPendingAction(extractPendingAction(result.data));
    setExchanges((current) => [...current, {
      id: `${Date.now()}-${current.length}`,
      prompt,
      response: result.data,
      error: result.data ? "" : result.message,
      createdAt: new Date().toISOString(),
    }]);
    if (result.data?.job_id) setSelectedJobId(result.data.job_id);
    if (result.connection === "CONNECTED") void refreshJobs(preferences.backendUrl, result.data?.job_id);
    setPage("Assistant");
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
  async function cancelTrackedJob(jobId: string) {
    const result = await cancelJob(preferences.backendUrl, jobId);
    if (result.connection !== "CONNECTED") {
      setConnection(result.connection);
      setJobs([]);
      setSelectedJobId(null);
      setLastError(result.message);
      return;
    }
    await refreshJobs(preferences.backendUrl, jobId);
  }
  function renderPage() {
    if (page === "Assistant") return <DashboardPage status={status} displayName={preferences.displayName} exchanges={exchanges} pendingAction={pendingAction} jobs={jobs} selectedJobId={selectedJobId} onSelectJob={setSelectedJobId} onCancelJob={(jobId) => void cancelTrackedJob(jobId)} onSuggestPrompt={setSuggestedPrompt} onOpenTasks={() => setPage("Tasks")} onOpenTools={() => setPage("Tools")} onRetry={() => void refresh()} onOpenSetup={() => setPage("Settings")} />;
    if (page === "Tasks") return <TasksPage jobs={jobs} selectedJobId={selectedJobId} status={status} onSelect={setSelectedJobId} onCancel={(jobId) => void cancelTrackedJob(jobId)} />;
    if (page === "Status") return <StatusPage status={status} onRetry={() => void refresh()} onOpenSetup={() => setPage("Settings")} />;
    if (page === "Settings") return <SettingsPage preferences={preferences} status={status} onSave={savePreferences} onReset={resetPreferences} onRetry={() => void refresh()} />;
    if (page === "Tools") return <CapabilitiesPage capabilities={snapshot?.capabilities ?? []} status={status} onOpenSetup={() => setPage("Settings")} />;
    if (page === "Builder") return <ToolBuilderPage plans={buildPlans} requests={missingCapabilities} />;
    return <FeaturePage page={page} status={status} onOpenSetup={() => setPage("Settings")} />;
  }
  return <><motion.div className="app-frame" variants={appEntrance} initial={reducedMotion ? false : "hidden"} animate="show"><Sidebar page={page} onPage={setPage} displayName={preferences.displayName} /><main className="main-shell"><TopBar connection={connection} capabilityCount={status.capabilityCount} mockMode={status.mockMode} /><div className="page-viewport"><AnimatePresence mode="wait"><PageTransition key={page}>{renderPage()}</PageTransition></AnimatePresence></div><CommandInput backendUrl={preferences.backendUrl} connected={backendReachable} externalMessage={lastResponse?.message ?? lastError} suggestedPrompt={suggestedPrompt} onSuggestedPromptUsed={() => setSuggestedPrompt("")} onResult={handleCoreResult} onOpenSetup={() => setPage("Settings")} /></main></motion.div><PendingActionModal action={pendingAction} busy={confirming} onReject={() => void rejectPending()} onApprove={(kind) => void confirmPending(kind)} />{!preferences.completed && <OnboardingWizard initial={preferences} onComplete={savePreferences} />}</>;
}
