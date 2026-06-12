import { DEFAULT_BACKEND_URL } from "./setupStorage";

export type BridgeConnectionStatus = "CONNECTED" | "NOT_CONNECTED" | "WRONG_URL";
export type BackendActionStatus = "OK" | "SUCCESS" | "PARTIAL" | "FAILED" | "NOT_CONFIGURED" | "NEEDS_CONFIRMATION" | "UNSUPPORTED" | "NOT_CONNECTED";

export interface BridgeResult<T> {
  connection: BridgeConnectionStatus;
  status: BackendActionStatus;
  message: string;
  data: T | null;
  httpStatus?: number;
}

export interface BackendSnapshot {
  health: Record<string, unknown> | null;
  setup: Record<string, unknown> | null;
  capabilities: Record<string, unknown>[];
}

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
      signal: AbortSignal.timeout(3500),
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

export async function getHealth(backendUrl: string) {
  return request<Record<string, unknown>>(backendUrl, "/health");
}

export async function getCapabilities(backendUrl: string) {
  const result = await request<{ capabilities?: Record<string, unknown>[] }>(backendUrl, "/core/capabilities");
  return { ...result, data: result.data?.capabilities ?? [] };
}

export async function getRuntimeStatus(backendUrl: string) {
  return request<Record<string, unknown>>(backendUrl, "/setup/status");
}

export async function testBackendConnection(backendUrl: string): Promise<BridgeResult<BackendSnapshot>> {
  const [health, setup, capabilities] = await Promise.all([
    getHealth(backendUrl),
    getRuntimeStatus(backendUrl),
    getCapabilities(backendUrl),
  ]);
  const connection = health.connection;
  if (connection !== "CONNECTED") return { connection, status: health.status, message: health.message, data: null };
  return {
    connection: "CONNECTED",
    status: "OK",
    message: "Connected to the local A.R.I.S. backend.",
    data: { health: health.data, setup: setup.data, capabilities: capabilities.data },
  };
}

export async function sendCoreInput(backendUrl: string, text: string) {
  return request<Record<string, unknown>>(backendUrl, "/core/input", {
    method: "POST",
    body: JSON.stringify({ message: text, source: "desktop", context: {}, include_debug: false }),
  });
}

export async function executeCapability(backendUrl: string, capabilityId: string, payload: Record<string, unknown> = {}) {
  return request<Record<string, unknown>>(backendUrl, `/core/capabilities/${encodeURIComponent(capabilityId)}/execute`, {
    method: "POST",
    body: JSON.stringify({ args: payload, confirmed: false, confirmation_kind: null, include_debug: false }),
  });
}
