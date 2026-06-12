import { AnimatePresence, motion } from "framer-motion";
import { ShieldAlert } from "lucide-react";
import { useReducedMotionFlag } from "../../hooks/useReducedMotionFlag";
import { modalTransition } from "../../motion/transitions";

export function ConfirmationModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const reducedMotion = useReducedMotionFlag();
  const transition = reducedMotion ? { duration: 0 } : modalTransition;
  return (
    <AnimatePresence>
      {open && <motion.div className="modal-backdrop" initial={reducedMotion ? false : { opacity: 0 }} animate={{ opacity: 1 }} exit={reducedMotion ? undefined : { opacity: 0 }} transition={transition} onClick={onClose}>
        <motion.div className="confirmation-modal" initial={reducedMotion ? false : { opacity: 0, scale: .97 }} animate={{ opacity: 1, scale: 1 }} exit={reducedMotion ? undefined : { opacity: 0, scale: .98 }} transition={transition} onClick={(event) => event.stopPropagation()}>
          <ShieldAlert size={24} /><h3>Confirmation preview</h3>
          <p>This shell never bypasses A.R.I.S. ActionBroker confirmations. Live confirmation wiring is not configured in UI-1B.</p>
          <div className="modal-actions"><button className="button primary" onClick={onClose}>Cancel safely</button><button className="button" disabled>Confirm unavailable</button></div>
        </motion.div>
      </motion.div>}
    </AnimatePresence>
  );
}
