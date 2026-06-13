import { LockKeyhole } from "lucide-react";
import type { BridgeConnectionStatus } from "../lib/arisApi";
import { StatusPill } from "./ui/StatusPill";

export function TopBar({ connection, capabilityCount, mockMode }: { connection: BridgeConnectionStatus; capabilityCount: number; mockMode: boolean }) {
  return <header className="topbar"><div><span className="eyebrow">LOCAL-FIRST ASSISTANT</span><h1>A.R.I.S.</h1></div>
    <div className="topbar-actions"><span className="topbar-trust"><LockKeyhole size={12} /> Private local bridge</span><StatusPill label={connection.replace("_", " ")} status={connection === "CONNECTED" ? "OK" : connection} /><StatusPill label={mockMode ? "NO CORE DATA" : `${capabilityCount} CAPABILITIES`} status={mockMode ? "UNKNOWN" : "OK"} /></div>
  </header>;
}
