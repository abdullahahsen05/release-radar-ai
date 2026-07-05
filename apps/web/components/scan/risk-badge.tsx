import { cn } from "@/lib/utils";
import type { Finding } from "@/lib/api";

const STYLES: Record<Finding["risk_level"], string> = {
  critical: "bg-signal-red/15 text-signal-red border-signal-red/40",
  high: "bg-signal-orange/15 text-signal-orange border-signal-orange/40",
  medium: "bg-signal-amber/15 text-signal-amber border-signal-amber/40",
  low: "bg-signal-green/15 text-signal-green border-signal-green/40",
  info: "bg-muted text-muted-foreground border-border",
};

export function RiskBadge({
  level,
  className,
}: {
  level: Finding["risk_level"];
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded border px-1.5 py-0.5 font-mono text-[11px] font-semibold uppercase tracking-wide",
        STYLES[level] ?? STYLES.info,
        className,
      )}
    >
      {level}
    </span>
  );
}
