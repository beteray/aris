import { ArrowUp, Sparkles, SlidersHorizontal } from "lucide-react";
import { useEffect, useState } from "react";
import { sendCoreInput, type BridgeResult, type CoreResponse } from "../lib/arisApi";

export function CommandInput({ backendUrl, connected, externalMessage, onOpenSetup, onResult }: { backendUrl: string; connected: boolean; externalMessage: string; onOpenSetup: () => void; onResult: (result: BridgeResult<CoreResponse>) => void }) {
  const [value, setValue] = useState("");
  const [message, setMessage] = useState("Local AI / Private / Requests route through A.R.I.S. Core");
  const [sending, setSending] = useState(false);
  useEffect(() => { if (externalMessage) setMessage(externalMessage); }, [externalMessage]);
  async function submit() {
    if (!value.trim() || sending) return;
    if (!connected) {
      setMessage("Backend not connected. Open Setup or start scripts\\start_aris.cmd --backend.");
      return;
    }
    setSending(true);
    setMessage("Sending through A.R.I.S. Core...");
    const result = await sendCoreInput(backendUrl, value.trim(), { surface: "premium_desktop" });
    setMessage(result.message);
    onResult(result);
    if (result.connection === "CONNECTED" && result.data) setValue("");
    setSending(false);
  }
  return <div className="command-wrap"><div className="command-input"><Sparkles size={17} /><input value={value} disabled={sending} onChange={(event) => setValue(event.target.value)} onKeyDown={(event) => event.key === "Enter" && void submit()} placeholder="Ask A.R.I.S. to do anything..." />
    <button className="icon-button" title="Command options coming soon" disabled><SlidersHorizontal size={16} /></button><button className="send-button" disabled={sending} title={connected ? "Send through A.R.I.S. Core" : "Backend not connected; click to see setup guidance"} onClick={() => void submit()}><ArrowUp size={16} /></button></div><small>{message} {!connected && <button className="inline-link" onClick={onOpenSetup}>Open Setup</button>}</small></div>;
}
