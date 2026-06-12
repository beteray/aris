import type { TaskState } from "../types/aris";

export const MOCK_ACTIVE_TASK: TaskState = {
  id: "DEMO-ARIS-0248",
  title: "Market Research & Competitive Analysis",
  priority: "High",
  status: "Working",
  progress: 62,
  plan: [
    { label: "Understand the goal", state: "complete" },
    { label: "Gather sources", state: "complete" },
    { label: "Analyze results", state: "working" },
    { label: "Prepare final output", state: "pending" },
  ],
  logs: [
    { time: "09:41:18", message: "Research plan prepared from the operator goal." },
    { time: "09:41:31", message: "Source collection completed with 8 candidates." },
    { time: "09:41:46", message: "Analyzing evidence and confidence signals." },
  ],
};
