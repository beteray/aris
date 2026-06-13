import { AlertTriangle, CheckCircle2, Route, ShieldAlert } from "lucide-react";
import type { CoreResponse, PendingAction } from "../lib/arisApi";
import { GlassCard } from "./ui/GlassCard";
import { StatusPill } from "./ui/StatusPill";

function printable(value: unknown): string {
  if (typeof value === "string") return value;
  try {
    return JSON.stringify(value);
  } catch {
    return String(value);
  }
}

export interface ToolBuildPlan {
  plan_id: string;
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
  next_safe_step: string;
}

export interface CoreTaskDetails {
  build_plans?: ToolBuildPlan[];
}

export function CoreResultPanel({ response, pendingAction, error }: { response: CoreResponse | null; pendingAction: PendingAction | null; error: string }) {
  if (!response && !error) return null;
  const parsed = response?.details?.parsed;
  const actions = parsed?.actions ?? [];
  const items = response?.details?.items ?? [];
  return <GlassCard className="core-result-panel">
    <div className="card-heading">
      <div><span className="eyebrow">LAST CORE RESPONSE</span><h3>{response?.message ?? error}</h3></div>
      <StatusPill label={response?.status ?? "FAILED"} status={(response?.status ?? "FAILED") as never} />
    </div>
    <div className="result-meta">
      <span><Route size={13} />{response?.module ?? "bridge"}</span>
      {response?.capability_id && <code>{response.capability_id}</code>}
    </div>
    {parsed?.goal && <p><strong>Goal:</strong> {parsed.goal}</p>}
    {actions.length > 0 && <div className="result-list"><strong>Plan / actions</strong>{actions.map((action, index) => <code key={index}>{printable(action)}</code>)}</div>}
    {items.length > 0 && <div className="result-list"><strong>Results</strong>{items.map((item, index) => <code key={index}>{printable(item)}</code>)}</div>}
    {response?.suggested_next_step && <p><CheckCircle2 size={13} /> {response.suggested_next_step}</p>}

    {/* Tool Builder Plans */}
    {Array.isArray((response?.details?.task as CoreTaskDetails | undefined)?.build_plans) && ((response?.details?.task as CoreTaskDetails).build_plans!).length > 0 && (
      <div className="result-list" style={{ marginTop: '1rem', border: '1px solid var(--border)', padding: '0.75rem', borderRadius: '6px' }}>
        <strong>Tool Build Plans (Not registered yet)</strong>
        {((response?.details?.task as CoreTaskDetails).build_plans!).map((plan: ToolBuildPlan, i: number) => (
          <div key={i} style={{ marginTop: '0.5rem', padding: '0.5rem', background: 'var(--surface-sunken)', borderRadius: '4px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.25rem' }}>
              <strong>{plan.capability_name}</strong>
              <StatusPill label={plan.status} status={plan.status === "BLOCKED" ? "FAILED" : "NEEDS_CONFIRMATION" as never} />
            </div>
            <p style={{ margin: '0 0 0.5rem 0', fontSize: '0.85rem', color: 'var(--text-muted)' }}>{plan.purpose}</p>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '0.5rem', fontSize: '0.8rem' }}>
              <div>
                <strong>Risk Level:</strong> {plan.risk_level}
              </div>
              <div>
                <strong>Next Step:</strong> {plan.next_safe_step}
              </div>
            </div>

            {plan.status === "BLOCKED" && (
              <p className="warning-copy" style={{ marginTop: '0.5rem' }}>
                <ShieldAlert size={12} /> {plan.safety_notes}
              </p>
            )}

            {plan.status !== "BLOCKED" && (
              <div style={{ marginTop: '0.5rem', fontSize: '0.8rem' }}>
                <strong>Files to create:</strong> {plan.files_to_create?.join(', ') || 'None'} <br/>
                <strong>Tests required:</strong> {plan.tests_to_create?.join(', ') || 'None'} <br/>
                <strong>Permissions:</strong> {plan.permissions_needed?.join(', ') || 'None'} <br/>
                <strong>Rollback:</strong> {plan.rollback_plan}
              </div>
            )}
            {plan.status !== "BLOCKED" && (
              <p className="warning-copy" style={{ marginTop: '0.5rem' }}>
                <AlertTriangle size={12} /> Needs confirmation before generation. Tool can be planned.
              </p>
            )}
          </div>
        ))}
      </div>
    )}

    {response?.status === "NEEDS_CONFIRMATION" && !pendingAction && <p className="warning-copy"><AlertTriangle size={14} /> Backend requires confirmation but did not provide a pending action ID. Approval is unavailable.</p>}
    {pendingAction && <p className="warning-copy"><ShieldAlert size={14} /> Pending action <code>{pendingAction.id}</code> requires explicit confirmation.</p>}
  </GlassCard>;
}
