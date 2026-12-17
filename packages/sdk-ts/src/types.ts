export interface HealthStatus {
  status: string;
  service: string;
  version: string;
}

export interface Workspace {
  id: string;
  slug: string;
  name: string;
  role: string;
  is_local_default: boolean;
}

export interface Project {
  id: string;
  workspace_id: string;
  slug: string;
  name: string;
  mode: string;
  primary_domain: string;
  playbook_id: string;
  status: string;
  created_at: string;
}

export interface PlanDetail {
  id: string;
  project_id: string;
  version_number: number;
  status: string;
  is_immutable: boolean;
  content_digest: string;
  architecture_summary: string;
  test_strategy: string[];
  uncertainty_notes: string[];
  requirements: Array<Record<string, string>>;
  milestones: Array<Record<string, unknown>>;
  tasks: Array<Record<string, unknown>>;
  risks: Array<Record<string, string>>;
}
