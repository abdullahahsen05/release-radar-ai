"use client";

import { Boxes, FileWarning, Layers, ShieldAlert } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import type { Report } from "@/lib/api";

const LEVELS = ["critical", "high", "medium", "low", "info"] as const;

const LEVEL_BAR: Record<(typeof LEVELS)[number], string> = {
  critical: "bg-signal-red",
  high: "bg-signal-orange",
  medium: "bg-signal-amber",
  low: "bg-signal-green",
  info: "bg-muted-foreground/40",
};

export function ScanOverview({ report }: { report: Report }) {
  const totals = report.json_report?.totals;
  const byLevel = totals?.by_risk_level ?? {};
  const findingCount = totals?.findings ?? 0;
  const actionable = (byLevel.critical ?? 0) + (byLevel.high ?? 0);

  const stats = [
    { icon: Boxes, label: "dependencies", value: totals?.dependencies ?? 0 },
    { icon: FileWarning, label: "findings", value: findingCount },
    { icon: ShieldAlert, label: "high / critical", value: actionable, alert: actionable > 0 },
    { icon: Layers, label: "evidence chunks", value: totals?.evidence_chunks ?? 0 },
  ];

  return (
    <div className="flex flex-col gap-6">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {stats.map((stat) => (
          <Card key={stat.label} className="border-border/70 bg-card/60 py-4">
            <CardContent className="flex items-center gap-3 px-4">
              <stat.icon
                className={cn(
                  "size-5",
                  stat.alert ? "text-signal-red" : "text-signal-cyan",
                )}
              />
              <div>
                <p className="text-2xl font-bold tabular-nums">{stat.value}</p>
                <p className="font-mono text-xs text-muted-foreground">{stat.label}</p>
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      <Card className="border-border/70 bg-card/60 py-4">
        <CardContent className="px-4">
          <p className="mb-3 font-mono text-xs uppercase tracking-widest text-muted-foreground">
            risk distribution
          </p>
          <div className="flex h-3 w-full overflow-hidden rounded-full bg-muted">
            {LEVELS.map((level) => {
              const count = byLevel[level] ?? 0;
              if (!count || !findingCount) return null;
              return (
                <div
                  key={level}
                  className={LEVEL_BAR[level]}
                  style={{ width: `${(count / findingCount) * 100}%` }}
                  title={`${level}: ${count}`}
                />
              );
            })}
          </div>
          <div className="mt-3 flex flex-wrap gap-4">
            {LEVELS.map((level) => (
              <span
                key={level}
                className="flex items-center gap-1.5 font-mono text-xs text-muted-foreground"
              >
                <span className={cn("size-2 rounded-full", LEVEL_BAR[level])} />
                {level} · {byLevel[level] ?? 0}
              </span>
            ))}
          </div>
        </CardContent>
      </Card>

      {report.executive_summary ? (
        <Card className="border-border/70 bg-card/60 py-4">
          <CardContent className="px-4">
            <p className="mb-2 font-mono text-xs uppercase tracking-widest text-muted-foreground">
              executive summary
            </p>
            <p className="text-sm leading-relaxed text-foreground/90">
              {report.executive_summary}
            </p>
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
