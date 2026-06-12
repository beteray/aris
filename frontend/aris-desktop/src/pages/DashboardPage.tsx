import { ExecutionCard } from "../components/ExecutionCard";
import { SystemHealthCard } from "../components/SystemHealthCard";
import { GlassCard } from "../components/ui/GlassCard";

export function DashboardPage() {
  return <div className="page dashboard-page"><div className="welcome"><span className="eyebrow">A.R.I.S. — TO EVERYTHING</span><h2>Welcome back, Operator.</h2><p>A.R.I.S. is ready as a premium demonstration shell. Live backend connection is not enabled.</p></div>
    <div className="overview-grid"><GlassCard index={0} className="readiness-card"><span className="eyebrow">READINESS</span><strong>Calm. Local. Safety-first.</strong><p>Python Core remains separate and authoritative. This UI cannot bypass confirmations.</p></GlassCard><SystemHealthCard /></div><ExecutionCard /></div>;
}
