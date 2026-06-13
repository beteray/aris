import { LockKeyhole, Search, ShieldCheck, Wrench } from "lucide-react";
import { useMemo, useState } from "react";
import { EmptyState } from "../components/ui/EmptyState";
import { GlassCard } from "../components/ui/GlassCard";
import { StatusPill } from "../components/ui/StatusPill";
import type { CoreCapability } from "../lib/arisApi";
import type { DesktopStatusModel } from "../lib/statusModel";

export function CapabilitiesPage({ capabilities, status, onOpenSetup }: { capabilities: CoreCapability[]; status: DesktopStatusModel; onOpenSetup: () => void }) {
  const connected = status.connection === "CONNECTED" || status.connection === "PARTIAL";
  const [query, setQuery] = useState("");
  const [owner, setOwner] = useState("ALL");
  const configured = capabilities.filter((capability) => ["OK", "WORKING", "READY"].includes(capability.status)).length;
  const owners = useMemo(() => ["ALL", ...new Set(capabilities.map((capability) => capability.owner))], [capabilities]);
  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase();
    return capabilities.filter((capability) => (owner === "ALL" || capability.owner === owner) && (!needle || `${capability.name} ${capability.description} ${capability.capability_id}`.toLowerCase().includes(needle)));
  }, [capabilities, owner, query]);
  return <div className="page capabilities-page"><div className="page-heading split-heading"><div><span className="eyebrow">CORE CAPABILITY REGISTRY</span><h2>Capabilities</h2><p>Read-only metadata from the local Capability Registry. Availability, risk, and configuration state are shown exactly as reported.</p></div><div className="capability-summary"><span><strong>{capabilities.length}</strong>reported</span><span><strong>{configured}</strong>ready</span><StatusPill label={connected ? "LIVE REGISTRY" : "MOCK PREVIEW"} status={connected ? "OK" : "MOCK_PREVIEW"} /></div></div>
    {connected && capabilities.length > 0 ? <><div className="capability-filters"><label><Search size={14} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Find a capability..." /></label><select value={owner} onChange={(event) => setOwner(event.target.value)} aria-label="Capability category">{owners.map((value) => <option value={value} key={value}>{value === "ALL" ? "All categories" : value}</option>)}</select><small>{filtered.length} visible</small></div>{filtered.length > 0 ? <div className="capability-grid">{filtered.map((capability, index) => <GlassCard key={capability.capability_id} className="capability-card" index={index}><div className="card-heading"><div className="capability-title"><span className="capability-icon"><Wrench size={14} /></span><div><span className="eyebrow">{capability.owner}</span><h3>{capability.name}</h3></div></div><StatusPill label={capability.status} status={capability.status as never} /></div><p>{capability.description}</p><code>{capability.capability_id}</code><div className="capability-meta"><span><ShieldCheck size={12} />Risk <strong>{capability.risk}</strong></span><span><LockKeyhole size={12} />Confirmation <strong>{capability.requires_confirmation ? "required" : "not required"}</strong></span></div>{capability.configuration_requirements.length > 0 && <div className="capability-requirements"><strong>Needs configuration</strong><span>{capability.configuration_requirements.join(", ")}</span></div>}</GlassCard>)}</div> : <EmptyState title="No capabilities match this filter." message="Change the local search or category filter. Registry data remains unchanged." />}</>
      : <><EmptyState title={connected ? "Capability Registry returned no capabilities." : "Backend disconnected - mock mode"} message={connected ? "No capability is presented as working without registry evidence." : "Connect the local backend to load real capability metadata. Backend disconnected - mock mode."} /><button className="button page-action" onClick={onOpenSetup}>Open Setup</button></>}
  </div>;
}
