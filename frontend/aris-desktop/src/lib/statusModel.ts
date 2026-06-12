import type { BackendSnapshot, BridgeConnectionStatus } from "./backendBridge";
import type { FeatureState, FeatureStatus } from "../types/aris";

export interface DesktopStatusModel {
  connection: BridgeConnectionStatus;
  items: FeatureState[];
  whatWorks: string[];
  needsSetup: string[];
}

function objectValue(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" ? value as Record<string, unknown> : {};
}

function mapStatus(value: unknown, fallback: FeatureStatus): FeatureStatus {
  const status = String(value ?? "").toUpperCase();
  const allowed: FeatureStatus[] = ["OK", "WORKING", "PARTIAL", "NOT_RUN", "NOT_CONNECTED", "NOT_CONFIGURED", "DISABLED", "COMING_SOON", "FAILED", "UNAVAILABLE", "RUNNING", "STOPPED", "UNKNOWN", "SKIPPED_LIVE", "NEEDS_CONFIRMATION", "UNSUPPORTED"];
  return allowed.includes(status as FeatureStatus) ? status as FeatureStatus : fallback;
}

export function buildDesktopStatus(connection: BridgeConnectionStatus, snapshot: BackendSnapshot | null): DesktopStatusModel {
  const setupResult = objectValue(snapshot?.setup);
  const setupData = objectValue(setupResult.data);
  const components = objectValue(setupData.components);
  const ollama = objectValue(components.ollama_server);
  const searxng = objectValue(components.searxng);
  const health = objectValue(snapshot?.health);
  const backendConnected = connection === "CONNECTED";
  const items: FeatureState[] = [
    { name: "Frontend", status: "OK", description: "Premium desktop UI is running locally.", nextStep: "Use Setup to connect the backend." },
    { name: "Backend bridge", status: backendConnected ? "OK" : "NOT_CONNECTED", description: backendConnected ? "Local backend API responded." : "Real commands are disabled until the backend responds.", nextStep: backendConnected ? "Connection verified." : "Start scripts\\start_aris.cmd --backend and retry." },
    { name: "A.R.I.S. Core", status: backendConnected && snapshot?.capabilities.length ? "OK" : "UNAVAILABLE", description: backendConnected ? `${snapshot?.capabilities.length ?? 0} capabilities reported by the Core.` : "Capability Registry is unavailable without the backend.", nextStep: backendConnected ? "Use the command composer for Core input." : "Connect the local backend." },
    { name: "Runtime", status: backendConnected ? "RUNNING" : "UNKNOWN", description: backendConnected ? String(health.summary ?? "Backend health loaded.") : "Runtime status is unknown while disconnected.", nextStep: backendConnected ? "Review detailed health when needed." : "Retry the backend connection." },
    { name: "Ollama", status: mapStatus(ollama.status, backendConnected ? "NOT_CONFIGURED" : "UNKNOWN"), description: String(ollama.message ?? (backendConnected ? "Live Ollama setup status loaded." : "Ollama status needs the backend.")), nextStep: "Use Setup to review local model status." },
    { name: "Web Research", status: mapStatus(searxng.status, backendConnected ? "NOT_CONFIGURED" : "UNKNOWN"), description: String(searxng.message ?? "SearXNG is optional and not claimed as live without verification."), nextStep: "Configure SearXNG only if live research is needed." },
    { name: "Native app", status: "OK", description: "A real native Tauri executable exists for this build.", nextStep: "Native packaging remains separate from backend availability." },
  ];
  return {
    connection,
    items,
    whatWorks: items.filter((item) => ["OK", "WORKING", "RUNNING"].includes(item.status)).map((item) => item.name),
    needsSetup: items.filter((item) => !["OK", "WORKING", "RUNNING"].includes(item.status)).map((item) => item.name),
  };
}
