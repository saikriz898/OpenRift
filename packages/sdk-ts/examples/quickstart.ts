import { OpenRiftClient } from "../dist/index.js";

async function main(): Promise<void> {
  const client = new OpenRiftClient({
    baseUrl: process.env.OPENRIFT_BASE_URL ?? "http://127.0.0.1:8000",
    token: process.env.OPENRIFT_TOKEN,
  });
  const health = await client.healthz();
  console.log("Service:", health.service, health.status);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
