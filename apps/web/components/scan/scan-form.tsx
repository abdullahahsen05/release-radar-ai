"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ApiError, createScan } from "@/lib/api";

export function ScanForm() {
  const router = useRouter();
  const [repoUrl, setRepoUrl] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    if (!repoUrl.trim() || submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      const scan = await createScan(repoUrl.trim());
      router.push(`/scans/${scan.scan_id}`);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Could not reach the Release Radar API. Is the backend running?",
      );
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="w-full max-w-xl">
      <div className="flex gap-2">
        <Input
          value={repoUrl}
          onChange={(event) => setRepoUrl(event.target.value)}
          placeholder="https://github.com/owner/repo"
          spellCheck={false}
          autoComplete="off"
          className="h-11 border-border bg-card font-mono text-sm"
          aria-label="Public GitHub repository URL"
        />
        <Button
          type="submit"
          disabled={submitting || !repoUrl.trim()}
          className="h-11 px-5 font-mono text-sm font-semibold"
        >
          {submitting ? (
            <Loader2 className="size-4 animate-spin" />
          ) : (
            <>
              scan
              <ArrowRight className="size-4" />
            </>
          )}
        </Button>
      </div>
      {error ? (
        <p className="mt-2 font-mono text-xs text-signal-red">{error}</p>
      ) : (
        <p className="mt-2 font-mono text-xs text-muted-foreground">
          public GitHub repositories only · npm/Node projects first
        </p>
      )}
    </form>
  );
}
