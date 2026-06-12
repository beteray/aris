import { motion } from "framer-motion";
import type { PropsWithChildren } from "react";
import { pageVariants } from "../motion/variants";

export function PageTransition({ children }: PropsWithChildren) {
  return <motion.div variants={pageVariants} initial="hidden" animate="show" exit="exit">{children}</motion.div>;
}
