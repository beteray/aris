import { SlidersHorizontal } from "lucide-react";

export function ProfileCard({ displayName, onOpenSetup }: { displayName: string; onOpenSetup: () => void }) {
  const initials = displayName.trim().slice(0, 2).toUpperCase() || "AO";
  return <button className="profile" onClick={onOpenSetup} title="Open setup"><span className="avatar">{initials}</span><div><strong>{displayName || "Operator"}</strong><small>Local profile</small></div><SlidersHorizontal size={15} /></button>;
}
