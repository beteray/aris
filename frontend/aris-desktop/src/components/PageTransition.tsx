import { motion } from "framer-motion";
import type { PropsWithChildren } from "react";
import { pageVariants } from "../motion/variants";
import { useReducedMotionFlag } from "../hooks/useReducedMotionFlag";

export function PageTransition({ children }: PropsWithChildren) {
  const reducedMotion = useReducedMotionFlag();
  return <motion.div variants={pageVariants} initial={reducedMotion ? false : "hidden"} animate="show" exit={reducedMotion ? undefined : "exit"}>{children}</motion.div>;
}
