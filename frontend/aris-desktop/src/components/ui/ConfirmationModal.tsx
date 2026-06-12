import { AnimatePresence, motion } from "framer-motion";
import { ShieldAlert } from "lucide-react";

export function ConfirmationModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  return (
    <AnimatePresence>
      {open && <motion.div className="modal-backdrop" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onClick={onClose}>
        <motion.div className="confirmation-modal" initial={{ opacity: 0, scale: .97 }} animate={{ opacity: 1, scale: 1 }} exit={{ opacity: 0, scale: .98 }} onClick={(event) => event.stopPropagation()}>
          <ShieldAlert size={24} /><h3>Confirmation preview</h3>
          <p>This shell never bypasses A.R.I.S. ActionBroker confirmations. Live confirmation wiring is not configured in UI-1B.</p>
          <div className="modal-actions"><button className="button primary" onClick={onClose}>Cancel safely</button><button className="button" disabled>Confirm unavailable</button></div>
        </motion.div>
      </motion.div>}
    </AnimatePresence>
  );
}
