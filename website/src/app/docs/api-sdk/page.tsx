import type { Metadata } from "next";
import Link from "next/link";
import { CodeBlock } from "@/components/CodeBlock";

export const metadata: Metadata = {
  title: "API & SDK Reference",
  description:
    "OpenRift OpenAPI 3.1 REST endpoints, Python SDK (openrift), and TypeScript SDK (@openrift/sdk) guide.",
};

export default function DocsApiSdkPage() {
  return (
    <div className="mx-auto max-w-4xl px-4 py-16 sm:px-6 lg:px-8">
      <Link
        href="/docs"
        className="font-[family-name:var(--font-mono)] text-xs text-[#42BFFF] hover:underline"
      >
        ← Back to Docs
      </Link>
      <h1 className="mt-4 font-[family-name:var(--font-space)] text-3xl font-semibold text-white">
        REST API &amp; Official SDKs
      </h1>
      <p className="mt-3 text-sm leading-relaxed text-[#9EB0C7]">
        All REST endpoints live under{" "}
        <code className="font-[family-name:var(--font-mono)] text-[#E5EDF7]">
          /api/v1/
        </code>{" "}
        and expose an OpenAPI 3.1 schema at{" "}
        <code className="font-[family-name:var(--font-mono)] text-[#E5EDF7]">
          /openapi.json
        </code>
        .
      </p>

      <div className="mt-8 space-y-6">
        <CodeBlock
          title="Python SDK: List & Assess Projects"
          language="python"
          code={`from openrift import OpenRiftClient

with OpenRiftClient(base_url="http://127.0.0.1:8000", token=token) as client:
    page = client.list_projects(workspace_id, limit=20, offset=0)
    for project in page.items:
        print(project.id, project.name, project.mode)`}
        />
        <CodeBlock
          title="TypeScript SDK: Query Engineering Intelligence"
          language="typescript"
          code={`import { OpenRiftClient } from "@openrift/sdk";

const client = new OpenRiftClient({ baseUrl: "http://127.0.0.1:8000", token });
const agents = await client.listAgents(workspaceId);
console.log(agents.items.map((a) => a.agent_id));`}
        />
      </div>
    </div>
  );
}
