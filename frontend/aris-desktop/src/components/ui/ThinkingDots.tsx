import { motion } from "framer-motion";

export function ThinkingDots() {
  return (
    <span className="thinking-dots" aria-label="Generating">
      {[0, 1, 2].map((item) => (
        <motion.i key={item} animate={{ opacity: [0.25, 1, 0.25], y: [0, -2, 0] }} transition={{ duration: 1.1, repeat: Infinity, delay: item * 0.14 }} />
      ))}
    </span>
  );
}
