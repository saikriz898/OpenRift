import type { Metadata } from "next";
import Link from "next/link";
import { CodeBlock } from "@/components/CodeBlock";

export const metadata: Metadata = {
  title: "SDK Downloads",
  description:
    "Official OpenRift V1.0 Python (openrift) and TypeScript (@openrift/sdk) packages, versions, compatibility, and install commands.",
};

const PACKAGES = [
  {
    name: "openrift",
    ecosystem: "Python SDK",
    version: "0.1.0",
    license: "Apache-2.0",
    runtime: "Python >= 3.12 (httpx >= 0.27.0, pydantic >= 2.9.0)",
    sourcePath: "packages/sdk-python",
    installCmd: "pip install -e ./packages/sdk-python",
    notes:
      "Typed synchronous OpenRiftClient with authentication, workspace, UPBI project/assessment/plan operations, intelligence queries, pagination, and typed exceptions.",
  },
  {
    name: "@openrift/sdk",
    ecosystem: "TypeScript / ESM SDK",
    version: "0.1.0",
    license: "Apache-2.0",
    runtime: "Node.js 20+ / TypeScript ^5.7.0 (ESM + .d.ts)",
    sourcePath: "packages/sdk-ts",
    installCmd: "npm install ./packages/sdk-ts",
    notes:
      "Zero-runtime-dependency Fetch-based typed client with full TypeScript declarations, pagination helpers, and structured OpenRiftApiError handling.",
  },
];

export default function DownloadsPage() {
  return (
    <div className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
      <div className="max-w-3xl">
        <div className="font-[family-name:var(--font-mono)] text-xs uppercase tracking-widest text-[#42BFFF]">
          Official SDKs &amp; Artifacts
        </div>
        <h1 className="mt-2 font-[family-name:var(--font-space)] text-4xl font-semibold tracking-tight text-white">
          Verified SDK Packages
        </h1>
        <p className="mt-4 text-base leading-relaxed text-[#9EB0C7]">
          Both official SDKs are built and tested directly inside the OpenRift
          monorepo. Install directly from the repository source until public
          registry publishing is authorized in Phase 12.
        </p>
      </div>

      <div className="mt-10 grid gap-6 lg:grid-cols-2">
        {PACKAGES.map((pkg) => (
          <div key={pkg.name} className="rift-panel rounded-xl p-6">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <div className="font-[family-name:var(--font-mono)] text-xs text-[#42BFFF]">
                  {pkg.ecosystem}
                </div>
                <h2 className="mt-1 font-[family-name:var(--font-space)] text-2xl font-semibold text-white">
                  {pkg.name}
                </h2>
              </div>
              <div className="flex items-center gap-2 font-[family-name:var(--font-mono)] text-xs">
                <span className="rounded border border-[#42BFFF]/30 bg-[#0B1424] px-2.5 py-1 text-[#42BFFF]">
                  v{pkg.version}
                </span>
                <span className="rounded border border-white/10 bg-[#10151D] px-2.5 py-1 text-[#9EB0C7]">
                  {pkg.license}
                </span>
              </div>
            </div>

            <p className="mt-4 text-sm leading-relaxed text-[#9EB0C7]">
              {pkg.notes}
            </p>

            <dl className="mt-5 space-y-2 border-t border-white/[0.06] pt-4 text-xs">
              <div className="flex justify-between gap-4">
                <dt className="text-[#7E91AA]">Compatibility</dt>
                <dd className="font-[family-name:var(--font-mono)] text-right text-[#E5EDF7]">
                  {pkg.runtime}
                </dd>
              </div>
              <div className="flex justify-between gap-4">
                <dt className="text-[#7E91AA]">Repository Source</dt>
                <dd className="font-[family-name:var(--font-mono)] text-right text-[#42BFFF]">
                  {pkg.sourcePath}
                </dd>
              </div>
            </dl>

            <div className="mt-5">
              <CodeBlock
                title="Local Repository Install"
                language="bash"
                code={pkg.installCmd}
              />
            </div>
          </div>
        ))}
      </div>

      <div className="mt-10 flex flex-wrap gap-4">
        <Link
          href="/docs/api-sdk"
          className="rounded-md bg-[#286FE8] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1E5CD0]"
        >
          Read SDK Usage Guide
        </Link>
        <Link
          href="/license"
          className="rounded-md border border-white/15 bg-[#10151D] px-4 py-2 text-xs font-medium text-[#E5EDF7] hover:border-[#42BFFF]/45"
        >
          View License &amp; Attribution
        </Link>
      </div>
    </div>
  );
}
