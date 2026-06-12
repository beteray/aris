import { CircleDashed } from "lucide-react";
import { GlassCard } from "./GlassCard";

export function EmptyState({ title, message }: { title: string; message: string }) {
  return <GlassCard className="empty-state"><CircleDashed size={24} /><h3>{title}</h3><p>{message}</p></GlassCard>;
}
