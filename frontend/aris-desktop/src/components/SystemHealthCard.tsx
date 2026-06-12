import { MOCK_SYSTEM_HEALTH } from "../mocks/dashboard";
import { GlassCard } from "./ui/GlassCard";

function MiniChart({ points }: { points: number[] }) {
  return <div className="mini-chart">{points.map((point, index) => <i key={index} style={{ height: `${Math.max(10, point)}%` }} />)}</div>;
}

export function SystemHealthCard() {
  return <GlassCard className="health-card" index={1}><div className="card-heading"><div><span className="eyebrow">SYSTEM HEALTH</span><h3>Local workstation</h3></div><small>MOCK PREVIEW</small></div>
    <div className="health-grid">{MOCK_SYSTEM_HEALTH.map((item) => <div className="metric" key={item.label}><span>{item.label}</span><strong>{item.value}</strong><MiniChart points={item.points} /></div>)}</div>
  </GlassCard>;
}
