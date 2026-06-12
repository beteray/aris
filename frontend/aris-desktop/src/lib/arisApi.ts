import { MOCK_FEATURES } from "../mocks/status";
import { MOCK_ACTIVE_TASK } from "../mocks/tasks";
import { MOCK_RUNTIME } from "../mocks/dashboard";

const bridgeEnabled = import.meta.env.VITE_ARIS_API_ENABLED === "true";
const baseUrl = import.meta.env.VITE_ARIS_API_URL ?? "http://127.0.0.1:8000";

async function localRequest<T>(path: string): Promise<T | null> {
  if (!bridgeEnabled) return null;
  try {
    const response = await fetch(`${baseUrl}${path}`, { signal: AbortSignal.timeout(2500) });
    if (!response.ok) return null;
    return (await response.json()) as T;
  } catch {
    return null;
  }
}

export async function getRuntimeStatus() {
  return (await localRequest<Record<string, unknown>>("/health")) ?? { ...MOCK_RUNTIME, mocked: true };
}
export async function getCapabilities() {
  return (await localRequest<unknown[]>("/tools")) ?? MOCK_FEATURES.map((item) => ({ ...item, mocked: true }));
}
export async function getTasks() {
  return [{ ...MOCK_ACTIVE_TASK, mocked: true }];
}
export async function getWebResearchStatus() {
  return MOCK_FEATURES.find((item) => item.name === "Web Research");
}
export async function sendCommand(command: string) {
  if (!bridgeEnabled) return { status: "PARTIAL", message: "Demo shell only. Python backend bridge is disabled.", command, mocked: true };
  return { status: "COMING_SOON", message: "Command POST bridge is intentionally not enabled in UI-1B.", command };
}
