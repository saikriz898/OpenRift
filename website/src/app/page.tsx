import Link from "next/link";
import {
  ArrowRight,
  Cpu,
  GitBranch,
  Layers,
  Lock,
  Network,
  ShieldCheck,
  Terminal,
  Activity,
} from "lucide-react";
import ObsidianField from "@/components/ObsidianField";
import { CodeBlock } from "@/components/CodeBlock";

const FOUR_MODES = [
  {
    code: "MODE 01",
    title: "New Project",
    desc: "Domain-adaptive intake, epistemic requirements, milestone graphs, and immutable approved baselines from day zero.",
  },
  {
    code: "MODE 02",
    title: "Existing Project",
    desc: "Evidence-backed repository & architecture assessment separating confirmed facts from assumptions and unknowns.",
  },
  {
    code: "MODE 03",
    title: "Project Upgrade",
    desc: "Change-impact analysis, dependency risk registers, and versioned plan revisions without breaking active baselines.",
  },
  {
    code: "MODE 04",
    title: "Failed Project Recovery",
    desc: "Structured triage under insufficient evidence, mandatory human expert gates, and verifiable recovery milestones.",
  },
];

const CORE_PILLARS = [
  {
    icon: Layers,
    title: "UPBI Planning Engine",
    desc: "5 adaptive DomainPlaybooks across software, AI/ML, data, hardware/IoT, and research/business with SHA-256 digest-bound approvals.",
    href: "/workflows",
  },
  {
    icon: Cpu,
    title: "12-Agent Intelligence & EGM",
    desc: "29-field Pydantic v2 AgentSpec, 9-state lifecycle, 5-gate evaluation harness, relational Knowledge Graph, and secret-free Elephant Gold Memory.",
    href: "/platform",
  },
  {
    icon: Network,
    title: "MCP Server & Official SDKs",
    desc: "Native MCP 1.30 (STDIO & Streamable HTTP), OpenAPI 3.1 REST API, plus typed openrift (Python) and @openrift/sdk (TypeScript).",
    href: "/developers",
  },
  {
    icon: Activity,
    title: "PORI Operations & Recovery",
    desc: "Independent durable worker queue, circuit breakers, L1/L2/L3 approval-gated recovery, and verified post-action health checks.",
    href: "/docs/pori",
  },
];

export default function HomePage() {
  return (
    <div className="bg-[#050608]">
      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-white/[0.08]">
        <ObsidianField />
        <div className="relative z-10 mx-auto max-w-7xl px-4 py-20 sm:px-6 sm:py-28 lg:px-8">
          <div className="max-w-3xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-[#42BFFF]/25 bg-[#0B1424]/80 px-3.5 py-1 text-xs font-medium text-[#42BFFF]">
              <span className="h-1.5 w-1.5 rounded-full bg-[#42BFFF]" />
              OpenRift V1.0 · Apache-2.0 Open Source
            </div>

            <h1 className="mt-6 font-[family-name:var(--font-space)] text-4xl font-semibold tracking-tight text-white sm:text-6xl sm:leading-[1.08]">
              One Vision.
              <br />
              <span className="bg-gradient-to-r from-[#E5EDF7] via-[#42BFFF] to-[#286FE8] bg-clip-text text-transparent">
                Every Discipline.
              </span>
            </h1>

            <p className="mt-6 max-w-2xl text-base leading-relaxed text-[#9EB0C7] sm:text-lg">
              OpenRift is an open-source Universal Project Build Intelligence,
              Engineering Intelligence, and Production Operations &amp; Recovery
              (PORI) platform. Designed for local-first SQLite speed and
              hosted PostgreSQL scale—with least-privilege agents, immutable
              plan baselines, and native MCP integration.
            </p>

            <div className="mt-8 flex flex-wrap items-center gap-4">
              <Link
                href="/docs"
                className="inline-flex items-center gap-2 rounded-md bg-[#286FE8] px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-[#1E5CD0]"
              >
                Read Quickstart
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                href="/downloads"
                className="inline-flex items-center gap-2 rounded-md border border-white/15 bg-[#10151D] px-5 py-2.5 text-sm font-medium text-[#E5EDF7] transition-colors hover:border-[#42BFFF]/45 hover:text-white"
              >
                <Terminal className="h-4 w-4 text-[#42BFFF]" />
                SDK Downloads
              </Link>
              <Link
                href="/integrations"
                className="inline-flex items-center gap-1.5 px-2 py-2 text-sm font-medium text-[#9EB0C7] transition-colors hover:text-white"
              >
                MCP Compatibility Matrix
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </div>

          {/* Telemetry & Verification Strip */}
          <div className="mt-14 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { label: "Backend Runtime", value: "Python 3.12+ · FastAPI" },
              { label: "Persistence", value: "SQLite Local · PostgreSQL Hosted" },
              { label: "Protocol", value: "MCP 1.30 · OpenAPI 3.1" },
              { label: "Governance", value: "SHA-256 Audit Ledger · RBAC" },
            ].map((item) => (
              <div
                key={item.label}
                className="rift-panel rounded-lg px-4 py-3"
              >
                <div className="font-[family-name:var(--font-mono)] text-[10px] uppercase tracking-widest text-[#7E91AA]">
                  {item.label}
                </div>
                <div className="mt-1 font-[family-name:var(--font-mono)] text-xs font-medium text-[#E5EDF7]">
                  {item.value}
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Four Core Pillars */}
      <section className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
        <div className="max-w-2xl">
          <div className="font-[family-name:var(--font-mono)] text-xs uppercase tracking-widest text-[#42BFFF]">
            Architecture Pillars
          </div>
          <h2 className="mt-2 font-[family-name:var(--font-space)] text-3xl font-semibold tracking-tight text-white">
            From intake to verified production recovery
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-[#9EB0C7]">
            Every subsystem enforces strict separation between Agent, Skill,
            Tool, and Knowledge—never trusting prompt instructions as security
            controls.
          </p>
        </div>

        <div className="mt-10 grid gap-6 md:grid-cols-2">
          {CORE_PILLARS.map((pillar) => {
            const Icon = pillar.icon;
            return (
              <Link
                key={pillar.title}
                href={pillar.href}
                className="rift-panel rift-panel-hover group rounded-xl p-6"
              >
                <div className="flex items-center justify-between">
                  <div className="inline-flex h-10 w-10 items-center justify-center rounded-lg border border-[#42BFFF]/25 bg-[#0B1424] text-[#42BFFF]">
                    <Icon className="h-5 w-5" />
                  </div>
                  <ArrowRight className="h-4 w-4 text-[#6B7C93] transition-transform group-hover:translate-x-1 group-hover:text-[#42BFFF]" />
                </div>
                <h3 className="mt-5 font-[family-name:var(--font-space)] text-xl font-semibold text-white">
                  {pillar.title}
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-[#9EB0C7]">
                  {pillar.desc}
                </p>
              </Link>
            );
          })}
        </div>
      </section>

      {/* Four UPBI Workflows */}
      <section className="border-y border-white/[0.08] bg-[#070A10]">
        <div className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
            <div>
              <div className="font-[family-name:var(--font-mono)] text-xs uppercase tracking-widest text-[#42BFFF]">
                Universal Project Build Intelligence
              </div>
              <h2 className="mt-2 font-[family-name:var(--font-space)] text-3xl font-semibold tracking-tight text-white">
                Four planning modes, one verifiable baseline
              </h2>
            </div>
            <Link
              href="/workflows"
              className="inline-flex items-center gap-1.5 text-sm font-medium text-[#42BFFF] hover:underline"
            >
              Explore workflows
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {FOUR_MODES.map((mode) => (
              <div key={mode.code} className="rift-panel rounded-xl p-5">
                <div className="font-[family-name:var(--font-mono)] text-[11px] text-[#42BFFF]">
                  {mode.code}
                </div>
                <h3 className="mt-2 font-[family-name:var(--font-space)] text-lg font-semibold text-white">
                  {mode.title}
                </h3>
                <p className="mt-2 text-xs leading-relaxed text-[#9EB0C7]">
                  {mode.desc}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Developer & SDK Preview */}
      <section className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
        <div className="grid items-center gap-10 lg:grid-cols-2">
          <div>
            <div className="font-[family-name:var(--font-mono)] text-xs uppercase tracking-widest text-[#42BFFF]">
              Developer Experience
            </div>
            <h2 className="mt-2 font-[family-name:var(--font-space)] text-3xl font-semibold tracking-tight text-white">
              Typed SDKs &amp; MCP out of the box
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-[#9EB0C7]">
              Connect IDE agents via MCP STDIO or Streamable HTTP, or automate
              UPBI planning and PORI operations directly from Python and
              TypeScript.
            </p>
            <ul className="mt-6 space-y-3 text-sm text-[#E5EDF7]">
              <li className="flex items-center gap-2.5">
                <ShieldCheck className="h-4 w-4 text-[#42BFFF]" />
                Single-use, parameter-bound write approvals on consequential MCP tools
              </li>
              <li className="flex items-center gap-2.5">
                <Lock className="h-4 w-4 text-[#42BFFF]" />
                Workspace-scoped RBAC &amp; tenant isolation across REST, MCP, and PORI
              </li>
              <li className="flex items-center gap-2.5">
                <GitBranch className="h-4 w-4 text-[#42BFFF]" />
                Immutable SHA-256 approved baselines &amp; hash-chained AuditEvents
              </li>
            </ul>
            <div className="mt-7 flex flex-wrap gap-3">
              <Link
                href="/developers"
                className="inline-flex items-center gap-2 rounded-md bg-[#286FE8] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1E5CD0]"
              >
                Developer Portal
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
              <Link
                href="/security"
                className="inline-flex items-center gap-2 rounded-md border border-white/15 bg-[#10151D] px-4 py-2 text-xs font-medium text-[#E5EDF7] hover:border-[#42BFFF]/45"
              >
                Security Architecture
              </Link>
            </div>
          </div>

          <div className="space-y-4">
            <CodeBlock
              title="Python SDK (openrift 0.1.0)"
              language="python"
              code={`from openrift import OpenRiftClient

with OpenRiftClient(base_url="http://127.0.0.1:8000", token=token) as client:
    project = client.create_project(
        workspace_id,
        name="Telemetry Gateway",
        mode="new",
        domain_family="software_cloud",
    )
    assessment = client.assess_project(workspace_id, project.id)`}
            />
            <CodeBlock
              title="TypeScript SDK (@openrift/sdk 0.1.0)"
              language="typescript"
              code={`import { OpenRiftClient } from "@openrift/sdk";

const client = new OpenRiftClient({
  baseUrl: "http://127.0.0.1:8000",
  token,
});
const { items } = await client.listProjects(workspaceId);`}
            />
          </div>
        </div>
      </section>
    </div>
  );
}
