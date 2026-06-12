import { BackendDownGuidance } from "../components/BackendDownGuidance";
import { ExecutionCard } from "../components/ExecutionCard";
import { EmptyState } from "../components/ui/EmptyState";
import { GlassCard } from "../components/ui/GlassCard";
import { StatusPill } from "../components/ui/StatusPill";
import type { DesktopStatusModel } from "../lib/statusModel";

export function DashboardPage({ status, displayName, onRetry, onOpenSetup }: { status: DesktopStatusModel; displayName: string; onRetry: () => void; onOpenSetup: () => void }) {
  const connected = status.connection === "CONNECTED";
  const showDemoExecution = import.meta.env.DEV && import.meta.env.VITE_ARIS_SHOW_MOCK_EXECUTION === "true";
  return <div className="page dashboard-page"><div className="welcome"><span className="eyebrow">A.R.I.S. — TO EVERYTHING</span><h2>Witaj, {displayName || "Operator"}.</h2><p>{connected ? "Lokalny backend jest połączony. Polecenia przechodzą przez A.R.I.S. Core." : "Interfejs desktopowy działa, ale realne polecenia są wyłączone do czasu połączenia backendu."}</p></div>
    {!connected && <BackendDownGuidance onRetry={onRetry} onOpenSetup={onOpenSetup} />}
    <div className="overview-grid"><GlassCard index={1} className="readiness-card"><div className="card-heading"><span className="eyebrow">WHAT WORKS NOW</span><StatusPill label={`${status.whatWorks.length} verified`} status="OK" /></div><strong>{status.whatWorks.join(" · ") || "Frontend only"}</strong><p>Każdy realny stan pochodzi z lokalnego bridge lub bieżącej sesji aplikacji.</p></GlassCard><GlassCard index={2} className="readiness-card"><div className="card-heading"><span className="eyebrow">NEEDS SETUP OR VERIFICATION</span><StatusPill label={`${status.needsSetup.length} items`} status={status.needsSetup.length ? "PARTIAL" : "OK"} /></div><strong>{status.needsSetup.join(" · ") || "Nothing required"}</strong><p>Brak konfiguracji lub dowodu nie jest prezentowany jako sukces.</p></GlassCard></div>
    {showDemoExecution ? <ExecutionCard /> : <EmptyState title="No active A.R.I.S. task yet." message="Real task timeline will appear here after Job System v1." />}</div>;
}
