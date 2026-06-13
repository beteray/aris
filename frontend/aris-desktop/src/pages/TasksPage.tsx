import { JobFeed } from "../components/JobFeed";
import type { JobRecord } from "../lib/arisApi";
import type { DesktopStatusModel } from "../lib/statusModel";

export function TasksPage({ jobs, selectedJobId, status, onSelect, onCancel }: { jobs: JobRecord[]; selectedJobId: string | null; status: DesktopStatusModel; onSelect: (jobId: string) => void; onCancel: (jobId: string) => void }) {
  const connected = status.connection === "CONNECTED" || status.connection === "PARTIAL";
  return <div className="page tasks-page"><div className="page-heading split-heading"><div><span className="eyebrow">REAL JOB HISTORY</span><h2>Tasks</h2><p>Every item reflects an actual request handled by A.R.I.S. Core in this backend session.</p></div><div className="safety-note">Cancellation stops tracking cooperatively. It never force-kills a process.</div></div><JobFeed jobs={jobs} selectedJobId={selectedJobId} connected={connected} onSelect={onSelect} onCancel={onCancel} /></div>;
}
