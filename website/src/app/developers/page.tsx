import type { Metadata } from "next";
import Link from "next/link";
import { CodeBlock } from "@/components/CodeBlock";

export const metadata: Metadata = {
  title: "Developers",
  description:
    "OpenRift REST API (OpenAPI 3.1), native MCP 1.30 server endpoints, and developer portal.",
};

export default function DevelopersPage() {
  return (
    <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
      <div className="max-w-3xl">
        <div className="font-[family-name:var(--font-mono)] text-xs uppercase tracking-widest text-[#42BFFF]">
          Developer Portal
        </div>
        <h1 className="mt-2 font-[family-name:var(--font-space)] text-4xl font-semibold tracking-tight text-white">
          REST API, OpenAPI 3.1 &amp; Native MCP
        </h1>
        <p className="mt-4 text-base leading-relaxed text-[#9EB0C7]">
          Every OpenRift capability—authentication, UPBI planning, agent
          intelligence, knowledge graph queries, and PORI incident recovery—is
          exposed through typed, workspace-isolated contracts.
        </p>
      </div>

      <div className="mt-10 grid gap-6 md:grid-cols-3">
        {[
          {
            title: "REST API (/api/v1/*)",
            desc: "FastAPI OpenAPI 3.1 endpoints with opaque bearer auth, RBAC, pagination, and deterministic error envelopes.",
          },
          {
            title: "MCP STDIO & Streamable HTTP",
            desc: "Official Python MCP 1.30 SDK server mounted at /mcp/ plus authenticated JSON-RPC gateway at /api/v1/mcp.",
          },
          {
            title: "Write Approval Binding",
            desc: "Consequential MCP write tools require single-use approvals bound to principal, workspace, tool name, and parameters.",
          },
        ].map((card) => (
          <div key={card.title} className="rift-panel rounded-xl p-6">
            <h2 className="font-[family-name:var(--font-space)] text-lg font-semibold text-white">
              {card.title}
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-[#9EB0C7]">
              {card.desc}
            </p>
          </div>
        ))}
      </div>

      <div className="mt-10 grid gap-6 lg:grid-cols-2">
        <CodeBlock
          title="Local API & MCP Endpoints"
          language="bash"
          code={`# Local API server (default localhost bind)
#   REST API:         http://127.0.0.1:8000/api/v1/
#   Streamable MCP:   http://127.0.0.1:8000/mcp/
#   OpenAPI 3.1 Spec: http://127.0.0.1:8000/openapi.json`}
        />
        <CodeBlock
          title="Health & OpenAPI Verification"
          language="bash"
          code={`curl -s http://127.0.0.1:8000/healthz
curl -s http://127.0.0.1:8000/readyz
curl -s http://127.0.0.1:8000/openapi.json | jq '.openapi'`}
        />
      </div>

      <div className="mt-10 flex flex-wrap gap-4">
        <Link
          href="/downloads"
          className="rounded-md bg-[#286FE8] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1E5CD0]"
        >
          View Official SDK Packages
        </Link>
        <Link
          href="/docs/api-sdk"
          className="rounded-md border border-white/15 bg-[#10151D] px-4 py-2 text-xs font-medium text-[#E5EDF7] hover:border-[#42BFFF]/45"
        >
          API &amp; SDK Guide
        </Link>
      </div>
    </div>
  );
}
