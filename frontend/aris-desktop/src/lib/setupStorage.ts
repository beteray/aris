export const SETUP_STORAGE_KEY = "aris_desktop_setup_v1";
export const DEFAULT_BACKEND_URL = import.meta.env.VITE_ARIS_BACKEND_URL?.trim() || "http://127.0.0.1:8765";

export type DesktopLanguage = "pl" | "en" | "auto";
export type DesktopUiMode = "simple" | "advanced";

export interface SetupPreferences {
  version: 1;
  completed: boolean;
  displayName: string;
  language: DesktopLanguage;
  uiMode: DesktopUiMode;
  safeMode: boolean;
  riskyConfirmations: boolean;
  dryRunFiles: boolean;
  backendUrl: string;
  webResearchSkipped: boolean;
}

export const DEFAULT_SETUP: SetupPreferences = {
  version: 1,
  completed: false,
  displayName: "Operator",
  language: "pl",
  uiMode: "simple",
  safeMode: true,
  riskyConfirmations: true,
  dryRunFiles: true,
  backendUrl: DEFAULT_BACKEND_URL,
  webResearchSkipped: false,
};

export function loadSetupPreferences(): SetupPreferences {
  try {
    const raw = localStorage.getItem(SETUP_STORAGE_KEY);
    if (!raw) return { ...DEFAULT_SETUP };
    const parsed = JSON.parse(raw) as Partial<SetupPreferences>;
    return { ...DEFAULT_SETUP, ...parsed, version: 1 };
  } catch {
    return { ...DEFAULT_SETUP };
  }
}

export function saveSetupPreferences(preferences: SetupPreferences): void {
  localStorage.setItem(SETUP_STORAGE_KEY, JSON.stringify({ ...preferences, version: 1 }));
}

export function resetSetupPreferences(): SetupPreferences {
  localStorage.removeItem(SETUP_STORAGE_KEY);
  return { ...DEFAULT_SETUP };
}
