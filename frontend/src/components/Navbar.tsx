"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Layers, PlusCircle, Terminal } from "lucide-react";
import { getHealth } from "@/lib/api";
import type { HealthStatus } from "@/lib/types";
import { ExecutionModeBadge } from "./ui/StatusBadge";
import { cn } from "@/lib/utils";

export function Navbar() {
  const pathname = usePathname();
  const [health, setHealth] = useState<HealthStatus | null>(null);

  useEffect(() => {
    let active = true;
    getHealth()
      .then((h) => {
        if (active) setHealth(h);
      })
      .catch(() => {
        // Ignore offline initial render
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <header className="sticky top-0 z-40 border-b border-slate-800/80 bg-obsidian/90 backdrop-blur-md">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
        <div className="flex items-center gap-6">
          <Link
            href="/"
            className="flex items-center gap-2.5 text-slate-100 transition-colors hover:text-cyan-300"
          >
            <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-violet-500/40 bg-violet-500/15 text-violet-300">
              <Layers className="h-4 w-4" aria-hidden="true" />
            </div>
            <div className="flex flex-col">
              <span className="text-sm font-bold tracking-wider">TRIAD</span>
              <span className="hidden text-[10px] font-medium tracking-wide text-slate-400 sm:block">
                THE AGENT TRIO
              </span>
            </div>
          </Link>

          <nav aria-label="Primary navigation" className="flex items-center gap-1">
            <Link
              href="/"
              aria-current={pathname === "/" ? "page" : undefined}
              className={cn(
                "rounded-md px-3 py-1.5 text-sm font-medium transition-colors",
                pathname === "/"
                  ? "bg-slate-800/80 text-white"
                  : "text-slate-400 hover:bg-slate-800/40 hover:text-slate-200"
              )}
            >
              Overview
            </Link>
            <Link
              href="/events/new"
              aria-current={pathname === "/events/new" ? "page" : undefined}
              className={cn(
                "inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium transition-colors",
                pathname === "/events/new"
                  ? "bg-violet-500/20 text-violet-200"
                  : "text-slate-400 hover:bg-slate-800/40 hover:text-slate-200"
              )}
            >
              <PlusCircle className="h-4 w-4" aria-hidden="true" />
              New Event
            </Link>
          </nav>
        </div>

        <div className="flex items-center gap-3">
          {health && <ExecutionModeBadge mode={health.execution_mode} />}
          <span
            role="status"
            aria-live="polite"
            className={cn(
              "hidden items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium sm:inline-flex",
              health?.status === "ok"
                ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                : "border-slate-700 bg-slate-800/80 text-slate-400"
            )}
          >
            <Terminal className="h-3 w-3" aria-hidden="true" />
            {health?.status === "ok" ? "API Connected" : "Connecting..."}
          </span>
        </div>
      </div>
    </header>
  );
}
