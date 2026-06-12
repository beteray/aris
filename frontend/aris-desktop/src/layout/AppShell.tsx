import { AnimatePresence, motion } from "framer-motion";
import { useState } from "react";
import { CommandInput } from "../components/CommandInput";
import { Sidebar } from "../components/Sidebar";
import { TopBar } from "../components/TopBar";
import { PageTransition } from "../components/PageTransition";
import { DashboardPage } from "../pages/DashboardPage";
import { FeaturePage } from "../pages/FeaturePage";
import { appEntrance } from "../motion/variants";
import { useReducedMotionFlag } from "../hooks/useReducedMotionFlag";

export function AppShell() {
  const [page, setPage] = useState("Dashboard");
  const reducedMotion = useReducedMotionFlag();
  return <motion.div className="app-frame" variants={appEntrance} initial={reducedMotion ? false : "hidden"} animate="show"><Sidebar page={page} onPage={setPage} /><main className="main-shell"><TopBar /><div className="page-viewport"><AnimatePresence mode="wait"><PageTransition key={page}>{page === "Dashboard" ? <DashboardPage /> : <FeaturePage page={page} />}</PageTransition></AnimatePresence></div><CommandInput /></main></motion.div>;
}
