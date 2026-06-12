import type { Variants } from "framer-motion";
import { easeOut } from "./easing";

export const appEntrance: Variants = {
  hidden: { opacity: 0, scale: 0.985 },
  show: { opacity: 1, scale: 1, transition: { duration: 0.34, ease: easeOut } },
};
export const pageVariants: Variants = {
  hidden: { opacity: 0, y: 8 },
  show: { opacity: 1, y: 0, transition: { duration: 0.22, ease: easeOut } },
  exit: { opacity: 0, y: -5, transition: { duration: 0.14 } },
};
export const cardReveal: Variants = {
  hidden: { opacity: 0, y: 10 },
  show: (index: number) => ({ opacity: 1, y: 0, transition: { delay: index * 0.045, duration: 0.24, ease: easeOut } }),
};
