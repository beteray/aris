import type { FeatureState } from "../types/aris";

export const MOCK_FEATURES: FeatureState[] = [
  { name: "Python Core", status: "PARTIAL", description: "The backend remains authoritative; live connection status is shown on the Status page.", nextStep: "Connect the local backend to verify Core availability." },
  { name: "Tauri Native Host", status: "UNKNOWN", description: "This preview does not claim that the current session runs inside the native host.", nextStep: "Use the real Status page for session evidence." },
  { name: "Web Research", status: "NOT_CONFIGURED", description: "The shell does not claim a live SearXNG connection.", nextStep: "Configure local SearXNG and enable the bridge explicitly." },
  { name: "Tasks", status: "MOCK_PREVIEW", description: "This page is a labeled visual preview. No active task is claimed.", nextStep: "Wait for Job System v1 before showing a real task timeline." },
  { name: "Automation", status: "COMING_SOON", description: "No hidden automation runs from this frontend.", nextStep: "Define brokered automation APIs with confirmation." },
  { name: "Memory", status: "NOT_CONFIGURED", description: "This desktop page has no live memory bridge.", nextStep: "Add read-only memory endpoint integration." },
  { name: "Files", status: "NOT_CONFIGURED", description: "This desktop page is not connected to the safety-gated file tools.", nextStep: "Connect safe file endpoints without bypassing ActionBroker." },
];
