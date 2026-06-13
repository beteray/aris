import { BackendDownGuidance } from "../components/BackendDownGuidance";
import { FeatureStatusCard } from "../components/ui/FeatureStatusCard";
import type { DesktopStatusModel } from "../lib/statusModel";

export function StatusPage({ status, onRetry, onOpenSetup }: { status: DesktopStatusModel; onRetry: () => void; onOpenSetup: () => void }) {
  const disconnected = status.connection === "NOT_CONNECTED" || status.connection === "WRONG_URL";
  return <div className="page"><div className="page-heading"><span className="eyebrow">REAL CONNECTION STATUS</span><h2>Status</h2><p>Statusy pochodza z lokalnego bridge i biezacej sesji. Brak dowodu jest prezentowany jako UNKNOWN, nie jako sukces.</p></div>{disconnected && <BackendDownGuidance onRetry={onRetry} onOpenSetup={onOpenSetup} />}<div className="feature-grid">{status.items.map((item, index) => <FeatureStatusCard key={item.name} feature={item} index={index} />)}</div></div>;
}
