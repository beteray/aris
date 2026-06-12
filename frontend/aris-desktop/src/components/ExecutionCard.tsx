import { MOCK_ACTIVE_TASK } from "../mocks/tasks";
import { LiveLog } from "./LiveLog";
import { PlanStep } from "./PlanStep";
import { ProgressBar } from "./ProgressBar";
import { GlassCard } from "./ui/GlassCard";
import { StatusPill } from "./ui/StatusPill";
import { ThinkingDots } from "./ui/ThinkingDots";

export function ExecutionCard() {
  const task = MOCK_ACTIVE_TASK;
  return <GlassCard className="execution-card" index={2}>
    <div className="card-heading"><div><span className="eyebrow">ACTIVE EXECUTION · MOCK PREVIEW</span><h2>{task.title}</h2><small>{task.id}</small></div><StatusPill label={task.priority} status="PARTIAL" /></div>
    <div className="execution-grid"><div className="plan"><h4>Plan</h4>{task.plan.map((step) => <PlanStep step={step} key={step.label} />)}</div>
      <div className="execution-status"><div className="working-line"><StatusPill label="Working" status="PARTIAL" working /><ThinkingDots /></div><ProgressBar value={task.progress} /><LiveLog entries={task.logs} /></div></div>
  </GlassCard>;
}
