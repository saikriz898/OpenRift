import type { Metadata } from "next";
import Link from "next/link";
import { CodeBlock } from "@/components/CodeBlock";

export const metadata: Metadata = {
  title: "Documentation",
  description:
    "OpenRift V1.0 documentation: local setup, UPBI planning, Intelligence & EGM, MCP setup, REST & SDK reference, and PORI operations.",
};

const DOC_GUIDES = [
  {
    href: "/docs/mcp",
    title: "MCP Setup & IDE Integration",
    desc: "Configure STDIO and Streamable HTTP transports, inspect tool permissions, and bind single-use write approvals.",
  },
  {
    href: "/docs/api-sdk",
    title: "REST API & Official SDKs",
    desc: "Authenticate, paginate, manage UPBI projects, and query engineering intelligence with openrift and @openrift/sdk.",
  },
  {
    href: "/docs/pori",
    title: "PORI Operations & Recovery",
    desc: "Run the independent pori_worker.py process, configure monitoring targets, and govern L1/L2/L3 recovery actions.",
  },
];

export default function DocsHomePage() {
  return (
    <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:px-8">
      <div className="max-w-3xl">
        <div className="font-[family-name:var(--font-mono)] text-xs uppercase tracking-widest text-[#42BFFF]">
          Documentation · V1.0
        </div>
        <h1 className="mt-2 font-[family-name:var(--font-space)] text-4xl font-semibold tracking-tight text-white">
          OpenRift Technical Documentation
        </h1>
        <p className="mt-4 text-base leading-relaxed text-[#9EB0C7]">
          Everything required to run OpenRift locally with SQLite, connect IDE
          agents via MCP, automate workflows with official SDKs, and operate
          PORI workers safely.
        </p>
      </div>

      <section className="mt-10 space-y-4">
        <h2 className="font-[family-name:var(--font-space)] text-2xl font-semibold text-white">
          Local-First Quickstart
        </h2>
        <CodeBlock
          title="Local-First API & Health Check"
          language="bash"
          code={`# Verify local-first OpenRift API readiness on localhost
curl -s http://127.0.0.1:8000/healthz
curl -s http://127.0.0.1:8000/readyz`}
        />
      </section>

      <section className="mt-12 grid gap-6 md:grid-cols-3">
        {DOC_GUIDES.map((guide) => (
          <Link
            key={guide.href}
            href={guide.href}
            className="rift-panel rift-panel-hover rounded-xl p-6"
          >
            <h3 className="font-[family-name:var(--font-space)] text-lg font-semibold text-white">
              {guide.title}
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-[#9EB0C7]">
              {guide.desc}
            </p>
          </Link>
        ))}
      </section>

      <section className="mt-12 rift-panel rounded-xl p-6 text-sm text-[#9EB0C7]">
        <h2 className="font-[family-name:var(--font-space)] text-lg font-semibold text-white">
          Verified Environment Notes
        </h2>
        <ul className="mt-3 list-disc space-y-1.5 pl-5">
          <li>
            SQLite local-first migrations and full test suites are verified in
            automated CI.
          </li>
          <li>
            PostgreSQL offline DDL generation is verified; live PostgreSQL
            instance execution remains pending a staging/local Postgres server.
          </li>
          <li>
            Offline PDF User Manual generation is scheduled as a separate
            owner-gated deliverable after Phase 11 review.
          </li>
        </ul>
      </section>
    </div>
  );
}
