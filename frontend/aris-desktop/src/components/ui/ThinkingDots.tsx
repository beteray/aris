import { motion } from "framer-motion";
import { useReducedMotionFlag } from "../../hooks/useReducedMotionFlag";

export function ThinkingDots() {
  const reducedMotion = useReducedMotionFlag();
  return (
    <span className="thinking-dots" aria-label="Generating">
      {[0, 1, 2].map((item) => (
        <motion.i
          key={item}
          animate={reducedMotion ? { opacity: 0.7 } : { opacity: [0.25, 1, 0.25], y: [0, -2, 0] }}
          transition={reducedMotion ? undefined : { duration: 1.1, repeat: Infinity, delay: item * 0.14 }}
        />
      ))}
    </span>
  );
}
