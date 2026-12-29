import React, { useCallback, useEffect, useState } from 'react';
import {
  ChevronDown,
  ChevronUp,
  Clapperboard,
  FileText,
  Film,
  ImagePlus,
  LayoutList,
  RefreshCw,
  Sliders,
  Sparkles,
  Volume2,
} from 'lucide-react';
import { api } from '../api';
import type { CategoryInfo, TabId } from '../types';

interface StoryScene {
  index: number;
  title: string;
  phase?: string;
  action: string;
  camera: string;
  mood: string;
  beat: string;
  duration_sec: number;
  character_name?: string;
  environment?: string;
}

const STYLE_OPTIONS = [
  { id: 'auto', label: 'Auto (Recommended for Genre)' },
  { id: 'dark_cinematic', label: 'Dark Cinematic' },
  { id: 'noir_neon', label: 'Noir Neon' },
  { id: 'noir_amber', label: 'Noir Amber Mystery' },
  { id: 'warm_sunset', label: 'Warm Emotional' },
  { id: 'bold_sunrise', label: 'Bold Motivational' },
  { id: 'claymation', label: 'Clay Animation / Claymation (Optional)' },
];

const STAGE_DEFS = [
  { id: 'strategy', label: 'Story & Strategy' },
  { id: 'screenplay', label: 'Screenplay & Language' },
  { id: 'duration', label: 'Duration Planning' },
  { id: 'storyboard', label: 'Storyboard' },
  { id: 'continuity', label: 'Character Continuity' },
  { id: 'engine', label: '2D / 3D Engine' },
  { id: 'voice', label: 'Voices & Narration' },
  { id: 'audio', label: 'Music & SFX' },
  { id: 'render', label: 'Render & Sync' },
  { id: 'qa', label: 'QA & FFprobe' },
];

function stageColor(state: string): string {
  if (state === 'DONE' || state === 'COMPLETED' || state === 'PASSED') return 'ok';
  if (state === 'RUNNING') return 'info';
  if (state === 'BLOCKED' || state === 'FAILED' || state === 'QA_FAILED') return 'danger';
  if (state === 'WARN' || state === 'READY') return 'warn';
  return '';
}

function defaultEnvForCategory(catId: string): string {
  if (['horror', 'thriller', 'mystery', 'suspense'].includes(catId)) return 'night_horror';
  if (catId === 'kids_animated_stories') return 'kids_park';
  return 'studio_stage';
}

function defaultMusicForCategory(catId: string): string {
  if (catId === 'horror') return 'horror';
  if (['thriller', 'mystery', 'suspense'].includes(catId)) return 'mystery';
  if (catId === 'kids_animated_stories') return 'kids';
  return 'uplifting';
}

export function UnifiedStoryWorkspace({
  categories,
  onNavigate,
  onProjectChange,
}: {
  categories: CategoryInfo[];
  onNavigate: (tab: TabId) => void;
  onProjectChange: () => void;
}) {
  const storyCats = categories.filter((c) => c.group === 'Fiction & Drama' || c.id === 'entertainment');

  // Core user-facing inputs (simple autonomous defaults!)
  const [title, setTitle] = useState('The Last Signal at Platform 0');
  const [brief, setBrief] = useState(
    'A late-night watchman returns to an abandoned platform where a black train 000 arrives in thick fog, bringing whispers, his own double, and a chilling final twist.'
  );
  const [screenplay, setScreenplay] = useState('');
  const [category, setCategory] = useState('horror');
  const [style, setStyle] = useState('auto');
  const [language, setLanguage] = useState('hi');
  const [audience, setAudience] = useState('General Adults / Horror Fans');
  const [formatProfile, setFormatProfile] = useState<'youtube_long' | 'youtube_short' | 'instagram_reel'>('youtube_long');
  const [durationMode, setDurationMode] = useState<'ai_decide' | 'custom_exact'>('ai_decide');
  const [customDur, setCustomDur] = useState<number>(210);
  const [minDur, setMinDur] = useState<string>('180');
  const [prefDur, setPrefDur] = useState<string>('');
  const [maxDur, setMaxDur] = useState<string>('');
  const [refImages, setRefImages] = useState<{ name: string; url: string; serverPath?: string }[]>([]);

  // Expandable Advanced Production Settings (autonomous defaults pre-selected!)
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [engine, setEngine] = useState<'auto_best_quality' | 'ai_video_cloud' | 'blender_bpy' | '2d_procedural'>('auto_best_quality');
  const [characterName, setCharacterName] = useState('Detective Vera');
  const [environment, setEnvironment] = useState('night_horror');
  const [musicMood, setMusicMood] = useState('auto');
  const [sfxKind, setSfxKind] = useState('auto');
  const [voiceHint, setVoiceHint] = useState('');

  // Live tool & voice diagnostics
  const [toolStatus, setToolStatus] = useState<any>(null);
  const [toolLoading, setToolLoading] = useState(true);
  const [toolError, setToolError] = useState('');
  const [toolErrorCode, setToolErrorCode] = useState<number | null>(null);
  const [sapiVoices, setSapiVoices] = useState<any[]>([]);
  const [voiceInfo, setVoiceInfo] = useState<any>(null);
  const [previewAudioUrl, setPreviewAudioUrl] = useState('');

  // Planning, storyboard, job & transparency state
  const [plan, setPlan] = useState<any>(null);
  const [scenes, setScenes] = useState<StoryScene[]>([]);
  const [scriptNote, setScriptNote] = useState('');
  const [busyAction, setBusyAction] = useState<'' | 'plan' | 'storyboard' | 'generate' | 'audio'>('');
  const [activeJobId, setActiveJobId] = useState('');
  const [pollActive, setPollActive] = useState(false);
  const [jobState, setJobState] = useState<any>(null);
  const [lastProjectId, setLastProjectId] = useState('');
  const [err, setErr] = useState('');
  const [notice, setNotice] = useState('');
  const [directorPack, setDirectorPack] = useState<any>(null);
  const [showDirectorShots, setShowDirectorShots] = useState(false);
  const [directorBusy, setDirectorBusy] = useState(false);
  const [mergeBusy, setMergeBusy] = useState(false);
  const [addAmbientBed, setAddAmbientBed] = useState(true);
  const [mergeResult, setMergeResult] = useState<any>(null);
  const [autoPlan, setAutoPlan] = useState<any>(null);
  const [autoBusy, setAutoBusy] = useState(false);
  const [inAppBusy, setInAppBusy] = useState(false);
  const [inAppResult, setInAppResult] = useState<any>(null);
  const [filmPrompt, setFilmPrompt] = useState('');
  const [filmBusy, setFilmBusy] = useState(false);
  const [filmResult, setFilmResult] = useState<any>(null);

  const runFilmDirector = async () => {
    const p = filmPrompt.trim() || brief.trim() || title.trim();
    if (!p) { setErr('Describe the film you want in one plain sentence.'); return; }
    setFilmBusy(true); setErr(''); setNotice('');
    try {
      const res = await api.directFilm({ prompt: p, title: title.trim(), enable_network_research: true, allow_local_fallback: false });
      setFilmResult(res);
      setLastProjectId(res.project_id);
      onProjectChange();
      setNotice(`Film Director completed planning: ${res.shot_count} shots (${res.planned_total_duration_sec}s) · Job: ${res.compute_job?.display_status}`);
    } catch (e: any) {
      setErr(e?.message || 'Autonomous Film Director failed.');
    } finally {
      setFilmBusy(false);
    }
  };

  const runInAppCinematic = async () => {
    if (!lastProjectId) { setErr('Create or select a project with scene frames first.'); return; }
    setInAppBusy(true); setErr(''); setNotice('');
    try {
      const res = await api.produceCinematicInApp(lastProjectId, { enable_network_research: true, allow_local_voice_fallback: true });
      setInAppResult(res);
      onProjectChange();
      setNotice(`In-app render complete: ${res.duration_sec}s (${res.asset_role}) · music=${res.music_mood} · research=${res.internet_research_summary?.sources_succeeded}/${res.internet_research_summary?.sources_total} sources`);
    } catch (e: any) {
      setErr(e?.message || 'In-app production failed.');
    } finally {
      setInAppBusy(false);
    }
  };

  const runAutoDirect = async () => {
    const q = (brief.trim() || title.trim() || screenplay.trim());
    if (!q) { setErr('Enter a topic or story title first.'); return; }
    setAutoBusy(true); setErr(''); setNotice('');
    try {
      const res = await api.autoDirect({
        topic: q,
        title: title.trim(),
        style_mode: style === 'auto' ? '' : style,
        auto_fetch_cc0: true,
        probe_github: true,
        enable_network: true,
      });
      setAutoPlan(res);
      const d = res.auto_decisions || {};
      if (d.category) setCategory(d.category);
      if (d.language) setLanguage(d.language);
      if (d.min_duration_sec) setMinDur(String(d.min_duration_sec));
      if (d.target_duration_sec) setCustomDur(Number(d.target_duration_sec));
      if (res.director_pack_markdown) {
        setDirectorPack({
          shot_count: res.director_pack_summary?.shot_count || 0,
          clip_duration_sec: 8,
          total_duration_sec: res.director_pack_summary?.total_duration_sec || 0,
          lip_sync_shot_count: res.director_pack_summary?.lip_sync_shot_count || 0,
          markdown: res.director_pack_markdown,
        });
      }
      setNotice(`Auto-Director ready: ${d.lighting_label} · ${res.live_readiness?.video_route} · ${res.live_readiness?.voice_route}`);
    } catch (e: any) {
      setErr(e?.message || 'Auto-Director failed.');
    } finally {
      setAutoBusy(false);
    }
  };

  const generateDirectorPack = async () => {
    setDirectorBusy(true); setErr(''); setNotice('');
    try {
      let pid = lastProjectId;
      const bodyText = (screenplay.trim() || brief.trim());
      if (!bodyText && !pid) {
        setErr('Enter a story brief or screenplay first.');
        return;
      }
      if (!pid && title.trim()) {
        const created = await api.createProject({
          title: title.trim(),
          topic: brief.trim() || title.trim(),
          screenplay_text: screenplay.trim(),
          category,
          language,
          format_profile: formatProfile,
          duration_target_sec: Math.max(180, Number(minDur) || 180),
          animation_mode: engine,
        }).catch(() => null);
        if (created?.project?.id) {
          pid = created.project.id;
          setLastProjectId(pid);
        }
      }
      const pack = await api.buildDirectorPack({
        project_id: pid || undefined,
        text: bodyText,
        title: title.trim() || 'Untitled Story',
        category,
        language,
        clip_duration_sec: 8,
        min_total_sec: Math.max(180, Number(minDur) || 180),
      });
      setDirectorPack(pack);
      setShowDirectorShots(true);
      setNotice(`Director Shot Pack ready: ${pack.shot_count} shots × ${pack.clip_duration_sec}s = ${pack.total_duration_sec}s (${pack.lip_sync_shot_count} lip-sync shots).`);
    } catch (e: any) {
      setErr(e?.message || 'Failed to build Director Shot Pack.');
    } finally {
      setDirectorBusy(false);
    }
  };

  const downloadDirectorPack = () => {
    if (!directorPack?.markdown) return;
    const blob = new Blob([directorPack.markdown], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${(title.trim() || 'story').replace(/[^a-z0-9-_]+/gi, '_').toLowerCase()}_director_pack.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleNativeClipsMerge = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []);
    if (!files.length) return;
    setMergeBusy(true); setErr(''); setNotice(''); setMergeResult(null);
    try {
      let pid = lastProjectId;
      if (!pid) {
        const created = await api.createProject({
          title: title.trim() || 'Native Lip-Sync Video',
          topic: brief.trim() || title.trim() || 'Imported native-audio clips',
          screenplay_text: screenplay.trim(),
          category,
          language,
          format_profile: formatProfile,
          duration_target_sec: Math.max(180, Number(minDur) || 180),
          animation_mode: engine,
        });
        pid = created?.project?.id || '';
        if (pid) setLastProjectId(pid);
      }
      if (!pid) throw new Error('Could not resolve project ID.');
      const res = await api.importNativeClips(pid, files, addAmbientBed, Math.max(180, Number(minDur) || 180));
      setMergeResult(res);
      setNotice(
        res.meets_min_duration
          ? `Merged ${res.clip_count} native-audio clips (${res.duration_sec}s) preserving lip-sync! Staged privately in Publishing.`
          : `Merged ${res.clip_count} clips (${res.duration_sec}s) — shorter than ${res.min_duration_sec}s, saved honestly as preview.`,
      );
    } catch (errM: any) {
      setErr(errM?.message || 'Clip merge failed.');
    } finally {
      setMergeBusy(false);
      e.target.value = '';
    }
  };

  const aspect = formatProfile === 'youtube_long' ? '16:9' : '9:16';

  const loadDiagnostics = useCallback(async (refresh = false) => {
    setToolLoading(true);
    setToolError('');
    setToolErrorCode(null);
    try {
      const [st, v] = await Promise.all([api.animationStatus(refresh), api.voices().catch(() => ({ sapi5_voices: [] }))]);
      setToolStatus(st);
      setVoiceInfo(v);
      setSapiVoices(v.sapi5_voices || []);
    } catch (e: any) {
      setToolStatus(null);
      setToolErrorCode(typeof e?.status === 'number' ? e.status : null);
      setToolError(e?.message || 'Unable to reach /api/animation/status.');
    } finally {
      setToolLoading(false);
    }
  }, []);

  useEffect(() => { loadDiagnostics(false); }, [loadDiagnostics]);

  // Auto-align autonomous environment default when category changes (user can still override in Advanced)
  useEffect(() => {
    setEnvironment(defaultEnvForCategory(category));
  }, [category]);

  // Clean up object URLs on unmount
  useEffect(() => () => {
    refImages.forEach((im) => URL.revokeObjectURL(im.url));
  }, [refImages]);

  // Live polling for active Blender multi-scene production job
  useEffect(() => {
    if (!activeJobId || !pollActive) return;
    const poll = async () => {
      try {
        const j = await api.get3dJob(activeJobId);
        setJobState(j);
        if (['completed', 'failed', 'qa_failed', 'cancelled'].includes(j.status)) {
          setPollActive(false);
          setBusyAction('');
          onProjectChange();
        }
      } catch {
        setPollActive(false);
        setBusyAction('');
      }
    };
    poll();
    const timer = setInterval(poll, 2500);
    return () => clearInterval(timer);
  }, [activeJobId, pollActive, onProjectChange]);

  const buildPayload = () => ({
    prompt: (screenplay.trim() || brief.trim() || title.trim()),
    category,
    character_name: characterName,
    environment,
    aspect_ratio: aspect,
    platform: formatProfile,
    duration_mode: durationMode,
    duration_sec: durationMode === 'custom_exact' ? Math.max(5, Math.min(1800, Math.round(customDur || 120))) : null,
    min_duration_sec: minDur.trim() ? Number(minDur) : null,
    preferred_duration_sec: prefDur.trim() ? Number(prefDur) : null,
    max_duration_sec: maxDur.trim() ? Number(maxDur) : null,
    target_age_group: audience,
    reference_image_paths: refImages.map((im) => im.serverPath).filter(Boolean),
    action: 'walk',
  });

  const handleRefUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files || []).slice(0, 4);
    for (const f of files) {
      const localUrl = URL.createObjectURL(f);
      try {
        const uploaded = await api.uploadReferenceImage(f);
        setRefImages((prev) => [...prev, { name: f.name, url: localUrl, serverPath: uploaded.server_path }].slice(0, 4));
      } catch (errUp: any) {
        setErr(`Reference upload failed for ${f.name}: ${errUp?.message || 'error'}`);
        URL.revokeObjectURL(localUrl);
      }
    }
  };

  const handleScreenplayFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const text = await file.text();
      setScreenplay(text);
      setNotice(`Loaded screenplay "${file.name}" (${text.length} chars, preserved verbatim).`);
    } catch (errF: any) {
      setErr(`Failed reading screenplay file: ${errF?.message || 'error'}`);
    }
  };

  // Action 1: Plan My Video (Lead Orchestrator duration + screenplay/dialogue draft)
  const planMyVideo = async () => {
    setBusyAction('plan'); setErr(''); setNotice('');
    try {
      const dp = await api.planDuration3d(buildPayload());
      setPlan(dp);
      setScenes(dp.scene_plan || []);
      // Run real Scriptwriter agent to draft/validate dialogue without overwriting user's verbatim screenplay
      const scRes = await api.runAgent('scriptwriter_lyrics', {
        title,
        topic: brief,
        screenplay_text: screenplay,
        category,
        language,
        duration_target_sec: dp.recommended_duration_sec,
      });
      if (scRes?.ok && scRes?.output) {
        setScriptNote(
          scRes.output.language_valid
            ? `Script validated (${scRes.output.segments_count} scenes, ${scRes.output.narration_chars} chars, mode: ${scRes.mode}).`
            : `Script needs language review (mode: ${scRes.mode}).`
        );
      }
      setNotice(`AI production plan ready: ${dp.recommended_duration_sec}s (${dp.recommended_duration_label}) across ${dp.planned_scenes_count} scenes using ${engine}.`);
    } catch (e: any) {
      setErr(e?.message || 'Failed to plan video.');
    } finally {
      setBusyAction('');
    }
  };

  // Action 2: Preview Storyboard (editable scene breakdown)
  const previewStoryboard = async () => {
    setBusyAction('storyboard'); setErr(''); setNotice('');
    try {
      const r = await api.previewStoryboard3d(buildPayload());
      setScenes(r.scenes || []);
      if (r.duration_plan) setPlan(r.duration_plan);
      setNotice(`Storyboard ready with ${r.scene_count} variable-paced scenes (${r.total_duration_sec}s total). You can edit scenes below before generating.`);
    } catch (e: any) {
      setErr(e?.message || 'Failed to generate storyboard.');
    } finally {
      setBusyAction('');
    }
  };

  // Action 3: Generate Complete Video (persists project + executes real Blender 3D or queues explicit 2D)
  const generateCompleteVideo = async () => {
    setBusyAction('generate'); setErr(''); setNotice('');
    try {
      // 1. Always persist the project with full screenplay & selected engine
      const projRes = await api.createProject({
        title: title.trim() || 'Untitled Story',
        topic: brief,
        screenplay_text: screenplay,
        category,
        language,
        format_profile: formatProfile,
        duration_mode: durationMode,
        duration_target_sec: durationMode === 'custom_exact' ? customDur : null,
        min_duration_sec: minDur.trim() ? Number(minDur) : null,
        preferred_duration_sec: prefDur.trim() ? Number(prefDur) : null,
        max_duration_sec: maxDur.trim() ? Number(maxDur) : null,
        animation_mode: engine,
        visual_style: style === 'auto' ? 'default' : style,
        auto_produce: engine !== 'blender_bpy', // 2D / cloud queue through persistent scheduler
      });
      setLastProjectId(projRes.project?.id || '');
      onProjectChange();

      if (engine === 'blender_bpy') {
        if (!toolStatus?.blender_installed) {
          throw new Error(toolStatus?.blender_error || 'Blender 3D is unavailable. Refusing to silently downgrade to 2D.');
        }
        const jobRes = await api.start3dJob({
          ...buildPayload(),
          prompt: (screenplay.trim() || brief.trim() || title.trim()),
        });
        setActiveJobId(jobRes.job_id);
        setJobState(jobRes.manifest);
        setPlan(jobRes.duration_plan || jobRes.manifest?.duration_plan || plan);
        setScenes(jobRes.manifest?.scenes || scenes);
        setPollActive(true);
        setNotice(`Project saved (${projRes.project?.id?.slice(0, 8)}) and real Blender 3D production started (${jobRes.job_id.slice(0, 8)}).`);
      } else {
        setBusyAction('');
        setNotice(`Project saved with explicit engine "${engine}" and queued in Job Scheduler (${projRes.job?.id?.slice(0, 8) || 'queued'}).`);
      }
    } catch (e: any) {
      setErr(e?.message || 'Production start failed.');
      setBusyAction('');
    }
  };

  // Optional audio preview helpers inside Advanced Settings
  const testAudio = async (kind: 'tts' | 'music' | 'sfx') => {
    setBusyAction('audio'); setErr('');
    try {
      let r: any;
      if (kind === 'tts') r = await api.tts({ text: (language === 'hi' ? 'नमस्ते, प्लेटफॉर्म नंबर शून्य पर काली ट्रेन आ रही है।' : (brief || title).slice(0, 220)), voice_hint: voiceHint, language, voice_role: 'man' });
      else if (kind === 'music') r = await api.music({ mood: musicMood === 'auto' ? defaultMusicForCategory(category) : musicMood, duration_sec: 8 });
      else r = await api.sfx({ kind: sfxKind === 'auto' ? 'whoosh' : sfxKind });
      if (r?.asset?.url) setPreviewAudioUrl(r.asset.url);
    } catch (e: any) {
      setErr(e?.message || `Audio preview (${kind}) failed.`);
    } finally {
      setBusyAction('');
    }
  };

  const updateSceneField = (idx: number, key: keyof StoryScene, value: string | number) => {
    setScenes((prev) => prev.map((s, i) => (i === idx ? { ...s, [key]: value } : s)));
  };

  const plannedTotalSec = scenes.reduce((acc, s) => acc + (Number(s.duration_sec) || 0), 0);
  const hasNativeVoice =
    language === 'hi'
      ? Boolean(voiceInfo?.hindi_voice_ready)
      : language === 'en'
        ? sapiVoices.length > 0
        : sapiVoices.some((v) => String(v.culture || '').toLowerCase().includes('kn-in'));
  const resolvedMusic = musicMood === 'auto' ? defaultMusicForCategory(category) : musicMood;

  const getStageState = (stageId: string): string => {
    if (stageId === 'strategy') return plan ? 'DONE' : 'NOT_RUN';
    if (stageId === 'screenplay') return screenplay.trim() || scriptNote ? 'DONE' : 'NOT_RUN';
    if (stageId === 'duration') return plan ? 'DONE' : 'NOT_RUN';
    if (stageId === 'storyboard') return scenes.length > 0 ? 'DONE' : 'NOT_RUN';
    if (stageId === 'continuity') return jobState?.scenes?.length ? 'DONE' : 'NOT_RUN';
    if (stageId === 'engine') {
      if (jobState?.status === 'running') return 'RUNNING';
      if (jobState?.status === 'completed') return 'DONE';
      if (jobState?.status === 'failed') return 'FAILED';
      return engine === 'blender_bpy' && !toolStatus?.blender_installed ? 'BLOCKED' : 'NOT_RUN';
    }
    if (stageId === 'voice') {
      if (!hasNativeVoice) return 'BLOCKED';
      return jobState?.audio_generated ? 'DONE' : 'NOT_RUN';
    }
    if (stageId === 'audio') {
      if (!toolStatus?.ffmpeg_installed) return 'BLOCKED';
      return jobState?.audio_generated ? 'DONE' : 'NOT_RUN';
    }
    if (stageId === 'render') {
      if (!jobState) return 'NOT_RUN';
      if (jobState.status === 'running') return 'RUNNING';
      if (jobState.status === 'completed') return 'COMPLETED';
      if (jobState.status === 'qa_failed') return 'QA_FAILED';
      if (['failed', 'cancelled'].includes(jobState.status)) return jobState.status.toUpperCase();
      return 'NOT_RUN';
    }
    if (stageId === 'qa') {
      if (!jobState?.qa) return 'NOT_RUN';
      return jobState.qa.passed ? 'PASSED' : 'QA_FAILED';
    }
    return 'NOT_RUN';
  };

  return (
    <div className="unified-ws">
      {/* Header status strip */}
      <div className="card mb">
        <div className="row" style={{ justifyContent: 'space-between', gap: 10 }}>
          <div>
            <h3 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
              <Clapperboard size={17} color="#38bdf8" /> Unified Stories &amp; Entertainment Studio
            </h3>
            <p className="muted" style={{ margin: '4px 0 0' }}>
              Describe your story once — CAIF automatically plans screenplay, pacing, storyboard, Blender 3D animation, audio, sync, and QA.
            </p>
          </div>
          <div className="row" style={{ gap: 6 }}>
            <span className={`badge ${toolError ? 'danger' : toolLoading ? 'warn' : toolStatus?.blender_installed ? 'ok' : 'danger'}`}>
              Blender: {toolError ? (toolErrorCode ? `Error (${toolErrorCode})` : 'Offline') : toolLoading ? 'Checking...' : toolStatus?.blender_installed ? `READY (${toolStatus.blender_version?.replace(/^Blender\s+/i, '')})` : 'Missing'}
            </span>
            <span className={`badge ${toolError ? 'danger' : toolLoading ? 'warn' : toolStatus?.ffmpeg_installed ? 'ok' : 'danger'}`}>
              FFmpeg: {toolError ? (toolErrorCode ? `Error (${toolErrorCode})` : 'Offline') : toolLoading ? 'Checking...' : toolStatus?.ffmpeg_installed ? 'READY' : 'Missing'}
            </span>
            <span className={`badge ${toolError ? 'danger' : toolLoading ? 'warn' : toolStatus?.ffprobe_installed ? 'ok' : 'danger'}`}>
              FFprobe: {toolError ? (toolErrorCode ? `Error (${toolErrorCode})` : 'Offline') : toolLoading ? 'Checking...' : toolStatus?.ffprobe_installed ? 'READY' : 'Missing'}
            </span>
            <button className="btn sm" disabled={toolLoading} onClick={() => loadDiagnostics(true)}><RefreshCw size={12} /> Recheck</button>
          </div>
        </div>
        {toolError && (
          <div className="alert err mt" style={{ marginBottom: 0 }}>
            <strong>{toolErrorCode ? `API Error (${toolErrorCode})` : 'Backend Offline'}:</strong> {toolError}
          </div>
        )}
      </div>

      {/* Main Unified Create Video Form */}
      <div className="card">
        <div className="grid-2">
          <label className="field">Story / Video Title
            <input className="input" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. The Last Train — Platform 0" />
          </label>
          <div className="grid-2" style={{ gap: 10 }}>
            <label className="field">Category
              <select className="select" value={category} onChange={(e) => setCategory(e.target.value)}>
                {(storyCats.length > 0 ? storyCats : [{ id: 'horror', name: 'Horror' }]).map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>
            </label>
            <label className="field">Visual Style
              <select className="select" value={style} onChange={(e) => setStyle(e.target.value)}>
                {STYLE_OPTIONS.map((st) => <option key={st.id} value={st.id}>{st.label}</option>)}
              </select>
            </label>
          </div>
        </div>

        <label className="field mt">Topic / Story / Creative Brief
          <textarea className="textarea" value={brief} onChange={(e) => setBrief(e.target.value)} placeholder="Describe the plot, characters, twists, mood, and ending..." />
        </label>

        <div className="grid-4 mt">
          <label className="field">Language
            <select className="select" value={language} onChange={(e) => setLanguage(e.target.value)}>
              <option value="en">English</option>
              <option value="hi">Hindi (हिन्दी)</option>
              <option value="kn">Kannada (ಕನ್ನಡ)</option>
            </select>
          </label>
          <label className="field">Target Audience
            <input className="input" value={audience} onChange={(e) => setAudience(e.target.value)} placeholder="e.g. Adults, Teens, Family" />
          </label>
          <label className="field">Video Format
            <select className="select" value={formatProfile} onChange={(e) => setFormatProfile(e.target.value as any)}>
              <option value="youtube_long">YouTube Long-Form (16:9)</option>
              <option value="youtube_short">YouTube Shorts (9:16 ≤180s)</option>
              <option value="instagram_reel">Instagram Reel (9:16 ≤90s)</option>
            </select>
          </label>
          <label className="field">Duration Mode
            <select className="select" value={durationMode} onChange={(e) => setDurationMode(e.target.value as any)}>
              <option value="ai_decide">AI Decide (Default)</option>
              <option value="custom_exact">Custom Exact (sec)</option>
            </select>
          </label>
        </div>

        {durationMode === 'custom_exact' && (
          <div className="mt" style={{ maxWidth: 260 }}>
            <label className="field">Custom Exact Duration (sec)
              <input className="input" type="number" min={5} max={1800} value={customDur} onChange={(e) => setCustomDur(Number(e.target.value))} />
            </label>
          </div>
        )}

        {/* Character / Reference Images (optional, local preview) */}
        <div className="row mt" style={{ justifyContent: 'space-between', alignItems: 'flex-start' }}>
          <div>
            <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
              <label className="btn sm" style={{ cursor: 'pointer' }}>
                <ImagePlus size={13} /> Add Character / Reference Images
                <input type="file" accept="image/*" multiple hidden onChange={handleRefUpload} />
              </label>
              <label className="btn sm" style={{ cursor: 'pointer' }}>
                <FileText size={13} /> Upload Screenplay (.txt/.md)
                <input type="file" accept=".txt,.md,.fountain" hidden onChange={handleScreenplayFile} />
              </label>
            </div>
            {screenplay.trim() && (
              <div className="muted mt" style={{ fontSize: 11.5 }}>
                Screenplay loaded: <strong>{screenplay.length.toLocaleString()} chars</strong> (preserved verbatim — zero truncation).
              </div>
            )}
            {refImages.length > 0 && (
              <div className="ref-thumb-grid mt">
                {refImages.map((im, i) => (
                  <div key={i} className="ref-thumb" title={im.name}>
                    <img src={im.url} alt={im.name} />
                    <button type="button" onClick={() => setRefImages((prev) => prev.filter((_, idx) => idx !== i))}>×</button>
                  </div>
                ))}
              </div>
            )}
          </div>
          <div className="muted" style={{ fontSize: 12 }}>
            Auto-defaults: <strong>{engine}</strong> · Character: <strong>{characterName}</strong> · Set: <strong>{environment}</strong> · Music: <strong>{resolvedMusic}</strong>
          </div>
        </div>

        {/* Expandable Advanced Production Settings */}
        <div className="mt" style={{ borderTop: '1px solid var(--border)', paddingTop: 12 }}>
          <button type="button" className="accordion-toggle" onClick={() => setShowAdvanced((v) => !v)}>
            <span className="row" style={{ gap: 7 }}><Sliders size={14} /> Advanced Production Settings (Optional — Screenplay, Engine, Voice, Music &amp; SFX)</span>
            {showAdvanced ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
          </button>

          {showAdvanced && (
            <div className="card mt" style={{ background: 'var(--surface-2)' }}>
              <label className="field">Complete Screenplay / Dialogue / Scenes (Optional — Unlimited Length, Preserved Verbatim)
                <textarea className="textarea" style={{ minHeight: 115 }} placeholder="Paste full scene-by-scene screenplay, character dialogue, twists, and ending..." value={screenplay} onChange={(e) => setScreenplay(e.target.value)} />
              </label>

              <div className="grid-3 mt">
                <label className="field">Animation Engine
                  <select className="select" value={engine} onChange={(e) => setEngine(e.target.value as any)}>
                    <option value="auto_best_quality">Auto Best Quality: AI Video → 3D Blender → 2D Procedural (Default)</option>
                    <option value="ai_video_cloud">AI Video Only — Free ZeroGPU LTX-Video</option>
                    <option value="blender_bpy">Blender 3D Only (blender_bpy)</option>
                    <option value="2d_procedural">2D Procedural Rig Only</option>
                  </select>
                </label>
                <label className="field">Character Rig Preset
                  <select className="select" value={characterName} onChange={(e) => setCharacterName(e.target.value)}>
                    {(toolStatus?.characters || ['Detective Vera', 'Pipeline Mentor', 'Sunny Cub', 'Atlas AI']).map((c: string) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </label>
                <label className="field">3D Environment Set
                  <select className="select" value={environment} onChange={(e) => setEnvironment(e.target.value)}>
                    {(toolStatus?.environments || [
                      { id: 'night_horror', label: 'Night Horror Alley / Station' },
                      { id: 'studio_stage', label: 'Studio Stage' },
                      { id: 'tech_datacenter', label: 'Tech Data Center' },
                      { id: 'kids_park', label: 'Kids Bright Park' },
                    ]).map((en: any) => <option key={en.id} value={en.id}>{en.label}</option>)}
                  </select>
                </label>
                <label className="field">Min / Preferred / Max Duration (sec)
                  <div className="row" style={{ gap: 6 }}>
                    <input className="input" type="number" placeholder="Min" value={minDur} onChange={(e) => setMinDur(e.target.value)} />
                    <input className="input" type="number" placeholder="Pref" value={prefDur} onChange={(e) => setPrefDur(e.target.value)} />
                    <input className="input" type="number" placeholder="Max" value={maxDur} onChange={(e) => setMaxDur(e.target.value)} />
                  </div>
                </label>
                <label className="field">Voice / Narration (Windows SAPI5)
                  <select className="select" value={voiceHint} onChange={(e) => setVoiceHint(e.target.value)}>
                    <option value="">Auto ({hasNativeVoice ? 'Native voice ready' : `No native ${language.toUpperCase()} desktop voice`})</option>
                    {sapiVoices.map((v: any) => <option key={v.name} value={v.name}>{v.name} ({v.culture})</option>)}
                  </select>
                </label>
                <label className="field">Music Mood &amp; SFX
                  <div className="row" style={{ gap: 6 }}>
                    <select className="select" value={musicMood} onChange={(e) => setMusicMood(e.target.value)}>
                      <option value="auto">Music: Auto ({defaultMusicForCategory(category)})</option>
                      <option value="horror">Horror Drone</option>
                      <option value="mystery">Mystery Tension</option>
                      <option value="uplifting">Emotional / Uplifting</option>
                      <option value="kids">Kids Cheerful</option>
                    </select>
                    <select className="select" value={sfxKind} onChange={(e) => setSfxKind(e.target.value)}>
                      <option value="auto">SFX: Auto</option>
                      <option value="whoosh">Whoosh</option>
                      <option value="riser">Riser</option>
                      <option value="chime">Chime</option>
                      <option value="pop">Pop</option>
                    </select>
                  </div>
                </label>
              </div>

              <div className="row mt" style={{ justifyContent: 'space-between' }}>
                <div className="row" style={{ gap: 6 }}>
                  <button className="btn sm" disabled={Boolean(busyAction)} onClick={() => testAudio('tts')}><Volume2 size={12} /> Test Voice</button>
                  <button className="btn sm" disabled={Boolean(busyAction)} onClick={() => testAudio('music')}>Test Music</button>
                  <button className="btn sm" disabled={Boolean(busyAction)} onClick={() => testAudio('sfx')}>Test SFX</button>
                </div>
                <div className="row" style={{ gap: 6 }}>
                  <button className="btn sm" onClick={() => onNavigate('providers')}>Provider Management</button>
                  <button className="btn sm" onClick={() => onNavigate('resources')}>Resource Manager</button>
                  <button className="btn sm" onClick={() => onNavigate('scheduler')}>Job Scheduler</button>
                </div>
              </div>
              {previewAudioUrl && <audio className="preview mt" controls src={previewAudioUrl} />}
            </div>
          )}
        </div>

        {/* Three Primary Actions */}
        <div className="row mt" style={{ gap: 10 }}>
          <button className="btn" disabled={Boolean(busyAction)} onClick={planMyVideo}>
            <Sparkles size={14} /> {busyAction === 'plan' ? 'Planning...' : 'Plan My Video'}
          </button>
          <button className="btn" disabled={Boolean(busyAction)} onClick={previewStoryboard}>
            <LayoutList size={14} /> {busyAction === 'storyboard' ? 'Building Storyboard...' : 'Preview Storyboard'}
          </button>
          <button className="btn primary" disabled={Boolean(busyAction)} onClick={generateCompleteVideo}>
            <Film size={14} /> {busyAction === 'generate' ? 'Producing Video...' : 'CREATE MY VIDEO'}
          </button>
          {activeJobId && jobState?.status === 'running' && (
            <button className="btn danger sm" onClick={() => api.cancel3dJob(activeJobId)}>Cancel After Scene</button>
          )}
          {activeJobId && ['failed', 'cancelled', 'qa_failed'].includes(jobState?.status) && (
            <button className="btn sm" onClick={async () => { setBusyAction('generate'); setErr(''); await api.resume3dJob(activeJobId); setPollActive(true); }}>Resume From Last Scene</button>
          )}
        </div>

        {notice && <div className="alert ok mt">{notice}</div>}
        {err && <div className="alert err mt">{err}</div>}
        {scriptNote && <div className="muted mt" style={{ fontSize: 12 }}>{scriptNote}</div>}
        {language === 'hi' && voiceInfo?.hindi_voice_ready && (
          <div className="alert ok mt">
            <strong>{voiceInfo.hindi_voice_status || 'Hindi Voice: Ready — Piper ONNX'}</strong> · Models: {(voiceInfo.piper_hindi_voices || []).map((v: any) => v.name).join(', ')} (man, announcer, girl, supernatural whisper).
          </div>
        )}
        {language === 'hi' && voiceInfo && !voiceInfo.hindi_voice_ready && (
          <div className="alert err mt">
            <strong>{voiceInfo.hindi_voice_status || `Hindi Voice: Unavailable — ${voiceInfo.hindi_voice_reason || 'Piper Hindi not ready'}`}</strong>. English TTS will never be substituted for Hindi dialogue.
          </div>
        )}
        {!hasNativeVoice && language === 'kn' && (
          <div className="alert mt" style={{ borderColor: 'rgba(245,158,11,0.45)', color: '#fbbf24' }}>
            <strong>Voice Notice:</strong> No verified native Kannada (<code>KN</code>) TTS voice is installed locally yet. Videos will use synchronized music/SFX without pretending English TTS is Kannada dialogue.
          </div>
        )}

        {/* 1-Sentence Autonomous Film Director (No Antigravity Required!) */}
        <div className="card mt" style={{ background: 'var(--surface-2)', border: '1px solid rgba(167,139,250,0.35)' }}>
          <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
            <div>
              <strong>🎬 Autonomous Film Studio (No Antigravity Needed)</strong>
              <div className="muted" style={{ fontSize: 12 }}>
                Enter one plain sentence — CAIF researches, builds the locked Production Bible, plans every shot &amp; camera lens, assigns voices/score, and queues real AI video honestly.
              </div>
            </div>
          </div>
          <div className="row mt" style={{ gap: 8, flexWrap: 'wrap' }}>
            <input
              className="input"
              style={{ flex: 1, minWidth: 260 }}
              placeholder="e.g. Create a 5-minute realistic cinematic Hindi horror film about a passenger on an isolated road..."
              value={filmPrompt}
              onChange={(e) => setFilmPrompt(e.target.value)}
            />
            <button className="btn primary sm" disabled={filmBusy} onClick={runFilmDirector}>
              {filmBusy ? 'Directing...' : 'Direct & Start Film'}
            </button>
          </div>
          {filmResult && (
            <div className="mt" style={{ borderTop: '1px solid var(--border)', paddingTop: 10, fontSize: 12 }}>
              <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
                <span className="badge info">{filmResult.parsed_request?.genre} · {filmResult.parsed_request?.language}</span>
                <span className="badge ok">{filmResult.shot_count} shots · {filmResult.planned_total_duration_sec}s</span>
                <span className={`badge ${filmResult.compute_job?.display_status === 'QUEUED' ? 'ok' : 'warn'}`}>
                  Compute: {filmResult.compute_job?.display_status}
                </span>
                <span className="badge ok">Antigravity Required: NO</span>
              </div>
              <div className="mt" style={{ display: 'grid', gap: 4 }}>
                {(filmResult.stages || []).map((st: any) => (
                  <div key={st.stage} className="row" style={{ justifyContent: 'space-between', gap: 8 }}>
                    <span>{st.stage}</span>
                    <span className="muted" style={{ fontSize: 11 }}>{st.detail}</span>
                    <span className={`badge ${st.status === 'DONE' || st.status === 'READY' ? 'ok' : 'warn'}`}>{st.status}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* 1-Click Native-Audio Lip-Sync Director Pack & Clip Merge (No Chat Needed) */}
        <div className="card mt" style={{ background: 'var(--surface-2)', border: '1px solid rgba(56,189,248,0.28)' }}>
          <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
            <div>
              <strong>Native-Audio Lip-Sync &amp; Eye-Expression Pack (No Chat Needed)</strong>
              <div className="muted" style={{ fontSize: 12 }}>
                Splits any story into 8s single-speaker ARRI Alexa shots (≥3 min) with eye/expression cues — then merges your downloaded clips while preserving native Hindi lip-sync.
              </div>
            </div>
            <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
              <button className="btn sm" disabled={autoBusy} onClick={runAutoDirect}>
                {autoBusy ? 'Selecting...' : '✨ Auto-Pick Best Free Tools'}
              </button>
              <button className="btn sm" disabled={directorBusy} onClick={generateDirectorPack}>
                {directorBusy ? 'Building Pack...' : '🎬 Generate 8s Director Pack'}
              </button>
              <button className="btn sm" disabled={inAppBusy || !lastProjectId} onClick={runInAppCinematic} title="Research -> Voice -> Original Music/SFX -> 4-Bus Mix -> Animated Render (in-app)">
                {inAppBusy ? 'Rendering...' : '🎥 Render In-App (Research+Voice+FX)'}
              </button>
              <label className="btn sm primary" style={{ cursor: mergeBusy ? 'not-allowed' : 'pointer', opacity: mergeBusy ? 0.65 : 1 }}>
                {mergeBusy ? 'Merging Clips...' : '📥 Upload & Merge Native Clips'}
                <input type="file" accept="video/mp4,video/quicktime,video/webm,.mp4,.mov,.webm,.mkv" multiple hidden disabled={mergeBusy} onChange={handleNativeClipsMerge} />
              </label>
              <label className="row muted" style={{ gap: 4, fontSize: 11.5 }}>
                <input type="checkbox" checked={addAmbientBed} onChange={(e) => setAddAmbientBed(e.target.checked)} /> Subtle horror ambience
              </label>
            </div>
          </div>

          {autoPlan && (
            <div className="mt" style={{ borderTop: '1px solid var(--border)', paddingTop: 10, fontSize: 12 }}>
              <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
                <span className="badge ok">Style: {autoPlan.auto_decisions?.style_detection?.style_mode || 'auto'}</span>
                <span className="badge ok">Lighting: {autoPlan.auto_decisions?.lighting_label}</span>
                <span className="badge info">Video: {autoPlan.live_readiness?.video_route}</span>
                <span className="badge ok">Voice: {autoPlan.live_readiness?.voice_route}</span>
                <span className="badge info">Music: {autoPlan.auto_decisions?.music_mood}</span>
                <span className="badge info">CC0 Assets: {(autoPlan.cc0_assets_prepared || []).length} checked</span>
              </div>
              {autoPlan.internet_research && (
                <div className="mt" style={{ fontSize: 11.5 }}>
                  <strong>Live Internet Research:</strong> {autoPlan.internet_research.sources_succeeded}/{autoPlan.internet_research.sources_total} free sources responded{' '}
                  <span className="muted">
                    ({(autoPlan.internet_research.sources_checked || []).map((s: any) => `${s.source}:${s.ok ? '✓' : s.skipped ? 'skip' : 'off'}`).join(' · ')})
                  </span>
                </div>
              )}
              {autoPlan.viral_cinematic_grammar && (
                <div className="muted mt" style={{ fontSize: 11.5 }}>
                  <strong>Viral-Reel Grammar ({autoPlan.viral_cinematic_grammar.archetype}):</strong> {autoPlan.viral_cinematic_grammar.hook_0_3s} · FX: {(autoPlan.viral_cinematic_grammar.atmosphere_fx || []).join(', ')}
                </div>
              )}
              <div className="muted mt" style={{ fontSize: 11.5 }}>
                Open-source stack: {(autoPlan.selected_opensource_stack || []).map((s: any) => s.name).join(' · ')}
              </div>
              {(autoPlan.trending_github_discovered || []).length > 0 && (
                <div className="muted mt" style={{ fontSize: 11 }}>
                  GitHub (read-only): {(autoPlan.trending_github_discovered || []).map((g: any) => `${g.name} (★${g.stars})`).join(' · ')}
                </div>
              )}
              {(autoPlan.internet_research?.hf_models || []).length > 0 && (
                <div className="muted mt" style={{ fontSize: 11 }}>
                  Hugging Face models: {(autoPlan.internet_research.hf_models || []).slice(0, 4).map((m: any) => m.id).join(' · ')}
                </div>
              )}
            </div>
          )}

          {directorPack && (
            <div className="mt" style={{ borderTop: '1px solid var(--border)', paddingTop: 10 }}>
              <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 6 }}>
                <span style={{ fontSize: 12.5 }}>
                  <strong>{directorPack.shot_count} shots</strong> × {directorPack.clip_duration_sec}s = <strong>{directorPack.total_duration_sec}s</strong> ({directorPack.lip_sync_shot_count} lip-sync)
                </span>
                <div className="row" style={{ gap: 6 }}>
                  <button className="btn sm" onClick={() => { navigator.clipboard?.writeText(directorPack.markdown || ''); setNotice('Copied full Director Shot Pack to clipboard!'); }}>Copy Pack</button>
                  <button className="btn sm" onClick={downloadDirectorPack}>Download .md</button>
                  <button className="btn sm" onClick={() => setShowDirectorShots((v) => !v)}>{showDirectorShots ? 'Hide Shots' : 'Show Shots'}</button>
                </div>
              </div>
              {showDirectorShots && (
                <textarea
                  className="textarea mt"
                  readOnly
                  style={{ minHeight: 190, fontFamily: 'monospace', fontSize: 11.5 }}
                  value={directorPack.markdown || ''}
                />
              )}
            </div>
          )}

          {inAppResult?.video_url && (
            <div className="mt" style={{ borderTop: '1px solid var(--border)', paddingTop: 10 }}>
              <video controls src={inAppResult.video_url} style={{ width: '100%', maxHeight: 280, borderRadius: 8, background: '#000' }} />
              <div className="muted mt" style={{ fontSize: 12 }}>
                In-App Render: <strong>{inAppResult.duration_sec}s</strong> · Role: <code>{inAppResult.asset_role}</code> · Music: <code>{inAppResult.music_mood}</code> · SFX: <code>{inAppResult.sfx_used}</code> · Audio QC: <strong>{inAppResult.audio_qc?.passed ? 'PASS' : 'CHECK'}</strong>
              </div>
            </div>
          )}

          {mergeResult?.video_url && (
            <div className="mt" style={{ borderTop: '1px solid var(--border)', paddingTop: 10 }}>
              <video controls src={mergeResult.video_url} style={{ width: '100%', maxHeight: 280, borderRadius: 8, background: '#000' }} />
              <div className="row mt" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
                <span className="muted" style={{ fontSize: 12 }}>
                  Merged <strong>{mergeResult.clip_count}</strong> clips · <strong>{mergeResult.duration_sec}s</strong> · Role: <code>{mergeResult.asset_role}</code> · Audio QC: <strong>{mergeResult.audio_qc?.passed ? 'PASS' : 'CHECK'}</strong>
                </span>
                <button className="btn sm primary" onClick={() => onNavigate('publishing')}>Open in Publishing →</button>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Live Production Pipeline Transparency */}
      <div className="card mt">
        <div className="row" style={{ justifyContent: 'space-between' }}>
          <h3>Production Pipeline Status</h3>
          {lastProjectId && <span className="muted">Project ID: <code>{lastProjectId.slice(0, 8)}</code></span>}
        </div>
        <div className="unified-stages mt">
          {STAGE_DEFS.map((st, idx) => {
            const state = getStageState(st.id);
            return (
              <div key={st.id} className="stage-pill">
                <span className="muted" style={{ fontSize: 11 }}>{idx + 1}. {st.label}</span>
                <span className={`badge ${stageColor(state)}`}>{state}</span>
              </div>
            );
          })}
        </div>

        {plan && (
          <div className="row mt" style={{ gap: 8, flexWrap: 'wrap' }}>
            <span className="badge ok">Planned: {plan.recommended_duration_sec}s ({plan.recommended_duration_label})</span>
            <span className="badge info">Scenes: {scenes.length || plan.planned_scenes_count} ({plannedTotalSec}s summed)</span>
            <span className="badge warn">Est. Render: {plan.estimated_render_label}</span>
            <span className="badge info">Engine: {engine}</span>
            {jobState?.ffprobe?.ok && <span className="badge ok">Verified (FFprobe): {jobState.ffprobe.duration_sec}s</span>}
            <div className="muted" style={{ width: '100%', fontSize: 12 }}>{plan.reasoning}</div>
          </div>
        )}

        {jobState && (
          <div className={`alert mt ${['failed', 'qa_failed'].includes(jobState.status) ? 'err' : 'ok'}`}>
            <div className="row" style={{ justifyContent: 'space-between' }}>
              <strong>Render Job {jobState.job_id?.slice(0, 8)} — {jobState.status.toUpperCase()} ({jobState.render_engine})</strong>
              <span className="muted">
                Scenes: {jobState.completed_scenes?.length || 0}/{jobState.scenes?.length || 0} · Elapsed: {jobState.elapsed_sec}s
                {jobState.eta_sec !== null && jobState.status === 'running' ? ` · ETA: ${jobState.eta_sec}s` : ''}
              </span>
            </div>
            <div className="progress-bar mt"><div className="progress-fill" style={{ width: `${jobState.progress_pct || 0}%` }} /></div>
            {jobState.error && <div className="mt" style={{ color: '#fb7185' }}>{jobState.error}</div>}
            {jobState.qa && (
              <div className="row mt" style={{ gap: 6 }}>
                <span className={`badge ${jobState.qa.passed ? 'ok' : 'danger'}`}>QA: {jobState.qa.passed ? 'PASSED' : 'FAILED'}</span>
                <span className={`badge ${jobState.qa.av_sync_ok ? 'ok' : 'danger'}`}>A/V Sync: {jobState.qa.av_sync_ok ? 'OK' : 'Mismatch'}</span>
                <span className={`badge ${jobState.qa.min_duration_satisfied ? 'ok' : 'danger'}`}>Min Duration: {jobState.qa.min_duration_satisfied ? 'Met' : 'Short'}</span>
                <span className={`badge ${jobState.qa.complete_ending ? 'ok' : 'warn'}`}>Ending: {jobState.qa.complete_ending ? 'Complete' : 'Check'}</span>
              </div>
            )}
            {jobState.video_url && jobState.status === 'completed' && (
              <div className="mt">
                <div className="muted">Saved at: <code>{jobState.output_mp4}</code></div>
                <video className="preview mt" controls src={jobState.video_url} />
              </div>
            )}
          </div>
        )}
      </div>

      {/* Editable Storyboard */}
      {scenes.length > 0 && (
        <div className="card mt">
          <div className="row" style={{ justifyContent: 'space-between' }}>
            <h3>Editable Storyboard ({scenes.length} scenes · {plannedTotalSec}s total)</h3>
            <span className="muted">Edit scene titles, actions, cameras, or durations before generating</span>
          </div>
          <div className="table-wrap mt">
            <table>
              <thead><tr><th>#</th><th>Scene Title &amp; Beat</th><th>Action</th><th>Camera</th><th>Mood</th><th>Sec</th></tr></thead>
              <tbody>
                {scenes.map((s, idx) => (
                  <tr key={s.index}>
                    <td>{s.index}</td>
                    <td>
                      <input className="input" value={s.title} onChange={(e) => updateSceneField(idx, 'title', e.target.value)} />
                      <div className="muted" style={{ marginTop: 4 }}>{s.beat}</div>
                    </td>
                    <td>
                      <select className="select" value={s.action} onChange={(e) => updateSceneField(idx, 'action', e.target.value)}>
                        {['walk', 'talk', 'interact', 'wave', 'dance', 'explain'].map((a) => <option key={a} value={a}>{a}</option>)}
                      </select>
                    </td>
                    <td>
                      <select className="select" value={s.camera} onChange={(e) => updateSceneField(idx, 'camera', e.target.value)}>
                        {['wide_establish', 'dolly_in', 'orbit_left', 'orbit_right', 'low_hero', 'pull_back'].map((c) => <option key={c} value={c}>{c}</option>)}
                      </select>
                    </td>
                    <td>
                      <select className="select" value={s.mood} onChange={(e) => updateSceneField(idx, 'mood', e.target.value)}>
                        {['tense', 'curious', 'surprised', 'neutral', 'happy', 'confident'].map((m) => <option key={m} value={m}>{m}</option>)}
                      </select>
                    </td>
                    <td style={{ width: 82 }}>
                      <input className="input" type="number" min={4} max={300} value={s.duration_sec} onChange={(e) => updateSceneField(idx, 'duration_sec', Number(e.target.value))} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
