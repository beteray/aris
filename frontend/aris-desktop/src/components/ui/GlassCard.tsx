import { motion } from "framer-motion";
import type { PropsWithChildren } from "react";
import { useReducedMotionFlag } from "../../hooks/useReducedMotionFlag";
import { easeOut } from "../../motion/easing";

export function GlassCard({ children, className = "", index = 0 }: PropsWithChildren<{ className?: string; index?: number }>) {
  const reducedMotion = useReducedMotionFlag();
  return (
    <motion.section
      className={`glass-card ${className}`}
      initial={reducedMotion ? false : { opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={reducedMotion ? { duration: 0 } : { delay: index * 0.045, duration: 0.24, ease: easeOut }}
    >
      {children}
    </motion.section>
  );
}
