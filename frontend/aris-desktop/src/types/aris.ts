export type FeatureStatus = "OK" | "WORKING" | "PARTIAL" | "NOT_RUN" | "NOT_CONNECTED" | "WRONG_URL" | "TESTING" | "NOT_CONFIGURED" | "DISABLED" | "COMING_SOON" | "FAILED" | "ERROR" | "UNAVAILABLE" | "RUNNING" | "STOPPED" | "UNKNOWN" | "SKIPPED_LIVE" | "NEEDS_CONFIRMATION" | "UNSUPPORTED" | "MOCK_PREVIEW";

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
