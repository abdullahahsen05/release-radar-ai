"use client";

import { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { AlertTriangle, RotateCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ProgressStepper } from "@/components/scan/progress-stepper";
import { ScanOverview } from "@/components/scan/overview";
import { FindingsTable } from "@/components/scan/findings-table";
import { ReportView } from "@/components/scan/report-view";
import { getReport, getScan, type Report, type ScanStatus } from "@/lib/api";

const POLL_MS = 2500;

export default function ScanPage() {
  const params = useParams<{ scanId: string }>();
  const scanId = params.scanId;

  const [scan, setScan] = useState<ScanStatus | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      const status = await getScan(scanId);
      setScan(status);
      setError(null);
      if (status.status === "succeeded") {
        setReport(await getReport(scanId));
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load scan");
    }
  }, [scanId]);

  useEffect(() => {
    // Initial load: state updates happen after the fetch resolves, not
    // synchronously inside the effect.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void refresh();
  }, [refresh]);

  useEffect(() => {
    if (!scan || scan.status === "succeeded" || scan.status === "failed") return;
    const timer = setInterval(() => void refresh(), POLL_MS);
    return () => clearInterval(timer);
  }, [scan, refresh]);

  if (error && !scan) {
    return (
      <div className="flex flex-col items-center gap-4 py-24 text-center">
        <AlertTriangle className="size-8 text-signal-red" />
        <p className="font-mono text-sm text-muted-foreground">{error}</p>
        <Button variant="outline" onClick={() => void refresh()} className="font-mono text-xs">
          <RotateCw className="size-3.5" /> retry
        </Button>
      </div>
    );
  }

  if (!scan) {
    return (
      <div className="mx-auto flex max-w-lg flex-col gap-3 py-16">
        <Skeleton className="h-4 w-1/2" />
        <Skeleton className="h-2 w-full" />
        {Array.from({ length: 6 }).map((_, i) => (
          <Skeleton key={i} className="h-9 w-full" />
        ))}
      </div>
    );
  }

  if (scan.status === "queued" || scan.status === "running") {
    return (
      <div className="py-12">
        <PageHeading scan={scan} />
        <ProgressStepper scan={scan} />
        <p className="mt-8 text-center font-mono text-xs text-muted-foreground">
          {scan.status === "queued"
            ? "waiting for a worker to claim this scan…"
            : "scanning — this page updates automatically"}
        </p>
      </div>
    );
  }

  if (scan.status === "failed" || scan.status === "cancelled") {
    return (
      <div className="py-12">
        <PageHeading scan={scan} />
        <ProgressStepper scan={scan} />
        <div className="mt-8 text-center">
          <Button asChild variant="outline" className="font-mono text-xs">
            <Link href="/">start a new scan</Link>
          </Button>
        </div>
      </div>
    );
  }

  // succeeded
  if (!report) {
    return (
      <div className="flex flex-col gap-3 py-16">
        <Skeleton className="h-8 w-1/3" />
        <Skeleton className="h-24 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  const findings = report.json_report?.findings ?? [];

  return (
    <div className="flex flex-col gap-6">
      <PageHeading scan={scan} repo={report.json_report?.repo} />
      <Tabs defaultValue="overview">
        <TabsList className="mb-4 font-mono text-xs">
          <TabsTrigger value="overview">overview</TabsTrigger>
          <TabsTrigger value="findings">
            risk queue ({findings.length})
          </TabsTrigger>
          <TabsTrigger value="report">report</TabsTrigger>
        </TabsList>
        <TabsContent value="overview">
          <ScanOverview report={report} />
        </TabsContent>
        <TabsContent value="findings">
          <FindingsTable findings={findings} />
        </TabsContent>
        <TabsContent value="report">
          <ReportView report={report} />
        </TabsContent>
      </Tabs>
    </div>
  );
}

function PageHeading({ scan, repo }: { scan: ScanStatus; repo?: string }) {
  return (
    <div className="mb-8">
      <p className="font-mono text-xs text-muted-foreground">
        scan {scan.scan_id.slice(0, 8)} · branch {scan.branch ?? "default"}
      </p>
      <h1 className="mt-1 text-2xl font-bold tracking-tight">
        {repo ?? "Repository scan"}
      </h1>
    </div>
  );
}
