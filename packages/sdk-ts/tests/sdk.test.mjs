import assert from "node:assert/strict";
import test from "node:test";
import { OpenRiftApiError, OpenRiftClient } from "../dist/index.js";

test("OpenRiftClient lists projects with pagination and handles API error envelopes", async () => {
  const calls = [];
  const fakeFetch = async (url, init) => {
    calls.push({ url: String(url), init });
    if (String(url).includes("/projects")) {
      return new Response(
        JSON.stringify([
          {
            id: "p1",
            workspace_id: "w1",
            slug: "demo",
            name: "Demo",
            mode: "new",
            primary_domain: "software_saas",
            playbook_id: "pb-software-saas-v1",
            status: "intake",
            created_at: "2026-12-16T00:00:00Z",
          },
        ]),
        { status: 200, headers: { "Content-Type": "application/json" } },
      );
    }
    return new Response(
      JSON.stringify({ error: { code: "http_401", message: "Unauthorized" } }),
      { status: 401, headers: { "Content-Type": "application/json" } },
    );
  };

  const client = new OpenRiftClient({
    baseUrl: "http://127.0.0.1:8000",
    token: "or_tok_test",
    fetchImpl: fakeFetch,
  });

  const projects = await client.listProjects("w1", { limit: 5, offset: 10, mode: "new" });
  assert.equal(projects.length, 1);
  assert.equal(projects[0].slug, "demo");
  assert.match(calls[0].url, /limit=5&offset=10&mode=new/);

  await assert.rejects(
    () => client.healthz(),
    (err) => err instanceof OpenRiftApiError && err.statusCode === 401 && err.code === "http_401",
  );
});
