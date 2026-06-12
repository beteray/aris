export function ProgressBar({ value }: { value: number }) {
  return <><div className="progress-meta"><span>Progress</span><strong>{value}%</strong></div><div className="progress"><span style={{ width: `${value}%` }} /></div></>;
}
