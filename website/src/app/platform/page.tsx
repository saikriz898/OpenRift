import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight, Cpu, Database, Shield, Workflow } from "lucide-react";

export const metadata: Metadata = {
  title: "Platform",
  description:
    "OpenRift V1.0 modular monolith architecture: UPBI, 12-Agent Ecosystem, Relational Knowledge Graph, EGM, MCP, and PORI.",
};

const SUBSYSTEMS = [
  {
    icon: Workflow,
    title: "Modular FastAPI Core",
    detail:
      "Python 3.12+ modular FastAPI monolith with Pydantic v2 validation, OpenTelemetry instrumentation, correlation IDs, and deterministic error envelopes.",
  },
  {
    icon: Database,
    title: "Hybrid Local-First & Hosted Storage",
    detail:
      "SQLAlchemy 2.x + Alembic supporting local-first SQLite out of the box and PostgreSQL for hosted multi-tenant deployments, including a relational Knowledge Graph without an extra graph DB.",
  },
  {
    icon: Cpu,
    title: "12-Agent Lean V1.0 Ecosystem",
    detail:
      "2 Orchestrators, 6 Specialists, 2 Reviewers, and 2 Verifiers governed by a 29-field AgentSpec, 9-state lifecycle, and 5-gate evaluation harness.",
  },
  {
    icon: Shield,
    title: "Independent PORI Control Plane",
    detail:
      "Durable database-backed job queue, worker heartbeats, lease expiry recovery, circuit breakers, DLQ replay, and L1/L2/L3 approval-gated recovery.",
  },
];

export default function PlatformPage() {
  return (
    <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
      <div className="max-w-3xl">
        <div className="font-[family-name:var(--font-mono)] text-xs uppercase tracking-widest text-[#42BFFF]">
          Platform Architecture
        </div>
        <h1 className="mt-2 font-[family-name:var(--font-space)] text-4xl font-semibold tracking-tight text-white">
          Engineered for traceability, least privilege, and operational survival
        </h1>
        <p className="mt-4 text-base leading-relaxed text-[#9EB0C7]">
          OpenRift separates planning intelligence (UPBI), engineering
          intelligence (PIA, SEI, AEI, SDI, EBG), curated memory (EGM), and
          production recovery (PORI) behind strict workspace-scoped RBAC.
        </p>
      </div>

      <div className="mt-12 grid gap-6 md:grid-cols-2">
        {SUBSYSTEMS.map((item) => {
          const Icon = item.icon;
          return (
            <div key={item.title} className="rift-panel rounded-xl p-6">
              <div className="inline-flex h-10 w-10 items-center justify-center rounded-lg border border-[#42BFFF]/25 bg-[#0B1424] text-[#42BFFF]">
                <Icon className="h-5 w-5" />
              </div>
              <h2 className="mt-4 font-[family-name:var(--font-space)] text-xl font-semibold text-white">
                {item.title}
              </h2>
              <p className="mt-2 text-sm leading-relaxed text-[#9EB0C7]">
                {item.detail}
              </p>
            </div>
          );
        })}
      </div>

      <div className="mt-12 rift-panel rounded-xl p-6 sm:p-8">
        <h2 className="font-[family-name:var(--font-space)] text-2xl font-semibold text-white">
          Canonical Lifecycle
        </h2>
        <p className="mt-2 text-sm text-[#9EB0C7]">
          Understand → Assess → Plan → Architect → Build → Test → Deliver →
          Operate → Monitor → Diagnose → Recover → Improve
        </p>
        <div className="mt-6 flex flex-wrap gap-3">
          <Link
            href="/workflows"
            className="inline-flex items-center gap-2 rounded-md bg-[#286FE8] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1E5CD0]"
          >
            Inspect UPBI Workflows
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
          <Link
            href="/docs/pori"
            className="inline-flex items-center gap-2 rounded-md border border-white/15 bg-[#10151D] px-4 py-2 text-xs font-medium text-[#E5EDF7] hover:border-[#42BFFF]/45"
          >
            Read PORI Architecture
          </Link>
        </div>
      </div>
    </div>
  );
}
