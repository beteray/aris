import { AnimatePresence, motion } from "framer-motion";
import { ArrowLeft, ArrowRight, Bot, CheckCircle2, LockKeyhole, Radio, Search, Server, Sparkles } from "lucide-react";
import { useState } from "react";
import { testBackendConnection, type BridgeConnectionStatus } from "../lib/backendBridge";
import type { SetupPreferences } from "../lib/setupStorage";
import { StatusPill } from "./ui/StatusPill";

const steps = [
  { title: "Witaj w A.R.I.S.", icon: Sparkles },
  { title: "Podstawowe ustawienia", icon: Bot },
  { title: "Bezpieczeństwo", icon: LockKeyhole },
  { title: "Połączenie z backendem", icon: Server },
  { title: "Modele lokalne", icon: Radio },
  { title: "Badania internetowe", icon: Search },
  { title: "Gotowe", icon: CheckCircle2 },
];

export function OnboardingWizard({ initial, onComplete }: { initial: SetupPreferences; onComplete: (value: SetupPreferences) => void }) {
  const [step, setStep] = useState(0);
  const [draft, setDraft] = useState(initial);
  const [connection, setConnection] = useState<BridgeConnectionStatus | "TESTING">("NOT_CONNECTED");
  const [connectionMessage, setConnectionMessage] = useState("Backend nie został jeszcze sprawdzony.");
  const update = (patch: Partial<SetupPreferences>) => setDraft((current) => ({ ...current, ...patch }));
  async function testConnection() {
    setConnection("TESTING");
    setConnectionMessage("Sprawdzam lokalny backend...");
    const result = await testBackendConnection(draft.backendUrl);
    setConnection(result.connection);
    setConnectionMessage(result.message);
  }
  function finish() {
    onComplete({ ...draft, completed: true });
  }
  const StepIcon = steps[step].icon;
  return <div className="onboarding-backdrop"><motion.section className="onboarding-shell" initial={{ opacity: 0, scale: .985 }} animate={{ opacity: 1, scale: 1 }}>
    <aside className="onboarding-rail"><div className="brand onboarding-brand"><div className="brand-mark"><Bot size={18} /></div><div><strong>A.R.I.S.</strong><span>FIRST RUN SETUP</span></div></div>
      <div className="onboarding-steps">{steps.map((item, index) => <div className={index === step ? "onboarding-step active" : index < step ? "onboarding-step complete" : "onboarding-step"} key={item.title}><span>{index + 1}</span><small>{item.title}</small></div>)}</div>
    </aside>
    <main className="onboarding-content"><div className="onboarding-heading"><span className="setup-icon"><StepIcon size={20} /></span><span className="eyebrow">KROK {step + 1} Z {steps.length}</span><h1>{steps[step].title}</h1></div>
      <AnimatePresence mode="wait"><motion.div className="onboarding-body" key={step} initial={{ opacity: 0, y: 7 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -4 }}>
        {step === 0 && <><p className="setup-lead">Lokalny asystent do zadań na komputerze, z kontrolą użytkownika na pierwszym miejscu.</p><div className="setup-callout"><LockKeyhole size={18} /><div><strong>Prywatnie i bezpiecznie</strong><p>Interfejs działa lokalnie. Ryzykowne działania nadal przechodzą przez A.R.I.S. Core i ActionBroker.</p></div></div></>}
        {step === 1 && <div className="setup-form"><label>Nazwa użytkownika<input value={draft.displayName} onChange={(event) => update({ displayName: event.target.value })} /></label><label>Język<select value={draft.language} onChange={(event) => update({ language: event.target.value as SetupPreferences["language"] })}><option value="pl">Polski</option><option value="en">English</option><option value="auto">Auto</option></select></label><label>Tryb interfejsu<select value={draft.uiMode} onChange={(event) => update({ uiMode: event.target.value as SetupPreferences["uiMode"] })}><option value="simple">Prosty</option><option value="advanced">Zaawansowany</option></select></label></div>}
        {step === 2 && <div className="toggle-list"><SetupToggle label="Tryb bezpieczny" detail="Domyślny tryb ogranicza działania systemowe." checked={draft.safeMode} onChange={(safeMode) => update({ safeMode })} /><SetupToggle label="Potwierdzenia ryzykownych działań" detail="A.R.I.S. poprosi o zgodę przed ryzykownym krokiem." checked={draft.riskyConfirmations} onChange={(riskyConfirmations) => update({ riskyConfirmations })} /><SetupToggle label="Dry-run operacji plikowych" detail="Preferuj podgląd planu przed zmianą plików." checked={draft.dryRunFiles} onChange={(dryRunFiles) => update({ dryRunFiles })} /></div>}
        {step === 3 && <div className="setup-form"><label>Adres lokalnego backendu<input value={draft.backendUrl} onChange={(event) => update({ backendUrl: event.target.value })} /></label><div className="connection-test"><StatusPill label={connection.replace("_", " ")} status={connection === "CONNECTED" ? "OK" : connection === "TESTING" ? "PARTIAL" : connection} /><p>{connectionMessage}</p><button className="button" onClick={() => void testConnection()}>Testuj połączenie</button></div><code className="setup-command">scripts\start_aris.cmd --backend</code></div>}
        {step === 4 && <><p className="setup-lead">Status Ollama i modeli jest pobierany z backendu po połączeniu. A.R.I.S. nigdy nie pobierze modelu automatycznie z tego kreatora.</p><div className="setup-callout"><Radio size={18} /><div><strong>{connection === "CONNECTED" ? "Backend połączony" : "Status modeli niedostępny"}</strong><p>{connection === "CONNECTED" ? "Szczegóły modeli będą widoczne na ekranie Setup." : "Uruchom backend i ponów test po zakończeniu konfiguracji."}</p></div></div></>}
        {step === 5 && <><p className="setup-lead">SearXNG jest opcjonalny. Bez niego A.R.I.S. nie będzie udawał, że wykonał live research.</p><SetupToggle label="Pomiń konfigurację web research" detail="Możesz wrócić do tego później w Setup." checked={draft.webResearchSkipped} onChange={(webResearchSkipped) => update({ webResearchSkipped })} /></>}
        {step === 6 && <div className="finish-summary"><Summary label="Użytkownik" value={draft.displayName || "Operator"} /><Summary label="Język / UI" value={`${draft.language.toUpperCase()} · ${draft.uiMode}`} /><Summary label="Bezpieczeństwo" value={draft.safeMode && draft.riskyConfirmations ? "Safe + confirmations" : "Wymaga przeglądu"} /><Summary label="Backend" value={connection === "CONNECTED" ? "Połączony" : "Niepołączony — aplikacja nadal się otworzy"} /><Summary label="Web research" value={draft.webResearchSkipped ? "Pominięty" : "Do sprawdzenia"} /></div>}
      </motion.div></AnimatePresence>
      <footer className="onboarding-actions"><button className="button" disabled={step === 0} title={step === 0 ? "Pierwszy krok" : "Wstecz"} onClick={() => setStep((value) => Math.max(0, value - 1))}><ArrowLeft size={15} /> Wstecz</button>{step < steps.length - 1 ? <button className="button primary" onClick={() => setStep((value) => value + 1)}>{step === 0 ? "Rozpocznij konfigurację" : "Dalej"} <ArrowRight size={15} /></button> : <button className="button primary" onClick={finish}>Otwórz A.R.I.S. <ArrowRight size={15} /></button>}</footer>
    </main>
  </motion.section></div>;
}

function SetupToggle({ label, detail, checked, onChange }: { label: string; detail: string; checked: boolean; onChange: (value: boolean) => void }) {
  return <label className="setup-toggle"><span><strong>{label}</strong><small>{detail}</small></span><input type="checkbox" checked={checked} onChange={(event) => onChange(event.target.checked)} /></label>;
}

function Summary({ label, value }: { label: string; value: string }) {
  return <div><span>{label}</span><strong>{value}</strong></div>;
}
