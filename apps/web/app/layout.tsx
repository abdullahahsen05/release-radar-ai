import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import Link from "next/link";
import { Radar } from "lucide-react";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "Release Radar",
  description:
    "Repo-aware dependency release intelligence: scan a GitHub repository and get an evidence-backed upgrade risk report.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className="dark">
      <body
        className={`${geistSans.variable} ${geistMono.variable} min-h-screen font-sans antialiased`}
      >
        <header className="sticky top-0 z-40 border-b border-border/70 bg-background/80 backdrop-blur">
          <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-4 sm:px-6">
            <Link href="/" className="flex items-center gap-2">
              <span className="flex size-7 items-center justify-center rounded-md bg-signal-green/15 text-signal-green">
                <Radar className="size-4" />
              </span>
              <span className="font-mono text-sm font-semibold tracking-tight">
                release<span className="text-signal-green">-radar</span>
              </span>
            </Link>
            <nav className="flex items-center gap-4 font-mono text-xs text-muted-foreground">
              <Link href="/" className="transition-colors hover:text-foreground">
                new scan
              </Link>
            </nav>
          </div>
        </header>
        <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6">{children}</main>
        <footer className="border-t border-border/70 py-6">
          <p className="text-center font-mono text-xs text-muted-foreground">
            deterministic scores · evidence-backed reports · AI explains, never invents
          </p>
        </footer>
      </body>
    </html>
  );
}
