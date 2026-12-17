import type { Metadata } from "next";
import Link from "next/link";
import { CodeBlock } from "@/components/CodeBlock";

export const metadata: Metadata = {
  title: "PORI Operations Guide",
  description:
    "Production Operations & Recovery Intelligence (PORI) durable worker, incident lifecycle, and L1/L2/L3 approval policy.",
};

export default function DocsPoriPage() {
  return (
    <div className="mx-auto max-w-4xl px-4 py-16 sm:px-6 lg:px-8">
      <Link
        href="/docs"
        className="font-[family-name:var(--font-mono)] text-xs text-[#42BFFF] hover:underline"
      >
        ← Back to Docs
      </Link>
      <h1 className="mt-4 font-[family-name:var(--font-space)] text-3xl font-semibold text-white">
        PORI Operations &amp; Recovery Intelligence
      </h1>
      <p className="mt-3 text-sm leading-relaxed text-[#9EB0C7]">
        PORI runs independently of the applications it monitors via a standalone
        worker runtime, backed by a durable database job queue with lease
        recovery, bounded exponential backoff, circuit breakers, and dead-letter
        replay.
      </p>

      <div className="mt-8 space-y-6">
        <CodeBlock
          title="PORI Independent Worker Guarantees"
          language="text"
          code={`Isolation      -> Separate worker process; monitored app outages do not stop triage
Durability     -> Database-backed job leases, heartbeats, and crash recovery
Resilience     -> Bounded exponential backoff, jitter, circuit breakers, and DLQ`}
        />
        <div className="rift-panel rounded-xl p-6 space-y-3 text-sm text-[#9EB0C7]">
          <h2 className="font-[family-name:var(--font-space)] text-lg font-semibold text-white">
            L1 / L2 / L3 Authorization Tiers
          </h2>
          <ul className="list-disc space-y-1.5 pl-5">
            <li>
              <strong className="text-white">L1 (Safe Automated):</strong>{" "}
              Pre-approved, low-risk, bounded actions with explicit verification
              criteria.
            </li>
            <li>
              <strong className="text-white">L2 (Approval-Required):</strong>{" "}
              Service restarts or configuration changes requiring single-use,
              time-limited principal + digest-bound approval.
            </li>
            <li>
              <strong className="text-white">L3 (Owner-Only Critical):</strong>{" "}
              Production rollbacks or high-impact actions requiring explicit
              project-owner authorization.
            </li>
          </ul>
        </div>
      </div>
    </div>
  );
}
