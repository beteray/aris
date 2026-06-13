import { DEFAULT_BACKEND_URL } from "./setupStorage";

export type BridgeConnectionStatus = "CONNECTED" | "PARTIAL" | "NOT_CONNECTED" | "WRONG_URL";
export type BackendActionStatus = "OK" | "SUCCESS" | "PARTIAL" | "FAILED" | "ERROR" | "NOT_CONFIGURED" | "NEEDS_CONFIRMATION" | "UNSUPPORTED" | "CANCELLED" | "NOT_CONNECTED" | "NOT_FOUND" | "NOT_CANCELLABLE";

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
    task?: CoreTaskDetails;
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
  build_plans?: ToolBuildPlan[];
  item?: Record<string, unknown>;
  job_id?: string;
}

export interface ToolBuildStep {
  step_id: string;
  title: string;
  description: string;
  status: string;
  writes_files: boolean;
  executes_code: boolean;
  requires_confirmation: boolean;
  risk_level: string;
}

export interface ToolBuildPlan {
  plan_id: string;
  source_missing_capability_id?: string;
  capability_name: string;
  purpose: string;
  suggested_tool_type: string;
  risk_level: string;
  permissions_needed: string[];
  files_to_create: string[];
  files_to_modify: string[];
  tests_to_create: string[];
  expected_inputs: Record<string, unknown>;
  expected_outputs: Record<string, unknown>;
  safety_notes: string;
  rollback_plan: string;
  status: string;
  can_generate_now: boolean;
  requires_confirmation: boolean;
  next_safe_step: string | null;
  steps?: ToolBuildStep[];
}

export interface CoreTaskDetails {
  build_plans?: ToolBuildPlan[];
  missing_capabilities?: MissingCapabilityRequest[];
}

export interface MissingCapabilityRequest {
  request_id: string;
  step_id: string;
  capability_id_needed: string;
  description: string;
  build_contract: {
    capability_id?: string;
    tool_name?: string;
    build_type?: string;
    estimated_effort?: string;
    auto_buildable?: boolean;
  } | null;
}

export type JobStatus = "QUEUED" | "RUNNING" | "NEEDS_CONFIRMATION" | "COMPLETED" | "FAILED" | "CANCELLED" | "PARTIAL" | "NOT_CONFIGURED" | "UNSUPPORTED";

export interface JobEvent {
  type: string;
  message: string;
  timestamp: string;
  data: Record<string, unknown>;
}

export interface JobStep {
  id: string;
  title: string;
  status: JobStatus;
  progress: number;
  started_at: string | null;
  completed_at: string | null;
  result_status: string | null;
}

export interface JobRecord {
  id: string;
  title: string;
  command: string | null;
  source: string;
  status: JobStatus;
  progress: number;
  current_step: string | null;
  steps: JobStep[];
  events?: JobEvent[];
  created_at: string;
  updated_at: string;
  completed_at: string | null;
  result_status: string | null;
  result_message: string | null;
  result: Record<string, unknown> | null;
  error: string | null;
  pending_action_id: string | null;
  cancellation_requested: boolean;
  cancellable: boolean;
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

export async function getJobs(backendUrl = DEFAULT_BACKEND_URL, limit = 50) {
  const result = await request<{ jobs?: JobRecord[] }>(backendUrl, `/jobs?limit=${Math.max(1, Math.min(limit, 200))}`);
  return { ...result, data: result.data?.jobs ?? [] };
}

export async function getJob(backendUrl: string, jobId: string) {
  const result = await request<{ job?: JobRecord }>(backendUrl, `/jobs/${encodeURIComponent(jobId)}`);
  return { ...result, data: result.data?.job ?? null };
}

export async function getJobEvents(backendUrl: string, jobId: string) {
  const result = await request<{ events?: JobEvent[] }>(backendUrl, `/jobs/${encodeURIComponent(jobId)}/events`);
  return { ...result, data: result.data?.events ?? [] };
}

export async function cancelJob(backendUrl: string, jobId: string) {
  const result = await request<{ job?: JobRecord }>(backendUrl, `/jobs/${encodeURIComponent(jobId)}/cancel`, { method: "POST" });
  return { ...result, data: result.data?.job ?? null };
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

export function extractToolBuildPlans(response: CoreResponse | null): ToolBuildPlan[] {
  if (Array.isArray(response?.build_plans)) return response.build_plans;
  const plans = response?.details?.task?.build_plans;
  return Array.isArray(plans) ? plans : [];
}

export function extractMissingCapabilities(response: CoreResponse | null): MissingCapabilityRequest[] {
  const missing = response?.details?.task?.missing_capabilities;
  return Array.isArray(missing) ? missing : [];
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
