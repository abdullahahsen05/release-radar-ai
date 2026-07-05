"use client";

import { useState } from "react";
import { ExternalLink, FileCode2 } from "lucide-react";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Separator } from "@/components/ui/separator";
import { RiskBadge } from "@/components/scan/risk-badge";
import type { ReportFinding } from "@/lib/api";

export function FindingsTable({ findings }: { findings: ReportFinding[] }) {
  const [selected, setSelected] = useState<ReportFinding | null>(null);

  return (
    <>
      <div className="overflow-hidden rounded-lg border border-border/70">
        <Table>
          <TableHeader>
            <TableRow className="bg-card/80 font-mono text-xs uppercase tracking-wide hover:bg-card/80">
              <TableHead>package</TableHead>
              <TableHead>risk</TableHead>
              <TableHead className="text-right">score</TableHead>
              <TableHead className="hidden sm:table-cell">type</TableHead>
              <TableHead className="hidden text-right md:table-cell">files</TableHead>
              <TableHead className="hidden text-right md:table-cell">confidence</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {findings.map((finding) => (
              <TableRow
                key={`${finding.package}-${finding.title}`}
                onClick={() => setSelected(finding)}
                className="cursor-pointer font-mono text-xs"
              >
                <TableCell className="font-semibold text-foreground">
                  {finding.package ?? "—"}
                </TableCell>
                <TableCell>
                  <RiskBadge level={finding.risk_level} />
                </TableCell>
                <TableCell className="text-right tabular-nums">
                  {Math.round(finding.risk_score)}
                </TableCell>
                <TableCell className="hidden text-muted-foreground sm:table-cell">
                  {finding.finding_type}
                </TableCell>
                <TableCell className="hidden text-right tabular-nums md:table-cell">
                  {finding.affected_files.length}
                </TableCell>
                <TableCell className="hidden text-right tabular-nums text-muted-foreground md:table-cell">
                  {finding.confidence != null ? finding.confidence.toFixed(2) : "—"}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>

      <Sheet open={selected !== null} onOpenChange={(open) => !open && setSelected(null)}>
        <SheetContent className="w-full overflow-y-auto sm:max-w-xl">
          {selected ? <FindingDetail finding={selected} /> : null}
        </SheetContent>
      </Sheet>
    </>
  );
}

function FindingDetail({ finding }: { finding: ReportFinding }) {
  const signals = finding.scoring_details?.signals ?? [];
  return (
    <>
      <SheetHeader>
        <div className="flex items-center gap-2">
          <RiskBadge level={finding.risk_level} />
          <span className="font-mono text-xs text-muted-foreground">
            score {Math.round(finding.risk_score)}/100 · confidence{" "}
            {finding.confidence != null ? finding.confidence.toFixed(2) : "n/a"}
          </span>
        </div>
        <SheetTitle className="text-left text-base leading-snug">
          {finding.title}
        </SheetTitle>
        {finding.summary ? (
          <SheetDescription className="text-left">{finding.summary}</SheetDescription>
        ) : null}
      </SheetHeader>

      <div className="flex flex-col gap-6 px-4 pb-8">
        {finding.ai_note ? (
          <section>
            <SectionLabel>why this matters here</SectionLabel>
            <p className="rounded-md border border-signal-cyan/30 bg-signal-cyan/5 p-3 text-sm leading-relaxed">
              {finding.ai_note}
            </p>
          </section>
        ) : null}

        {signals.length > 0 ? (
          <section>
            <SectionLabel>score breakdown</SectionLabel>
            <ul className="flex flex-col gap-1.5">
              {signals.map((signal) => (
                <li
                  key={signal.signal}
                  className="flex items-baseline gap-2 font-mono text-xs"
                >
                  <span
                    className={
                      signal.points >= 0 ? "text-signal-amber" : "text-signal-green"
                    }
                  >
                    {signal.points >= 0 ? `+${signal.points}` : signal.points}
                  </span>
                  <span className="text-foreground">{signal.signal}</span>
                  <span className="truncate text-muted-foreground">{signal.detail}</span>
                </li>
              ))}
            </ul>
          </section>
        ) : null}

        {finding.affected_files.length > 0 ? (
          <section>
            <SectionLabel>affected files</SectionLabel>
            <ul className="flex flex-col gap-1">
              {finding.affected_files.slice(0, 12).map((file) => (
                <li
                  key={file}
                  className="flex items-center gap-2 font-mono text-xs text-muted-foreground"
                >
                  <FileCode2 className="size-3.5 shrink-0 text-signal-cyan" />
                  {file}
                </li>
              ))}
            </ul>
          </section>
        ) : null}

        {finding.evidence.length > 0 ? (
          <section>
            <SectionLabel>evidence</SectionLabel>
            <div className="flex flex-col gap-3">
              {finding.evidence.map((item, index) => (
                <blockquote
                  key={index}
                  className="rounded-md border border-border/70 bg-card/60 p-3"
                >
                  <p className="text-xs leading-relaxed text-foreground/85">
                    {item.snippet}
                  </p>
                  <footer className="mt-2 flex items-center gap-2 font-mono text-[11px] text-muted-foreground">
                    <span>{item.source_type}</span>
                    {item.source_url ? (
                      <a
                        href={item.source_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-signal-cyan hover:underline"
                      >
                        source <ExternalLink className="size-3" />
                      </a>
                    ) : null}
                  </footer>
                </blockquote>
              ))}
            </div>
          </section>
        ) : null}

        {finding.recommended_action ? (
          <section>
            <Separator className="mb-4" />
            <SectionLabel>recommended action</SectionLabel>
            <p className="text-sm leading-relaxed">{finding.recommended_action}</p>
          </section>
        ) : null}
      </div>
    </>
  );
}

function SectionLabel({ children }: { children: React.ReactNode }) {
  return (
    <p className="mb-2 font-mono text-xs uppercase tracking-widest text-muted-foreground">
      {children}
    </p>
  );
}
