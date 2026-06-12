import { ArrowUp, Sparkles, SlidersHorizontal } from "lucide-react";
import { useState } from "react";
import { sendCoreInput } from "../lib/backendBridge";

export function CommandInput({ backendUrl, connected, onOpenSetup }: { backendUrl: string; connected: boolean; onOpenSetup: () => void }) {
  const [value, setValue] = useState("");
  const [message, setMessage] = useState("Local AI · Private · Secure · Commands route through A.R.I.S. Core");
  async function submit() {
    if (!value.trim()) return;
    if (!connected) {
      setMessage("Backend not connected. Open Setup or start scripts\\start_aris.cmd --backend.");
      return;
    }
    setMessage("Sending through A.R.I.S. Core...");
    const result = await sendCoreInput(backendUrl, value.trim());
    setMessage(result.message);
    if (result.connection === "CONNECTED") setValue("");
  }
  return <div className="command-wrap"><div className="command-input"><Sparkles size={17} /><input value={value} onChange={(event) => setValue(event.target.value)} onKeyDown={(event) => event.key === "Enter" && void submit()} placeholder="Ask A.R.I.S. to do anything..." />
    <button className="icon-button" title="Command options coming soon" disabled><SlidersHorizontal size={16} /></button><button className="send-button" title={connected ? "Send through A.R.I.S. Core" : "Backend not connected; click to see setup guidance"} onClick={() => void submit()}><ArrowUp size={16} /></button></div><small>{message} {!connected && <button className="inline-link" onClick={onOpenSetup}>Open Setup</button>}</small></div>;
}
