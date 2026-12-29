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
  hybridBenchmark: (runProbe = true) => req<any>(`/resources/hybrid-benchmark?run_probe=${runProbe}`),
  hybridStatus: (liveProbe = false) => req<any>(`/resources/hybrid-status?live_probe=${liveProbe}`),
  routeAnimation: (body: { category: string; duration_sec?: number; explicit_preference?: string; live_probe?: boolean }) =>
    req<any>('/resources/route-animation', { method: 'POST', body: JSON.stringify(body) }),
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

  projects: (includeArchived = false) => req<any>(includeArchived ? '/projects?include_archived=true' : '/projects'),
  projectDetail: (id: string) => req<any>(`/projects/${id}`),
  createProject: (body: any) => req<any>('/projects', { method: 'POST', body: JSON.stringify(body) }),
  produceProject: (id: string) => req<any>(`/projects/${id}/produce`, { method: 'POST' }),
  archiveProject: (id: string) => req<any>(`/projects/${id}/archive`, { method: 'POST' }),
  restoreProject: (id: string) => req<any>(`/projects/${id}/restore`, { method: 'POST' }),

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

  jobs: (includeCancelled = false) => req<any>(includeCancelled ? '/jobs?include_cancelled=true' : '/jobs'),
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
  academyOverview: () => req<any>('/academy/overview'),
  academyModules: (track?: string, search?: string) => {
    const qs = new URLSearchParams();
    if (track) qs.set('track', track);
    if (search) qs.set('search', search);
    const s = qs.toString();
    return req<any>(s ? `/academy/modules?${s}` : '/academy/modules');
  },
  academyIncidents: (domain?: string, search?: string) => {
    const qs = new URLSearchParams();
    if (domain) qs.set('domain', domain);
    if (search) qs.set('search', search);
    const s = qs.toString();
    return req<any>(s ? `/academy/incidents?${s}` : '/academy/incidents');
  },
  academyJournal: (search?: string) => req<any>(search ? `/academy/journal?search=${encodeURIComponent(search)}` : '/academy/journal'),
  captureAcademyJournal: () => req<any>('/academy/journal/capture', { method: 'POST' }),
  academyAdrs: () => req<any>('/academy/adrs'),
  academySource: (path = '') => req<any>(path ? `/academy/source-explorer?path=${encodeURIComponent(path)}` : '/academy/source-explorer'),
  saveAcademyProgress: (body: { item_type: string; item_id: string; completed?: boolean; saved?: boolean; notes?: string; assessment_score?: number }) =>
    req<any>('/academy/progress', { method: 'POST', body: JSON.stringify(body) }),
  academySimulations: () => req<any>('/academy/simulations'),
  submitAcademySimulation: (body: any) => req<any>('/academy/simulations/submit', { method: 'POST', body: JSON.stringify(body) }),
  academyDesignChallenges: () => req<any>('/academy/design-challenges'),
  submitAcademyDesignChallenge: (body: any) => req<any>('/academy/design-challenges/submit', { method: 'POST', body: JSON.stringify(body) }),
  academyCompetencies: () => req<any>('/academy/competencies'),
  academyRunSqlLab: (query: string, dataset = 'orders') => req<any>('/academy/labs/run-sql', { method: 'POST', body: JSON.stringify({ query, dataset }) }),
  academyLearningPath: () => req<any>('/academy/learning-path'),
  academyLabDatasets: () => req<any>('/academy/lab-datasets'),
  academyCaifLiveExplorer: () => req<any>('/academy/caif-live-explorer'),
  academyCaseStudies: () => req<any>('/academy/case-studies'),
  academyArchitectureCritique: (body: { design_text: string; tradeoffs_text?: string; case_key?: string }) =>
    req<any>('/academy/architecture-critique', { method: 'POST', body: JSON.stringify(body) }),
  academyMentorRoles: () => req<any>('/academy/mentor/roles'),
  academyAskMentor: (body: { role: string; question: string; context_topic?: string }) =>
    req<any>('/academy/mentor/ask', { method: 'POST', body: JSON.stringify(body) }),
  academyInterviews: () => req<any>('/academy/interviews'),
  academySubmitInterview: (body: { question_id: string; answer_text: string }) =>
    req<any>('/academy/interviews/submit', { method: 'POST', body: JSON.stringify(body) }),
  academyPortfolio: () => req<any>('/academy/portfolio'),
  academyProductionObservations: (status = '', limit = 30) => {
    const qs = new URLSearchParams();
    if (status) qs.set('status', status);
    qs.set('limit', String(limit));
    return req<any>(`/academy/production-observations?${qs.toString()}`);
  },
  academyProductionObservationDetail: (jobId: string) =>
    req<any>(`/academy/production-observations/${encodeURIComponent(jobId)}`),
  academyRealIncidents: (limit = 20) =>
    req<any>(`/academy/real-incidents?limit=${limit}`),
  academyWorkbenchJob: (jobId: string) =>
    req<any>(`/academy/workbench/job/${encodeURIComponent(jobId)}`),
  academyWorkbenchRunSql: (query: string) =>
    req<any>('/academy/workbench/run-sql', { method: 'POST', body: JSON.stringify({ query }) }),
  academyWorkbenchCreateReplay: (jobId: string, focusStage = '') =>
    req<any>('/academy/workbench/replays', { method: 'POST', body: JSON.stringify({ job_id: jobId, focus_stage: focusStage }) }),
  academyWorkbenchDiagnose: (replayId: string, diagnosisText: string, revealSolution = true) =>
    req<any>(`/academy/workbench/replays/${encodeURIComponent(replayId)}/diagnose`, {
      method: 'POST',
      body: JSON.stringify({ diagnosis_text: diagnosisText, reveal_solution: revealSolution }),
    }),
  academyWorkbenchExecuteReplay: (replayId: string, customCode: string, testCode: string) =>
    req<any>(`/academy/workbench/replays/${encodeURIComponent(replayId)}/execute`, {
      method: 'POST',
      body: JSON.stringify({ custom_code: customCode, test_code: testCode }),
    }),
  academyWorkbenchProposal: (replayId: string) =>
    req<any>(`/academy/workbench/replays/${encodeURIComponent(replayId)}/proposal`),
  academyEngineeringEvaluation: () =>
    req<any>('/academy/engineering-evaluation'),
  academyRunPythonLab: (code: string) => req<any>('/academy/labs/run-python', { method: 'POST', body: JSON.stringify({ code }) }),
  academySimulatePipeline: (sim_type: string) => req<any>('/academy/labs/simulate', { method: 'POST', body: JSON.stringify({ sim_type }) }),
  academyModuleLessons: (moduleNumber: number) => req<any>(`/academy/modules/${moduleNumber}/lessons`),
  academyLessonDetail: (slugOrId: string) => req<any>(`/academy/lessons/${encodeURIComponent(slugOrId)}`),
  academyOpenLesson: (slugOrId: string) => req<any>(`/academy/lessons/${encodeURIComponent(slugOrId)}/open`, { method: 'POST' }),
  academyValidateLessonLab: (slugOrId: string) => req<any>(`/academy/lessons/${encodeURIComponent(slugOrId)}/lab-validated`, { method: 'POST' }),
  academySubmitLessonQuiz: (slugOrId: string, answers: Record<string, number>) =>
    req<any>(`/academy/lessons/${encodeURIComponent(slugOrId)}/submit-quiz`, { method: 'POST', body: JSON.stringify({ answers }) }),
  academyAskTutor: (slugOrId: string, question: string, level: string) =>
    req<any>(`/academy/lessons/${encodeURIComponent(slugOrId)}/tutor`, { method: 'POST', body: JSON.stringify({ question, level }) }),
  adaptiveDecision: (body: { job_type?: string; animation_mode?: string; duration_sec?: number; live_probe?: boolean }) =>
    req<any>('/resources/adaptive-decision', { method: 'POST', body: JSON.stringify(body) }),
  planClaymation: (body: { prompt: string; strategy?: string; mood?: string; duration_sec?: number }) =>
    req<any>('/animation/plan-claymation', { method: 'POST', body: JSON.stringify(body) }),
  academyCoverageMatrix: () => req<any>('/academy/coverage-matrix'),
  academyCapabilities: (probeLive = true) => req<any>(`/academy/capabilities?probe_live=${probeLive}`),
  academyGuidedSession: (minutes = 120) => req<any>(`/academy/guided-session?minutes=${minutes}`),
  academyLogLessonTime: (slugOrId: string, minutes: number) =>
    req<any>(`/academy/lessons/${encodeURIComponent(slugOrId)}/log-time`, { method: 'POST', body: JSON.stringify({ minutes }) }),
  academyDraftIncident: (expId: string) =>
    req<any>(`/academy/incidents/from-experience/${encodeURIComponent(expId)}`, { method: 'POST' }),
  academyTransitionIncident: (incidentId: string, body: { next_state: string; actor?: string; note?: string; regression_test_path?: string; approved?: boolean }) =>
    req<any>(`/academy/incidents/${encodeURIComponent(incidentId)}/transition`, { method: 'POST', body: JSON.stringify(body) }),
  renderClaymation: (body: { duration_sec?: number; quality_preset?: string; mood?: string }) =>
    req<any>('/animation/render-claymation', { method: 'POST', body: JSON.stringify(body) }),

  buildDirectorPack: (body: { project_id?: string; text?: string; title?: string; category?: string; language?: string; clip_duration_sec?: number; min_total_sec?: number; camera_preset?: string }) =>
    req<any>('/scripts/director-pack', { method: 'POST', body: JSON.stringify(body) }),
  autoDirect: (body: { topic: string; title?: string; category?: string; language?: string; style_mode?: string; auto_fetch_cc0?: boolean; probe_github?: boolean; enable_network?: boolean }) =>
    req<any>('/production/auto-direct', { method: 'POST', body: JSON.stringify(body) }),
  importNativeClips: async (projectId: string, files: File[], addAmbientBed = true, minDurationSec = 180) => {
    const fd = new FormData();
    files.forEach((f) => fd.append('files', f));
    fd.append('add_ambient_bed', String(addAmbientBed));
    fd.append('min_duration_sec', String(minDurationSec));
    const res = await fetch(`${BASE}/projects/${encodeURIComponent(projectId)}/import-native-clips`, {
      method: 'POST',
      body: fd,
    });
    if (!res.ok) {
      const txt = await res.text();
      throw new Error(txt || `HTTP ${res.status}`);
    }
    return res.json();
  },
  publishing: () => req<any>('/publishing'),
  youtubeAuthUrl: () => req<any>('/publishing/youtube/auth-url'),
  approvePublish: (id: string, body: any) => req<any>(`/publishing/${id}/approve`, { method: 'POST', body: JSON.stringify(body) }),
  rejectPublish: (id: string, reason = '', queueRevision = true) =>
    req<any>(`/publishing/${id}/reject`, { method: 'POST', body: JSON.stringify({ reason, queue_revision: queueRevision }) }),
  reopenPublish: (id: string) => req<any>(`/publishing/${id}/reopen`, { method: 'POST' }),
  resubmitRevised: (id: string) => req<any>(`/publishing/${id}/resubmit-revised`, { method: 'POST' }),
  characterLibrary: () => req<any>('/characters/library'),
  uploadYouTube: (id: string) => req<any>(`/publishing/${id}/upload-youtube`, { method: 'POST' }),
  stageYouTube: (projectId: string) => req<any>(`/publishing/projects/${projectId}/stage-youtube`, { method: 'POST' }),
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
  auditLibrary: () => req<any>('/assets/audit'),
  cleanInvalidVideos: () => req<any>('/assets/clean-invalid', { method: 'POST' }),
  archivedVideos: () => req<any>('/assets/archive'),
  restoreArchivedVideo: (id: string) => req<any>(`/assets/archive/${id}/restore`, { method: 'POST' }),
  deleteArchivedVideo: (id: string) => req<any>(`/assets/archive/${id}`, { method: 'DELETE' }),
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
  runShortsResearch: (perChannel = 5) => req<any>('/trends/shorts-research', { method: 'POST', body: JSON.stringify({ per_channel: perChannel }) }),
  latestShortsResearch: () => req<any>('/trends/shorts-latest'),
  scheduleDailyShortsResearch: () => req<any>('/trends/shorts-schedule-daily', { method: 'POST' }),
  runAnimationResearch: (perChannel = 4) => req<any>('/trends/animation-research', { method: 'POST', body: JSON.stringify({ per_channel: perChannel }) }),
  latestAnimationResearch: () => req<any>('/trends/animation-latest'),
  scheduleDailyAnimationResearch: () => req<any>('/trends/animation-schedule-daily', { method: 'POST' }),
  discoverAnimationResources: () => req<any>('/discovery/animation-resources', { method: 'POST' }),
  dailyCreatorReport: () => req<any>('/reports/daily-creator'),
  produceAnimatedShort: (useGeminiFirst = true) => req<any>('/animation/produce-short', { method: 'POST', body: JSON.stringify({ use_gemini_first: useGeminiFirst }) }),

  musicIntel: () => req<any>('/music-intelligence'),
  scanMusicIntel: (body: any) => req<any>('/music-intelligence/scan', { method: 'POST', body: JSON.stringify(body) }),

  dynamicResearch: (body: any) => req<any>('/research/dynamic', { method: 'POST', body: JSON.stringify(body) }),
  produceCinematicInApp: (projectId: string, body: any = {}) => req<any>(`/projects/${projectId}/produce-cinematic`, { method: 'POST', body: JSON.stringify(body) }),
  filmmakingVocabulary: () => req<any>('/filmmaking/vocabulary'),
  filmmakingModels: () => req<any>('/filmmaking/models'),
  syncFilmmakingModels: () => req<any>('/filmmaking/models/sync', { method: 'POST' }),
  auditInstallScript: (script: string) => req<any>('/filmmaking/models/audit-install', { method: 'POST', body: JSON.stringify({ script }) }),
  benchmarkHindiVoices: (body: any = {}) => req<any>('/filmmaking/voice/benchmark', { method: 'POST', body: JSON.stringify(body) }),
  buildProductionBible: (projectId: string, body: any = {}) => req<any>(`/projects/${projectId}/production-bible`, { method: 'POST', body: JSON.stringify(body) }),
  hybridComputeMatrix: (liveProbe = false) => req<any>(`/resources/hybrid-compute-matrix?live_probe=${liveProbe}`),
  resumeWaitingJobs: () => req<any>('/jobs/resume-waiting', { method: 'POST' }),
  enqueueHybridJob: (body: any) => req<any>('/jobs/enqueue-hybrid', { method: 'POST', body: JSON.stringify(body) }),
  returnExternalAsset: (body: any) => req<any>('/assets/return-external', { method: 'POST', body: JSON.stringify(body) }),
  ownerControlSummary: () => req<any>('/owner-control/summary'),
  policyCheck: (body: any) => req<any>('/review/policy-check', { method: 'POST', body: JSON.stringify(body) }),
  reviewDevelopment: (body: any) => req<any>('/review/development', { method: 'POST', body: JSON.stringify(body) }),
  reviewContent: (projectId: string, body: any = {}) => req<any>(`/review/content/${projectId}`, { method: 'POST', body: JSON.stringify(body) }),
  workersStatus: () => req<any>('/workers/status'),
  directFilm: (body: { prompt: string; title?: string; project_id?: string; enable_network_research?: boolean; allow_local_fallback?: boolean }) =>
    req<any>('/film-studio/direct', { method: 'POST', body: JSON.stringify(body) }),
  antigravityStatus: () => req<any>('/film-studio/antigravity-status'),
  discoverExternalResources: () => req<any>('/external/discover', { method: 'POST' }),
  probeGradioSpace: (spaceId: string) => req<any>('/external/probe-space', { method: 'POST', body: JSON.stringify({ space_id: spaceId }) }),
  runGradioSpace: (body: any) => req<any>('/external/run-space', { method: 'POST', body: JSON.stringify(body) }),
  analyzeReferenceUrl: (body: { url: string; original_topic?: string; reference_style?: string; needs_singing?: boolean }) =>
    req<any>('/reference/analyze-url', { method: 'POST', body: JSON.stringify(body) }),
  analyzeReferenceUpload: (body: { file_path: string; original_topic?: string; reference_style?: string; needs_singing?: boolean }) =>
    req<any>('/reference/analyze-upload', { method: 'POST', body: JSON.stringify(body) }),
  matchGenerationEngine: (body: { reference_style?: string; needs_hindi_voice?: boolean; needs_singing?: boolean }) =>
    req<any>('/reference/match-engine', { method: 'POST', body: JSON.stringify(body) }),
};
