import { EmptyState } from "../components/ui/EmptyState";
import { FeatureStatusCard } from "../components/ui/FeatureStatusCard";
import { MOCK_FEATURES } from "../mocks/status";

const mapping: Record<string, string[]> = {
  Tasks: ["Tasks"], "Web Research": ["Web Research"], Memory: ["Memory"], Files: ["Files"], Automation: ["Automation"],
  Tools: ["Python Core", "Automation"], Status: ["Python Core", "Tauri Native Host", "Web Research", "Tasks", "Memory", "Files", "Automation"], Settings: ["Python Core", "Tauri Native Host"],
};

export function FeaturePage({ page }: { page: string }) {
  const features = MOCK_FEATURES.filter((item) => (mapping[page] ?? []).includes(item.name));
  return <div className="page"><div className="page-heading"><span className="eyebrow">HONEST FEATURE STATUS</span><h2>{page}</h2><p>This page is a visual foundation. Statuses below are explicit demo-shell states, not live backend claims.</p></div>
    {features.length ? <div className="feature-grid">{features.map((feature, index) => <FeatureStatusCard key={feature.name} feature={feature} index={index} />)}</div> : <EmptyState title={`${page} is not connected`} message="No live backend contract is enabled for this surface in UI-1C." />}</div>;
}
