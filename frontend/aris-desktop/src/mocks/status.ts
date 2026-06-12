import type { FeatureState } from "../types/aris";

export const MOCK_FEATURES: FeatureState[] = [
  { name: "Python Core", status: "PARTIAL", description: "The backend remains authoritative; live connection status is shown on the Status page.", nextStep: "Connect the local backend to verify Core availability." },
  { name: "Tauri Native Host", status: "OK", description: "A real native Tauri executable was built for this desktop shell.", nextStep: "Keep native packaging separate from backend availability." },
  { name: "Web Research", status: "NOT_CONFIGURED", description: "The shell does not claim a live SearXNG connection.", nextStep: "Configure local SearXNG and enable the bridge explicitly." },
  { name: "Tasks", status: "PARTIAL", description: "Visual task foundation uses demo data. Full Job System is not implemented.", nextStep: "Map real runtime activity to the task contract." },
  { name: "Automation", status: "COMING_SOON", description: "No hidden automation runs from this frontend.", nextStep: "Define brokered automation APIs with confirmation." },
  { name: "Memory", status: "PARTIAL", description: "Backend memory exists; this shell has no live memory bridge yet.", nextStep: "Add read-only memory endpoint integration." },
  { name: "Files", status: "PARTIAL", description: "Backend file tools exist and remain safety-gated.", nextStep: "Connect safe file endpoints without bypassing ActionBroker." },
];
