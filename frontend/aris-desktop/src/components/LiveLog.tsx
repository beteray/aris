export function LiveLog({ entries }: { entries: { time: string; message: string }[] }) {
  return <div className="live-log"><h4>Live log</h4>{entries.map((log) => <div key={log.time}><time>{log.time}</time><span>{log.message}</span></div>)}</div>;
}
