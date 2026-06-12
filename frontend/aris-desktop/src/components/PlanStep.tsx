import { Check, Circle, Clock3 } from "lucide-react";
import type { PlanStepState } from "../types/aris";

export function PlanStep({ step }: { step: PlanStepState }) {
  return <div className={`plan-step ${step.state}`}>{step.state === "complete" ? <Check size={14} /> : step.state === "working" ? <Clock3 size={14} /> : <Circle size={12} />}<span>{step.label}</span></div>;
}
