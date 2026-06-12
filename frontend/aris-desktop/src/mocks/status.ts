import type { FeatureState } from "../types/aris";

export const MOCK_FEATURES: FeatureState[] = [
  { name: "Python Core", status: "OK", description: "Existing A.R.I.S. backend remains the source of truth.", nextStep: "Connect the local API bridge in a later phase." },
  { name: "Tauri Native Host", status: "NOT_RUN", description: "The native source scaffold exists, but no native build is claimed on this machine.", nextStep: "Install Rust, Cargo, MSVC Build Tools, and the Windows SDK, then run npm run tauri build." },
  { name: "Web Research", status: "NOT_CONFIGURED", description: "The shell does not claim a live SearXNG connection.", nextStep: "Configure local SearXNG and enable the bridge explicitly." },
  { name: "Tasks", status: "PARTIAL", description: "Visual task foundation uses demo data. Full Job System is not implemented.", nextStep: "Map real runtime activity to the task contract." },
  { name: "Automation", status: "COMING_SOON", description: "No hidden automation runs from this frontend.", nextStep: "Define brokered automation APIs with confirmation." },
  { name: "Memory", status: "PARTIAL", description: "Backend memory exists; this shell has no live memory bridge yet.", nextStep: "Add read-only memory endpoint integration." },
  { name: "Files", status: "PARTIAL", description: "Backend file tools exist and remain safety-gated.", nextStep: "Connect safe file endpoints without bypassing ActionBroker." },
];
