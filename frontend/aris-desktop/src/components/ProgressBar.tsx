import { motion } from "framer-motion";
import { useReducedMotionFlag } from "../hooks/useReducedMotionFlag";
import { easeOut } from "../motion/easing";

export function ProgressBar({ value }: { value: number }) {
  const reducedMotion = useReducedMotionFlag();
  const boundedValue = Math.min(100, Math.max(0, value));
  return <><div className="progress-meta"><span>Progress</span><strong>{boundedValue}%</strong></div><div className="progress" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={boundedValue}><motion.span initial={reducedMotion ? false : { width: 0 }} animate={{ width: `${boundedValue}%` }} transition={reducedMotion ? { duration: 0 } : { duration: .55, ease: easeOut }} /></div></>;
}
