import type { Metadata } from "next";
import Link from "next/link";
import { CodeBlock } from "@/components/CodeBlock";

export const metadata: Metadata = {
  title: "MCP Setup Guide",
  description:
    "Configure OpenRift MCP 1.30 STDIO and Streamable HTTP transports with approval-gated write tools.",
};

export default function DocsMcpPage() {
  return (
    <div className="mx-auto max-w-4xl px-4 py-16 sm:px-6 lg:px-8">
      <Link
        href="/docs"
        className="font-[family-name:var(--font-mono)] text-xs text-[#42BFFF] hover:underline"
      >
        ← Back to Docs
      </Link>
      <h1 className="mt-4 font-[family-name:var(--font-space)] text-3xl font-semibold text-white">
        MCP Setup &amp; Security Boundaries
      </h1>
      <p className="mt-3 text-sm leading-relaxed text-[#9EB0C7]">
        OpenRift ships an official Python MCP 1.30 server supporting local
        STDIO transport and authenticated Streamable HTTP at{" "}
        <code className="font-[family-name:var(--font-mono)] text-[#E5EDF7]">
          /mcp/
        </code>
        .
      </p>

      <div className="mt-8 space-y-6">
        <CodeBlock
          title="Supported MCP Transports"
          language="text"
          code={`Local STDIO Transport     -> Workspace-scoped local agent integration
Streamable HTTP (/mcp/)   -> Authenticated remote & IDE client sessions
JSON-RPC Gateway          -> /api/v1/mcp (authenticated REST bridge)`}
        />
        <div className="rift-panel rounded-xl p-6 text-sm text-[#9EB0C7] space-y-2">
          <h2 className="font-[family-name:var(--font-space)] text-lg font-semibold text-white">
            Write Approval Enforcement
          </h2>
          <p>
            Read-only discovery tools execute within the authenticated
            workspace scope. Consequential write tools (
            <code className="font-[family-name:var(--font-mono)] text-[#E5EDF7]">
              openrift_create_project
            </code>
            ,{" "}
            <code className="font-[family-name:var(--font-mono)] text-[#E5EDF7]">
              openrift_run_engineering_analysis
            </code>
            ) require a single-use approval bound to the exact principal,
            workspace, tool name, and parameters.
          </p>
        </div>
      </div>
    </div>
  );
}
