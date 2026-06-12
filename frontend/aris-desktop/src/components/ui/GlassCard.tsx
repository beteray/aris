import { motion } from "framer-motion";
import type { PropsWithChildren } from "react";

export function GlassCard({ children, className = "", index = 0 }: PropsWithChildren<{ className?: string; index?: number }>) {
  return (
    <motion.section
      className={`glass-card ${className}`}
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: index * 0.045, duration: 0.24 }}
    >
      {children}
    </motion.section>
  );
}
