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
    {response?.status === "NEEDS_CONFIRMATION" && !pendingAction && <p className="warning-copy"><AlertTriangle size={14} /> Backend requires confirmation but did not provide a pending action ID. Approval is unavailable.</p>}
    {pendingAction && <p className="warning-copy"><ShieldAlert size={14} /> Pending action <code>{pendingAction.id}</code> requires explicit confirmation.</p>}
  </GlassCard>;
}
