import { ArrowUpRight, CheckCircle2, Compass, LockKeyhole, Sparkles, Wrench } from "lucide-react";
import { AssistantConversation, type AssistantExchange } from "../components/AssistantConversation";
import { BackendDownGuidance } from "../components/BackendDownGuidance";
import { JobFeed } from "../components/JobFeed";
import { StatusPill } from "../components/ui/StatusPill";
import type { JobRecord, PendingAction } from "../lib/arisApi";
import type { DesktopStatusModel } from "../lib/statusModel";

const EXAMPLES = [
  { label: "Check what needs setup", prompt: "Jarvis, sprawdź czego brakuje", icon: Compass },
  { label: "Show system status", prompt: "status", icon: CheckCircle2 },
  { label: "Plan a complex task", prompt: "Zaplanuj wykonanie mojego następnego zadania", icon: Sparkles },
] as const;

export function DashboardPage({ status, displayName, exchanges, pendingAction, jobs, selectedJobId, onSelectJob, onCancelJob, onSuggestPrompt, onOpenTasks, onOpenTools, onRetry, onOpenSetup }: { status: DesktopStatusModel; displayName: string; exchanges: AssistantExchange[]; pendingAction: PendingAction | null; jobs: JobRecord[]; selectedJobId: string | null; onSelectJob: (jobId: string) => void; onCancelJob: (jobId: string) => void; onSuggestPrompt: (prompt: string) => void; onOpenTasks: () => void; onOpenTools: () => void; onRetry: () => void; onOpenSetup: () => void }) {
  const connected = status.connection === "CONNECTED" || status.connection === "PARTIAL";
  const activeJob = jobs.find((job) => ["QUEUED", "RUNNING", "NEEDS_CONFIRMATION"].includes(job.status));
  return <div className="page assistant-page">
    {exchanges.length === 0 && <section className="assistant-intro">
      <div className="assistant-orb"><Sparkles size={22} /></div>
      <span className="eyebrow">A.R.I.S. / LOCAL INTELLIGENCE</span>
      <h2>How can I help, {displayName || "Operator"}?</h2>
      <p>Describe the outcome you want. A.R.I.S. will route it through Core, use verified capabilities, and pause before actions that need confirmation.</p>
      <div className="trust-line"><LockKeyhole size={13} /><span>Local-first</span><i /> <span>Broker-safe actions</span><i /><span>Honest capability states</span></div>
      <div className="assistant-examples" aria-label="Prompt suggestions">{EXAMPLES.map(({ label, prompt, icon: Icon }) => <button key={prompt} onClick={() => onSuggestPrompt(prompt)}><Icon size={15} /><span><strong>{label}</strong><small>{prompt}</small></span><ArrowUpRight size={14} /></button>)}</div>
      <div className="assistant-links"><button onClick={onOpenTools}><Wrench size={14} />What can A.R.I.S. do?</button><button onClick={onOpenTasks}>View task history</button></div>
    </section>}
    {!connected && <BackendDownGuidance onRetry={onRetry} onOpenSetup={onOpenSetup} />}
    <AssistantConversation exchanges={exchanges} pendingAction={pendingAction} />
    {(jobs.length > 0 || !connected) && <section className="assistant-task-flow">
      <div className="section-label"><div><span className="eyebrow">{activeJob ? "CURRENT TASK FLOW" : "RECENT TASK FLOW"}</span><h3>{activeJob ? "A.R.I.S. is tracking a real Core request" : "Real task history from this backend session"}</h3></div>{activeJob && <StatusPill label={activeJob.status} status={activeJob.status as never} working={activeJob.status === "RUNNING"} />}</div>
      <JobFeed jobs={jobs} selectedJobId={selectedJobId} connected={connected} compact onSelect={onSelectJob} onCancel={onCancelJob} />
    </section>}
  </div>;
}
