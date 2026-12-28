const BASE = '/api';

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text();
    const err = new Error(text || `HTTP ${res.status}`) as Error & { status?: number };
    err.status = res.status;
    throw err;
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => req<any>('/health'),
  overview: () => req<any>('/overview'),
  catalog: () => req<any>('/catalog'),
  resources: () => req<any>('/resources'),
  providers: () => req<any>('/providers'),
  providerMatrix: () => req<any>('/providers/matrix'),
  evaluateProviders: () => req<any>('/providers/evaluate', { method: 'POST' }),
  cleanupTmp: () => req<any>('/providers/cleanup-tmp', { method: 'POST' }),
  providerUsage: () => req<any>('/providers/usage'),
  tools: () => req<any>('/tools'),
  testTool: (toolId: string) => req<any>(`/tools/${toolId}/test`, { method: 'POST' }),
  toggleTool: (toolId: string, enabled: boolean) => req<any>(`/tools/${toolId}/toggle`, { method: 'POST', body: JSON.stringify({ enabled }) }),
  providerCredentials: () => req<any>('/providers/credentials'),
  saveProviderCredential: (body: { provider_id: string; values?: Record<string, string>; enabled?: boolean }) =>
    req<any>('/providers/credentials', { method: 'POST', body: JSON.stringify(body) }),
  revokeProviderCredential: (providerId: string) =>
    req<any>(`/providers/credentials/${providerId}`, { method: 'DELETE' }),
  testProviderCredential: (providerId: string) =>
    req<any>(`/providers/credentials/${providerId}/test`, { method: 'POST' }),
  cloudVideoCandidates: () => req<any>('/providers/cloud-video'),
  testCloudVideoEndpoint: (endpoint_url: string) => req<any>('/providers/cloud-video/test-endpoint', { method: 'POST', body: JSON.stringify({ endpoint_url }) }),
  exportCloudVideoPromptPack: (body: any = {}) => req<any>('/providers/cloud-video/prompt-pack', { method: 'POST', body: JSON.stringify(body) }),
  uploadReferenceImage: async (file: File) => {
    const fd = new FormData();
    fd.append('file', file);
    const res = await fetch(`${BASE}/projects/upload-reference`, { method: 'POST', body: fd });
    if (!res.ok) throw new Error(await res.text());
    return res.json() as Promise<{ ok: boolean; filename: string; server_path: string; size_bytes: number }>;
  },
  updateWorkspace: (body: any) => req<any>('/workspace', { method: 'PATCH', body: JSON.stringify(body) }),

  agents: () => req<any>('/agents'),
  agentExecutions: () => req<any>('/agents/executions?limit=40'),
  runAgent: (key: string, payload: any = {}) => req<any>(`/agents/${key}/run`, { method: 'POST', body: JSON.stringify(payload) }),

  trends: () => req<any>('/trends'),
  discoverTrends: (body: any) => req<any>('/trends/discover', { method: 'POST', body: JSON.stringify(body) }),
  promoteIdea: (id: string) => req<any>(`/trends/${id}/promote`, { method: 'POST' }),

  projects: () => req<any>('/projects'),
  projectDetail: (id: string) => req<any>(`/projects/${id}`),
  createProject: (body: any) => req<any>('/projects', { method: 'POST', body: JSON.stringify(body) }),
  produceProject: (id: string) => req<any>(`/projects/${id}/produce`, { method: 'POST' }),

  characters: () => req<any>('/characters'),
  animationStatus: (refresh = false) => req<any>(refresh ? '/animation/status?refresh=true' : '/animation/status'),
  planDuration3d: (body: any) => req<any>('/animation/plan-duration', { method: 'POST', body: JSON.stringify(body) }),
  previewStoryboard3d: (body: any) => req<any>('/animation/storyboard-3d', { method: 'POST', body: JSON.stringify(body) }),
  start3dJob: (body: any) => req<any>('/animation/jobs-3d', { method: 'POST', body: JSON.stringify(body) }),
  get3dJob: (jobId: string) => req<any>(`/animation/jobs-3d/${jobId}`),
  cancel3dJob: (jobId: string) => req<any>(`/animation/jobs-3d/${jobId}/cancel`, { method: 'POST' }),
  resume3dJob: (jobId: string) => req<any>(`/animation/jobs-3d/${jobId}/resume`, { method: 'POST' }),
  render2d: (body: any) => req<any>('/animation/render-2d', { method: 'POST', body: JSON.stringify(body) }),
  render3d: (body: any) => req<any>('/animation/render-3d', { method: 'POST', body: JSON.stringify(body) }),

  voices: () => req<any>('/audio/voices'),
  tts: (body: any) => req<any>('/audio/tts', { method: 'POST', body: JSON.stringify(body) }),
  music: (body: any) => req<any>('/audio/music', { method: 'POST', body: JSON.stringify(body) }),
  sfx: (body: any) => req<any>('/audio/sfx', { method: 'POST', body: JSON.stringify(body) }),

  jobs: () => req<any>('/jobs'),
  createJob: (body: any) => req<any>('/jobs', { method: 'POST', body: JSON.stringify(body) }),
  retryJob: (id: string) => req<any>(`/jobs/${id}/retry`, { method: 'POST' }),
  cancelJob: (id: string) => req<any>(`/jobs/${id}/cancel`, { method: 'POST' }),
  runJobNow: (id: string) => req<any>(`/jobs/${id}/run-now`, { method: 'POST' }),

  repos: () => req<any>('/academy/repos'),
  syncRepo: (id: string) => req<any>(`/academy/repos/${id}/sync`, { method: 'POST' }),
  syncAllRepos: () => req<any>('/academy/repos/sync-all', { method: 'POST' }),
  courses: () => req<any>('/academy/courses'),
  buildCourse: (repoId: string) => req<any>(`/academy/repos/${repoId}/build-course`, { method: 'POST' }),
  produceLessonVideo: (lessonId: string) => req<any>(`/academy/lessons/${lessonId}/produce-video`, { method: 'POST' }),

  publishing: () => req<any>('/publishing'),
  youtubeAuthUrl: () => req<any>('/publishing/youtube/auth-url'),
  approvePublish: (id: string, body: any) => req<any>(`/publishing/${id}/approve`, { method: 'POST', body: JSON.stringify(body) }),
  uploadYouTube: (id: string) => req<any>(`/publishing/${id}/upload-youtube`, { method: 'POST' }),
  stageInstagram: (projectId: string) => req<any>(`/publishing/projects/${projectId}/stage-instagram`, { method: 'POST' }),

  analytics: () => req<any>('/analytics'),
  syncAnalytics: () => req<any>('/analytics/sync', { method: 'POST' }),

  assets: (type?: string, role?: string) => {
    const qs = new URLSearchParams();
    if (type) qs.set('asset_type', type);
    if (role) qs.set('asset_role', role);
    const s = qs.toString();
    return req<any>(s ? `/assets?${s}` : '/assets');
  },
  auditLogs: () => req<any>('/audit-logs'),

  channels: () => req<any>('/channels'),
  updateChannel: (key: string, body: any) => req<any>(`/channels/${key}`, { method: 'PATCH', body: JSON.stringify(body) }),
  regenerateBranding: (key: string) => req<any>(`/channels/${key}/regenerate-branding`, { method: 'POST' }),

  songs: () => req<any>('/songs'),
  svsOptions: () => req<any>('/songs/svs-options'),
  composeSong: (body: any) => req<any>('/songs/compose', { method: 'POST', body: JSON.stringify(body) }),
  verifyVocal: (songId: string, audioPath: string) => req<any>(`/songs/${songId}/verify-vocal`, { method: 'POST', body: JSON.stringify({ audio_path: audioPath }) }),
  systemStatus: () => req<any>('/system/status'),
  runDailyTrends: () => req<any>('/trends/run-daily', { method: 'POST' }),

  musicIntel: () => req<any>('/music-intelligence'),
  scanMusicIntel: (body: any) => req<any>('/music-intelligence/scan', { method: 'POST', body: JSON.stringify(body) }),
};
