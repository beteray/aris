import { useState } from "react";
import type { DesktopStatusModel } from "../lib/statusModel";
import type { SetupPreferences } from "../lib/setupStorage";
import { testBackendConnection } from "../lib/backendBridge";
import { ConfirmationModal } from "../components/ui/ConfirmationModal";
import { StatusPill } from "../components/ui/StatusPill";
import { BackendDownGuidance } from "../components/BackendDownGuidance";

export function SettingsPage({ preferences, status, onSave, onReset, onRetry }: { preferences: SetupPreferences; status: DesktopStatusModel; onSave: (value: SetupPreferences) => void; onReset: () => void; onRetry: () => void }) {
  const [draft, setDraft] = useState(preferences);
  const [testMessage, setTestMessage] = useState("Połączenie nie było testowane z tego ekranu.");
  const [resetOpen, setResetOpen] = useState(false);
  const update = (patch: Partial<SetupPreferences>) => setDraft((current) => ({ ...current, ...patch }));
  async function test() {
    const result = await testBackendConnection(draft.backendUrl);
    setTestMessage(result.message);
  }
  return <div className="page settings-page"><div className="page-heading"><span className="eyebrow">SETUP & PREFERENCES</span><h2>Setup</h2><p>Preferencje interfejsu są lokalne. Ustawienia bezpieczeństwa backendu i ActionBroker pozostają autorytatywne.</p></div>
    {status.connection !== "CONNECTED" && <BackendDownGuidance onRetry={onRetry} />}
    <div className="settings-grid"><section className="glass-card settings-section"><div className="card-heading"><h3>Profil i interfejs</h3><StatusPill label={draft.uiMode} status="OK" /></div><label>Nazwa użytkownika<input value={draft.displayName} onChange={(event) => update({ displayName: event.target.value })} /></label><label>Język<select value={draft.language} onChange={(event) => update({ language: event.target.value as SetupPreferences["language"] })}><option value="pl">Polski</option><option value="en">English</option><option value="auto">Auto</option></select></label><label>Tryb UI<select value={draft.uiMode} onChange={(event) => update({ uiMode: event.target.value as SetupPreferences["uiMode"] })}><option value="simple">Prosty</option><option value="advanced">Zaawansowany</option></select></label></section>
      <section className="glass-card settings-section"><div className="card-heading"><h3>Backend bridge</h3><StatusPill label={status.connection.replace("_", " ")} status={status.connection === "CONNECTED" ? "OK" : status.connection} /></div><label>Adres backendu<input value={draft.backendUrl} onChange={(event) => update({ backendUrl: event.target.value })} /></label><p>{testMessage}</p><div className="settings-actions"><button className="button" onClick={() => void test()}>Testuj połączenie</button><code>scripts\start_aris.cmd --backend</code></div></section>
      <section className="glass-card settings-section"><div className="card-heading"><h3>Bezpieczeństwo UI</h3><StatusPill label="Core authoritative" status="PARTIAL" /></div><SettingCheck label="Tryb bezpieczny" checked={draft.safeMode} onChange={(safeMode) => update({ safeMode })} /><SettingCheck label="Potwierdzenia ryzykownych działań" checked={draft.riskyConfirmations} onChange={(riskyConfirmations) => update({ riskyConfirmations })} /><SettingCheck label="Dry-run plików" checked={draft.dryRunFiles} onChange={(dryRunFiles) => update({ dryRunFiles })} /><p>Te opcje opisują preferencje UI. Frontend nie omija reguł Core ani brokera.</p></section>
      <section className="glass-card settings-section"><div className="card-heading"><h3>Build i integracje</h3><StatusPill label="SESSION EVIDENCE" status="UNKNOWN" /></div>{status.items.filter((item) => ["Ollama", "Web Research", "Native app"].includes(item.name)).map((item) => <div className="settings-status" key={item.name}><span>{item.name}</span><StatusPill label={item.status.replace("_", " ")} status={item.status} /></div>)}</section>
    </div><div className="settings-footer"><button className="button" onClick={() => setResetOpen(true)}>Resetuj konfigurację</button><button className="button primary" onClick={() => onSave(draft)}>Zapisz ustawienia</button></div>
    <ConfirmationModal open={resetOpen} onClose={() => setResetOpen(false)} onConfirm={onReset} title="Reset first-run setup?" message="Lokalne preferencje UI zostaną usunięte i kreator pojawi się ponownie. Backend i dane A.R.I.S. nie zostaną zmienione." confirmLabel="Resetuj setup" /></div>;
}

function SettingCheck({ label, checked, onChange }: { label: string; checked: boolean; onChange: (value: boolean) => void }) {
  return <label className="setting-check"><span>{label}</span><input type="checkbox" checked={checked} onChange={(event) => onChange(event.target.checked)} /></label>;
}
