import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "Solutions",
  description:
    "Adaptive DomainPlaybooks across software, AI/ML, data engineering, hardware/IoT, and research & business systems.",
};

const PLAYBOOKS = [
  {
    family: "software_cloud",
    title: "Software, Web & Cloud Systems",
    domains: "Backend, Frontend, APIs, DevOps, SRE, Cybersecurity",
    notes:
      "Covers service boundaries, CI/CD gates, OWASP threat modeling, and observability contracts.",
  },
  {
    family: "ai_ml",
    title: "AI, ML & Agentic Systems",
    domains: "AI Engineering, Machine Learning, Deep Learning, Eval Harnesses",
    notes:
      "Integrates 5-gate evaluation, prompt-injection boundaries, model provenance, and cost/token budgets.",
  },
  {
    family: "data_platform",
    title: "Data Engineering & Analytics",
    domains: "Pipelines, Warehouses, Data Science, Governance",
    notes:
      "Focuses on schema contracts, lineage, retention rules, and reproducible validation checks.",
  },
  {
    family: "hardware_iot_robotics",
    title: "Hardware, Embedded, IoT & Robotics",
    domains: "Embedded Systems, IoT, Robotics, Electrical & Mechanical",
    notes:
      "Enforces mandatory human expert review gates, physical safety constraints, and BOM/firmware traceability.",
  },
  {
    family: "research_business",
    title: "Research, Scientific & Business Operations",
    domains: "Scientific Computing, Product & Process Engineering",
    notes:
      "Separates experimental hypotheses from verified findings and models operational dependencies cleanly.",
  },
];

export default function SolutionsPage() {
  return (
    <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
      <div className="max-w-3xl">
        <div className="font-[family-name:var(--font-mono)] text-xs uppercase tracking-widest text-[#42BFFF]">
          Multi-Discipline Playbooks
        </div>
        <h1 className="mt-2 font-[family-name:var(--font-space)] text-4xl font-semibold tracking-tight text-white">
          Built for every engineering discipline
        </h1>
        <p className="mt-4 text-base leading-relaxed text-[#9EB0C7]">
          OpenRift maps projects across 5 adaptive DomainPlaybook families so
          hardware, AI, data, and research initiatives receive domain-accurate
          milestones, risks, and human expert gates.
        </p>
      </div>

      <div className="mt-12 space-y-4">
        {PLAYBOOKS.map((pb) => (
          <div key={pb.family} className="rift-panel rounded-xl p-6">
            <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-center">
              <h2 className="font-[family-name:var(--font-space)] text-xl font-semibold text-white">
                {pb.title}
              </h2>
              <span className="w-fit rounded border border-[#42BFFF]/25 bg-[#0B1424] px-2.5 py-1 font-[family-name:var(--font-mono)] text-xs text-[#42BFFF]">
                {pb.family}
              </span>
            </div>
            <div className="mt-2 font-[family-name:var(--font-mono)] text-xs text-[#8A9BB3]">
              {pb.domains}
            </div>
            <p className="mt-3 text-sm leading-relaxed text-[#9EB0C7]">
              {pb.notes}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
