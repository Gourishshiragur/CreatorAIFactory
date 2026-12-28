export type TabId =
  | 'overview'
  | 'create_tech'
  | 'create_other'
  | 'discovery'
  | 'music_intel'
  | 'channels'
  | 'production'
  | 'stories'
  | 'kids_songs'
  | 'animation'
  | 'audio'
  | 'academy'
  | 'publishing'
  | 'analytics'
  | 'agents'
  | 'scheduler'
  | 'providers'
  | 'resources'
  | 'library'
  | 'settings';

export interface OverviewData {
  workspace: {
    id: string;
    name: string;
    monetized_channel: boolean;
    auto_publish_enabled: boolean;
    daily_publish_limit: number;
    default_language: string;
  };
  zero_budget_mode: boolean;
  kpis: Record<string, number | null>;
  resources: {
    os: string;
    cpu_count: number;
    total_ram_mb: number;
    free_ram_mb: number;
    used_ram_pct: number;
    disk_d_free_gb: number;
    disk_d_total_gb: number;
    disk_c_free_gb: number;
    ffmpeg_available: boolean;
    ffprobe_available: boolean;
    blender_available: boolean;
    gpu_summary: string;
    has_cuda: boolean;
  };
  recent_projects: Project[];
  daily_recommendations: { id: string; title: string; category: string; opportunity_score: number; source: string; status: string }[];
  recent_executions: { id: string; agent_name: string; status: string; execution_mode: string; provider_used: string; duration_ms: number; started_at: string }[];
}

export interface Project {
  id: string;
  title: string;
  topic: string;
  category: string;
  language: string;
  format_profile: string;
  aspect_ratio: string;
  resolution: string;
  duration_target_sec: number;
  animation_mode: string;
  visual_style: string;
  status: string;
  final_video_url: string;
  thumbnail_url: string;
  qa_score: number | null;
  qa_passed: boolean | null;
  created_at: string;
}

export interface AgentInfo {
  number: number;
  key: string;
  name: string;
  group: string;
  responsibility: string;
  tools: string[];
  executions_count: number;
  last_status: string;
  last_mode: string;
  last_provider: string;
  last_duration_ms: number;
  last_error: string;
}

export interface JobInfo {
  id: string;
  project_id: string | null;
  job_type: string;
  priority: number;
  status: string;
  progress_pct: number;
  current_stage: string;
  error_message: string;
  waiting_reason: string;
  blocked_provider: string;
  attempts: number;
  max_attempts: number;
  created_at: string;
}

export interface ProviderInfo {
  provider_id: string;
  name: string;
  capability: string;
  tier: string;
  requires_billing: boolean;
  requires_approval: boolean;
  commercial_safe: boolean;
  enabled: boolean;
  status: string;
  daily_limit_requests: number | null;
  notes: string;
  unavailable_reason: string;
  official_docs: string;
}

export interface AssetInfo {
  id: string;
  project_id: string | null;
  asset_type: string;
  title: string;
  url: string;
  mime_type: string;
  size_bytes: number;
  duration_sec: number;
  width: number;
  height: number;
  provider: string;
  license_type: string;
  commercial_safe: boolean;
  created_at: string;
}

export interface CategoryInfo {
  id: string;
  name: string;
  group: string;
  default_animation: string;
  tone: string;
  palette: string[];
}
