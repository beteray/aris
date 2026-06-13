import { AlertTriangle, FileCode2, FlaskConical, KeyRound, ShieldCheck } from "lucide-react";
import type { ReactNode } from "react";
import type { ToolBuildPlan } from "../lib/arisApi";
import { GlassCard } from "./ui/GlassCard";
import { StatusPill } from "./ui/StatusPill";

function ListBlock({ icon, title, items }: { icon: ReactNode; title: string; items: string[] }) {
  return <div className="builder-list"><span>{icon}{title}</span>{items.length > 0 ? <ul>{items.map((item) => <li key={item}>{item}</li>)}</ul> : <small>None declared.</small>}</div>;
}

export function ToolBuildPlanCard({ plan, index = 0 }: { plan: ToolBuildPlan; index?: number }) {
  const blocked = plan.status === "BLOCKED";
  return <GlassCard className="builder-plan" index={index}>
    <div className="card-heading">
      <div><span className="eyebrow">MISSING CAPABILITY PLAN</span><h3>{plan.capability_name}</h3></div>
      <StatusPill label={plan.status} status={(blocked ? "FAILED" : "NEEDS_CONFIRMATION") as never} />
    </div>
    <p>{plan.purpose}</p>
    <div className="builder-summary">
      <span><strong>Type</strong>{plan.suggested_tool_type}</span>
      <span><strong>Risk</strong>{plan.risk_level}</span>
      <span><strong>Plan ID</strong><code>{plan.plan_id}</code></span>
    </div>
    <div className="builder-columns">
      <ListBlock icon={<KeyRound size={13} />} title="Required permissions" items={plan.permissions_needed ?? []} />
      <ListBlock icon={<FileCode2 size={13} />} title="Files to create" items={plan.files_to_create ?? []} />
      <ListBlock icon={<FlaskConical size={13} />} title="Tests to create" items={plan.tests_to_create ?? []} />
    </div>
    <div className={`builder-safety ${blocked ? "blocked" : ""}`}>
      {blocked ? <AlertTriangle size={15} /> : <ShieldCheck size={15} />}
      <div><strong>{blocked ? "Blocked by safety review" : "Planning only"}</strong><p>{plan.safety_notes || plan.next_safe_step || "Generation and execution require an explicit confirmed backend flow."}</p></div>
    </div>
  </GlassCard>;
}
