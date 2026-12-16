import Link from "next/link";

const FOOTER_COLUMNS = [
  {
    title: "Platform",
    links: [
      { href: "/platform", label: "Architecture Overview" },
      { href: "/workflows", label: "Four UPBI Workflows" },
      { href: "/solutions", label: "Engineering Domains" },
      { href: "/integrations", label: "MCP & IDE Matrix" },
    ],
  },
  {
    title: "Developers",
    links: [
      { href: "/developers", label: "API & MCP Portal" },
      { href: "/downloads", label: "Official SDKs" },
      { href: "/docs", label: "Documentation" },
      { href: "/docs/pori", label: "PORI Operations" },
    ],
  },
  {
    title: "Trust & Governance",
    links: [
      { href: "/security", label: "Security Architecture" },
      { href: "/license", label: "Apache-2.0 License" },
      { href: "/docs/mcp", label: "MCP Permissions" },
      { href: "/docs/api-sdk", label: "REST & SDK Guide" },
    ],
  },
];

export function SiteFooter() {
  return (
    <footer className="border-t border-white/[0.08] bg-[#050608]">
      <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
        <div className="grid gap-10 md:grid-cols-4">
          <div className="space-y-3">
            <div className="font-[family-name:var(--font-space)] text-base font-semibold tracking-tight text-white">
              OpenRift
            </div>
            <p className="text-xs leading-relaxed text-[#8A9BB3]">
              One Vision. Every Discipline. Open-source project intelligence,
              controlled agent orchestration, and approval-gated production
              recovery.
            </p>
            <p className="font-[family-name:var(--font-mono)] text-[11px] text-[#42BFFF]/80">
              Apache-2.0 Licensed · Local-First & Hosted
            </p>
          </div>

          {FOOTER_COLUMNS.map((col) => (
            <div key={col.title}>
              <h3 className="font-[family-name:var(--font-mono)] text-[11px] font-semibold uppercase tracking-widest text-[#9EB0C7]">
                {col.title}
              </h3>
              <ul className="mt-3 space-y-2">
                {col.links.map((item) => (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      className="text-sm text-[#8A9BB3] transition-colors hover:text-white"
                    >
                      {item.label}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>

        <div className="mt-10 flex flex-col items-start justify-between gap-4 border-t border-white/[0.06] pt-6 text-xs text-[#6B7C93] sm:flex-row sm:items-center">
          <span>
            OpenRift V1.0 Platform Portal — built with honest capability reporting.
          </span>
          <span className="font-[family-name:var(--font-mono)]">
            Python 3.12+ · FastAPI · Next.js 16 · MCP 1.30
          </span>
        </div>
      </div>
    </footer>
  );
}
