import { DEFAULT_BACKEND_URL } from "./setupStorage";

export type BridgeConnectionStatus = "CONNECTED" | "PARTIAL" | "NOT_CONNECTED" | "WRONG_URL";
export type BackendActionStatus = "OK" | "SUCCESS" | "PARTIAL" | "FAILED" | "ERROR" | "NOT_CONFIGURED" | "NEEDS_CONFIRMATION" | "UNSUPPORTED" | "CANCELLED" | "NOT_CONNECTED";

export interface BridgeResult<T> {
  connection: BridgeConnectionStatus;
  status: BackendActionStatus;
  message: string;
  data: T | null;
  httpStatus?: number;
}

export interface CoreCapability {
  capability_id: string;
  name: string;
  description: string;
  owner: string;
  command_examples: string[];
  status: string;
  risk: string;
  requires_confirmation: boolean;
  tool_name: string | null;
  undo_supported: boolean;
  configuration_requirements: string[];
  implemented: boolean;
}

export interface PendingAction {
  id: string;
  status: string;
  action: {
    intent?: string;
    target?: string | null;
    risk?: string;
    tool_name?: string | null;
    args?: Record<string, unknown>;
    required_confirmation?: string | null;
  };
  result?: Record<string, unknown> | null;
}

export interface CoreResponse {
  status: string;
  message: string;
  details?: {
    data?: Record<string, unknown>;
    items?: Record<string, unknown>[];
    pending_confirmation?: PendingAction | null;
    parsed?: {
      goal?: string;
      actions?: Record<string, unknown>[];
      clarification_needed?: boolean;
      clarification_question?: string | null;
    };
    [key: string]: unknown;
  };
  source?: string;
  module?: string;
  capability_id?: string | null;
  suggested_next_step?: string | null;
  pending_confirmation?: PendingAction | null;
  item?: Record<string, unknown>;
}

export interface RuntimeSnapshot {
  runtime: CoreResponse | null;
  autostart: CoreResponse | null;
  tray: CoreResponse | null;
  models: CoreResponse | null;
  web: CoreResponse | null;
}

export interface BackendSnapshot {
  health: Record<string, unknown> | null;
  setup: Record<string, unknown> | null;
  capabilities: CoreCapability[];
  runtime: RuntimeSnapshot;
}

const REQUEST_TIMEOUT_MS = 8000;
const READ_ONLY_RUNTIME_CAPABILITIES = {
  runtime: "runtime.status",
  autostart: "runtime.autostart_status",
  tray: "runtime.tray_status",
  models: "model.status",
  web: "web.provider_status",
} as const;

function normalizeBaseUrl(value: string): string | null {
  try {
    const url = new URL(value.trim() || DEFAULT_BACKEND_URL);
    const loopback = ["127.0.0.1", "localhost", "::1", "[::1]"].includes(url.hostname);
    if (!loopback || !["http:", "https:"].includes(url.protocol)) return null;
    return url.origin;
  } catch {
    return null;
  }
}

function extractMessage(payload: unknown, fallback: string): string {
  if (payload && typeof payload === "object" && "message" in payload && typeof payload.message === "string") return payload.message;
  return fallback;
}

function extractStatus(payload: unknown, fallback: BackendActionStatus): BackendActionStatus {
  if (payload && typeof payload === "object" && "status" in payload && typeof payload.status === "string") {
    return payload.status as BackendActionStatus;
  }
  return fallback;
}

async function request<T>(backendUrl: string, path: string, init?: RequestInit): Promise<BridgeResult<T>> {
  const baseUrl = normalizeBaseUrl(backendUrl);
  if (!baseUrl) return { connection: "WRONG_URL", status: "FAILED", message: "Backend URL must use localhost or 127.0.0.1.", data: null };
  try {
    const response = await fetch(`${baseUrl}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    });
    const payload = await response.json().catch(() => null) as T | null;
    if (!response.ok) {
      return {
        connection: "CONNECTED",
        status: extractStatus(payload, "FAILED"),
        message: extractMessage(payload, `Backend returned HTTP ${response.status}.`),
        data: payload,
        httpStatus: response.status,
      };
    }
    return {
      connection: "CONNECTED",
      status: extractStatus(payload, "OK"),
      message: extractMessage(payload, "Backend responded."),
      data: payload,
      httpStatus: response.status,
    };
  } catch {
    return {
      connection: "NOT_CONNECTED",
      status: "NOT_CONNECTED",
      message: "A.R.I.S. backend is not running or cannot be reached.",
      data: null,
    };
  }
}

export function getBackendHealth(backendUrl = DEFAULT_BACKEND_URL) {
  return request<Record<string, unknown>>(backendUrl, "/health");
}

export async function getCapabilities(backendUrl = DEFAULT_BACKEND_URL) {
  const result = await request<{ capabilities?: CoreCapability[] }>(backendUrl, "/core/capabilities");
  return { ...result, data: result.data?.capabilities ?? [] };
}

export function getSetupStatus(backendUrl = DEFAULT_BACKEND_URL) {
  return request<Record<string, unknown>>(backendUrl, "/setup/status");
}

export function sendCoreInput(backendUrl: string, text: string, context: Record<string, unknown> = {}) {
  return request<CoreResponse>(backendUrl, "/core/input", {
    method: "POST",
    body: JSON.stringify({ message: text, source: "desktop", context, include_debug: false }),
  });
}

export function executeCapability(backendUrl: string, capabilityId: string, payload: Record<string, unknown> = {}) {
  return request<CoreResponse>(backendUrl, `/core/capabilities/${encodeURIComponent(capabilityId)}/execute`, {
    method: "POST",
    body: JSON.stringify({ args: payload, confirmed: false, confirmation_kind: null, include_debug: false }),
  });
}

export function approvePendingAction(backendUrl: string, pendingId: string, confirmationKind: "popup" | "typed" = "popup") {
  return request<CoreResponse>(backendUrl, "/commands/confirm", {
    method: "POST",
    body: JSON.stringify({ confirmed: Boolean(pendingId), confirmation_kind: confirmationKind, pending_action_id: pendingId }),
  });
}

export function rejectPendingAction(backendUrl: string, pendingId: string) {
  return request<CoreResponse>(backendUrl, "/commands/confirm", {
    method: "POST",
    body: JSON.stringify({ confirmed: false, confirmation_kind: null, pending_action_id: pendingId }),
  });
}

export function extractPendingAction(response: CoreResponse | null): PendingAction | null {
  return response?.details?.pending_confirmation ?? response?.pending_confirmation ?? null;
}

export async function getRuntimeStatus(backendUrl = DEFAULT_BACKEND_URL): Promise<BridgeResult<RuntimeSnapshot>> {
  const entries = await Promise.all(
    Object.entries(READ_ONLY_RUNTIME_CAPABILITIES).map(async ([key, capabilityId]) => [key, await executeCapability(backendUrl, capabilityId)] as const),
  );
  const firstDisconnected = entries.find(([, result]) => result.connection !== "CONNECTED");
  const data = Object.fromEntries(entries.map(([key, result]) => [key, result.data])) as unknown as RuntimeSnapshot;
  return {
    connection: firstDisconnected ? "PARTIAL" : "CONNECTED",
    status: firstDisconnected ? "PARTIAL" : "OK",
    message: firstDisconnected ? "Some read-only runtime status calls were unavailable." : "Read-only runtime status loaded through A.R.I.S. Core.",
    data,
  };
}

export async function testBackendConnection(backendUrl = DEFAULT_BACKEND_URL): Promise<BridgeResult<BackendSnapshot>> {
  const health = await getBackendHealth(backendUrl);
  if (health.connection !== "CONNECTED") return { connection: health.connection, status: health.status, message: health.message, data: null };

  const [setup, capabilities, runtime] = await Promise.all([
    getSetupStatus(backendUrl),
    getCapabilities(backendUrl),
    getRuntimeStatus(backendUrl),
  ]);
  const partial = setup.connection !== "CONNECTED" || capabilities.connection !== "CONNECTED" || runtime.connection !== "CONNECTED" || capabilities.data.length === 0;
  return {
    connection: partial ? "PARTIAL" : "CONNECTED",
    status: partial ? "PARTIAL" : "OK",
    message: partial ? "Backend responded, but some Core status data is unavailable." : "Connected to the local A.R.I.S. backend and Capability Registry.",
    data: {
      health: health.data,
      setup: setup.data,
      capabilities: capabilities.data,
      runtime: runtime.data ?? { runtime: null, autostart: null, tray: null, models: null, web: null },
    },
  };
}
