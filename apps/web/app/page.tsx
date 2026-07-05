import {
  FileSearch,
  GitBranch,
  Radar,
  ScrollText,
  ShieldAlert,
  Sigma,
} from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { ScanForm } from "@/components/scan/scan-form";

const PIPELINE = [
  {
    icon: GitBranch,
    title: "Fetch & parse",
    text: "Pulls manifests, lockfiles, and source from the repo — never executes its code.",
  },
  {
    icon: ShieldAlert,
    title: "Enrich",
    text: "npm registry versions, GitHub release notes, and OSV vulnerability advisories.",
  },
  {
    icon: FileSearch,
    title: "Usage detection",
    text: "Finds where each dependency is actually used: webhooks, middleware, auth, payments.",
  },
  {
    icon: Sigma,
    title: "Deterministic scoring",
    text: "Risk scores come from explicit weighted signals, not model vibes.",
  },
  {
    icon: ScrollText,
    title: "Evidence-backed report",
    text: "AI writes the narrative from stored evidence only, with citations and eval checks.",
  },
];

export default function Home() {
  return (
    <div className="flex flex-col gap-16">
      <section className="flex flex-col items-center gap-6 pt-12 text-center">
        <div className="inline-flex items-center gap-2 rounded-full border border-signal-green/30 bg-signal-green/10 px-3 py-1 font-mono text-xs text-signal-green">
          <Radar className="size-3.5" />
          dependency release intelligence
        </div>
        <h1 className="max-w-3xl text-4xl font-bold tracking-tight sm:text-5xl">
          Know what an upgrade will break{" "}
          <span className="text-signal-green">before</span> you ship it
        </h1>
        <p className="max-w-2xl text-balance text-muted-foreground">
          Release Radar scans a public GitHub repository, cross-references every
          dependency against release notes and security advisories, maps them to
          the files that actually use them, and produces an evidence-backed
          upgrade risk report.
        </p>
        <ScanForm />
      </section>

      <section>
        <h2 className="mb-4 font-mono text-xs uppercase tracking-widest text-muted-foreground">
          {"// how a scan works"}
        </h2>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {PIPELINE.map((step, index) => (
            <Card key={step.title} className="border-border/70 bg-card/60 py-4">
              <CardContent className="flex flex-col gap-2 px-4">
                <div className="flex items-center gap-2">
                  <step.icon className="size-4 text-signal-cyan" />
                  <span className="font-mono text-xs text-muted-foreground">
                    0{index + 1}
                  </span>
                </div>
                <h3 className="text-sm font-semibold">{step.title}</h3>
                <p className="text-xs leading-relaxed text-muted-foreground">
                  {step.text}
                </p>
              </CardContent>
            </Card>
          ))}
        </div>
      </section>
    </div>
  );
}
