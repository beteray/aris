import { EmptyState } from "../components/ui/EmptyState";
import { GlassCard } from "../components/ui/GlassCard";
import { StatusPill } from "../components/ui/StatusPill";
import type { CoreCapability } from "../lib/arisApi";
import type { DesktopStatusModel } from "../lib/statusModel";

export function CapabilitiesPage({ capabilities, status, onOpenSetup }: { capabilities: CoreCapability[]; status: DesktopStatusModel; onOpenSetup: () => void }) {
  const connected = status.connection === "CONNECTED" || status.connection === "PARTIAL";
  return <div className="page"><div className="page-heading"><span className="eyebrow">CORE CAPABILITY REGISTRY</span><div className="card-heading"><h2>Tools</h2><StatusPill label={connected ? `${capabilities.length} REAL` : "MOCK PREVIEW"} status={connected ? "OK" : "MOCK_PREVIEW"} /></div><p>{connected ? "Read-only capability metadata reported by the local A.R.I.S. Core. Actions still route through the broker." : "Backend disconnected - mock mode. No capability is claimed as available."}</p></div>
    {connected && capabilities.length > 0 ? <div className="capability-grid">{capabilities.map((capability) => <GlassCard key={capability.capability_id} className="capability-card"><div className="card-heading"><div><span className="eyebrow">{capability.owner}</span><h3>{capability.name}</h3></div><StatusPill label={capability.status} status={capability.status as never} /></div><code>{capability.capability_id}</code><p>{capability.description}</p><div className="capability-meta"><span>Risk: <strong>{capability.risk}</strong></span><span>Confirmation: <strong>{capability.requires_confirmation ? "required" : "not required"}</strong></span><span>Implemented: <strong>{capability.implemented ? "yes" : "no"}</strong></span></div>{capability.configuration_requirements.length > 0 && <small>Requires: {capability.configuration_requirements.join(", ")}</small>}</GlassCard>)}</div>
      : <><EmptyState title={connected ? "Capability Registry returned no capabilities." : "Backend disconnected - mock mode"} message={connected ? "No capability is presented as working without registry evidence." : "Connect the local backend to load real capability metadata."} /><button className="button page-action" onClick={onOpenSetup}>Open Setup</button></>}
  </div>;
}
