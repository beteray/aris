import { ArrowUp, Sparkles, SlidersHorizontal } from "lucide-react";
import { useState } from "react";
import { sendCommand } from "../lib/arisApi";

export function CommandInput() {
  const [value, setValue] = useState("");
  const [message, setMessage] = useState("Local AI • Private • Secure • Demo bridge disabled");
  async function submit() {
    if (!value.trim()) return;
    const result = await sendCommand(value.trim());
    setMessage(result.message);
    setValue("");
  }
  return <div className="command-wrap"><div className="command-input"><Sparkles size={17} /><input value={value} onChange={(event) => setValue(event.target.value)} onKeyDown={(event) => event.key === "Enter" && void submit()} placeholder="Ask A.R.I.S. to do anything..." />
    <button className="icon-button" title="Command options"><SlidersHorizontal size={16} /></button><button className="send-button" title="Send demo command" onClick={() => void submit()}><ArrowUp size={16} /></button></div><small>{message}</small></div>;
}
