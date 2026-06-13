import type { BackendSnapshot, BridgeConnectionStatus, CoreResponse } from "./arisApi";
import type { FeatureState, FeatureStatus } from "../types/aris";

export interface DesktopStatusModel {
  connection: BridgeConnectionStatus;
  capabilityCount: number;
  mockMode: boolean;
  items: FeatureState[];
  whatWorks: string[];
  needsSetup: string[];
}

function objectValue(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" ? value as Record<string, unknown> : {};
}

function mapStatus(value: unknown, fallback: FeatureStatus): FeatureStatus {
  const status = String(value ?? "").toUpperCase();
  const allowed: FeatureStatus[] = ["OK", "WORKING", "PARTIAL", "NOT_RUN", "NOT_CONNECTED", "NOT_CONFIGURED", "DISABLED", "COMING_SOON", "FAILED", "ERROR", "UNAVAILABLE", "RUNNING", "STOPPED", "UNKNOWN", "SKIPPED_LIVE", "NEEDS_CONFIRMATION", "UNSUPPORTED"];
  return allowed.includes(status as FeatureStatus) ? status as FeatureStatus : fallback;
}

function coreData(result: CoreResponse | null | undefined): Record<string, unknown> {
  return objectValue(result?.details?.data);
}

export function buildDesktopStatus(connection: BridgeConnectionStatus, snapshot: BackendSnapshot | null, nativeHostDetected = false): DesktopStatusModel {
  const setupResult = objectValue(snapshot?.setup);
  const setupData = objectValue(setupResult.data);
  const components = objectValue(setupData.components);
  const ollama = objectValue(components.ollama_server);
  const searxng = objectValue(components.searxng);
  const runtime = coreData(snapshot?.runtime.runtime);
  const autostart = coreData(snapshot?.runtime.autostart);
  const tray = coreData(snapshot?.runtime.tray);
  const modelStatus = coreData(snapshot?.runtime.models);
  const modelServer = objectValue(modelStatus.ollama_server);
  const web = coreData(snapshot?.runtime.web);
  const backendConnected = connection === "CONNECTED" || connection === "PARTIAL";
  const coreAvailable = backendConnected && Boolean(snapshot?.capabilities.length);
  const backendStatus: FeatureStatus = connection === "CONNECTED" ? "OK" : connection === "PARTIAL" ? "PARTIAL" : "NOT_CONNECTED";
  const runtimeStatus = typeof runtime.backend_running === "boolean" ? (runtime.backend_running ? "RUNNING" : "STOPPED") : "UNKNOWN";
  const items: FeatureState[] = [
    { name: "Frontend", status: "OK", description: "Premium desktop UI is running locally.", nextStep: "Use Setup to connect the backend." },
    { name: "Backend bridge", status: backendStatus, description: connection === "PARTIAL" ? "Backend responded, but some read-only status calls were unavailable." : backendConnected ? "Local backend API responded." : "Real commands are disabled until the backend responds.", nextStep: backendConnected ? "Connection verified." : "Start scripts\\start_aris.cmd --backend and retry." },
    { name: "A.R.I.S. Core", status: coreAvailable ? "OK" : "UNAVAILABLE", description: coreAvailable ? `${snapshot?.capabilities.length ?? 0} capabilities reported by the Core.` : backendConnected ? "The backend responded, but Capability Registry availability was not verified." : "Capability Registry is unavailable without the backend.", nextStep: coreAvailable ? "Use the command composer for Core input." : "Verify the local backend and Capability Registry." },
    { name: "Runtime", status: backendConnected ? runtimeStatus : "UNKNOWN", description: backendConnected ? String(snapshot?.runtime.runtime?.message ?? "Runtime status loaded through A.R.I.S. Core.") : "Runtime status is unavailable while the backend is disconnected.", nextStep: runtimeStatus === "RUNNING" ? "Runtime reports the backend process as running." : "Start backend manually using scripts\\start_aris.cmd --backend, then retry status." },
    { name: "Autostart", status: backendConnected && typeof autostart.autostart_enabled === "boolean" ? (autostart.autostart_enabled ? "OK" : "DISABLED") : "UNKNOWN", description: backendConnected ? String(snapshot?.runtime.autostart?.message ?? "Autostart state was not verified.") : "Autostart evidence is unavailable while the backend is disconnected.", nextStep: "Review runtime setup before changing autostart." },
    { name: "Tray", status: backendConnected ? mapStatus(snapshot?.runtime.tray?.status ?? tray.status, "NOT_CONFIGURED") : "UNKNOWN", description: backendConnected ? String(snapshot?.runtime.tray?.message ?? "Tray runtime status was not verified.") : "Tray evidence is unavailable while the backend is disconnected.", nextStep: "Configure tray runtime only if needed." },
    { name: "Ollama", status: backendConnected ? mapStatus(modelServer.status ?? snapshot?.runtime.models?.status ?? ollama.status, "NOT_CONFIGURED") : "UNKNOWN", description: backendConnected ? String(snapshot?.runtime.models?.message ?? ollama.message ?? "Live Ollama status loaded through Core.") : "Ollama evidence is unavailable while the backend is disconnected.", nextStep: "Use Setup to review local model status." },
    { name: "Web Research", status: backendConnected ? mapStatus(web.status ?? snapshot?.runtime.web?.status ?? searxng.status, "NOT_CONFIGURED") : "UNKNOWN", description: backendConnected ? String(snapshot?.runtime.web?.message ?? searxng.message ?? "SearXNG is optional and not claimed as live without verification.") : "Web provider evidence is unavailable while the backend is disconnected.", nextStep: "Configure SearXNG only if live research is needed." },
    { name: "Native app", status: nativeHostDetected ? "OK" : "UNKNOWN", description: nativeHostDetected ? "The current UI session is running inside the native Tauri host." : "Native host status is not verified in this browser session.", nextStep: nativeHostDetected ? "Native host verified for this session." : "Run the native executable to verify the Tauri host." },
  ];
  return {
    connection,
    capabilityCount: snapshot?.capabilities.length ?? 0,
    mockMode: !backendConnected,
    items,
    whatWorks: items.filter((item) => ["OK", "WORKING", "RUNNING"].includes(item.status)).map((item) => item.name),
    needsSetup: items.filter((item) => !["OK", "WORKING", "RUNNING"].includes(item.status)).map((item) => item.name),
  };
}
