import type { Metadata } from "next";
import Link from "next/link";
import { ArrowRight } from "lucide-react";

export const metadata: Metadata = {
  title: "Workflows",
  description:
    "The four OpenRift UPBI planning modes: New Project, Existing Project, Project Upgrade, and Failed Project Recovery.",
};

const WORKFLOWS = [
  {
    id: "new",
    name: "New Project",
    summary:
      "Transforms initial goals and constraints into structured requirements, domain-appropriate milestones, and a SHA-256 digest-bound approved baseline.",
    guarantees: [
      "No invented requirements — explicit unknowns & assumptions separation",
      "Cycle-checked task dependency graphs",
      "Mandatory human expert gates for specialist hardware/medical/safety domains",
    ],
  },
  {
    id: "existing",
    name: "Existing Project",
    summary:
      "Audits in-flight repositories and systems, anchoring every finding to verifiable source evidence before proposing changes.",
    guarantees: [
      "Epistemic status tags on every assessment item",
      "Knowledge Graph linkage across components, risks, and standards",
      "Zero silent modification of existing approved baselines",
    ],
  },
  {
    id: "upgrade",
    name: "Project Upgrade",
    summary:
      "Models architectural migrations, dependency upgrades, and platform transitions with versioned plan revisions and impact analysis.",
    guarantees: [
      "Deterministic SHA-256 content digests per revision",
      "Preserved historical approved baselines for rollback & audit",
      "SEI & AEI impact workflows integrated prior to execution",
    ],
  },
  {
    id: "recovery",
    name: "Failed Project Recovery",
    summary:
      "Stabilizes stalled, degraded, or failed initiatives under incomplete evidence, pairing UPBI triage with PORI operational recovery.",
    guarantees: [
      "Explicit insufficient-evidence warnings rather than guesswork",
      "Prioritized risk register and stabilization milestones",
      "Approval-gated L1/L2/L3 execution for live infrastructure recovery",
    ],
  },
];

export default function WorkflowsPage() {
  return (
    <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
      <div className="max-w-3xl">
        <div className="font-[family-name:var(--font-mono)] text-xs uppercase tracking-widest text-[#42BFFF]">
          UPBI Workflows
        </div>
        <h1 className="mt-2 font-[family-name:var(--font-space)] text-4xl font-semibold tracking-tight text-white">
          Four project modes built on epistemic rigor
        </h1>
        <p className="mt-4 text-base leading-relaxed text-[#9EB0C7]">
          OpenRift never forces non-software projects into a generic software
          template. Every mode adapts to the target domain playbook while
          preserving immutable baselines.
        </p>
      </div>

      <div className="mt-12 grid gap-6 lg:grid-cols-2">
        {WORKFLOWS.map((wf, idx) => (
          <div key={wf.id} className="rift-panel rounded-xl p-6">
            <div className="font-[family-name:var(--font-mono)] text-xs text-[#42BFFF]">
              0{idx + 1} · MODE={wf.id.toUpperCase()}
            </div>
            <h2 className="mt-2 font-[family-name:var(--font-space)] text-2xl font-semibold text-white">
              {wf.name}
            </h2>
            <p className="mt-2 text-sm leading-relaxed text-[#9EB0C7]">
              {wf.summary}
            </p>
            <ul className="mt-5 space-y-2 border-t border-white/[0.06] pt-4 text-xs text-[#E5EDF7]">
              {wf.guarantees.map((g) => (
                <li key={g} className="flex items-start gap-2">
                  <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-[#42BFFF]" />
                  <span>{g}</span>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>

      <div className="mt-10">
        <Link
          href="/solutions"
          className="inline-flex items-center gap-2 text-sm font-medium text-[#42BFFF] hover:underline"
        >
          See supported engineering domain playbooks
          <ArrowRight className="h-4 w-4" />
        </Link>
      </div>
    </div>
  );
}
