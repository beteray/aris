import { Copy, RefreshCw, Settings } from "lucide-react";
import { useState } from "react";
import { GlassCard } from "./ui/GlassCard";
import { StatusPill } from "./ui/StatusPill";

export const BACKEND_START_COMMAND = "scripts\\start_aris.cmd --backend";

export function BackendDownGuidance({ onRetry, onOpenSetup }: { onRetry: () => void; onOpenSetup?: () => void }) {
  const [copyMessage, setCopyMessage] = useState("Uruchom komendę ręcznie z katalogu projektu.");

  async function copyCommand() {
    try {
      await navigator.clipboard.writeText(BACKEND_START_COMMAND);
      setCopyMessage("Komenda skopiowana.");
    } catch {
      setCopyMessage("Nie udało się skopiować automatycznie. Zaznacz komendę poniżej.");
    }
  }

  return <GlassCard className="connection-panel backend-down-guidance">
    <div className="backend-down-copy"><div className="card-heading"><span className="eyebrow">BACKEND NOT CONNECTED</span><StatusPill label="NOT CONNECTED" status="NOT_CONNECTED" /></div>
      <h3>A.R.I.S. desktop UI is open, but backend is not running.</h3>
      <p>Realne komendy są wyłączone. Uruchom backend ręcznie, a następnie ponów połączenie.</p>
      <div className="copy-command"><input aria-label="Backend start command" readOnly value={BACKEND_START_COMMAND} onFocus={(event) => event.currentTarget.select()} /><button className="icon-button" title="Kopiuj komendę uruchomienia backendu" onClick={() => void copyCommand()}><Copy size={15} /></button></div>
      <small>{copyMessage}</small>
    </div>
    <div className="connection-actions"><button className="button" onClick={onRetry}><RefreshCw size={15} />Ponów połączenie</button>{onOpenSetup && <button className="button primary" onClick={onOpenSetup}><Settings size={15} />Otwórz Setup</button>}</div>
  </GlassCard>;
}
