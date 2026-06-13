import { Bell, MoreHorizontal } from "lucide-react";
import type { BridgeConnectionStatus } from "../lib/arisApi";
import { StatusPill } from "./ui/StatusPill";

export function TopBar({ connection, capabilityCount, mockMode }: { connection: BridgeConnectionStatus; capabilityCount: number; mockMode: boolean }) {
  return <header className="topbar"><div><span className="eyebrow">LOCAL-FIRST COMMAND SURFACE</span><h1>A.R.I.S. Command Center</h1></div>
    <div className="topbar-actions"><StatusPill label="Frontend OK" /><StatusPill label={connection.replace("_", " ")} status={connection === "CONNECTED" ? "OK" : connection} /><StatusPill label={mockMode ? "MOCK PREVIEW" : `${capabilityCount} CORE CAPS`} status={mockMode ? "MOCK_PREVIEW" : "OK"} />
      <button className="icon-button" title="Notifications coming soon" disabled><Bell size={16} /></button><button className="icon-button" title="More actions coming soon" disabled><MoreHorizontal size={17} /></button></div>
  </header>;
}
