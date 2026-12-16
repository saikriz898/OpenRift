"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Menu, X, Terminal } from "lucide-react";

const NAV_ITEMS = [
  { href: "/platform", label: "Platform" },
  { href: "/workflows", label: "Workflows" },
  { href: "/solutions", label: "Solutions" },
  { href: "/integrations", label: "Integrations" },
  { href: "/developers", label: "Developers" },
  { href: "/downloads", label: "SDKs" },
  { href: "/docs", label: "Docs" },
  { href: "/security", label: "Security" },
];

export function SiteHeader() {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);

  return (
    <header className="sticky top-0 z-40 border-b border-white/[0.08] bg-[#050608]/85 backdrop-blur-md">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
        <Link
          href="/"
          className="flex items-center gap-3 text-white transition-opacity hover:opacity-90"
        >
          <Image
            src="/branding/openrift-logo-dark.png"
            alt="OpenRift"
            width={118}
            height={36}
            priority
            className="h-7 w-auto object-contain"
          />
          <span className="hidden rounded border border-[#42BFFF]/25 bg-[#0B1424] px-2 py-0.5 font-[family-name:var(--font-mono)] text-[10px] uppercase tracking-widest text-[#42BFFF] sm:inline-block">
            V1.0
          </span>
        </Link>

        <nav aria-label="Primary" className="hidden items-center gap-1 lg:flex">
          {NAV_ITEMS.map((item) => {
            const active =
              pathname === item.href ||
              (item.href !== "/" && pathname?.startsWith(`${item.href}/`));
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${
                  active
                    ? "bg-[#0B1424] text-[#42BFFF]"
                    : "text-[#9EB0C7] hover:bg-white/[0.04] hover:text-white"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>

        <div className="hidden items-center gap-3 lg:flex">
          <Link
            href="/docs"
            className="inline-flex items-center gap-2 rounded-md border border-white/10 bg-[#10151D] px-3.5 py-1.5 text-xs font-medium text-[#E5EDF7] transition-colors hover:border-[#42BFFF]/40 hover:text-white"
          >
            <Terminal className="h-3.5 w-3.5 text-[#42BFFF]" />
            Quickstart
          </Link>
          <Link
            href="/downloads"
            className="inline-flex items-center rounded-md bg-[#286FE8] px-3.5 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-[#1E5CD0]"
          >
            Get SDKs
          </Link>
        </div>

        <button
          type="button"
          onClick={() => setOpen((prev) => !prev)}
          aria-expanded={open}
          aria-label="Toggle navigation menu"
          className="inline-flex items-center justify-center rounded-md border border-white/10 p-2 text-[#E5EDF7] hover:bg-white/[0.05] lg:hidden"
        >
          {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>

      {open && (
        <div className="border-t border-white/[0.08] bg-[#050608] px-4 py-4 lg:hidden">
          <nav aria-label="Mobile" className="flex flex-col gap-1">
            {NAV_ITEMS.map((item) => {
              const active =
                pathname === item.href ||
                (item.href !== "/" && pathname?.startsWith(`${item.href}/`));
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={() => setOpen(false)}
                  className={`rounded-md px-3 py-2 text-sm font-medium ${
                    active
                      ? "bg-[#0B1424] text-[#42BFFF]"
                      : "text-[#9EB0C7] hover:bg-white/[0.04] hover:text-white"
                  }`}
                >
                  {item.label}
                </Link>
              );
            })}
          </nav>
        </div>
      )}
    </header>
  );
}
