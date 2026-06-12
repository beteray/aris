import { useReducedMotion } from "framer-motion";

export function useReducedMotionFlag() {
  return Boolean(useReducedMotion());
}
