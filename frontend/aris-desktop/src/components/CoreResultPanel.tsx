import { AlertTriangle, CheckCircle2, Route, ShieldAlert } from "lucide-react";
import type { CoreResponse, PendingAction } from "../lib/arisApi";
import { StatusPill } from "./ui/StatusPill";
import { extractToolBuildPlans } from "../lib/arisApi";
import { ToolBuildPlanCard } from "./ToolBuildPlanCard";

function printable(value: unknown): string {
  if (typeof value === "string") return value;
  try {
    return JSON.stringify(value);
  } catch {
    return String(value);
  }
}

function record(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" ? value as Record<string, unknown> : {};
}

function stringValue(value: unknown, fallback: string): string {
  return typeof value === "string" && value ? value : fallback;
}

export function CoreResultPanel({ response, pendingAction, error }: { response: CoreResponse | null; pendingAction: PendingAction | null; error: string }) {
  if (!response && !error) return null;
  const parsed = response?.details?.parsed;
  const actions = parsed?.actions ?? [];
  const items = response?.details?.items ?? [];
  const buildPlans = extractToolBuildPlans(response);
  const responsePending = response?.details?.pending_confirmation ?? response?.pending_confirmation ?? null;
  return <section className="core-result-panel">
    <div className="card-heading">
      <div><span className="eyebrow">LAST CORE RESPONSE</span><h3>{response?.message ?? error}</h3></div>
      <StatusPill label={response?.status ?? "FAILED"} status={(response?.status ?? "FAILED") as never} />
    </div>
    <div className="result-meta">
      <span><Route size={13} />{response?.module ?? "bridge"}</span>
      {response?.capability_id && <code>{response.capability_id}</code>}
    </div>
    {parsed?.goal && <p><strong>Goal:</strong> {parsed.goal}</p>}
    {actions.length > 0 && <div className="action-summary"><strong>Planned actions</strong>{actions.map((action, index) => {
      const data = record(action);
      return <div key={index}><span>{index + 1}</span><div><strong>{stringValue(data.tool_name ?? data.intent, "Core action")}</strong><small>{stringValue(data.target, "No target specified")} / {stringValue(data.risk, "UNKNOWN risk")}</small></div><StatusPill label={data.requires_confirmation ? "CONFIRM" : "READY"} status={data.requires_confirmation ? "NEEDS_CONFIRMATION" : "OK"} /></div>;
    })}</div>}
    {items.length > 0 && <div className="action-summary result-summary"><strong>Core results</strong>{items.map((item, index) => {
      const data = record(item);
      const result = record(data.result);
      const itemStatus = stringValue(data.status ?? result.status, "UNKNOWN");
      return <div key={index}><span>{index + 1}</span><div><strong>{stringValue(result.message ?? data.message, "Result returned by Core")}</strong><small>{stringValue(record(data.action).tool_name, stringValue(result.tool_name, "Core action"))}</small></div><StatusPill label={itemStatus} status={itemStatus as never} /></div>;
    })}</div>}
    {(actions.length > 0 || items.length > 0) && <details className="technical-details"><summary>Technical details</summary>{actions.map((action, index) => <code key={`action-${index}`}>{printable(action)}</code>)}{items.map((item, index) => <code key={`item-${index}`}>{printable(item)}</code>)}</details>}
    {response?.suggested_next_step && <p><CheckCircle2 size={13} /> {response.suggested_next_step}</p>}

    {buildPlans.length > 0 && <div className="inline-build-plans"><strong>Tool build plans</strong>{buildPlans.map((plan, index) => <ToolBuildPlanCard plan={plan} index={index} key={plan.plan_id} />)}</div>}

    {response?.status === "NEEDS_CONFIRMATION" && !responsePending && <p className="warning-copy"><AlertTriangle size={14} /> Backend requires confirmation but did not provide a pending action ID. Approval is unavailable.</p>}
    {pendingAction && <p className="warning-copy"><ShieldAlert size={14} /> Pending action <code>{pendingAction.id}</code> requires explicit confirmation.</p>}
    {!pendingAction && responsePending && <p className="historical-pending"><ShieldAlert size={13} /> This response created pending action <code>{responsePending.id}</code>. Its current state is shown in the latest response and task flow.</p>}
  </section>;
}
