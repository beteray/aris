import { BackendDownGuidance } from "../components/BackendDownGuidance";
import { FeatureStatusCard } from "../components/ui/FeatureStatusCard";
import type { DesktopStatusModel } from "../lib/statusModel";

export function StatusPage({ status, onRetry, onOpenSetup }: { status: DesktopStatusModel; onRetry: () => void; onOpenSetup: () => void }) {
  return <div className="page"><div className="page-heading"><span className="eyebrow">REAL CONNECTION STATUS</span><h2>Status</h2><p>Statusy pochodzą z lokalnego bridge i bieżącej sesji. Brak dowodu jest prezentowany jako UNKNOWN, nie jako sukces.</p></div>{status.connection !== "CONNECTED" && <BackendDownGuidance onRetry={onRetry} onOpenSetup={onOpenSetup} />}<div className="feature-grid">{status.items.map((item, index) => <FeatureStatusCard key={item.name} feature={item} index={index} />)}</div></div>;
}
