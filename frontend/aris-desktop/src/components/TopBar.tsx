import { Bell, MoreHorizontal } from "lucide-react";
import { StatusPill } from "./ui/StatusPill";

export function TopBar() {
  return <header className="topbar"><div><span className="eyebrow">LOCAL-FIRST COMMAND SURFACE</span><h1>A.R.I.S. Command Center</h1></div>
    <div className="topbar-actions"><StatusPill label="Demo Online" /><StatusPill label="Backend mock" status="PARTIAL" /><StatusPill label="SAFE" />
      <button className="icon-button" title="Notifications"><Bell size={16} /></button><button className="icon-button" title="More"><MoreHorizontal size={17} /></button></div>
  </header>;
}
