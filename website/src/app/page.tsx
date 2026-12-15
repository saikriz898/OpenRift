import Image from "next/image";
import { ArrowUpRight } from "lucide-react";
import ObsidianField from "@/components/ObsidianField";

export default function HomePage() {
  return (
    <div className="relative flex h-dvh w-screen flex-col justify-between overflow-hidden bg-[#06070A] text-slate-100">
      {/* Opening Sequence: Crisp Rift-Split Curtain */}
      <div className="rift-curtain" aria-hidden="true">
        <div className="rift-half rift-half-left" />
        <div className="rift-half rift-half-right" />
        <svg className="rift-seam" viewBox="0 0 100 100" preserveAspectRatio="none">
          <defs>
            <linearGradient id="riftSeamGrad" x1="0%" y1="0%" x2="0%" y2="100%">
              <stop offset="0%" stopColor="#94A3B8" stopOpacity="0.4" />
              <stop offset="50%" stopColor="#2563EB" stopOpacity="0.95" />
              <stop offset="100%" stopColor="#94A3B8" stopOpacity="0.4" />
            </linearGradient>
          </defs>
          <line x1="54" y1="0" x2="46" y2="100" pathLength="1" />
        </svg>
      </div>

      {/* Architectural Hairline Grid + Soft Top Vignette */}
      <div className="pointer-events-none fixed inset-0 z-0" aria-hidden="true">
        <div className="obsidian-grid" />
        <div className="absolute inset-x-0 top-0 h-72 bg-gradient-to-b from-[#2563EB]/[0.07] to-transparent" />
      </div>

      {/* Lightweight 60fps Micro-Starlight Canvas */}
      <ObsidianField />

      {/* 1. Full-Bleed Navbar: Logo Left | Under Development + GitHub Right */}
      <header className="relative z-10 flex w-full items-center justify-between border-b border-white/[0.06] px-6 py-4 sm:px-10">
        <div className="flex items-center">
          <Image
            src="/branding/openrift-logo-dark.png"
            alt="OpenRift — One Vision. Every Discipline."
            width={280}
            height={74}
            priority
            className="h-12 w-auto object-contain sm:h-14 md:h-16"
          />
        </div>

        <div className="flex items-center gap-3 sm:gap-4">
          <span className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-white/[0.03] px-3.5 py-1.5 font-[family-name:var(--font-mono)] text-[11px] tracking-wider text-slate-300">
            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-[#2563EB]" />
            UNDER DEVELOPMENT
          </span>

          <a
            href="https://github.com/saikriz898/OpenRift"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/[0.04] px-4 py-1.5 text-xs font-medium text-slate-200 transition hover:border-white/30 hover:bg-white/[0.08] hover:text-white sm:text-sm"
          >
            GitHub
            <ArrowUpRight className="h-3.5 w-3.5" />
          </a>
        </div>
      </header>

      {/* 2. Single Hero Section: Architectural Obsidian, No Logo in Hero, No Countdown */}
      <main className="relative z-10 mx-auto flex w-full max-w-3xl flex-1 flex-col items-center justify-center px-6 text-center">
        <div className="reveal-1 mb-6 inline-flex items-center gap-2.5 rounded-full border border-white/10 bg-white/[0.03] px-4 py-1.5 font-[family-name:var(--font-mono)] text-[11px] tracking-[0.2em] text-slate-300 uppercase">
          <span className="h-1.5 w-1.5 rounded-full bg-[#2563EB]" />
          <span>Upcoming · Under Progress</span>
        </div>

        <h1 className="reveal-2 font-[family-name:var(--font-space)] text-5xl font-semibold tracking-tight text-white sm:text-7xl">
          Opening Soon
        </h1>

        <p className="reveal-3 mt-5 max-w-xl text-base leading-relaxed text-slate-400 sm:text-lg">
          An open-source technology ecosystem bringing together ideas, engineering, and innovation.{" "}
          <span className="text-slate-200">One Vision. Every Discipline.</span>
        </p>

        {/* Clean Single-Line Progress Indicator */}
        <div className="reveal-4 mt-9 flex w-full max-w-sm flex-col items-center gap-3">
          <div className="relative h-[2px] w-full overflow-hidden rounded-full bg-white/10">
            <div className="animate-shimmer h-full w-1/3 rounded-full bg-gradient-to-r from-transparent via-[#2563EB] to-slate-200" />
          </div>
          <span className="whitespace-nowrap font-[family-name:var(--font-mono)] text-[11px] tracking-[0.16em] text-slate-400 uppercase">
            Foundation In Progress · Upcoming Release
          </span>
        </div>

        <div className="reveal-4 mt-8">
          <a
            href="https://github.com/saikriz898/OpenRift"
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-2 rounded-full bg-[#2563EB] px-7 py-3 text-sm font-medium text-white transition hover:bg-[#1D4ED8]"
          >
            Follow on GitHub
            <ArrowUpRight className="h-4 w-4" />
          </a>
        </div>
      </main>

      {/* 3. Full-Bleed Bottom Bar (No Scroll) */}
      <footer className="relative z-10 flex w-full items-center justify-between border-t border-white/[0.06] px-6 py-4 text-xs text-slate-400 sm:px-10">
        <span>OpenRift — One Vision. Every Discipline.</span>
        <span className="font-[family-name:var(--font-mono)] tracking-widest text-slate-300 uppercase">
          Explore. Build. Innovate.
        </span>
      </footer>
    </div>
  );
}
