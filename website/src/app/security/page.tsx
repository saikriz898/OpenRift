import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Security",
  description:
    "OpenRift defense-in-depth security architecture: RBAC, tenant isolation, scrypt, hash-chained AuditEvents, SSRF guards, and L1/L2/L3 PORI approvals.",
};

const CONTROLS = [
  {
    title: "Hybrid Auth & Tenant Isolation",
    detail:
      "Local-first mode binds safely with Host/Origin DNS-rebinding guards; hosted mode uses scrypt (N=2^14, r=8, p=1) and opaque SHA-256 bearer sessions. Every workspace endpoint validates server-side membership.",
  },
  {
    title: "Tamper-Evident Audit Ledger",
    detail:
      "Sensitive identity, UPBI approval, intelligence, MCP, and PORI transitions emit hash-chained AuditEvents with automatic secret redaction before persistence.",
  },
  {
    title: "Least-Privilege Agent & MCP Boundaries",
    detail:
      "Agent permissions never exceed the invoking user's RBAC scope. Consequential MCP write tools require single-use approvals bound to principal, workspace, tool, and parameters.",
  },
  {
    title: "PORI SSRF & L1/L2/L3 Recovery Gates",
    detail:
      "Monitoring targets block loopback/private/link-local SSRF vectors. L2/L3 recovery actions require digest-bound human/owner approvals revalidated immediately before execution.",
  },
];

export default function SecurityPage() {
  return (
    <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
      <div className="max-w-3xl">
        <div className="font-[family-name:var(--font-mono)] text-xs uppercase tracking-widest text-[#42BFFF]">
          Security &amp; Trust
        </div>
        <h1 className="mt-2 font-[family-name:var(--font-space)] text-4xl font-semibold tracking-tight text-white">
          Governance enforced in code, never in prompts
        </h1>
        <p className="mt-4 text-base leading-relaxed text-[#9EB0C7]">
          OpenRift treats LLM outputs and upstream external content as untrusted
          data. Authorization, secret redaction, SSRF protection, and human
          approvals are enforced deterministically at the API and worker layers.
        </p>
      </div>

      <div className="mt-12 grid gap-6 md:grid-cols-2">
        {CONTROLS.map((ctrl) => (
          <div key={ctrl.title} className="rift-panel rounded-xl p-6">
            <h2 className="font-[family-name:var(--font-space)] text-xl font-semibold text-white">
              {ctrl.title}
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-[#9EB0C7]">
              {ctrl.detail}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
