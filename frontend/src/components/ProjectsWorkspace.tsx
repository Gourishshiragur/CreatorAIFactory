import { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  Archive,
  ArrowLeft,
  CheckCircle2,
  Download,
  Film,
  FolderOpen,
  Play,
  Rocket,
  RotateCcw,
  Search,
  ShieldCheck,
} from 'lucide-react';
import { api } from '../api';

type FilterKey =
  | 'all'
  | 'in_progress'
  | 'needs_attention'
  | 'ready_to_publish'
  | 'published'
  | 'drafts'
  | 'archived';

type DetailTab = 'overview' | 'history' | 'pipeline' | 'output' | 'qa';

const STATUS_META: Record<string, { label: string; cls: string; desc: string }> = {
  draft: { label: 'Draft', cls: '', desc: 'Project created; production not started.' },
  queued: { label: 'Queued', cls: 'info', desc: 'Waiting for resources or provider.' },
  generating: { label: 'Generating', cls: 'info', desc: 'Production is running.' },
  needs_review: { label: 'Needs Review', cls: 'warn', desc: 'Requires inspection or missing final MP4.' },
  blocked: { label: 'Blocked', cls: 'danger', desc: 'Dependency or validation prevents progress.' },
  failed: { label: 'Failed', cls: 'danger', desc: 'Production failed.' },
  ready_to_publish: { label: 'Ready to Publish', cls: 'ok', desc: 'Final MP4 exists and passed QA.' },
  published: { label: 'Published', cls: 'ok', desc: 'Published and verified.' },
  archived: { label: 'Archived', cls: '', desc: 'Hidden from active production.' },
};

function fmtDate(iso?: string): string {
  if (!iso) return '—';
  return String(iso).replace('T', ' ').slice(0, 16);
}

function fmtStatus(st: string) {
  return STATUS_META[st] || { label: st.replace(/_/g, ' '), cls: '', desc: '' };
}

export function ProjectsWorkspace({
  categories,
  languages,
  formats,
  onRefresh,
}: {
  categories: any[];
  languages: any[];
  formats: any[];
  onRefresh: () => void;
}) {
  const [projects, setProjects] = useState<any[]>([]);
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [filter, setFilter] = useState<FilterKey>('all');
  const [search, setSearch] = useState('');
  const [showCreate, setShowCreate] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const [activeDetail, setActiveDetail] = useState<any>(null);
  const [detailTab, setDetailTab] = useState<DetailTab>('overview');

  // Create form state (preserved cleanly!)
  const [title, setTitle] = useState('');
  const [topic, setTopic] = useState('');
  const [screenplay, setScreenplay] = useState('');
  const [category, setCategory] = useState('data_engineering');
  const [language, setLanguage] = useState('hi');
  const [formatProfile, setFormatProfile] = useState('youtube_long');
  const [animationMode, setAnimationMode] = useState('auto_best_quality');
  const [duration, setDuration] = useState(180);

  const load = useCallback(async () => {
    setErr('');
    try {
      const r = await api.projects(true);
      setProjects(r.projects || []);
      setCounts(r.counts || {});
    } catch (e: any) {
      setErr(e?.message || 'Failed loading projects.');
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const openProject = async (id: string, tab: DetailTab = 'overview') => {
    setErr('');
    try {
      const detail = await api.projectDetail(id);
      setActiveDetail(detail);
      setDetailTab(tab);
      window.scrollTo({ top: 0, behavior: 'smooth' });
    } catch (e: any) {
      setErr(e?.message || 'Could not load project details.');
    }
  };

  const create = async (autoProduce: boolean) => {
    if (!title.trim()) {
      setErr('Enter a project title first.');
      return;
    }
    setBusy(true);
    setMsg('');
    setErr('');
    try {
      const res = await api.createProject({
        title: title.trim(),
        topic: topic.trim() || title.trim(),
        screenplay_text: screenplay,
        category,
        language,
        format_profile: formatProfile,
        duration_target_sec: duration,
        animation_mode: animationMode,
        auto_produce: autoProduce,
      });
      setMsg(autoProduce ? `Created & queued production job (${res.job?.id?.slice(0, 8)}).` : 'Draft project saved.');
      setShowCreate(false);
      setTitle('');
      setTopic('');
      setScreenplay('');
      await load();
      onRefresh();
    } catch (e: any) {
      setErr(e?.message || 'Failed creating project.');
    } finally {
      setBusy(false);
    }
  };

  const startProduction = async (id: string, confirmRerun = false) => {
    if (confirmRerun && !window.confirm('This project already has a verified final output. Start another production run?')) return;
    setBusy(true);
    setErr('');
    try {
      const res = await api.produceProject(id);
      setMsg(`Queued production job ${res.job?.id?.slice(0, 8) || ''}.`);
      await load();
      if (activeDetail?.project?.id === id) {
        setActiveDetail(await api.projectDetail(id));
      }
      onRefresh();
    } catch (e: any) {
      setErr(e?.message || 'Could not queue production.');
    } finally {
      setBusy(false);
    }
  };

  const archiveProj = async (id: string, projTitle: string) => {
    setErr('');
    try {
      await api.archiveProject(id);
      setMsg(`Archived "${projTitle}". All scripts, jobs, and files remain preserved and recoverable.`);
      if (activeDetail?.project?.id === id) setActiveDetail(null);
      await load();
      onRefresh();
    } catch (e: any) {
      setErr(e?.message || 'Archive failed.');
    }
  };

  const restoreProj = async (id: string, projTitle: string) => {
    setErr('');
    try {
      await api.restoreProject(id);
      setMsg(`Restored "${projTitle}" back into Drafts.`);
      await load();
      if (activeDetail?.project?.id === id) {
        setActiveDetail(await api.projectDetail(id));
      }
      onRefresh();
    } catch (e: any) {
      setErr(e?.message || 'Restore failed.');
    }
  };

  // --- FULL PROJECT DETAILS PAGE ---
  if (activeDetail) {
    const p = activeDetail.project;
    const sm = fmtStatus(p.status);
    const checks = activeDetail.readiness_checks || {};
    const jobs: any[] = activeDetail.jobs || [];
    const stages: any[] = activeDetail.pipeline_stages || [];
    const qrs: any[] = activeDetail.quality_reports || [];
    const latestQa = qrs[0] || null;
    const canContinue = ['draft', 'queued', 'failed', 'blocked', 'needs_review'].includes(p.status);

    return (
      <div style={{ display: 'grid', gap: 14 }}>
        <div className="card">
          <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
            <div style={{ display: 'grid', gap: 4 }}>
              <button className="btn sm ghost" style={{ justifySelf: 'start', paddingLeft: 0 }} onClick={() => setActiveDetail(null)}>
                <ArrowLeft size={13} /> Back to Projects
              </button>
              <div className="row" style={{ gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
                <h2 style={{ margin: 0, fontSize: 19 }}>{p.title}</h2>
                <span className={`badge ${sm.cls}`}>{sm.label}</span>
                {p.is_test_run && <span className="badge warn">Test Run</span>}
                {p.is_duplicate && <span className="badge">Duplicate</span>}
              </div>
              <div className="muted" style={{ fontSize: 12 }}>
                {p.category.replace(/_/g, ' ')} · {p.language.toUpperCase()} · {p.aspect_ratio} · Target {p.duration_target_sec}s · Updated {fmtDate(p.updated_at)}
              </div>
            </div>
            <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
              {canContinue && (
                <button className="btn sm primary" disabled={busy} onClick={() => startProduction(p.id, false)}>
                  <Rocket size={12} /> Continue Production
                </button>
              )}
              {p.status === 'archived' ? (
                <button className="btn sm" onClick={() => restoreProj(p.id, p.title)}><RotateCcw size={12} /> Restore</button>
              ) : (
                <button className="btn sm" onClick={() => archiveProj(p.id, p.title)}><Archive size={12} /> Archive</button>
              )}
            </div>
          </div>

          {p.status_reason && (
            <div className="alert err mt" style={{ fontSize: 12, marginBottom: 0 }}>
              <AlertTriangle size={13} style={{ verticalAlign: -2, marginRight: 6 }} />
              {p.status_reason}
            </div>
          )}
          {msg && <div className="alert ok mt" style={{ fontSize: 12, marginBottom: 0 }}>{msg}</div>}
          {err && <div className="alert err mt" style={{ fontSize: 12, marginBottom: 0 }}>{err}</div>}

          <div className="row mt" style={{ gap: 6, flexWrap: 'wrap', borderTop: '1px solid rgba(148,163,184,0.16)', paddingTop: 10 }}>
            {([
              ['overview', 'Overview'],
              ['history', `Production History (${jobs.length})`],
              ['pipeline', 'Production Pipeline'],
              ['output', 'Final Output'],
              ['qa', `Quality Report (${qrs.length})`],
            ] as [DetailTab, string][]).map(([k, lbl]) => (
              <button key={k} className={`btn sm ${detailTab === k ? 'primary' : ''}`} onClick={() => setDetailTab(k)}>
                {lbl}
              </button>
            ))}
          </div>
        </div>

        {/* OVERVIEW TAB */}
        {detailTab === 'overview' && (
          <div className="grid-2" style={{ gap: 14, alignItems: 'start' }}>
            <div className="card" style={{ display: 'grid', gap: 10, fontSize: 13 }}>
              <h3 style={{ margin: 0, fontSize: 14 }}>Project Overview</h3>
              <div><strong>Description / Brief:</strong> <div className="muted" style={{ marginTop: 3 }}>{p.topic || '—'}</div></div>
              <div className="grid-2" style={{ gap: 8, fontSize: 12.5 }}>
                <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}><div className="muted">Content Type</div><strong>{p.category.replace(/_/g, ' ')}</strong></div>
                <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}><div className="muted">Language</div><strong>{p.language.toUpperCase()}</strong></div>
                <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}><div className="muted">Target Duration</div><strong>{p.duration_target_sec}s</strong></div>
                <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}><div className="muted">Aspect / Engine</div><strong>{p.aspect_ratio} · {p.animation_mode}</strong></div>
              </div>
              {p.screenplay_text && (
                <div>
                  <strong>Screenplay Excerpt:</strong>
                  <pre style={{ background: '#0f172a', padding: 10, borderRadius: 6, fontSize: 11.5, maxHeight: 200, overflow: 'auto', margin: '4px 0 0', whiteSpace: 'pre-wrap' }}>
                    {p.screenplay_text.slice(0, 1400)}
                  </pre>
                </div>
              )}
            </div>

            <div className="card" style={{ display: 'grid', gap: 8 }}>
              <h3 style={{ margin: 0, fontSize: 14, display: 'flex', alignItems: 'center', gap: 6 }}>
                <ShieldCheck size={15} color="#22c55e" /> Publishing Readiness Checks
              </h3>
              <p className="muted" style={{ margin: 0, fontSize: 12 }}>
                A project is marked <strong>Ready to Publish</strong> ONLY when every check below passes on disk.
              </p>
              {([
                ['Final MP4 Exists on Disk', checks.final_mp4_exists],
                ['Valid Output Metadata (duration > 0)', checks.valid_output_metadata],
                ['Required QA Passed', checks.qa_passed],
                ['Copyright Passed', checks.copyright_passed],
                ['Safety Passed', checks.safety_passed],
              ] as [string, boolean][]).map(([lbl, ok]) => (
                <div key={lbl} className="row" style={{ justifyContent: 'space-between', padding: '7px 10px', background: 'var(--surface-2)', borderRadius: 6, fontSize: 12.5 }}>
                  <span>{lbl}</span>
                  <span className={`badge ${ok ? 'ok' : 'danger'}`}>{ok ? 'PASS' : 'MISSING / FAIL'}</span>
                </div>
              ))}
              <div className="muted" style={{ fontSize: 11 }}>
                Raw DB status: <code>{p.raw_db_status}</code> · Standardized status: <code>{p.status}</code>
              </div>
            </div>
          </div>
        )}

        {/* PRODUCTION HISTORY TAB (Individual Jobs!) */}
        {detailTab === 'history' && (
          <div className="card">
            <h3 style={{ marginTop: 0, fontSize: 14 }}>Production History — Individual Generation Attempts ({jobs.length})</h3>
            {jobs.length === 0 ? (
              <p className="muted" style={{ margin: 0 }}>No ProductionJob records linked to this project yet.</p>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Job ID</th><th>Type</th><th>Created</th><th>Provider(s)</th><th>Tries</th><th>Status</th><th>Stage / Error</th></tr></thead>
                  <tbody>
                    {jobs.map((j) => (
                      <tr key={j.id}>
                        <td><code>{j.id.slice(0, 8)}</code></td>
                        <td style={{ fontSize: 11.5 }}>{j.job_type}</td>
                        <td className="muted" style={{ fontSize: 11 }}>{fmtDate(j.created_at)}</td>
                        <td style={{ fontSize: 11 }}>{(j.providers_used || []).join(', ') || '—'}</td>
                        <td>{j.attempts}/{j.max_attempts}</td>
                        <td><span className={`badge ${j.status === 'completed' ? 'ok' : j.status === 'failed' ? 'danger' : j.status === 'running' ? 'info' : 'warn'}`}>{j.status}</span></td>
                        <td className="muted" style={{ fontSize: 11 }}>{j.error_message || j.current_stage}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}

        {/* PRODUCTION PIPELINE TAB (Actual Stages Only!) */}
        {detailTab === 'pipeline' && (
          <div className="card">
            <h3 style={{ marginTop: 0, fontSize: 14 }}>Actual Production Pipeline (9 Stages — Never Fabricated)</h3>
            <div style={{ display: 'grid', gap: 8 }}>
              {stages.map((s, idx) => (
                <div key={s.stage} className="row" style={{ justifyContent: 'space-between', padding: '10px 12px', background: 'var(--surface-2)', borderRadius: 6, fontSize: 13 }}>
                  <div className="row" style={{ gap: 10 }}>
                    <span className="muted" style={{ fontFamily: 'monospace' }}>{String(idx + 1).padStart(2, '0')}</span>
                    <strong>{s.stage}</strong>
                    <span className="muted" style={{ fontSize: 11.5 }}>{s.detail}</span>
                  </div>
                  <span className={`badge ${s.status === 'completed' ? 'ok' : s.status === 'failed' ? 'danger' : s.status === 'running' ? 'info' : ''}`}>
                    {s.status.replace(/_/g, ' ')}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* FINAL OUTPUT TAB */}
        {detailTab === 'output' && (
          <div className="card" style={{ display: 'grid', gap: 12 }}>
            <h3 style={{ margin: 0, fontSize: 14 }}>Final Output</h3>
            {p.final_video_url ? (
              <>
                <video src={p.final_video_url} controls preload="metadata" style={{ width: '100%', maxHeight: 460, borderRadius: 8, background: '#000' }} />
                <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
                  <div className="muted" style={{ fontSize: 12 }}>
                    Verified MP4 · {p.final_video_duration_sec.toFixed(1)}s · {(p.final_video_size_bytes / (1024 * 1024)).toFixed(2)} MB
                  </div>
                  <div className="row" style={{ gap: 8 }}>
                    <a className="btn sm primary" href={p.final_video_url} download><Download size={12} /> Download MP4</a>
                    <button className="btn sm" disabled={busy} onClick={() => startProduction(p.id, true)}>
                      <Rocket size={12} /> Start Another Production Run
                    </button>
                  </div>
                </div>
              </>
            ) : (
              <div className="card" style={{ background: 'var(--surface-2)', textAlign: 'center', padding: 28 }}>
                <Film size={28} className="muted" />
                <h4 style={{ margin: '10px 0 4px' }}>No Verified Final MP4 Available</h4>
                <p className="muted" style={{ margin: '0 auto 12px', maxWidth: 420, fontSize: 12.5 }}>
                  {p.status_reason || 'This project has no active final MP4 file on disk. It will not be labeled Ready to Publish until a valid MP4 renders and passes QA.'}
                </p>
                {p.status !== 'archived' && (
                  <button className="btn sm primary" disabled={busy} onClick={() => startProduction(p.id, false)}>
                    <Rocket size={12} /> Continue Production
                  </button>
                )}
              </div>
            )}
          </div>
        )}

        {/* QUALITY REPORT TAB */}
        {detailTab === 'qa' && (
          <div className="card" style={{ display: 'grid', gap: 12 }}>
            <h3 style={{ margin: 0, fontSize: 14 }}>Quality Report</h3>
            {!latestQa ? (
              <p className="muted" style={{ margin: 0 }}>No Quality Report has been generated for this project yet.</p>
            ) : (
              <>
                <div className="grid-4" style={{ gap: 10 }}>
                  <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}>
                    <div className="kpi-lbl">Overall Score</div>
                    <div className="kpi-val">{latestQa.overall_score}</div>
                  </div>
                  <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}>
                    <div className="kpi-lbl">Technical / QA</div>
                    <div style={{ marginTop: 6 }}><span className={`badge ${latestQa.passed ? 'ok' : 'danger'}`}>{latestQa.passed ? 'PASS' : 'FAIL'}</span></div>
                  </div>
                  <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}>
                    <div className="kpi-lbl">Copyright</div>
                    <div style={{ marginTop: 6 }}><span className={`badge ${latestQa.copyright_passed ? 'ok' : 'danger'}`}>{latestQa.copyright_passed ? 'PASS' : 'FAIL'}</span></div>
                  </div>
                  <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}>
                    <div className="kpi-lbl">Safety</div>
                    <div style={{ marginTop: 6 }}><span className={`badge ${latestQa.safety_passed ? 'ok' : 'danger'}`}>{latestQa.safety_passed ? 'PASS' : 'FAIL'}</span></div>
                  </div>
                </div>
                <div className="grid-3" style={{ gap: 10, fontSize: 12 }}>
                  <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}><strong>Visual Quality</strong><div className="muted mt">{latestQa.checks?.visual_quality ?? latestQa.checks?.motion_score ?? 'Not separately scored'}</div></div>
                  <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}><strong>Audio Quality</strong><div className="muted mt">{latestQa.checks?.audio_quality ?? latestQa.checks?.mean_volume_db ?? 'Not separately scored'}</div></div>
                  <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}><strong>Character Consistency</strong><div className="muted mt">{latestQa.checks?.character_consistency ?? 'Not separately scored'}</div></div>
                </div>
                {(latestQa.defects || []).length > 0 ? (
                  <div className="alert err" style={{ fontSize: 12 }}>
                    <strong>Defects:</strong>
                    <ul style={{ margin: '4px 0 0', paddingLeft: 18 }}>
                      {latestQa.defects.map((d: string) => <li key={d}>{d}</li>)}
                    </ul>
                    {latestQa.revision_stage && <div className="mt">Revision stage: <code>{latestQa.revision_stage}</code></div>}
                  </div>
                ) : (
                  <div className="alert ok" style={{ fontSize: 12 }}><CheckCircle2 size={13} style={{ verticalAlign: -2, marginRight: 6 }} /> Zero QA defects reported.</div>
                )}
              </>
            )}
          </div>
        )}
      </div>
    );
  }

  // --- CLEAN ENTERPRISE PROJECTS LIST ---
  const visible = projects.filter((p) => {
    if (search.trim() && !`${p.title} ${p.category} ${p.status}`.toLowerCase().includes(search.toLowerCase())) return false;
    if (filter === 'archived') return p.status === 'archived';
    if (p.status === 'archived') return false;
    if (filter === 'in_progress') return p.status === 'queued' || p.status === 'generating';
    if (filter === 'needs_attention') return p.status === 'needs_review' || p.status === 'blocked' || p.status === 'failed';
    if (filter === 'ready_to_publish') return p.status === 'ready_to_publish';
    if (filter === 'published') return p.status === 'published';
    if (filter === 'drafts') return p.status === 'draft';
    return true;
  });

  const filters: [FilterKey, string][] = [
    ['all', `All Projects (${counts.all_active ?? 0})`],
    ['in_progress', `In Progress (${counts.in_progress ?? 0})`],
    ['needs_attention', `Needs Attention (${counts.needs_attention ?? 0})`],
    ['ready_to_publish', `Ready to Publish (${counts.ready_to_publish ?? 0})`],
    ['published', `Published (${counts.published ?? 0})`],
    ['drafts', `Drafts (${counts.drafts ?? 0})`],
    ['archived', `Archived (${counts.archived ?? 0})`],
  ];

  return (
    <div style={{ display: 'grid', gap: 14 }}>
      <div className="card">
        <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
          <div>
            <h3 style={{ margin: 0 }}>Projects</h3>
            <div className="muted" style={{ fontSize: 12, marginTop: 2 }}>
              {counts.all_active ?? 0} active projects · {counts.ready_to_publish ?? 0} verified ready · {counts.archived ?? 0} archived/test runs preserved
            </div>
          </div>
          <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
            <div style={{ position: 'relative' }}>
              <Search size={13} className="muted" style={{ position: 'absolute', left: 9, top: '50%', transform: 'translateY(-50%)' }} />
              <input
                className="input"
                placeholder="Search projects..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                style={{ width: 200, padding: '6px 10px 6px 28px' }}
              />
            </div>
            <button className="btn primary sm" onClick={() => setShowCreate((v) => !v)}>
              {showCreate ? 'Close Form' : '+ New Project'}
            </button>
          </div>
        </div>

        <div className="row mt" style={{ gap: 6, flexWrap: 'wrap' }}>
          {filters.map(([k, lbl]) => (
            <button key={k} className={`btn sm ${filter === k ? 'primary' : ''}`} onClick={() => setFilter(k)}>
              {lbl}
            </button>
          ))}
        </div>

        {msg && <div className="alert ok mt" style={{ marginBottom: 0 }}>{msg}</div>}
        {err && <div className="alert err mt" style={{ marginBottom: 0 }}>{err}</div>}

        {showCreate && (
          <div className="card mt" style={{ background: 'var(--surface-2)' }}>
            <div className="grid-2">
              <label className="field">Title<input className="input" placeholder="e.g. Platform Number 0 — Part 3" value={title} onChange={(e) => setTitle(e.target.value)} /></label>
              <label className="field">Category
                <select className="select" value={category} onChange={(e) => setCategory(e.target.value)}>
                  {categories.map((c) => <option key={c.id} value={c.id}>{c.group} — {c.name}</option>)}
                </select>
              </label>
              <label className="field">Format
                <select className="select" value={formatProfile} onChange={(e) => setFormatProfile(e.target.value)}>
                  {formats.map((f) => <option key={f.id} value={f.id}>{f.name} ({f.aspect_ratio})</option>)}
                </select>
              </label>
              <label className="field">Engine
                <select className="select" value={animationMode} onChange={(e) => setAnimationMode(e.target.value)}>
                  <option value="auto_best_quality">Auto Best Quality (Cloud Free First)</option>
                  <option value="ai_video_cloud">Free Cloud AI Video</option>
                  <option value="blender_bpy">Blender 3D</option>
                  <option value="2d_procedural">2D Procedural</option>
                </select>
              </label>
              <label className="field">Language
                <select className="select" value={language} onChange={(e) => setLanguage(e.target.value)}>
                  {languages.map((l) => <option key={l.code} value={l.code}>{l.name} ({l.native_name})</option>)}
                </select>
              </label>
              <label className="field">Target Duration (sec, ≥180 recommended)
                <input className="input" type="number" min={30} max={900} value={duration} onChange={(e) => setDuration(Number(e.target.value))} />
              </label>
            </div>
            <label className="field mt">Story / Topic Brief<textarea className="textarea" value={topic} onChange={(e) => setTopic(e.target.value)} /></label>
            <label className="field mt">Full Screenplay (Optional)<textarea className="textarea" style={{ minHeight: 90 }} value={screenplay} onChange={(e) => setScreenplay(e.target.value)} /></label>
            <div className="row mt">
              <button className="btn primary sm" disabled={busy} onClick={() => create(true)}><Rocket size={13} /> Create &amp; Queue</button>
              <button className="btn sm" disabled={busy} onClick={() => create(false)}>Save Draft</button>
            </div>
          </div>
        )}
      </div>

      {/* Responsive Clean Enterprise Project Cards */}
      {visible.length === 0 ? (
        <div className="card"><p className="muted" style={{ margin: 0 }}>No projects match this filter.</p></div>
      ) : (
        <div className="grid-2" style={{ gap: 12 }}>
          {visible.map((p) => {
            const sm = fmtStatus(p.status);
            const canContinue = ['draft', 'queued', 'failed', 'blocked', 'needs_review'].includes(p.status);
            return (
              <div key={p.id} className="card" style={{ display: 'grid', gap: 10, padding: 14 }}>
                <div className="row" style={{ gap: 12, alignItems: 'flex-start', flexWrap: 'nowrap' }}>
                  {p.thumbnail_url ? (
                    <img
                      src={p.thumbnail_url}
                      alt={p.title}
                      style={{ width: 96, height: 64, objectFit: 'cover', borderRadius: 6, flexShrink: 0, background: '#0f172a' }}
                    />
                  ) : (
                    <div style={{ width: 96, height: 64, borderRadius: 6, flexShrink: 0, background: 'var(--surface-2)', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                      <Film size={20} className="muted" />
                    </div>
                  )}
                  <div style={{ minWidth: 0, flex: 1 }}>
                    <div className="row" style={{ justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 }}>
                      <strong style={{ fontSize: 14, lineHeight: 1.3 }}>{p.title}</strong>
                      <span className={`badge ${sm.cls}`} style={{ whiteSpace: 'nowrap' }}>{sm.label}</span>
                    </div>
                    <div className="muted" style={{ fontSize: 11.5, marginTop: 4 }}>
                      {p.category.replace(/_/g, ' ')} · {p.language.toUpperCase()} · {p.aspect_ratio} · Updated {fmtDate(p.updated_at)}
                    </div>
                    <div className="row mt" style={{ gap: 5, flexWrap: 'wrap' }}>
                      {p.qa_score !== null && (
                        <span className={`badge ${p.qa_passed ? 'ok' : 'danger'}`}>QA {p.qa_score}</span>
                      )}
                      {p.jobs_count > 0 && <span className="badge">{p.jobs_count} job{p.jobs_count === 1 ? '' : 's'}</span>}
                      {p.is_test_run && <span className="badge warn">Test Run</span>}
                      {p.is_duplicate && <span className="badge">Duplicate</span>}
                      {!p.is_duplicate && p.final_mp4_exists && <span className="badge ok">Primary</span>}
                    </div>
                  </div>
                </div>

                {p.status_reason && p.status !== 'ready_to_publish' && p.status !== 'draft' && (
                  <div className="muted" style={{ fontSize: 11.5, background: 'rgba(245,158,11,0.08)', padding: '5px 8px', borderRadius: 5 }}>
                    {p.status_reason}
                  </div>
                )}

                <div className="row" style={{ gap: 6, flexWrap: 'wrap', borderTop: '1px solid rgba(148,163,184,0.14)', paddingTop: 8 }}>
                  <button className="btn sm primary" onClick={() => openProject(p.id, 'overview')}>
                    <FolderOpen size={12} /> Open Project
                  </button>
                  {canContinue && (
                    <button className="btn sm" disabled={busy} onClick={() => startProduction(p.id, false)}>
                      Continue Production
                    </button>
                  )}
                  {p.final_video_url && (
                    <button className="btn sm" onClick={() => openProject(p.id, 'output')}>
                      <Play size={12} /> Preview
                    </button>
                  )}
                  {p.qa_score !== null && (
                    <button className="btn sm" onClick={() => openProject(p.id, 'qa')}>
                      View QA Report
                    </button>
                  )}
                  {p.status === 'archived' ? (
                    <button className="btn sm" onClick={() => restoreProj(p.id, p.title)}>
                      <RotateCcw size={12} /> Restore
                    </button>
                  ) : (
                    <button className="btn sm ghost" onClick={() => archiveProj(p.id, p.title)}>
                      Archive
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
