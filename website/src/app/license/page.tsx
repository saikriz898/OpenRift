import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "License",
  description: "OpenRift Apache-2.0 open-source license and attribution notices.",
};

export default function LicensePage() {
  return (
    <div className="mx-auto max-w-4xl px-4 py-16 sm:px-6 lg:px-8">
      <div className="font-[family-name:var(--font-mono)] text-xs uppercase tracking-widest text-[#42BFFF]">
        Open Source Licensing
      </div>
      <h1 className="mt-2 font-[family-name:var(--font-space)] text-4xl font-semibold tracking-tight text-white">
        Apache License 2.0
      </h1>
      <p className="mt-4 text-base leading-relaxed text-[#9EB0C7]">
        Original OpenRift source code, backend services, MCP server, and
        official Python/TypeScript SDKs are licensed under the Apache License,
        Version 2.0.
      </p>

      <div className="mt-8 rift-panel rounded-xl p-6 space-y-4 text-sm text-[#9EB0C7]">
        <p>
          Full license text is maintained in the repository root{" "}
          <code className="font-[family-name:var(--font-mono)] text-[#E5EDF7]">
            LICENSE
          </code>{" "}
          file, with upstream &amp; third-party notices tracked in{" "}
          <code className="font-[family-name:var(--font-mono)] text-[#E5EDF7]">
            NOTICE
          </code>
          .
        </p>
        <p>
          CI enforces dependency license compliance checks on every commit,
          including exclusion of incompatible copyleft binaries from core
          distribution.
        </p>
      </div>
    </div>
  );
}
