import { AnimatePresence, motion } from "framer-motion";
import { ShieldAlert } from "lucide-react";
import { useReducedMotionFlag } from "../../hooks/useReducedMotionFlag";
import { modalTransition } from "../../motion/transitions";

export function ConfirmationModal({ open, onClose, onConfirm, title = "Confirm action", message = "This action requires confirmation.", confirmLabel = "Confirm" }: { open: boolean; onClose: () => void; onConfirm?: () => void; title?: string; message?: string; confirmLabel?: string }) {
  const reducedMotion = useReducedMotionFlag();
  const transition = reducedMotion ? { duration: 0 } : modalTransition;
  return (
    <AnimatePresence>
      {open && <motion.div className="modal-backdrop" initial={reducedMotion ? false : { opacity: 0 }} animate={{ opacity: 1 }} exit={reducedMotion ? undefined : { opacity: 0 }} transition={transition} onClick={onClose}>
        <motion.div className="confirmation-modal" initial={reducedMotion ? false : { opacity: 0, scale: .97 }} animate={{ opacity: 1, scale: 1 }} exit={reducedMotion ? undefined : { opacity: 0, scale: .98 }} transition={transition} onClick={(event) => event.stopPropagation()}>
          <ShieldAlert size={24} /><h3>{title}</h3>
          <p>{message}</p>
          <div className="modal-actions"><button className="button" onClick={onClose}>Cancel</button><button className="button primary" disabled={!onConfirm} title={onConfirm ? confirmLabel : "Confirm unavailable"} onClick={onConfirm}>{onConfirm ? confirmLabel : "Confirm unavailable"}</button></div>
        </motion.div>
      </motion.div>}
    </AnimatePresence>
  );
}
