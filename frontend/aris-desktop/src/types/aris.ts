export type FeatureStatus = "OK" | "PARTIAL" | "NOT_RUN" | "NOT_CONFIGURED" | "COMING_SOON" | "FAILED";

export interface FeatureState {
  name: string;
  status: FeatureStatus;
  description: string;
  nextStep: string;
}

export interface PlanStepState {
  label: string;
  state: "complete" | "working" | "pending";
}

export interface TaskState {
  id: string;
  title: string;
  priority: "Normal" | "High";
  status: string;
  progress: number;
  plan: PlanStepState[];
  logs: { time: string; message: string }[];
}
