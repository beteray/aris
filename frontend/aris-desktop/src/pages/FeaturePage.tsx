import { EmptyState } from "../components/ui/EmptyState";
import { FeatureStatusCard } from "../components/ui/FeatureStatusCard";
import { StatusPill } from "../components/ui/StatusPill";
import type { DesktopStatusModel } from "../lib/statusModel";
import { MOCK_FEATURES } from "../mocks/status";

const mapping: Record<string, string[]> = {
  Tasks: ["Tasks"], "Web Research": ["Web Research"], Memory: ["Memory"], Files: ["Files"], Automation: ["Automation"],
  Tools: ["Python Core", "Automation"], Status: ["Python Core", "Tauri Native Host", "Web Research", "Tasks", "Memory", "Files", "Automation"], Settings: ["Python Core", "Tauri Native Host"],
};

export function FeaturePage({ page, status, onOpenSetup }: { page: string; status: DesktopStatusModel; onOpenSetup: () => void }) {
  const connected = status.connection === "CONNECTED" || status.connection === "PARTIAL";
  const realByName = new Map(status.items.map((item) => [item.name, item]));
  const features = MOCK_FEATURES.filter((item) => (mapping[page] ?? []).includes(item.name)).map((item) => {
    if (item.name === "Python Core") return realByName.get("A.R.I.S. Core") ?? item;
    if (item.name === "Tauri Native Host") return realByName.get("Native app") ?? item;
    if (item.name === "Web Research") return realByName.get("Web Research") ?? item;
    return item;
  });
  return <div className="page"><div className="page-heading"><span className="eyebrow">HONEST FEATURE STATUS</span><div className="card-heading"><h2>{page}</h2><StatusPill label="MOCK PREVIEW" status="MOCK_PREVIEW" /></div><p>{connected ? "Backend jest połączony, ale ta powierzchnia pozostaje oznaczonym podglądem do czasu podłączenia jej kontraktu." : "Backend nie jest połączony. Ta strona jest oznaczonym podglądem i nie udaje działania funkcji."}</p></div>
    {features.length ? <><div className="feature-grid">{features.map((feature, index) => <FeatureStatusCard key={feature.name} feature={feature} index={index} />)}</div><button className="button page-action" onClick={onOpenSetup}>Otwórz Setup</button></> : <EmptyState title={`${page} is coming soon`} message="This surface has no connected backend contract in UI-2B-A." />}</div>;
}
