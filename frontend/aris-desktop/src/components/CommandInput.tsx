import { ArrowUp, LockKeyhole, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { sendCoreInput, type BridgeResult, type CoreResponse } from "../lib/arisApi";

export function CommandInput({ backendUrl, connected, externalMessage, suggestedPrompt, onSuggestedPromptUsed, onOpenSetup, onResult }: { backendUrl: string; connected: boolean; externalMessage: string; suggestedPrompt: string; onSuggestedPromptUsed: () => void; onOpenSetup: () => void; onResult: (result: BridgeResult<CoreResponse>, prompt: string) => void }) {
  const [value, setValue] = useState("");
  const [message, setMessage] = useState("Local AI / Private / Commands route through A.R.I.S. Core");
  const [sending, setSending] = useState(false);
  useEffect(() => { if (externalMessage) setMessage(externalMessage); }, [externalMessage]);
  useEffect(() => {
    if (!suggestedPrompt) return;
    setValue(suggestedPrompt);
    onSuggestedPromptUsed();
  }, [onSuggestedPromptUsed, suggestedPrompt]);
  async function submit() {
    const prompt = value.trim();
    if (!prompt || sending) return;
    if (!connected) {
      setMessage("Backend not connected. Open Setup or start scripts\\start_aris.cmd --backend.");
      return;
    }
    setSending(true);
    setMessage("Sending through A.R.I.S. Core...");
    const result = await sendCoreInput(backendUrl, prompt, { surface: "premium_desktop" });
    setMessage(result.message);
    onResult(result, prompt);
    if (result.connection === "CONNECTED" && result.data) setValue("");
    setSending(false);
  }
  return <div className="command-wrap"><div className={`command-input ${sending ? "sending" : ""}`}><Sparkles size={18} /><textarea rows={1} value={value} disabled={sending} onChange={(event) => setValue(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); void submit(); } }} placeholder="Ask A.R.I.S. to solve a task..." />
    <button className="send-button" disabled={sending || !value.trim()} title={connected ? "Send through A.R.I.S. Core" : "Backend not connected; click to see setup guidance"} onClick={() => void submit()}><ArrowUp size={17} /></button></div><div className="composer-meta"><small><LockKeyhole size={11} />{message}</small>{!connected && <button className="inline-link" onClick={onOpenSetup}>Open Setup</button>}</div></div>;
}
