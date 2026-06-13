import { JobFeed } from "../components/JobFeed";
import type { JobRecord } from "../lib/arisApi";
import type { DesktopStatusModel } from "../lib/statusModel";

export function TasksPage({ jobs, selectedJobId, status, onSelect, onCancel }: { jobs: JobRecord[]; selectedJobId: string | null; status: DesktopStatusModel; onSelect: (jobId: string) => void; onCancel: (jobId: string) => void }) {
  const connected = status.connection === "CONNECTED" || status.connection === "PARTIAL";
  return <div className="page"><div className="page-heading"><span className="eyebrow">REAL JOB HISTORY</span><h2>Tasks</h2><p>Jobs reflect actual A.R.I.S. Core requests, structured events, results, and confirmation state. No process is force-killed by job cancellation.</p></div><JobFeed jobs={jobs} selectedJobId={selectedJobId} connected={connected} onSelect={onSelect} onCancel={onCancel} /></div>;
}
