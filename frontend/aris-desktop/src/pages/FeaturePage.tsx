import { EmptyState } from "../components/ui/EmptyState";
import { FeatureStatusCard } from "../components/ui/FeatureStatusCard";
import { MOCK_FEATURES } from "../mocks/status";

const mapping: Record<string, string[]> = {
  Tasks: ["Tasks"], "Web Research": ["Web Research"], Memory: ["Memory"], Files: ["Files"], Automation: ["Automation"],
  Tools: ["Python Core", "Automation"], Status: ["Python Core", "Tauri Native Host", "Web Research", "Tasks", "Memory", "Files", "Automation"], Settings: ["Python Core", "Tauri Native Host"],
};

export function FeaturePage({ page, connected, onOpenSetup }: { page: string; connected: boolean; onOpenSetup: () => void }) {
  const features = MOCK_FEATURES.filter((item) => (mapping[page] ?? []).includes(item.name)).map((item) => item.name === "Python Core" ? {
    ...item,
    status: connected ? "OK" as const : "UNAVAILABLE" as const,
    description: connected ? "The local backend bridge verified A.R.I.S. Core availability." : "Core availability cannot be claimed while the backend is disconnected.",
  } : item);
  return <div className="page"><div className="page-heading"><span className="eyebrow">HONEST FEATURE STATUS</span><h2>{page}</h2><p>{connected ? "Backend jest połączony, ale ta powierzchnia pozostaje czytelnym podglądem do czasu podłączenia jej kontraktu." : "Backend nie jest połączony. Ta strona nie udaje działania funkcji."}</p></div>
    {features.length ? <><div className="feature-grid">{features.map((feature, index) => <FeatureStatusCard key={feature.name} feature={feature} index={index} />)}</div><button className="button page-action" onClick={onOpenSetup}>Otwórz Setup</button></> : <EmptyState title={`${page} is coming soon`} message="This surface has no connected backend contract in UI-2A." />}</div>;
}
