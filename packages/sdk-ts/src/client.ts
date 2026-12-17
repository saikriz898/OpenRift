import { OpenRiftApiError } from "./errors.js";
import type { HealthStatus, PlanDetail, Project, Workspace } from "./types.js";

export interface OpenRiftClientOptions {
  baseUrl?: string;
  token?: string;
  fetchImpl?: typeof fetch;
}

export class OpenRiftClient {
  private readonly baseUrl: string;
  private readonly token?: string;
  private readonly fetchImpl: typeof fetch;

  constructor(options: OpenRiftClientOptions = {}) {
    this.baseUrl = (options.baseUrl ?? "http://127.0.0.1:8000").replace(/\/$/, "");
    this.token = options.token;
    this.fetchImpl = options.fetchImpl ?? fetch;
  }

  private async request<T>(method: string, path: string, body?: unknown): Promise<T> {
    const headers: Record<string, string> = { Accept: "application/json" };
    if (this.token) {
      headers["Authorization"] = `Bearer ${this.token}`;
    }
    if (body !== undefined) {
      headers["Content-Type"] = "application/json";
    }
    const resp = await this.fetchImpl(`${this.baseUrl}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
    if (!resp.ok) {
      let code = `http_${resp.status}`;
      let message = await resp.text();
      try {
        const parsed = JSON.parse(message) as { error?: { code?: string; message?: string } };
        if (parsed.error) {
          code = parsed.error.code ?? code;
          message = parsed.error.message ?? message;
        }
      } catch {
        // keep raw text
      }
      throw new OpenRiftApiError(resp.status, code, message);
    }
    if (resp.status === 204) {
      return undefined as T;
    }
    return (await resp.json()) as T;
  }

  healthz(): Promise<HealthStatus> {
    return this.request<HealthStatus>("GET", "/healthz");
  }

  listWorkspaces(): Promise<Workspace[]> {
    return this.request<Workspace[]>("GET", "/api/v1/workspaces");
  }

  createProject(
    workspaceId: string,
    input: { slug: string; name: string; mode: string; primary_domain: string; summary: string },
  ): Promise<Project> {
    return this.request<Project>("POST", `/api/v1/workspaces/${workspaceId}/projects`, input);
  }

  listProjects(
    workspaceId: string,
    options: { limit?: number; offset?: number; mode?: string } = {},
  ): Promise<Project[]> {
    const params = new URLSearchParams();
    params.set("limit", String(options.limit ?? 20));
    params.set("offset", String(options.offset ?? 0));
    if (options.mode) {
      params.set("mode", options.mode);
    }
    return this.request<Project[]>(
      "GET",
      `/api/v1/workspaces/${workspaceId}/projects?${params.toString()}`,
    );
  }

  generatePlan(workspaceId: string, projectId: string): Promise<PlanDetail> {
    return this.request<PlanDetail>(
      "POST",
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/plans`,
      {},
    );
  }

  approvePlan(
    workspaceId: string,
    projectId: string,
    revisionId: string,
    input: { content_digest: string; approval_note?: string },
  ): Promise<PlanDetail> {
    return this.request<PlanDetail>(
      "POST",
      `/api/v1/workspaces/${workspaceId}/projects/${projectId}/plans/${revisionId}/approve`,
      input,
    );
  }

  analyzeProject(
    workspaceId: string,
    projectId: string,
    input: { proposed_change?: string } = {},
  ): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(
      "POST",
      `/api/v1/workspaces/${workspaceId}/intelligence/projects/${projectId}/analyze`,
      input,
    );
  }

  listAgents(workspaceId: string, category?: string): Promise<Array<Record<string, unknown>>> {
    const qs = category ? `?category=${encodeURIComponent(category)}` : "";
    return this.request<Array<Record<string, unknown>>>(
      "GET",
      `/api/v1/workspaces/${workspaceId}/intelligence/agents${qs}`,
    );
  }

  listMemory(
    workspaceId: string,
    projectId: string,
    options: { limit?: number; offset?: number } = {},
  ): Promise<Array<Record<string, unknown>>> {
    const params = new URLSearchParams({
      limit: String(options.limit ?? 20),
      offset: String(options.offset ?? 0),
    });
    return this.request<Array<Record<string, unknown>>>(
      "GET",
      `/api/v1/workspaces/${workspaceId}/intelligence/projects/${projectId}/memory?${params.toString()}`,
    );
  }
}
