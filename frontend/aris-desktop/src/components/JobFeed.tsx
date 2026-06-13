import { Ban, Check, Circle, Clock3, ListTodo } from "lucide-react";
import type { JobRecord } from "../lib/arisApi";
import { ProgressBar } from "./ProgressBar";
import { EmptyState } from "./ui/EmptyState";
import { GlassCard } from "./ui/GlassCard";
import { StatusPill } from "./ui/StatusPill";

function timeLabel(value: string): string {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function StepIcon({ status }: { status: string }) {
  if (status === "COMPLETED") return <Check size={14} />;
  if (["RUNNING", "NEEDS_CONFIRMATION"].includes(status)) return <Clock3 size={14} />;
  if (["FAILED", "CANCELLED", "NOT_CONFIGURED", "UNSUPPORTED"].includes(status)) return <Ban size={14} />;
  return <Circle size={12} />;
}

export function JobFeed({ jobs, selectedJobId, connected, compact = false, onSelect, onCancel }: { jobs: JobRecord[]; selectedJobId: string | null; connected: boolean; compact?: boolean; onSelect: (jobId: string) => void; onCancel: (jobId: string) => void }) {
  if (!connected) return <EmptyState title="Backend disconnected - no live task data." message="Live jobs are cleared when the local backend cannot be verified." />;
  if (jobs.length === 0) return <EmptyState title="No A.R.I.S. jobs yet." message="A real job will appear after a command is sent through A.R.I.S. Core." />;
  const visibleJobs = compact ? jobs.slice(0, 5) : jobs;
  const selected = jobs.find((job) => job.id === selectedJobId) ?? jobs[0];
  if (compact) return <div className="job-feed compact">
    <div className="compact-job-heading"><div><strong>{selected.title}</strong><small>{selected.result_message ?? "Core is processing this request."}</small></div><StatusPill label={selected.status} status={selected.status as never} working={selected.status === "RUNNING"} /></div>
    <ProgressBar value={selected.progress} />
    <div className="compact-job-steps">{selected.steps.map((step) => <div className={`job-step status-${step.status.toLowerCase()}`} key={step.id}><StepIcon status={step.status} /><span>{step.title}</span><small>{step.result_status ?? step.status}</small></div>)}</div>
    <div className="compact-job-history">{visibleJobs.map((job) => <button key={job.id} className={selected.id === job.id ? "active" : ""} onClick={() => onSelect(job.id)}><span>{job.title}</span><StatusPill label={job.status} status={job.status as never} /></button>)}</div>
    {selected.cancellable && <button className="button job-cancel" onClick={() => onCancel(selected.id)}><Ban size={14} />Cancel job tracking</button>}
    {selected.status === "NEEDS_CONFIRMATION" && <small className="job-confirmation-note">A.R.I.S. is paused. Use the safety confirmation card to approve or reject the pending action.</small>}
  </div>;
  return <div className={`job-feed ${compact ? "compact" : ""}`}>
    <GlassCard className="job-list-panel"><div className="card-heading"><div><span className="eyebrow">LIVE TASK FEED</span><h3>{jobs.length} tracked jobs</h3></div><ListTodo size={17} /></div><div className="job-list">{visibleJobs.map((job) => <button key={job.id} className={`job-row ${selected.id === job.id ? "active" : ""}`} onClick={() => onSelect(job.id)}><span><strong>{job.title}</strong><small>{timeLabel(job.updated_at)} / {job.id.slice(0, 8)}</small></span><StatusPill label={job.status} status={job.status as never} /></button>)}</div></GlassCard>
    <GlassCard className="job-detail-panel"><div className="card-heading"><div><span className="eyebrow">JOB DETAIL</span><h3>{selected.title}</h3><small>{selected.id}</small></div><StatusPill label={selected.status} status={selected.status as never} /></div>
      <ProgressBar value={selected.progress} />
      <div className="job-result"><span>Result</span><strong>{selected.result_message ?? "No result message yet."}</strong>{selected.error && <small>{selected.error}</small>}</div>
      <div className="job-steps"><h4>Real steps</h4>{selected.steps.map((step) => <div className={`job-step status-${step.status.toLowerCase()}`} key={step.id}><StepIcon status={step.status} /><span>{step.title}</span><small>{step.result_status ?? step.status}</small></div>)}</div>
      {!compact && <div className="job-events"><h4>Structured events</h4>{(selected.events ?? []).map((event, index) => <div key={`${event.timestamp}-${index}`}><time>{timeLabel(event.timestamp)}</time><span><strong>{event.type}</strong>{event.message}</span></div>)}</div>}
      {selected.cancellable && <button className="button job-cancel" onClick={() => onCancel(selected.id)}><Ban size={14} />Cancel job tracking</button>}
      {selected.status === "NEEDS_CONFIRMATION" && <small className="job-confirmation-note">Confirmation is handled only through the pending action modal.</small>}
    </GlassCard>
  </div>;
}
