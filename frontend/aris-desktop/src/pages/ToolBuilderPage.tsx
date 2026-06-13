import { Hammer, ShieldAlert } from "lucide-react";
import { ToolBuildPlanCard } from "../components/ToolBuildPlanCard";
import { EmptyState } from "../components/ui/EmptyState";
import type { MissingCapabilityRequest, ToolBuildPlan } from "../lib/arisApi";
import { StatusPill } from "../components/ui/StatusPill";

export function ToolBuilderPage({ plans, requests }: { plans: ToolBuildPlan[]; requests: MissingCapabilityRequest[] }) {
  return <div className="page builder-page">
    <div className="page-heading split-heading">
      <div><span className="eyebrow">SAFE CAPABILITY PLANNING</span><h2>Tool Builder</h2><p>Proposed capability plans from A.R.I.S. Core. This view cannot generate, register, or execute tools.</p></div>
      <div className="safety-note"><ShieldAlert size={15} /><span>Generation and execution require an explicit confirmed backend flow.</span></div>
    </div>
    {requests.length > 0 && <section className="missing-requests"><div className="section-label"><div><span className="eyebrow">REPORTED BY CORE</span><h3>Missing capability requests</h3></div><StatusPill label={`${requests.length} REPORTED`} status="UNSUPPORTED" /></div><div className="missing-request-grid">{requests.map((request) => <article key={request.request_id}><strong>{request.capability_id_needed}</strong><p>{request.description}</p><small>{request.build_contract ? `${request.build_contract.build_type ?? "UNKNOWN"} / ${request.build_contract.estimated_effort ?? "unknown effort"}` : "No build contract provided."}</small></article>)}</div></section>}
    {plans.length > 0 ? <div className="builder-grid">{plans.map((plan, index) => <ToolBuildPlanCard plan={plan} index={index} key={plan.plan_id} />)}</div>
      : <EmptyState title="No ToolBuildPlan has been returned." message="When Core returns a real plan, its permissions, files, tests, and risks will appear here. Nothing is generated from this view." />}
    <div className="builder-footer-note"><Hammer size={14} /> Planning is visible. Automatic tool generation is not exposed in this desktop UI.</div>
  </div>;
}
