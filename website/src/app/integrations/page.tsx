import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Integrations",
  description:
    "OpenRift MCP 1.30 IDE compatibility matrix and Render / Vercel deployment adapter capability boundaries.",
};

const IDE_MATRIX = [
  {
    host: "Google Antigravity",
    transport: "STDIO & Streamable HTTP",
    config: "Antigravity MCP Profile",
    status: "Verified MCP Contract · Config Tested",
  },
  {
    host: "OpenAI Codex",
    transport: "STDIO (TOML MCP)",
    config: "Codex TOML MCP Profile",
    status: "Documented · Requires External CLI Verification",
  },
  {
    host: "Claude Code",
    transport: "STDIO / HTTP (.mcp.json)",
    config: "Claude Code .mcp.json Profile",
    status: "Documented · Requires External CLI Verification",
  },
  {
    host: "Cursor",
    transport: "STDIO / Streamable HTTP",
    config: "Cursor MCP Profile",
    status: "Documented · Requires External IDE Verification",
  },
  {
    host: "Kiro",
    transport: "STDIO (.kiro/settings/mcp.json)",
    config: "Kiro MCP Settings Profile",
    status: "Documented · Requires External IDE Verification",
  },
];

const ADAPTERS = [
  {
    provider: "Render",
    scope: "Backend & Worker Services",
    capabilities:
      "Read-only service discovery, deployment status, build/runtime log inspection, plus approval-gated PORI restart/rollback contracts.",
    verification: "Tested via deterministic mock transports; live API calls require owner token.",
  },
  {
    provider: "Vercel",
    scope: "Frontend Deployments",
    capabilities:
      "Read-only project discovery, deployment status, build log inspection, plus approval-gated PORI promotion/rollback contracts.",
    verification: "Tested via deterministic mock transports; live API calls require owner token.",
  },
];

export default function IntegrationsPage() {
  return (
    <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
      <div className="max-w-3xl">
        <div className="font-[family-name:var(--font-mono)] text-xs uppercase tracking-widest text-[#42BFFF]">
          Ecosystem &amp; Compatibility
        </div>
        <h1 className="mt-2 font-[family-name:var(--font-space)] text-4xl font-semibold tracking-tight text-white">
          MCP Hosts &amp; Deployment Adapters
        </h1>
        <p className="mt-4 text-base leading-relaxed text-[#9EB0C7]">
          OpenRift distinguishes verified protocol conformance from documented
          host configurations—never claiming live third-party compatibility
          without test evidence.
        </p>
      </div>

      <section className="mt-12">
        <h2 className="font-[family-name:var(--font-space)] text-2xl font-semibold text-white">
          IDE &amp; AI Host Compatibility Matrix
        </h2>
        <div className="mt-4 overflow-x-auto rounded-xl border border-white/[0.09]">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-white/[0.08] bg-[#0B1424] font-[family-name:var(--font-mono)] text-xs uppercase text-[#9EB0C7]">
              <tr>
                <th className="px-4 py-3">Host</th>
                <th className="px-4 py-3">MCP Transport</th>
                <th className="px-4 py-3">Setup Guide</th>
                <th className="px-4 py-3">Verification Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/[0.06] bg-[#070A10]">
              {IDE_MATRIX.map((row) => (
                <tr key={row.host}>
                  <td className="px-4 py-3 font-medium text-white">{row.host}</td>
                  <td className="px-4 py-3 font-[family-name:var(--font-mono)] text-xs text-[#E5EDF7]">
                    {row.transport}
                  </td>
                  <td className="px-4 py-3 font-[family-name:var(--font-mono)] text-xs text-[#42BFFF]">
                    {row.config}
                  </td>
                  <td className="px-4 py-3 text-xs text-[#9EB0C7]">{row.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="mt-14">
        <h2 className="font-[family-name:var(--font-space)] text-2xl font-semibold text-white">
          Cloud Deployment Adapters
        </h2>
        <div className="mt-5 grid gap-6 md:grid-cols-2">
          {ADAPTERS.map((ad) => (
            <div key={ad.provider} className="rift-panel rounded-xl p-6">
              <div className="flex items-center justify-between">
                <h3 className="font-[family-name:var(--font-space)] text-xl font-semibold text-white">
                  {ad.provider}
                </h3>
                <span className="font-[family-name:var(--font-mono)] text-xs text-[#42BFFF]">
                  {ad.scope}
                </span>
              </div>
              <p className="mt-3 text-sm leading-relaxed text-[#9EB0C7]">
                {ad.capabilities}
              </p>
              <p className="mt-3 border-t border-white/[0.06] pt-3 font-[family-name:var(--font-mono)] text-[11px] text-[#8A9BB3]">
                {ad.verification}
              </p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
