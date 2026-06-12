import { motion } from "framer-motion";
import type { FeatureStatus } from "../../types/aris";

export function StatusPill({ label, status = "OK", working = false }: { label: string; status?: FeatureStatus; working?: boolean }) {
  return (
    <motion.span
      className={`status-pill status-${status.toLowerCase()}`}
      animate={working ? { opacity: [0.72, 1, 0.72] } : undefined}
      transition={working ? { duration: 1.8, repeat: Infinity } : undefined}
    >
      <i />
      {label}
    </motion.span>
  );
}
