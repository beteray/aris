import { BackendDownGuidance } from "../components/BackendDownGuidance";
import { CoreResultPanel } from "../components/CoreResultPanel";
import { ExecutionCard } from "../components/ExecutionCard";
import { EmptyState } from "../components/ui/EmptyState";
import { GlassCard } from "../components/ui/GlassCard";
import { StatusPill } from "../components/ui/StatusPill";
import type { CoreResponse, PendingAction } from "../lib/arisApi";
import type { DesktopStatusModel } from "../lib/statusModel";

export function DashboardPage({ status, displayName, response, pendingAction, lastError, onRetry, onOpenSetup }: { status: DesktopStatusModel; displayName: string; response: CoreResponse | null; pendingAction: PendingAction | null; lastError: string; onRetry: () => void; onOpenSetup: () => void }) {
  const connected = status.connection === "CONNECTED" || status.connection === "PARTIAL";
  const showDemoExecution = import.meta.env.DEV && import.meta.env.VITE_ARIS_SHOW_MOCK_EXECUTION === "true";
  return <div className="page dashboard-page"><div className="welcome"><span className="eyebrow">A.R.I.S. / TO EVERYTHING</span><h2>Witaj, {displayName || "Operator"}.</h2><p>{connected ? "Lokalny backend jest polaczony. Polecenia przechodza przez A.R.I.S. Core." : "Interfejs desktopowy dziala, ale realne polecenia sa wylaczone do czasu polaczenia backendu."}</p></div>
    {!connected && <BackendDownGuidance onRetry={onRetry} onOpenSetup={onOpenSetup} />}
    <div className="bridge-summary"><GlassCard><span className="eyebrow">BACKEND</span><strong>{status.connection}</strong></GlassCard><GlassCard><span className="eyebrow">CORE CAPABILITIES</span><strong>{status.capabilityCount}</strong></GlassCard><GlassCard><span className="eyebrow">LAST RESPONSE</span><strong>{response?.status ?? "NONE"}</strong></GlassCard><GlassCard><span className="eyebrow">MODE</span><strong>{status.mockMode ? "MOCK PREVIEW" : "REAL CORE"}</strong></GlassCard></div>
    <CoreResultPanel response={response} pendingAction={pendingAction} error={lastError} />
    <div className="overview-grid"><GlassCard index={1} className="readiness-card"><div className="card-heading"><span className="eyebrow">WHAT WORKS NOW</span><StatusPill label={`${status.whatWorks.length} verified`} status="OK" /></div><strong>{status.whatWorks.join(" / ") || "Frontend only"}</strong><p>Kazdy realny stan pochodzi z lokalnego bridge lub biezacej sesji aplikacji.</p></GlassCard><GlassCard index={2} className="readiness-card"><div className="card-heading"><span className="eyebrow">NEEDS SETUP OR VERIFICATION</span><StatusPill label={`${status.needsSetup.length} items`} status={status.needsSetup.length ? "PARTIAL" : "OK"} /></div><strong>{status.needsSetup.join(" / ") || "Nothing required"}</strong><p>Brak konfiguracji lub dowodu nie jest prezentowany jako sukces.</p></GlassCard></div>
    {showDemoExecution ? <ExecutionCard /> : <EmptyState title="No active A.R.I.S. task yet." message="Real task timeline will appear here after Job System v1." />}</div>;
}
