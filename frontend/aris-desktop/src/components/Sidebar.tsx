import { motion } from "framer-motion";
import { Blocks, Bot, Brain, ChartNoAxesCombined, Files, Gauge, ListTodo, Settings, Telescope, Wrench } from "lucide-react";
import { ProfileCard } from "./ProfileCard";
import { useReducedMotionFlag } from "../hooks/useReducedMotionFlag";

export const NAV_ITEMS = [
  ["Dashboard", Gauge], ["Tasks", ListTodo], ["Web Research", Telescope], ["Memory", Brain], ["Tools", Wrench],
  ["Files", Files], ["Automation", Blocks], ["Status", ChartNoAxesCombined], ["Settings", Settings],
] as const;

export function Sidebar({ page, onPage, displayName }: { page: string; onPage: (page: string) => void; displayName: string }) {
  const reducedMotion = useReducedMotionFlag();
  return <aside className="sidebar">
    <div className="brand"><div className="brand-mark"><Bot size={18} /></div><div><strong>A.R.I.S.</strong><span>Adaptive Reasoning<br />& Integrated System</span></div></div>
    <nav>{NAV_ITEMS.map(([label, Icon]) => <button key={label} className={page === label ? "nav-item active" : "nav-item"} onClick={() => onPage(label)}>
      {page === label && <motion.span layoutId="nav-highlight" className="nav-highlight" transition={{ duration: reducedMotion ? 0 : .2 }} />}
      <Icon size={16} /><span>{label}</span>
    </button>)}</nav>
    <div className="sidebar-bottom"><ProfileCard displayName={displayName} onOpenSetup={() => onPage("Settings")} /></div>
  </aside>;
}
