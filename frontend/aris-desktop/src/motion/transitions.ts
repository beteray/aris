import { easeInOut, easeOut } from "./easing";

export const motionDurations = { micro: 0.15, page: 0.22, modal: 0.26, entrance: 0.34 };
export const pageTransition = { duration: motionDurations.page, ease: easeOut };
export const modalTransition = { duration: motionDurations.modal, ease: easeInOut };
