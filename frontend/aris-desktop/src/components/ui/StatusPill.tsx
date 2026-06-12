import { motion } from "framer-motion";
import type { FeatureStatus } from "../../types/aris";
import { useReducedMotionFlag } from "../../hooks/useReducedMotionFlag";

export function StatusPill({ label, status = "OK", working = false }: { label: string; status?: FeatureStatus; working?: boolean }) {
  const reducedMotion = useReducedMotionFlag();
  const shouldPulse = working && !reducedMotion;
  return (
    <motion.span
      className={`status-pill status-${status.toLowerCase().replaceAll(" ", "_")}`}
      animate={shouldPulse ? { opacity: [0.76, 1, 0.76] } : undefined}
      transition={shouldPulse ? { duration: 1.8, repeat: Infinity } : undefined}
    >
      <i />
      {label}
    </motion.span>
  );
}
