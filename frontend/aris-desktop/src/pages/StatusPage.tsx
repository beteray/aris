import type { DesktopStatusModel } from "../lib/statusModel";
import { FeatureStatusCard } from "../components/ui/FeatureStatusCard";

export function StatusPage({ status }: { status: DesktopStatusModel }) {
  return <div className="page"><div className="page-heading"><span className="eyebrow">REAL CONNECTION STATUS</span><h2>Status</h2><p>Statusy pochodzą z lokalnego bridge. Gdy backend nie odpowiada, aplikacja pokazuje stan niepołączony zamiast zielonego sukcesu.</p></div><div className="feature-grid">{status.items.map((item, index) => <FeatureStatusCard key={item.name} feature={item} index={index} />)}</div></div>;
}
