import { AnimatePresence, motion } from "framer-motion";
import { ShieldAlert } from "lucide-react";
import { useEffect, useState } from "react";
import type { PendingAction } from "../lib/arisApi";
import { useReducedMotionFlag } from "../hooks/useReducedMotionFlag";
import { modalTransition } from "../motion/transitions";

export function PendingActionModal({ action, busy, onReject, onApprove }: { action: PendingAction | null; busy: boolean; onReject: () => void; onApprove: (kind: "popup" | "typed") => void }) {
  const reducedMotion = useReducedMotionFlag();
  const [typed, setTyped] = useState("");
  useEffect(() => setTyped(""), [action?.id]);
  const required = action?.action.required_confirmation === "typed" ? "typed" : "popup";
  const canApprove = Boolean(action?.id) && !busy && (required !== "typed" || typed === "CONFIRM");
  return <AnimatePresence>{action && <motion.div className="modal-backdrop" initial={reducedMotion ? false : { opacity: 0 }} animate={{ opacity: 1 }} exit={reducedMotion ? undefined : { opacity: 0 }} transition={reducedMotion ? { duration: 0 } : modalTransition}>
    <motion.div className="confirmation-modal" initial={reducedMotion ? false : { opacity: 0, scale: .97 }} animate={{ opacity: 1, scale: 1 }} exit={reducedMotion ? undefined : { opacity: 0, scale: .98 }} transition={reducedMotion ? { duration: 0 } : modalTransition}>
      <ShieldAlert size={24} /><h3>Action requires confirmation</h3>
      <p>A.R.I.S. Core paused this action. Review it before approving.</p>
      <div className="confirmation-details">
        <span>Pending ID <code>{action.id}</code></span>
        <span>Tool <code>{action.action.tool_name ?? "unknown"}</code></span>
        <span>Risk <code>{action.action.risk ?? "unknown"}</code></span>
        <span>Target <code>{action.action.target ?? "not specified"}</code></span>
      </div>
      {required === "typed" && <label className="typed-confirmation">Type CONFIRM to approve<input value={typed} onChange={(event) => setTyped(event.target.value)} autoComplete="off" /></label>}
      <div className="modal-actions"><button className="button" disabled={busy} onClick={onReject}>Reject</button><button className="button primary" disabled={!canApprove} onClick={() => onApprove(required)}>{busy ? "Working..." : "Approve pending action"}</button></div>
    </motion.div>
  </motion.div>}</AnimatePresence>;
}
