import { ExecutionCard } from "../components/ExecutionCard";
import { GlassCard } from "../components/ui/GlassCard";
import { StatusPill } from "../components/ui/StatusPill";
import type { DesktopStatusModel } from "../lib/statusModel";

export function DashboardPage({ status, displayName, onRetry, onOpenSetup }: { status: DesktopStatusModel; displayName: string; onRetry: () => void; onOpenSetup: () => void }) {
  const connected = status.connection === "CONNECTED";
  return <div className="page dashboard-page"><div className="welcome"><span className="eyebrow">A.R.I.S. — TO EVERYTHING</span><h2>Witaj, {displayName || "Operator"}.</h2><p>{connected ? "Lokalny backend jest połączony. Polecenia przechodzą przez A.R.I.S. Core." : "Interfejs desktopowy działa, ale realne polecenia są wyłączone do czasu połączenia backendu."}</p></div>
    {!connected && <GlassCard className="connection-panel" index={0}><div><span className="eyebrow">BACKEND NOT CONNECTED</span><h3>A.R.I.S. backend nie jest jeszcze uruchomiony.</h3><p>Możesz przeglądać interfejs i konfigurację. Realne komendy pozostają wyłączone.</p><code>scripts\start_aris.cmd --backend</code></div><div className="connection-actions"><button className="button" onClick={onRetry}>Ponów połączenie</button><button className="button primary" onClick={onOpenSetup}>Otwórz Setup</button></div></GlassCard>}
    <div className="overview-grid"><GlassCard index={1} className="readiness-card"><div className="card-heading"><span className="eyebrow">WHAT WORKS NOW</span><StatusPill label={`${status.whatWorks.length} ready`} status="OK" /></div><strong>{status.whatWorks.join(" · ") || "Frontend only"}</strong><p>Każdy realny stan pochodzi z lokalnego bridge lub samego buildu frontendu.</p></GlassCard><GlassCard index={2} className="readiness-card"><div className="card-heading"><span className="eyebrow">NEEDS SETUP</span><StatusPill label={`${status.needsSetup.length} items`} status={status.needsSetup.length ? "PARTIAL" : "OK"} /></div><strong>{status.needsSetup.join(" · ") || "Nothing required"}</strong><p>Brak konfiguracji nie jest prezentowany jako sukces.</p></GlassCard></div><ExecutionCard /></div>;
}
