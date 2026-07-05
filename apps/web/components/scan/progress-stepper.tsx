"use client";

import { Check, Loader2, XCircle } from "lucide-react";
import { Progress } from "@/components/ui/progress";
import { cn } from "@/lib/utils";
import type { ScanStatus } from "@/lib/api";

const STEP_LABELS: Record<string, string> = {
  fetch_repo: "Fetching repository files",
  parse_dependencies: "Parsing dependencies & lockfiles",
  enrich_dependencies: "Enriching with releases & advisories",
  scan_usage: "Detecting dependency usage",
  ingest_evidence: "Embedding evidence chunks",
  score_risk: "Computing deterministic risk scores",
  generate_report: "Generating evidence-backed report",
  run_eval_checks: "Running quality eval checks",
};

const STEP_ORDER = Object.keys(STEP_LABELS);

export function ProgressStepper({ scan }: { scan: ScanStatus }) {
  const { completed_steps: done, total_steps: total, current_step } = scan.progress;
  const failed = scan.status === "failed";
  const percent = Math.round((done / Math.max(total, 1)) * 100);

  return (
    <div className="mx-auto w-full max-w-lg">
      <div className="mb-6 flex items-center justify-between font-mono text-xs text-muted-foreground">
        <span>
          scan {scan.status} · step {Math.min(done + 1, total)}/{total}
        </span>
        <span>{percent}%</span>
      </div>
      <Progress value={percent} className="mb-8 h-1.5" />
      <ol className="flex flex-col gap-3">
        {STEP_ORDER.map((step, index) => {
          const isDone = index < done;
          const isCurrent = step === current_step && !failed;
          const isFailedHere = failed && step === current_step;
          return (
            <li
              key={step}
              className={cn(
                "flex items-center gap-3 rounded-md border px-3 py-2 font-mono text-xs transition-colors",
                isDone && "border-signal-green/30 bg-signal-green/5 text-foreground",
                isCurrent && "border-signal-cyan/40 bg-signal-cyan/5 text-foreground",
                isFailedHere && "border-signal-red/40 bg-signal-red/5",
                !isDone && !isCurrent && !isFailedHere && "border-border/60 text-muted-foreground",
              )}
            >
              {isDone ? (
                <Check className="size-3.5 shrink-0 text-signal-green" />
              ) : isFailedHere ? (
                <XCircle className="size-3.5 shrink-0 text-signal-red" />
              ) : isCurrent ? (
                <Loader2 className="size-3.5 shrink-0 animate-spin text-signal-cyan" />
              ) : (
                <span className="size-3.5 shrink-0 rounded-full border border-border" />
              )}
              {STEP_LABELS[step]}
            </li>
          );
        })}
      </ol>
      {failed && scan.error_message ? (
        <p className="mt-6 rounded-md border border-signal-red/40 bg-signal-red/10 p-3 font-mono text-xs text-signal-red">
          {scan.error_message}
        </p>
      ) : null}
    </div>
  );
}
