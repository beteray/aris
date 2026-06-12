import type { FeatureState } from "../../types/aris";
import { GlassCard } from "./GlassCard";
import { StatusPill } from "./StatusPill";

export function FeatureStatusCard({ feature, index = 0 }: { feature: FeatureState; index?: number }) {
  return (
    <GlassCard index={index}>
      <div className="card-heading"><h3>{feature.name}</h3><StatusPill label={feature.status.replace("_", " ")} status={feature.status} /></div>
      <p>{feature.description}</p>
      <small>Next step · {feature.nextStep}</small>
    </GlassCard>
  );
}
