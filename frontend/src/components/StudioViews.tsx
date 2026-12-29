import React, { useCallback, useEffect, useState } from 'react';
import {
  BookOpen,
  CheckCircle2,
  Download,
  ExternalLink,
  Play,
  RefreshCw,
  Rocket,
  RotateCcw,
  ShieldAlert,
  Square,
  XCircle,
  Zap,
} from 'lucide-react';
import { api } from '../api';
import { CharactersGalleryPanel } from './CharactersGalleryPanel';
import type { AgentInfo, AssetInfo, CategoryInfo, JobInfo, OverviewData, Project, ProviderInfo, TabId } from '../types';

const statusBadge = (s: string) => {
  if (['completed', 'available', 'passed', 'qa_passed', 'synced', 'approved', 'published', 'connected'].includes(s)) return 'ok';
  if (['pending', 'running', 'queued', 'staged', 'waiting_for_provider', 'waiting_for_quota', 'pending_approval', 'not_configured', 'read_only', 'export_pack_ready', 'waiting'].includes(s)) return 'warn';
  if (['failed', 'error', 'disabled_paid', 'disabled_policy', 'missing_binary', 'offline', 'rejected', 'cancelled', 'needs_revision'].includes(s)) return 'danger';
  return 'info';
};

/* -------------------------------------------------------------------------- */
/* 1. DASHBOARD (CREATOR-FIRST, PROGRESSIVE DISCLOSURE)                       */
/* -------------------------------------------------------------------------- */
export function OverviewView({ overview, onNavigate, onRefresh }: { overview: OverviewData | null; onNavigate: (t: TabId) => void; onRefresh: () => void }) {
  const [showSystem, setShowSystem] = useState(false);
  const [pubSummary, setPubSummary] = useState<any>(null);
  const [analyticsSummary, setAnalyticsSummary] = useState<any>(null);
  const [dailyReport, setDailyReport] = useState<any>(null);

  useEffect(() => {
    let alive = true;
    Promise.all([
      api.publishing().catch(() => null),
      api.analytics().catch(() => null),
      api.dailyCreatorReport().catch(() => null),
    ]).then(([pub, an, dr]) => {
      if (!alive) return;
      setPubSummary(pub);
      setAnalyticsSummary(an);
      setDailyReport(dr);
    });
    return () => { alive = false; };
  }, []);

  if (!overview) return <div className="card muted">Loading dashboard from live backend...</div>;
  const k = overview.kpis;
  const r = overview.resources;
  const prettyStatus = (s: string) => s.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());

  const pubRecords: any[] = pubSummary?.records || [];
  const readyForReview = pubRecords.filter((x) => x.approval_status === 'pending_approval' || (!x.approval_status && ['staged', 'export_pack_ready', 'pending_approval'].includes(x.publish_status || x.status))).length;
  const approvedCount = pubRecords.filter((x) => x.approval_status === 'approved').length;
  const publishedCount = pubRecords.filter((x) => x.publish_status === 'published' || x.status === 'published').length;
  const failedJobs = Number(k.jobs_failed ?? 0);
  const activeProjects = overview.recent_projects.filter((p) => !['archived', 'rejected_cleaned_up'].includes(p.status));
  const completedVideos: any[] = dailyReport?.report?.F_finished_videos || [];
  const highlights: any[] = (overview.daily_recommendations || []).slice(0, 4);
  const nextRec = dailyReport?.report?.H_recommended_next_production;
  const analyticsRows: any[] = analyticsSummary?.records || [];
  const totalViews = analyticsRows.reduce((s, x) => s + Number(x.views || 0), 0);
  const totalLikes = analyticsRows.reduce((s, x) => s + Number(x.likes || 0), 0);

  return (
    <div>
      {/* 5 compact creator-outcome KPI cards */}
      <div className="grid-5">
        <button type="button" className="kpi-card clickable" onClick={() => onNavigate('production')}>
          <span className="kpi-lbl">Active Projects</span>
          <span className="kpi-val">{k.projects_total ?? 0}</span>
          <span className="kpi-sub">{(k.jobs_running ?? 0) + (k.jobs_pending ?? 0)} running/queued</span>
        </button>
        <button type="button" className="kpi-card clickable" onClick={() => onNavigate('publishing')}>
          <span className="kpi-lbl">Ready for Review</span>
          <span className="kpi-val" style={{ color: readyForReview > 0 ? '#fbbf24' : undefined }}>{readyForReview}</span>
          <span className="kpi-sub">Owner approval queue</span>
        </button>
        <button type="button" className="kpi-card clickable" onClick={() => onNavigate('publishing')}>
          <span className="kpi-lbl">Approved Videos</span>
          <span className="kpi-val" style={{ color: approvedCount > 0 ? '#34d399' : undefined }}>{approvedCount}</span>
          <span className="kpi-sub">Private-first ready</span>
        </button>
        <button type="button" className="kpi-card clickable" onClick={() => onNavigate('channels')}>
          <span className="kpi-lbl">Published Videos</span>
          <span className="kpi-val">{publishedCount}</span>
          <span className="kpi-sub">{(k as any).ready_videos_count ?? 0} total MP4s</span>
        </button>
        <button type="button" className="kpi-card clickable" onClick={() => onNavigate('scheduler')}>
          <span className="kpi-lbl">Failed Jobs</span>
          <span className="kpi-val" style={{ color: failedJobs > 0 ? '#fb7185' : '#34d399' }}>{failedJobs}</span>
          <span className="kpi-sub">{k.jobs_waiting ?? 0} waiting quota/GPU</span>
        </button>
      </div>

      {/* Compact quick-create bar */}
      <div className="card compact mt">
        <div className="row" style={{ justifyContent: 'space-between' }}>
          <div className="row">
            <button className="btn primary sm" onClick={() => onNavigate('stories')}><BookOpen size={13} /> New Story / Film</button>
            <button className="btn sm" onClick={() => onNavigate('create_tech')}><Rocket size={13} /> Tech &amp; Data</button>
            <button className="btn sm" onClick={() => onNavigate('kids_songs')}><Play size={13} /> Kids Songs</button>
            <button className="btn sm" onClick={() => onNavigate('create_other')}>Other Videos</button>
          </div>
          <div className="row">
            <button className="btn sm" onClick={() => onNavigate('publishing')}>Review Queue →</button>
            <button className="btn sm ghost" onClick={onRefresh} title="Refresh dashboard"><RefreshCw size={12} /></button>
          </div>
        </div>
      </div>

      {/* Main 2-column creator workspace */}
      <div className="grid-dash mt">
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div className="card">
            <div className="row mb" style={{ justifyContent: 'space-between' }}>
              <h3 style={{ margin: 0 }}>Current Production Projects</h3>
              <button className="btn sm ghost" onClick={() => onNavigate('production')}>View all →</button>
            </div>
            {activeProjects.length === 0 ? (
              <div className="empty-state">No active projects yet. Start from Stories &amp; Entertainment or Technology &amp; Data Stories.</div>
            ) : (
              <div className="dash-list">
                {activeProjects.slice(0, 6).map((p) => (
                  <div key={p.id} className="dash-row">
                    <div className="dash-row-main">
                      <span className="dash-row-title">{p.title}</span>
                      <span className="dash-row-meta">{p.category} · {p.language} · {p.aspect_ratio} · {p.animation_mode}</span>
                    </div>
                    <div className="row" style={{ gap: 6, flexWrap: 'nowrap' }}>
                      {p.qa_score !== null && <span className="badge ok">QA {p.qa_score}</span>}
                      <span className={`badge ${statusBadge(p.status)}`}>{prettyStatus(p.status)}</span>
                      <button className="btn sm" onClick={() => onNavigate(p.final_video_url ? 'publishing' : 'production')}>
                        {p.final_video_url ? 'Review' : 'Open'}
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="card">
            <div className="row mb" style={{ justifyContent: 'space-between' }}>
              <h3 style={{ margin: 0 }}>Recent Completed Work</h3>
              <button className="btn sm ghost" onClick={() => onNavigate('library')}>Video Library →</button>
            </div>
            {completedVideos.length === 0 ? (
              <div className="empty-state">No verified completed videos reported yet. Finished MP4s appear here after QA checks pass.</div>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Video</th><th>Specs</th><th>QA</th><th>Action</th></tr></thead>
                  <tbody>
                    {completedVideos.slice(0, 5).map((v: any) => (
                      <tr key={v.asset_id}>
                        <td><strong style={{ fontSize: 12 }}>{v.title}</strong><div className="muted" style={{ fontSize: 11 }}>{v.provider}</div></td>
                        <td className="muted">{v.duration_sec != null ? `${Number(v.duration_sec).toFixed(1)}s` : '—'} · {v.width}×{v.height}</td>
                        <td>{v.qa_score !== null ? <span className={`badge ${v.qa_passed ? 'ok' : 'warn'}`}>{v.qa_score}</span> : '—'}</td>
                        <td>{v.video_url ? <a className="btn sm" href={v.video_url} target="_blank" rel="noreferrer"><Play size={11} /> Watch</a> : '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <div className="card">
            <div className="row mb" style={{ justifyContent: 'space-between' }}>
              <h3 style={{ margin: 0 }}>Daily Research Highlights</h3>
              <button className="btn sm ghost" onClick={() => onNavigate('discovery')}>Open Radar →</button>
            </div>
            {nextRec?.recommended_title && (
              <div className="alert ok mb" style={{ marginBottom: 8 }}>
                <div style={{ fontSize: 10.5, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em', opacity: 0.85 }}>Next Recommended</div>
                <strong style={{ display: 'block', marginTop: 2 }}>{nextRec.recommended_title}</strong>
                <span className="muted" style={{ fontSize: 11 }}>{nextRec.animation_format} · ₹0</span>
              </div>
            )}
            {highlights.length === 0 ? (
              <div className="empty-state">No trend highlights yet. Run YouTube Shorts Research inside Trends &amp; Research.</div>
            ) : (
              <div className="dash-list">
                {highlights.map((h) => (
                  <div key={h.id} className="dash-row">
                    <div className="dash-row-main">
                      <span className="dash-row-title">{h.title}</span>
                      <span className="dash-row-meta">{h.category} · {h.source}</span>
                    </div>
                    <span className="badge ok">{h.opportunity_score}</span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="card">
            <div className="row mb" style={{ justifyContent: 'space-between' }}>
              <h3 style={{ margin: 0 }}>Channel &amp; Publishing Performance</h3>
              <button className="btn sm ghost" onClick={() => onNavigate('analytics')}>Analytics →</button>
            </div>
            <div className="grid-3 mb">
              <div style={{ background: 'var(--surface-2)', border: '1px solid var(--border)', borderRadius: 7, padding: '8px 10px' }}>
                <div className="kpi-lbl">Views</div>
                <div className="kpi-val" style={{ fontSize: 17 }}>{totalViews.toLocaleString()}</div>
              </div>
              <div style={{ background: 'var(--surface-2)', border: '1px solid var(--border)', borderRadius: 7, padding: '8px 10px' }}>
                <div className="kpi-lbl">Likes</div>
                <div className="kpi-val" style={{ fontSize: 17 }}>{totalLikes.toLocaleString()}</div>
              </div>
              <div style={{ background: 'var(--surface-2)', border: '1px solid var(--border)', borderRadius: 7, padding: '8px 10px' }}>
                <div className="kpi-lbl">QA Pass</div>
                <div className="kpi-val" style={{ fontSize: 17 }}>{k.qa_pass_rate !== null ? `${k.qa_pass_rate}%` : '—'}</div>
              </div>
            </div>
            <div className="muted" style={{ fontSize: 11.5 }}>
              {analyticsRows.length === 0
                ? 'Real YouTube stats only (zero fabricated metrics). Connect & publish a video to sync views, likes, and comments.'
                : `${analyticsRows.length} tracked video metric snapshot(s) from connected platforms.`}
            </div>
          </div>
        </div>
      </div>

      {/* Progressive disclosure: system diagnostics & agent logs hidden from main creator overview */}
      <div className="card compact mt">
        <button type="button" className="accordion-toggle" onClick={() => setShowSystem((v) => !v)}>
          <span className="row" style={{ gap: 8 }}>
            <strong style={{ fontSize: 12 }}>System Diagnostics &amp; Execution Logs</strong>
            <span className={`badge ${r.ffmpeg_available ? 'ok' : 'danger'}`}>FFmpeg</span>
            <span className={`badge ${r.blender_available ? 'ok' : 'warn'}`}>Blender</span>
            <span className="muted" style={{ fontSize: 11.5 }}>{Math.round(r.free_ram_mb)} MB RAM free · D:\ {r.disk_d_free_gb} GB</span>
          </span>
          <span className="muted" style={{ fontSize: 11.5 }}>{showSystem ? 'Hide ▲' : 'Expand ▼'}</span>
        </button>
        {showSystem && (
          <div className="grid-2 mt">
            <div className="table-wrap">
              <table>
                <tbody>
                  <tr><td className="muted">CPU / OS</td><td>{r.cpu_count} threads · {r.os}</td></tr>
                  <tr><td className="muted">RAM</td><td>{Math.round(r.free_ram_mb)} MB free / {Math.round(r.total_ram_mb)} MB ({r.used_ram_pct}% used)</td></tr>
                  <tr><td className="muted">GPU</td><td>{r.gpu_summary} {r.has_cuda ? '(CUDA)' : '(CPU-only)'}</td></tr>
                  <tr><td className="muted">Disk Free</td><td>D:\ {r.disk_d_free_gb} GB · C:\ {r.disk_c_free_gb} GB</td></tr>
                  <tr><td className="muted">Agents / Storage</td><td>{k.agents_total ?? 30} agents ({k.agent_executions ?? 0} runs) · {k.media_storage_mb ?? 0} MB media</td></tr>
                </tbody>
              </table>
              <div className="row mt">
                <button className="btn sm" onClick={() => onNavigate('agents')}>Open AI Agents →</button>
                <button className="btn sm" onClick={() => onNavigate('resources')}>Open Resource Managers →</button>
              </div>
            </div>
            <div>
              {overview.recent_executions.length === 0 ? (
                <div className="empty-state">No recent agent executions logged.</div>
              ) : (
                <div className="table-wrap">
                  <table>
                    <thead><tr><th>Agent</th><th>Provider</th><th>Status</th><th>ms</th></tr></thead>
                    <tbody>
                      {overview.recent_executions.map((e) => (
                        <tr key={e.id}>
                          <td>{e.agent_name}</td>
                          <td className="muted">{e.provider_used}</td>
                          <td><span className={`badge ${statusBadge(e.status)}`}>{e.status}</span></td>
                          <td className="muted">{e.duration_ms}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* 2. AI CONTENT DISCOVERY                                                    */
/* -------------------------------------------------------------------------- */
export function DiscoveryView({ categories, languages, onPromoted }: { categories: CategoryInfo[]; languages: any[]; onPromoted: () => void }) {
  const [section, setSection] = useState<'brief' | 'radar' | 'search'>('brief');
  const [ideas, setIdeas] = useState<any[]>([]);
  const [shortsData, setShortsData] = useState<any>(null);
  const [dailyReport, setDailyReport] = useState<any>(null);
  const [animBusy, setAnimBusy] = useState(false);
  const [shortsBusy, setShortsBusy] = useState(false);
  const [query, setQuery] = useState('artificial intelligence OR data engineering');
  const [language, setLanguage] = useState('hi');
  const [category, setCategory] = useState('');
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState('');

  const load = useCallback(async () => {
    const [res, sr, dr] = await Promise.all([
      api.trends(),
      api.latestShortsResearch().catch(() => null),
      api.dailyCreatorReport().catch(() => null),
    ]);
    setIdeas(res.ideas || []);
    if (sr) setShortsData(sr);
    if (dr) setDailyReport(dr);
  }, []);
  useEffect(() => { load(); }, [load]);

  const runAnimationScan = async () => {
    setAnimBusy(true);
    setMsg('');
    try {
      const out = await api.runAnimationResearch(4);
      setMsg(`Animation Shorts scan complete: ${out.candidates_total} videos (${out.shorts_count} Shorts, ${out.emerging_count} emerging) across ${out.feeds_succeeded}/${out.feeds_total} feeds.`);
      await load();
    } catch (e: any) {
      setMsg(`Error: ${e.message}`);
    } finally {
      setAnimBusy(false);
    }
  };

  const runAnimResourceScan = async () => {
    setAnimBusy(true);
    setMsg('');
    try {
      const out = await api.discoverAnimationResources();
      setMsg(`Discovered ${out.total_discovered} animation resources (${out.inserted} new, ${out.updated} updated). Blind GPU downloads blocked.`);
      await load();
    } catch (e: any) {
      setMsg(`Error: ${e.message}`);
    } finally {
      setAnimBusy(false);
    }
  };

  const runProduceShort = async () => {
    setAnimBusy(true);
    setMsg('Producing original 9:16 Hindi animated Short (voices + lip-sync + camera parallax + rain + QA)...');
    try {
      const out = await api.produceAnimatedShort(true);
      setMsg(`Animated Short ready! ${out.ffprobe?.duration_sec}s · ${out.ffprobe?.width}×${out.ffprobe?.height} · motion=${out.temporal_motion?.motion_score} · QA ${out.qa_score}.`);
      await load();
    } catch (e: any) {
      setMsg(`Error: ${e.message}`);
    } finally {
      setAnimBusy(false);
    }
  };

  const runShorts = async () => {
    setShortsBusy(true);
    setMsg('');
    try {
      const out = await api.runShortsResearch(5);
      setMsg(`YouTube Shorts scan complete: ${out.candidates_total} candidates (${out.shorts_count} Shorts, ${out.emerging_count} emerging, ${out.established_old_count} old lifetime) — ${out.saved_new_db_rows} new DB row(s).`);
      await load();
    } catch (e: any) {
      setMsg(`Error: ${e.message}`);
    } finally {
      setShortsBusy(false);
    }
  };

  const scheduleDailyShorts = async () => {
    setShortsBusy(true);
    try {
      const out = await api.scheduleDailyShortsResearch();
      setMsg(`Daily YouTube Shorts research scheduled (${out.job?.status || 'queued'} · id ${String(out.job?.id || '').slice(0, 8)}).`);
      await load();
    } catch (e: any) {
      setMsg(`Error: ${e.message}`);
    } finally {
      setShortsBusy(false);
    }
  };

  const discover = async () => {
    setBusy(true);
    setMsg('');
    try {
      const out = await api.discoverTrends({ query, language, category: category || null });
      setMsg(`Checked ${out.sources_checked.join(', ')} — saved ${out.saved_count} real topic(s).` + (out.source_errors?.length ? ` Errors: ${out.source_errors.join(' | ')}` : ''));
      await load();
    } catch (e: any) {
      setMsg(`Error: ${e.message}`);
    } finally {
      setBusy(false);
    }
  };

  const promote = async (id: string) => {
    await api.promoteIdea(id);
    onPromoted();
  };

  return (
    <div>
      {/* Compact consolidated research actions */}
      <div className="card compact mb">
        <div className="row" style={{ justifyContent: 'space-between' }}>
          <div className="row">
            <button className="btn sm primary" onClick={runShorts} disabled={shortsBusy}>{shortsBusy ? 'Scanning...' : 'Scan YouTube Shorts'}</button>
            <button className="btn sm" onClick={runAnimationScan} disabled={animBusy}>{animBusy ? 'Scanning...' : 'Scan Animation Formats'}</button>
            <button className="btn sm" onClick={scheduleDailyShorts} disabled={shortsBusy}>Schedule Daily</button>
            <button className="btn sm" onClick={runAnimResourceScan} disabled={animBusy}>Discover Tools</button>
            <button className="btn sm" onClick={runProduceShort} disabled={animBusy}>Run 9:16 Proof</button>
          </div>
          <span className="badge ok">Free RSS &amp; Public APIs</span>
        </div>
        {msg && <div className="alert ok mt" style={{ marginBottom: 0 }}>{msg}</div>}
      </div>

      {/* Unified Trend Discovery + Shorts Radar tabs (consolidates overlapping views!) */}
      <div className="tab-bar" role="tablist">
        <button className={`tab-item ${section === 'brief' ? 'active' : ''}`} onClick={() => setSection('brief')}>
          Daily Creator Report
        </button>
        <button className={`tab-item ${section === 'radar' ? 'active' : ''}`} onClick={() => setSection('radar')}>
          YouTube Shorts Radar ({shortsData?.report?.candidates_total ?? 0})
        </button>
        <button className={`tab-item ${section === 'search' ? 'active' : ''}`} onClick={() => setSection('search')}>
          Topic Search &amp; Ideas ({ideas.length})
        </button>
      </div>

      {section === 'brief' && (
        dailyReport?.report ? (
          <div className="card">
            <div className="row mb" style={{ justifyContent: 'space-between' }}>
              <h3 style={{ margin: 0 }}>Daily Autonomous Creator Report (₹0 Zero-Budget)</h3>
              <div className="row">
                <span className="badge ok">{dailyReport.report.A_trending_animation_formats?.candidates_total || 0} Anim Videos</span>
                <span className="badge info">{dailyReport.report.D_selected_engines?.discovered_resources_total || 0} Resources</span>
                <span className="badge ok">{(dailyReport.report.F_finished_videos || []).length} Verified MP4s</span>
                <span className="badge warn">{(dailyReport.report.G_failed_or_waiting_jobs || []).length} Waiting/Failed</span>
              </div>
            </div>

            <div className="grid-2 mt">
              <div>
                <h4>Trending YouTube Animation Formats</h4>
                <div className="table-wrap">
                  <table>
                    <thead><tr><th>Format</th><th>Videos</th><th>Shorts</th><th>Emerging</th></tr></thead>
                    <tbody>
                      {Object.entries(dailyReport.report.A_trending_animation_formats?.formats_summary || {}).map(([fmt, info]: [string, any]) => (
                        <tr key={fmt}>
                          <td><strong>{fmt.replace(/_/g, ' ')}</strong></td>
                          <td>{info.count}</td>
                          <td>{info.shorts_count}</td>
                          <td><span className="badge ok">{info.emerging_count}</span></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div>
                <h4>Recommended Next Production</h4>
                <div className="alert ok">
                  <strong>{dailyReport.report.H_recommended_next_production?.recommended_title}</strong>
                  <div className="muted mt" style={{ fontSize: 11.5 }}>
                    Format: {dailyReport.report.H_recommended_next_production?.animation_format} · Engine: <code>{dailyReport.report.H_recommended_next_production?.recommended_engine}</code> · ₹0
                  </div>
                  <div className="muted mt" style={{ fontSize: 11.5 }}>{dailyReport.report.H_recommended_next_production?.reason}</div>
                </div>
                <h4>Active Engines (Local + Free Cloud)</h4>
                <div className="muted" style={{ fontSize: 11.5 }}>
                  {(dailyReport.report.D_selected_engines?.local_engines || []).map((e: any) => (
                    <div key={e.id}>• <strong>{e.label}</strong> — {e.capabilities}</div>
                  ))}
                </div>
              </div>
            </div>

            {(dailyReport.report.F_finished_videos || []).length > 0 && (
              <div className="mt">
                <h4>Finished Verified Video Previews</h4>
                <div className="table-wrap">
                  <table>
                    <thead><tr><th>Title</th><th>Role / Engine</th><th>Specs</th><th>QA</th><th>Preview</th></tr></thead>
                    <tbody>
                      {(dailyReport.report.F_finished_videos || []).slice(0, 6).map((v: any) => (
                        <tr key={v.asset_id}>
                          <td><strong>{v.title}</strong></td>
                          <td className="muted">{v.asset_role} · {v.provider}</td>
                          <td className="muted">{v.duration_sec}s · {v.width}×{v.height} · {v.size_mb} MB</td>
                          <td>{v.qa_score !== null ? <span className={`badge ${v.qa_passed ? 'ok' : 'warn'}`}>{v.qa_score}</span> : '—'}</td>
                          <td>{v.video_url ? <a className="btn sm" href={v.video_url} target="_blank" rel="noreferrer"><Play size={11} /> Play</a> : '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {(dailyReport.report.G_failed_or_waiting_jobs || []).length > 0 && (
              <div className="mt">
                <h4>Failed / Quota-Waiting Jobs</h4>
                <div className="table-wrap">
                  <table>
                    <thead><tr><th>Job</th><th>Status</th><th>Reason</th></tr></thead>
                    <tbody>
                      {(dailyReport.report.G_failed_or_waiting_jobs || []).slice(0, 6).map((j: any) => (
                        <tr key={j.id}>
                          <td className="muted">{j.job_type} ({j.id.slice(0, 8)})</td>
                          <td><span className={`badge ${statusBadge(j.status)}`}>{j.status}</span></td>
                          <td className="muted">{j.reason}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        ) : (
          <div className="empty-state">No daily creator report yet. Click &quot;Scan YouTube Shorts&quot; or &quot;Scan Animation Formats&quot; above.</div>
        )
      )}

      {section === 'radar' && (
        shortsData?.report ? (
          <div className="card">
            <div className="row mb" style={{ justifyContent: 'space-between' }}>
              <h3 style={{ margin: 0 }}>YouTube Shorts Trend Radar (Official Public RSS)</h3>
              <div className="row">
                <span className="badge ok">Feeds {shortsData.report.feeds_succeeded}/{shortsData.report.feeds_total}</span>
                <span className="badge info">Shorts {shortsData.report.shorts_count}</span>
                <span className="badge ok">Emerging {shortsData.report.emerging_count}</span>
                <span className="badge warn">Old {shortsData.report.established_old_count}</span>
                <span className="badge info">DB {shortsData.db_persisted_rows}</span>
              </div>
            </div>
            <div className="muted mb" style={{ fontSize: 11.5 }}>
              Last run: {shortsData.report.checked_at} · Scheduled jobs: {(shortsData.scheduled_jobs || []).length} · Unavailable public metrics: {(shortsData.report.unavailable_metrics || []).slice(0, 5).join(', ')}
            </div>
            <h4>Top 5 Original Concepts (Never Copied)</h4>
            <div className="table-wrap">
              <table>
                <thead><tr><th>Concept</th><th>Category</th><th>Breakdown</th><th>Score</th><th>Conf.</th></tr></thead>
                <tbody>
                  {(shortsData.report.original_concepts_top5 || []).map((c: any) => (
                    <tr key={c.title}>
                      <td>
                        <strong>{c.title}</strong>
                        <div className="muted" style={{ fontSize: 11 }}>{c.rationale}</div>
                        {c.source_url && <a href={c.source_url} target="_blank" rel="noreferrer" className="muted" style={{ fontSize: 11 }}>Ref: {c.inspired_by_channel} <ExternalLink size={10} /></a>}
                      </td>
                      <td><span className="badge info">{c.category}</span></td>
                      <td className="muted">M:{c.ranking_breakdown?.trend_momentum} · O:{c.ranking_breakdown?.originality} · F:{c.ranking_breakdown?.production_feasibility}</td>
                      <td><span className="badge ok">{c.score}/100</span></td>
                      <td className="muted">{c.confidence}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <h4 className="mt">Discovered YouTube Videos &amp; Shorts ({(shortsData.report.candidates_sample || []).length})</h4>
            <div className="table-wrap">
              <table>
                <thead><tr><th>Title / Source</th><th>Cat.</th><th>Bucket</th><th>Views</th><th>Vel. (vph)</th><th>Age (d)</th><th>Basis</th></tr></thead>
                <tbody>
                  {(shortsData.report.candidates_sample || []).map((v: any) => (
                    <tr key={v.video_id || v.title}>
                      <td>
                        <a href={v.source_url} target="_blank" rel="noreferrer"><strong>{v.title}</strong> <ExternalLink size={10} /></a>
                        <div className="muted" style={{ fontSize: 11 }}>{v.channel} · {v.is_short ? 'Short' : 'Video'} · {v.published_at?.slice(0, 10)}</div>
                      </td>
                      <td><span className="badge info">{v.category}</span></td>
                      <td><span className={`badge ${v.trend_bucket === 'emerging' ? 'ok' : 'warn'}`}>{v.trend_bucket === 'emerging' ? 'EMERGING' : 'OLD'}</span></td>
                      <td>{Number(v.views || 0).toLocaleString()}</td>
                      <td>{Number(v.views_per_hour || 0).toLocaleString()}</td>
                      <td>{v.age_days}</td>
                      <td className="muted">{v.metric_basis === 'measured_historical_delta' ? 'MEASURED' : 'EST/AGE'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        ) : (
          <div className="empty-state">No Shorts radar scan cached yet. Click &quot;Scan YouTube Shorts&quot; above.</div>
        )
      )}

      {section === 'search' && (
        <div>
          <div className="card mb">
            <h3>Live Keyword Trend Search (Wikimedia, GDELT, YouTube Data API)</h3>
            <div className="grid-3 mt">
              <label className="field">Search Query
                <input className="input" value={query} onChange={(e) => setQuery(e.target.value)} />
              </label>
              <label className="field">Category Override
                <select className="select" value={category} onChange={(e) => setCategory(e.target.value)}>
                  <option value="">Auto-classify</option>
                  {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
              </label>
              <label className="field">Language
                <select className="select" value={language} onChange={(e) => setLanguage(e.target.value)}>
                  {languages.map((l) => <option key={l.code} value={l.code}>{l.name}</option>)}
                </select>
              </label>
            </div>
            <button className="btn primary sm mt" onClick={discover} disabled={busy}>{busy ? 'Querying Live APIs...' : 'Scan Live Trends'}</button>
          </div>
          <div className="card">
            <h3>Scored Content Opportunities ({ideas.length})</h3>
            {ideas.length === 0 ? <div className="empty-state">No trend records yet. Click &quot;Scan Live Trends&quot; to fetch real public data.</div> : (
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Topic</th><th>Category</th><th>Source</th><th>Score</th><th>Action</th></tr></thead>
                  <tbody>
                    {ideas.map((i) => (
                      <tr key={i.id}>
                        <td>
                          <strong>{i.title}</strong>
                          <div className="muted" style={{ fontSize: 11 }}>{i.rationale}</div>
                          {i.source_url && <a href={i.source_url} target="_blank" rel="noreferrer" className="muted" style={{ fontSize: 11 }}>Source <ExternalLink size={10} /></a>}
                        </td>
                        <td><span className="badge info">{i.category}</span></td>
                        <td className="muted">{i.source}</td>
                        <td><span className="badge ok">{i.opportunity_score}/100</span></td>
                        <td>
                          {i.status === 'promoted' ? <span className="badge ok">Promoted</span> : (
                            <button className="btn sm primary" onClick={() => promote(i.id)}>Create Project</button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* 3. PRODUCTION STUDIO                                                       */
/* -------------------------------------------------------------------------- */
export function ProductionView({ categories, formats, languages, onRefresh }: { categories: CategoryInfo[]; formats: any[]; languages: any[]; onRefresh: () => void }) {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selected, setSelected] = useState<any>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [filter, setFilter] = useState<'all' | 'ready' | 'waiting' | 'other'>('all');
  const [search, setSearch] = useState('');
  const [title, setTitle] = useState('');
  const [topic, setTopic] = useState('');
  const [screenplay, setScreenplay] = useState('');
  const [category, setCategory] = useState('horror');
  const [language, setLanguage] = useState('hi');
  const [formatProfile, setFormatProfile] = useState('youtube_long');
  const [duration, setDuration] = useState(210);
  const [animationMode, setAnimationMode] = useState('auto_best_quality');
  const [msg, setMsg] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    const res = await api.projects();
    const rows: Project[] = res.projects || [];
    setProjects(rows);
    // Auto-select first ready project so the inspector feels alive immediately
    if (rows.length > 0 && !selected) {
      const firstReady = rows.find((p) => p.status === 'ready_to_publish') || rows[0];
      api.projectDetail(firstReady.id).then(setSelected).catch(() => {});
    }
  }, [selected]);
  useEffect(() => { load(); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const create = async (autoProduce: boolean) => {
    if (!title.trim()) { setMsg('Enter a project title first.'); return; }
    setBusy(true); setMsg('');
    try {
      const res = await api.createProject({ title: title.trim(), topic: topic.trim() || title.trim(), screenplay_text: screenplay, category, language, format_profile: formatProfile, duration_target_sec: duration, animation_mode: animationMode, auto_produce: autoProduce });
      setMsg(autoProduce ? `Created & queued (${res.job?.id?.slice(0, 8)}).` : 'Draft saved.');
      setShowCreate(false);
      setTitle(''); setTopic(''); setScreenplay('');
      await load();
      onRefresh();
    } catch (e: any) {
      setMsg(`Error: ${e.message}`);
    } finally {
      setBusy(false);
    }
  };

  const produce = async (id: string) => {
    await api.produceProject(id);
    setMsg('Queued production job.');
    await load();
  };

  const archive = async (id: string, projTitle: string) => {
    await api.archiveProject(id);
    setMsg(`Archived "${projTitle}" (safely recoverable; files untouched).`);
    if (selected?.project?.id === id) setSelected(null);
    await load();
    onRefresh();
  };

  const openDetail = async (id: string) => {
    const detail = await api.projectDetail(id);
    setSelected(detail);
  };

  const matchesFilter = (p: Project) => {
    if (search.trim() && !`${p.title} ${p.category} ${p.status}`.toLowerCase().includes(search.toLowerCase())) return false;
    if (filter === 'ready') return ['ready_to_publish', 'completed', 'qa_passed'].includes(p.status);
    if (filter === 'waiting') return ['waiting_for_quota', 'waiting_for_provider', 'queued', 'running'].includes(p.status);
    if (filter === 'other') return !['ready_to_publish', 'completed', 'qa_passed', 'waiting_for_quota', 'waiting_for_provider', 'queued', 'running'].includes(p.status);
    return true;
  };
  const visible = projects.filter(matchesFilter);
  const readyCount = projects.filter((p) => ['ready_to_publish', 'completed', 'qa_passed'].includes(p.status)).length;
  const waitCount = projects.filter((p) => ['waiting_for_quota', 'waiting_for_provider', 'queued', 'running'].includes(p.status)).length;
  const prettyStatus = (s: string) => s.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase());

  return (
    <div>
      {/* Clean compact header bar — create form tucked behind a single toggle button */}
      <div className="card">
        <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
          <div>
            <h3 style={{ margin: 0 }}>Projects ({projects.length})</h3>
            <div className="muted" style={{ fontSize: 12, marginTop: 2 }}>
              {readyCount} ready to publish · {waitCount} waiting · Test/duplicate runs archived cleanly
            </div>
          </div>
          <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
            <input
              className="input"
              placeholder="Search projects..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              style={{ width: 180, padding: '6px 10px' }}
            />
            <button className="btn primary sm" onClick={() => setShowCreate((v) => !v)}>
              {showCreate ? 'Close Form' : '+ New Project'}
            </button>
          </div>
        </div>

        <div className="row mt" style={{ gap: 6, flexWrap: 'wrap' }}>
          {([
            ['all', `All (${projects.length})`],
            ['ready', `Ready (${readyCount})`],
            ['waiting', `Waiting (${waitCount})`],
            ['other', `Other (${projects.length - readyCount - waitCount})`],
          ] as const).map(([key, label]) => (
            <button key={key} className={`btn sm ${filter === key ? 'primary' : ''}`} onClick={() => setFilter(key)}>
              {label}
            </button>
          ))}
        </div>

        {msg && <div className="alert ok mt" style={{ marginBottom: 0 }}>{msg}</div>}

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

      {/* Calm side-by-side clean card list + live preview inspector */}
      <div className="grid-2 mt" style={{ alignItems: 'start' }}>
        <div style={{ display: 'grid', gap: 10 }}>
          {visible.length === 0 ? (
            <div className="card"><p className="muted" style={{ margin: 0 }}>No projects match this filter.</p></div>
          ) : visible.map((p) => {
            const isSel = selected?.project?.id === p.id;
            return (
              <div
                key={p.id}
                className="card"
                onClick={() => openDetail(p.id)}
                style={{
                  cursor: 'pointer',
                  padding: '14px 16px',
                  borderColor: isSel ? 'rgba(56,189,248,0.65)' : undefined,
                  background: isSel ? 'rgba(56,189,248,0.06)' : undefined,
                }}
              >
                <div className="row" style={{ justifyContent: 'space-between', alignItems: 'flex-start', gap: 10 }}>
                  <div style={{ minWidth: 0 }}>
                    <strong style={{ fontSize: 14.5 }}>{p.title}</strong>
                    <div className="muted" style={{ fontSize: 12, marginTop: 4 }}>
                      {p.category.replace(/_/g, ' ')} · {p.language.toUpperCase()} · {p.aspect_ratio}
                      {p.qa_score !== null && <> · QA <strong>{p.qa_score}</strong></>}
                    </div>
                  </div>
                  <span className={`badge ${statusBadge(p.status)}`} style={{ whiteSpace: 'nowrap' }}>
                    {prettyStatus(p.status)}
                  </span>
                </div>
                <div className="row mt" style={{ gap: 6, justifyContent: 'flex-end' }} onClick={(e) => e.stopPropagation()}>
                  {p.status !== 'ready_to_publish' && (
                    <button className="btn sm" onClick={() => produce(p.id)}>Produce</button>
                  )}
                  <button className="btn sm" onClick={() => archive(p.id, p.title)}>Archive</button>
                </div>
              </div>
            );
          })}
        </div>

        <div className="card" style={{ position: 'sticky', top: 14 }}>
          <h3 style={{ marginTop: 0 }}>Preview &amp; Details</h3>
          {!selected ? (
            <p className="muted" style={{ margin: 0 }}>Click any project on the left to preview its video, QA score, and script.</p>
          ) : (
            <div>
              <div className="row" style={{ gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
                <strong style={{ fontSize: 15 }}>{selected.project.title}</strong>
                <span className={`badge ${statusBadge(selected.project.status)}`}>{prettyStatus(selected.project.status)}</span>
              </div>
              <div className="muted mt" style={{ fontSize: 12 }}>
                {selected.project.category.replace(/_/g, ' ')} · {selected.project.language.toUpperCase()} · {selected.project.aspect_ratio} · Target {selected.project.duration_target_sec}s
              </div>
              {selected.project.final_video_url ? (
                <video className="preview mt" controls src={selected.project.final_video_url} />
              ) : (
                <div className="alert info mt" style={{ fontSize: 12 }}>
                  No final MP4 yet ({prettyStatus(selected.project.status)}).
                </div>
              )}
              {selected.quality_reports?.length > 0 && (
                <div className="mt">
                  <div className="kpi-lbl">Quality Report</div>
                  <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
                    <span className={`badge ${selected.quality_reports[0].passed ? 'ok' : 'danger'}`}>Score {selected.quality_reports[0].overall_score}</span>
                    <span className={`badge ${selected.quality_reports[0].copyright_passed ? 'ok' : 'danger'}`}>Copyright OK</span>
                    <span className={`badge ${selected.quality_reports[0].safety_passed ? 'ok' : 'danger'}`}>Safety OK</span>
                  </div>
                  {(selected.quality_reports[0].defects || []).map((d: string, idx: number) => (
                    <div key={idx} className="muted" style={{ fontSize: 12, marginTop: 4 }}>• {d}</div>
                  ))}
                </div>
              )}
              {selected.scripts?.length > 0 && (
                <div className="mt">
                  <div className="kpi-lbl">Script Preview</div>
                  <div className="code-block" style={{ maxHeight: 170, overflowY: 'auto' }}>{selected.scripts[0].body_text}</div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* 4. ANIMATION STUDIO                                                        */
/* -------------------------------------------------------------------------- */
export function AnimationView({ categories, formats }: { categories: CategoryInfo[]; formats: any[] }) {
  const [animTab, setAnimTab] = useState<'3d' | '2d'>('3d');
  const [status, setStatus] = useState<any>(null);
  const [statusLoading, setStatusLoading] = useState<boolean>(true);
  const [statusError, setStatusError] = useState<string>('');
  const [statusErrorKind, setStatusErrorKind] = useState<'none' | 'offline' | 'http'>('none');
  const [statusHttpCode, setStatusHttpCode] = useState<number | null>(null);
  // 2D state
  const [title, setTitle] = useState('Animated Character Proof of Concept');
  const [category, setCategory] = useState('kids_animated_songs');
  const [formatProfile, setFormatProfile] = useState('youtube_short');
  const [narration, setNarration] = useState('Hello! I am running locally with articulated limbs, blinking eyes, lip-sync, parallax motion, and original music at zero cost!');
  const [mode, setMode] = useState('2d_procedural');
  // 3D Blender state
  const [prompt3d, setPrompt3d] = useState('Full-body 3D mascot waving in a lit studio stage with orbiting camera, floating cubes, and cast shadows.');
  const [char3d, setChar3d] = useState('Pipeline Mentor');
  const [env3d, setEnv3d] = useState('studio_stage');
  const [action3d, setAction3d] = useState('wave');
  const [aspect3d, setAspect3d] = useState('16:9');
  const [platform3d, setPlatform3d] = useState('youtube_long');
  const [durationMode, setDurationMode] = useState<'ai_decide' | 'custom_exact'>('ai_decide');
  const [minDur3d, setMinDur3d] = useState<string>('');
  const [prefDur3d, setPrefDur3d] = useState<string>('');
  const [maxDur3d, setMaxDur3d] = useState<string>('');
  const [customDur3d, setCustomDur3d] = useState<number>(180);
  const [ageGroup3d, setAgeGroup3d] = useState<string>('');
  const [durationPlan, setDurationPlan] = useState<any>(null);
  const [storyboard3d, setStoryboard3d] = useState<any[]>([]);
  const [activeJobId, setActiveJobId] = useState<string>('');
  const [pollActive, setPollActive] = useState(false);
  const [jobState, setJobState] = useState<any>(null);
  // Shared
  const [busy, setBusy] = useState(false);
  const [progressNote, setProgressNote] = useState('');
  const [result, setResult] = useState<any>(null);
  const [result3d, setResult3d] = useState<any>(null);
  const [err, setErr] = useState('');

  const loadStatus = useCallback(async (refresh = false) => {
    setStatusLoading(true);
    setStatusError('');
    setStatusErrorKind('none');
    setStatusHttpCode(null);
    try {
      const s = await api.animationStatus(refresh);
      setStatus(s);
    } catch (e: any) {
      setStatus(null);
      const code = typeof e?.status === 'number' ? e.status : null;
      setStatusHttpCode(code);
      setStatusErrorKind(code ? 'http' : 'offline');
      setStatusError(e?.message || 'Unable to reach /api/animation/status on backend.');
    } finally {
      setStatusLoading(false);
    }
  }, []);

  useEffect(() => {
    loadStatus(false);
  }, [loadStatus]);

  useEffect(() => {
    if (!activeJobId || !pollActive) return;
    const poll = async () => {
      try {
        const j = await api.get3dJob(activeJobId);
        setJobState(j);
        if (['completed', 'failed', 'cancelled'].includes(j.status)) {
          setPollActive(false);
          setBusy(false);
        }
      } catch {
        setPollActive(false);
        setBusy(false);
      }
    };
    poll();
    const t = setInterval(poll, 2500);
    return () => clearInterval(t);
  }, [activeJobId, pollActive]);

  const buildPlanPayload = () => ({
    prompt: prompt3d,
    category,
    character_name: char3d,
    environment: env3d,
    aspect_ratio: aspect3d,
    platform: platform3d,
    duration_mode: durationMode,
    duration_sec: durationMode === 'custom_exact' ? Math.max(5, Math.min(1800, Math.round(customDur3d || 180))) : null,
    min_duration_sec: minDur3d.trim() ? Number(minDur3d) : null,
    preferred_duration_sec: prefDur3d.trim() ? Number(prefDur3d) : null,
    max_duration_sec: maxDur3d.trim() ? Number(maxDur3d) : null,
    target_age_group: ageGroup3d,
    action: action3d,
  });

  const planDuration = async () => {
    setErr('');
    try {
      const dp = await api.planDuration3d(buildPlanPayload());
      setDurationPlan(dp);
      setStoryboard3d(dp.scene_plan || []);
    } catch (e: any) {
      setErr(e.message);
    }
  };

  const previewSb = async () => {
    setErr('');
    try {
      const r = await api.previewStoryboard3d(buildPlanPayload());
      setStoryboard3d(r.scenes || []);
      if (r.duration_plan) setDurationPlan(r.duration_plan);
    } catch (e: any) {
      setErr(e.message);
    }
  };

  const startLongJob = async () => {
    setBusy(true); setErr(''); setResult3d(null);
    try {
      const r = await api.start3dJob(buildPlanPayload());
      setActiveJobId(r.job_id);
      setJobState(r.manifest);
      setDurationPlan(r.duration_plan || r.manifest?.duration_plan || null);
      setStoryboard3d(r.manifest.scenes || []);
      setPollActive(true);
    } catch (e: any) {
      setErr(e.message); setBusy(false);
    }
  };

  const run2d = async () => {
    setBusy(true); setErr(''); setResult(null); setProgressNote('Rendering 2D articulated frames at 24fps via FFmpeg...');
    try {
      const res = await api.render2d({ title, category, format_profile: formatProfile, duration_sec: 8, animation_mode: mode, narration_text: narration });
      setResult(res);
    } catch (e: any) {
      setErr(e.message);
    } finally {
      setBusy(false); setProgressNote('');
    }
  };

  const run3dQuick = async () => {
    setBusy(true); setErr(''); setResult3d(null);
    setProgressNote(`Executing quick 5s single-scene Blender bpy test (@ 24fps, ${aspect3d}) and validating MP4 with FFprobe...`);
    try {
      const res = await api.render3d({
        prompt: prompt3d,
        category,
        character_name: char3d,
        environment: env3d,
        aspect_ratio: aspect3d,
        duration_sec: 5,
        is_preview: true,
        action: action3d,
      });
      setResult3d(res);
    } catch (e: any) {
      setErr(e.message);
    } finally {
      setBusy(false); setProgressNote('');
    }
  };

  return (
    <div>
      <div className="card mb">
        <div className="row" style={{ justifyContent: 'space-between' }}>
          <div className="row" style={{ gap: 8 }}>
            <button className={`btn ${animTab === '3d' ? 'primary' : ''}`} onClick={() => setAnimTab('3d')}><Zap size={14} /> Blender 3D Animation</button>
            <button className={`btn ${animTab === '2d' ? 'primary' : ''}`} onClick={() => setAnimTab('2d')}><Play size={14} /> 2D Animation</button>
          </div>
          <div className="row" style={{ gap: 8 }}>
            <span className={`badge ${statusError ? 'danger' : statusLoading ? 'warn' : status?.blender_installed ? 'ok' : 'danger'}`}>
              Blender: {statusError ? (statusErrorKind === 'http' ? `API Error${statusHttpCode ? ` (${statusHttpCode})` : ''}` : 'API Offline') : statusLoading ? 'Checking...' : status?.blender_installed ? `READY${status.blender_version ? ` (${status.blender_version.replace(/^Blender\s+/i, '')})` : ''}` : 'Missing'}
            </span>
            <span className={`badge ${statusError ? 'danger' : statusLoading ? 'warn' : status?.ffmpeg_installed ? 'ok' : 'danger'}`}>
              FFmpeg: {statusError ? (statusErrorKind === 'http' ? `API Error${statusHttpCode ? ` (${statusHttpCode})` : ''}` : 'API Offline') : statusLoading ? 'Checking...' : status?.ffmpeg_installed ? `READY${status.ffmpeg_version ? ` (${status.ffmpeg_version.replace(/^FFMPEG\s+/i, '').split('-')[0]})` : ''}` : 'Missing'}
            </span>
            <span className={`badge ${statusError ? 'danger' : statusLoading ? 'warn' : status?.ffprobe_installed ? 'ok' : 'danger'}`}>
              FFprobe: {statusError ? (statusErrorKind === 'http' ? `API Error${statusHttpCode ? ` (${statusHttpCode})` : ''}` : 'API Offline') : statusLoading ? 'Checking...' : status?.ffprobe_installed ? `READY${status.ffprobe_version ? ` (${status.ffprobe_version.replace(/^FFPROBE\s+/i, '').split('-')[0]})` : ''}` : 'Missing'}
            </span>
            <button className="btn sm" disabled={statusLoading} onClick={() => loadStatus(true)} title="Re-detect and verify Blender, FFmpeg, and FFprobe">
              <RefreshCw size={12} /> Recheck
            </button>
          </div>
        </div>
        {statusError && (
          <div className="alert err mt">
            {statusErrorKind === 'http' ? (
              <>
                <strong>API endpoint error ({statusHttpCode}):</strong> {statusError}
                {statusHttpCode === 404 && <> — an older CAIF backend process may still be running on port <code>8000</code>. Restart the backend with <code>scripts\start_caif.ps1</code> and click <strong>Recheck</strong>.</>}
              </>
            ) : (
              <>
                <strong>Backend API offline:</strong> {statusError} — confirm the CAIF backend is running on <code>http://127.0.0.1:8000</code> and click <strong>Recheck</strong>.
              </>
            )}
          </div>
        )}
        {status && (
          <div className="muted mt" style={{ fontSize: 11.5, display: 'grid', gap: 2 }}>
            <div>Blender: <code>{status.blender_path || 'Not found'}</code> {status.blender_version ? `— ${status.blender_version}` : ''}{status.blender_error ? <span style={{ color: '#fb7185' }}> · {status.blender_error}</span> : null}</div>
            <div>FFmpeg: <code>{status.ffmpeg_path || 'Not found'}</code> {status.ffmpeg_version ? `— ${status.ffmpeg_version}` : ''}{status.ffmpeg_error ? <span style={{ color: '#fb7185' }}> · {status.ffmpeg_error}</span> : null}</div>
            <div>FFprobe: <code>{status.ffprobe_path || 'Not found'}</code> {status.ffprobe_version ? `— ${status.ffprobe_version}` : ''}{status.ffprobe_error ? <span style={{ color: '#fb7185' }}> · {status.ffprobe_error}</span> : null}</div>
          </div>
        )}
      </div>

      {progressNote && <div className="alert ok">{progressNote}</div>}
      {err && <div className="alert err">{err}</div>}

      {animTab === '3d' ? (
        <div className="card">
          <h3>Blender 3D Animation Workspace (Real `bpy` Render + FFprobe)</h3>
          <p className="muted">Executes the installed Blender binary directly via Python `bpy` script to render consistent multi-scene 3D character movement, facial expressions, environment depth, camera moves, studio lighting, and cast shadows with laptop-aware CPU memory cleanup. Production jobs refuse to silently substitute a procedural fallback if Blender fails.</p>
          <label className="field mt">Animation Prompt / Scene Description
            <textarea className="textarea" value={prompt3d} onChange={(e) => setPrompt3d(e.target.value)} />
          </label>
          <div className="grid-3 mt">
            <label className="field">Character
              <select className="select" value={char3d} onChange={(e) => setChar3d(e.target.value)}>
                {(status?.characters || ['Pipeline Mentor', 'Sunny Cub', 'Detective Vera', 'Atlas AI']).map((c: string) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </label>
            <label className="field">Environment
              <select className="select" value={env3d} onChange={(e) => setEnv3d(e.target.value)}>
                {(status?.environments || [{ id: 'studio_stage', label: 'Studio Stage' }]).map((en: any) => (
                  <option key={en.id} value={en.id}>{en.label}</option>
                ))}
              </select>
            </label>
            <label className="field">Action
              <select className="select" value={action3d} onChange={(e) => setAction3d(e.target.value)}>
                {(status?.actions || ['wave', 'walk', 'dance', 'explain']).map((a: string) => (
                  <option key={a} value={a}>{a}</option>
                ))}
              </select>
            </label>
            <label className="field">Output Format
              <select className="select" value={aspect3d} onChange={(e) => setAspect3d(e.target.value)}>
                <option value="16:9">Landscape 16:9 (640×360 prod / 1280×720 quick)</option>
                <option value="9:16">Portrait 9:16 (360×640 prod / 720×1280 quick)</option>
              </select>
            </label>
            <label className="field">Platform
              <select className="select" value={platform3d} onChange={(e) => {
                const p = e.target.value;
                setPlatform3d(p);
                if (p === 'youtube_short' || p === 'instagram_reel') setAspect3d('9:16');
                else setAspect3d('16:9');
              }}>
                <option value="youtube_long">YouTube Long-Form (No fixed cap)</option>
                <option value="youtube_short">YouTube Shorts (≤180s platform limit)</option>
                <option value="instagram_reel">Instagram Reels (≤90s platform limit)</option>
              </select>
            </label>
            <label className="field">Duration Mode
              <select className="select" value={durationMode} onChange={(e) => setDurationMode(e.target.value as 'ai_decide' | 'custom_exact')}>
                <option value="ai_decide">AI Decide (Default — Content-Aware)</option>
                <option value="custom_exact">Custom Exact Duration</option>
              </select>
            </label>
            <label className="field">Category Style
              <select className="select" value={category} onChange={(e) => setCategory(e.target.value)}>
                {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </label>
            <label className="field">Target Audience / Age Group
              <input className="input" placeholder="e.g. 3-7, teens, data engineers" value={ageGroup3d} onChange={(e) => setAgeGroup3d(e.target.value)} />
            </label>
            {durationMode === 'custom_exact' ? (
              <label className="field">Custom Exact Duration (sec)
                <input className="input" type="number" min={5} max={1800} value={customDur3d} onChange={(e) => setCustomDur3d(Number(e.target.value))} />
              </label>
            ) : (
              <label className="field">Min Duration (sec, optional)
                <input className="input" type="number" min={5} max={1800} placeholder="Auto guideline" value={minDur3d} onChange={(e) => setMinDur3d(e.target.value)} />
              </label>
            )}
            <label className="field">Preferred / Max (sec, optional)
              <div className="row" style={{ gap: 6 }}>
                <input className="input" type="number" min={5} max={1800} placeholder="Preferred" value={prefDur3d} onChange={(e) => setPrefDur3d(e.target.value)} />
                <input className="input" type="number" min={5} max={1800} placeholder="Max (opt)" value={maxDur3d} onChange={(e) => setMaxDur3d(e.target.value)} />
              </div>
            </label>
          </div>
          <div className="row mt">
            <button className="btn" disabled={busy} onClick={planDuration}>Plan Duration (AI)</button>
            <button className="btn" disabled={busy} onClick={run3dQuick}>Quick 5s Preview</button>
            <button className="btn" disabled={busy} onClick={previewSb}>Preview Multi-Scene Storyboard</button>
            <button className="btn primary" disabled={busy} onClick={startLongJob}>
              <Zap size={14} /> {busy ? 'Rendering Multi-Scene Blender 3D...' : durationMode === 'custom_exact' ? `Start Render (${customDur3d}s Custom)` : 'Start Production Render (AI Decide)'}
            </button>
            {activeJobId && jobState?.status === 'running' && (
              <button className="btn danger sm" onClick={() => api.cancel3dJob(activeJobId)}>Cancel After Current Scene</button>
            )}
            {activeJobId && ['failed', 'cancelled'].includes(jobState?.status) && (
              <button className="btn sm" onClick={async () => { setBusy(true); setErr(''); await api.resume3dJob(activeJobId); setPollActive(true); }}>Resume From Last Scene</button>
            )}
          </div>

          {durationPlan && (
            <div className="card mt" style={{ background: 'var(--surface-2)' }}>
              <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
                <strong>Intelligent Duration Plan ({durationPlan.duration_mode === 'custom_exact' ? 'Custom Exact' : 'AI Decide'})</strong>
                <div className="row" style={{ gap: 8 }}>
                  <span className="badge ok">Recommended: {durationPlan.recommended_duration_sec}s ({durationPlan.recommended_duration_label})</span>
                  <span className="badge info">Scenes: {durationPlan.planned_scenes_count}</span>
                  <span className="badge warn">Est. Render: {durationPlan.estimated_render_label}</span>
                  {jobState?.ffprobe?.ok && <span className="badge ok">Actual (FFprobe): {jobState.ffprobe.duration_sec}s</span>}
                </div>
              </div>
              <p className="muted mt" style={{ fontSize: 12.5 }}>{durationPlan.reasoning}</p>
              {durationPlan.singing_gate_note && (
                <div className="muted mt" style={{ fontSize: 12, color: '#fbbf24' }}>{durationPlan.singing_gate_note}</div>
              )}
            </div>
          )}

          {jobState && (
            <div className={`alert mt ${jobState.status === 'failed' ? 'err' : 'ok'}`}>
              <div className="row" style={{ justifyContent: 'space-between' }}>
                <strong>Job {jobState.job_id?.slice(0, 8)} — {jobState.status.toUpperCase()} ({jobState.render_engine})</strong>
                <span className="muted">Scenes done: {jobState.completed_scenes?.length || 0} / {jobState.scenes?.length || 0} · Elapsed: {jobState.elapsed_sec}s {jobState.eta_sec !== null && jobState.status === 'running' ? `· ETA: ${jobState.eta_sec}s` : ''}</span>
              </div>
              <div className="progress-bar mt"><div className="progress-fill" style={{ width: `${jobState.progress_pct || 0}%` }} /></div>
              {jobState.error && <div className="mt" style={{ color: '#fb7185' }}>{jobState.error}</div>}
              {jobState.video_url && jobState.status === 'completed' && (
                <div className="mt">
                  <div className="muted">Output MP4: <code>{jobState.output_mp4}</code></div>
                  {jobState.ffprobe?.ok && <div className="badge info mt">FFprobe: {jobState.ffprobe.width}×{jobState.ffprobe.height} · {jobState.ffprobe.fps} fps · {jobState.ffprobe.duration_sec}s · {jobState.ffprobe.video_codec}/{jobState.ffprobe.audio_codec}</div>}
                  {jobState.qa && (
                    <div className="row mt" style={{ gap: 6, flexWrap: 'wrap' }}>
                      <span className={`badge ${jobState.qa.passed ? 'ok' : 'warn'}`}>QA: {jobState.qa.passed ? 'PASSED' : 'REVIEW'}</span>
                      <span className={`badge ${jobState.qa.av_sync_ok ? 'ok' : 'danger'}`}>A/V Sync: {jobState.qa.av_sync_ok ? 'OK' : 'Mismatch'}</span>
                      <span className={`badge ${jobState.qa.min_duration_satisfied ? 'ok' : 'danger'}`}>Min Duration: {jobState.qa.min_duration_satisfied ? 'Met' : 'Short'}</span>
                      <span className={`badge ${jobState.qa.complete_ending ? 'ok' : 'warn'}`}>Ending: {jobState.qa.complete_ending ? 'Complete' : 'Check'}</span>
                      {jobState.qa.defects?.length > 0 && <span className="muted" style={{ color: '#fb7185' }}>{jobState.qa.defects.join(' ')}</span>}
                    </div>
                  )}
                  <video className="preview mt" controls src={jobState.video_url} />
                </div>
              )}
            </div>
          )}

          {storyboard3d.length > 0 && (
            <div className="table-wrap mt">
              <table>
                <thead><tr><th>#</th><th>Scene</th><th>Action</th><th>Camera</th><th>Mood</th><th>Duration</th></tr></thead>
                <tbody>
                  {storyboard3d.map((s: any) => (
                    <tr key={s.index}>
                      <td>{s.index}</td>
                      <td><strong>{s.title}</strong><div className="muted">{s.beat}</div></td>
                      <td><span className="badge info">{s.action}</span></td>
                      <td className="muted">{s.camera}</td>
                      <td className="muted">{s.mood}</td>
                      <td>{s.duration_sec}s</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {result3d && (
            <div className="mt">
              <div className={`alert ${result3d.ok ? 'ok' : 'err'}`}>
                <div className="row" style={{ gap: 8 }}>
                  <strong>Status: {result3d.status}</strong>
                  <span className={`badge ${result3d.backend === 'blender_bpy' ? 'ok' : 'warn'}`}>
                    Engine: {result3d.backend} {result3d.fallback_used ? '(Fallback)' : '(Real Blender bpy)'}
                  </span>
                  {result3d.ffprobe?.ok && (
                    <span className="badge info">
                      FFprobe: {result3d.ffprobe.width}×{result3d.ffprobe.height} · {result3d.ffprobe.fps} fps · {result3d.ffprobe.duration_sec}s · {result3d.ffprobe.video_codec}/{result3d.ffprobe.audio_codec || 'no-audio'}
                    </span>
                  )}
                </div>
                <div className="muted mt">MP4 saved at: <code>{result3d.path}</code></div>
                <div className="muted">bpy script saved at: <code>{result3d.script_path}</code></div>
                {result3d.blender_error && <div className="muted" style={{ color: '#fb7185' }}>Blender error: {result3d.blender_error}</div>}
              </div>
              {result3d.asset?.url && result3d.ok && <video className="preview" controls src={result3d.asset.url} />}
            </div>
          )}
        </div>
      ) : (
        <div className="card">
          <h3>Procedural 2D Character Animation (Real MP4 Render)</h3>
          <p className="muted">Frame-by-frame articulated rig (arms, legs, torso bob, blinking eyes, eyebrows, audio-envelope lip-sync), parallax hills, particles &amp; moving DE pipeline packets piped straight to FFmpeg.</p>
          <div className="grid-2 mt">
            <label className="field">Title<input className="input" value={title} onChange={(e) => setTitle(e.target.value)} /></label>
            <label className="field">Category<select className="select" value={category} onChange={(e) => setCategory(e.target.value)}>{categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
            <label className="field">Format<select className="select" value={formatProfile} onChange={(e) => setFormatProfile(e.target.value)}>{formats.map((f) => <option key={f.id} value={f.id}>{f.name} ({f.resolution})</option>)}</select></label>
            <label className="field">Animation Mode<select className="select" value={mode} onChange={(e) => setMode(e.target.value)}><option value="2d_procedural">2D Character Rig</option><option value="hybrid_de_diagram">2D Character + DE Pipeline Diagram</option></select></label>
          </div>
          <label className="field mt">Dialogue / Narration (drives real lip-sync)<textarea className="textarea" value={narration} onChange={(e) => setNarration(e.target.value)} /></label>
          <div className="row mt">
            <button className="btn primary" disabled={busy} onClick={run2d}><Play size={14} /> {busy ? 'Rendering 24fps MP4...' : 'Render Live 2D Animation'}</button>
          </div>
          {result?.asset && (
            <div className="mt">
              <div className="alert ok">Rendered {result.frames} real animated frames ({result.asset.duration_sec}s, TTS synced: {result.tts_ok ? 'Yes' : 'No'}).</div>
              <video className="preview" controls src={result.asset.url} />
            </div>
          )}
        </div>
      )}
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* 5. AUDIO STUDIO                                                            */
/* -------------------------------------------------------------------------- */
export function AudioView() {
  const [text, setText] = useState('Welcome to Creator AI Factory! This narration was synthesized completely offline at zero cost.');
  const [mood, setMood] = useState('kids');
  const [sfxKind, setSfxKind] = useState('whoosh');
  const [voices, setVoices] = useState<any[]>([]);
  const [lastAudio, setLastAudio] = useState<AssetInfo | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => { api.voices().then((v) => setVoices(v.sapi5_voices || [])).catch(() => {}); }, []);

  const gen = async (fn: () => Promise<any>) => {
    setBusy(true);
    try { const r = await fn(); setLastAudio(r.asset); } finally { setBusy(false); }
  };

  return (
    <div className="grid-2">
      <div className="card">
        <h3>Offline Narration (Windows SAPI5)</h3>
        <p className="muted">Detected voices: {voices.length}. Optional Kokoro-ONNX (Apache-2.0) adapter prepared for higher-fidelity neural voices later.</p>
        <label className="field mt">Narration Text<textarea className="textarea" value={text} onChange={(e) => setText(e.target.value)} /></label>
        <button className="btn primary mt" disabled={busy} onClick={() => gen(() => api.tts({ text }))}>Synthesize Speech</button>
      </div>
      <div className="card">
        <h3>Original Procedural Music &amp; SFX (₹0 Copyright-Safe)</h3>
        <div className="grid-2 mt">
          <label className="field">Music Mood
            <select className="select" value={mood} onChange={(e) => setMood(e.target.value)}>
              <option value="kids">Kids Cheerful Arpeggio</option>
              <option value="uplifting">Uplifting Ambient</option>
              <option value="tech">Data Eng / Tech Pad</option>
              <option value="mystery">Mystery Tension</option>
              <option value="horror">Horror Dark Drone</option>
            </select>
          </label>
          <label className="field">SFX Kind
            <select className="select" value={sfxKind} onChange={(e) => setSfxKind(e.target.value)}>
              <option value="whoosh">Whoosh</option>
              <option value="chime">Chime</option>
              <option value="pop">Pop</option>
              <option value="riser">Riser</option>
            </select>
          </label>
        </div>
        <div className="row mt">
          <button className="btn" disabled={busy} onClick={() => gen(() => api.music({ mood, duration_sec: 8 }))}>Generate Music Bed</button>
          <button className="btn" disabled={busy} onClick={() => gen(() => api.sfx({ kind: sfxKind }))}>Generate SFX</button>
        </div>
        {lastAudio && (
          <div className="mt">
            <div className="badge ok">{lastAudio.title} ({lastAudio.duration_sec}s)</div>
            <audio className="preview" controls src={lastAudio.url} />
          </div>
        )}
      </div>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* 6. AGENT CONTROL CENTRE (All 30 Agents)                                    */
/* -------------------------------------------------------------------------- */
export function AgentsView() {
  const [agents, setAgents] = useState<AgentInfo[]>([]);
  const [execs, setExecs] = useState<any[]>([]);
  const [msg, setMsg] = useState('');

  const load = useCallback(async () => {
    const [a, e] = await Promise.all([api.agents(), api.agentExecutions()]);
    setAgents(a.agents || []);
    setExecs(e.executions || []);
  }, []);
  useEffect(() => { load(); }, [load]);

  const runNow = async (key: string) => {
    setMsg(`Running ${key}...`);
    const res = await api.runAgent(key, { topic: 'Incremental ETL Architecture' });
    setMsg(`${key}: ${res.waiting ? 'WAITING' : res.ok ? 'COMPLETED' : 'FAILED'} (${res.mode} · ${res.provider})`);
    await load();
  };

  return (
    <div>
      <div className="card">
        <div className="row" style={{ justifyContent: 'space-between' }}>
          <h3>All 30 Specialized Executable Agents</h3>
          <button className="btn sm" onClick={load}><RefreshCw size={13} /> Refresh</button>
        </div>
        {msg && <div className="alert ok mt">{msg}</div>}
        <div className="table-wrap mt">
          <table>
            <thead><tr><th>#</th><th>Agent</th><th>Group</th><th>Runs</th><th>Last Status</th><th>Action</th></tr></thead>
            <tbody>
              {agents.map((a) => (
                <tr key={a.key}>
                  <td className="muted">{a.number}</td>
                  <td><strong>{a.name}</strong><div className="muted">{a.responsibility}</div></td>
                  <td className="muted">{a.group}</td>
                  <td>{a.executions_count}</td>
                  <td><span className={`badge ${statusBadge(a.last_status)}`}>{a.last_status}</span>{a.last_provider && <div className="muted">{a.last_provider}</div>}</td>
                  <td><button className="btn sm" onClick={() => runNow(a.key)}>Run</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card mt">
        <h3>Recent Execution History</h3>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Agent</th><th>Mode / Provider</th><th>Status</th><th>Duration</th><th>Error</th></tr></thead>
            <tbody>
              {execs.map((e) => (
                <tr key={e.id}>
                  <td>{e.agent_name}</td>
                  <td className="muted">{e.execution_mode} · {e.provider_used}</td>
                  <td><span className={`badge ${statusBadge(e.status)}`}>{e.status}</span></td>
                  <td className="muted">{e.duration_ms} ms</td>
                  <td className="muted">{e.error_message || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* 7. JOB SCHEDULER                                                           */
/* -------------------------------------------------------------------------- */
export function SchedulerView() {
  const [jobs, setJobs] = useState<JobInfo[]>([]);
  const [showCancelled, setShowCancelled] = useState(false);
  const [cancelledCount, setCancelledCount] = useState(0);
  const load = useCallback(async () => {
    const r = await api.jobs(showCancelled);
    setJobs(r.jobs || []);
    setCancelledCount(r.cancelled_count || 0);
  }, [showCancelled]);
  useEffect(() => { load(); const t = setInterval(load, 4000); return () => clearInterval(t); }, [load]);

  const queueTest = async (jobType: string) => {
    await api.createJob({ job_type: jobType, priority: 4, payload: { title: `Scheduled ${jobType}` } });
    await load();
  };

  return (
    <div className="card">
      <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
        <div>
          <h3 style={{ margin: 0 }}>Active Video Jobs ({jobs.length})</h3>
          <div className="muted" style={{ fontSize: 12 }}>Cancelled &amp; old duplicate runs are hidden by default so you only see live/real jobs.</div>
        </div>
        <div className="row" style={{ flexWrap: 'wrap', gap: 6 }}>
          {cancelledCount > 0 && (
            <button className="btn sm" onClick={() => setShowCancelled((v) => !v)}>
              {showCancelled ? 'Hide Cancelled' : `Show Cancelled (${cancelledCount})`}
            </button>
          )}
          <button className="btn sm" onClick={() => queueTest('trend_discovery')}>+ Trend Scan</button>
          <button className="btn sm" onClick={load}><RefreshCw size={13} /></button>
        </div>
      </div>
      {jobs.length === 0 ? <p className="muted mt">No jobs in queue yet.</p> : (
        <div className="table-wrap mt">
          <table>
            <thead><tr><th>Job Type</th><th>Priority</th><th>Status</th><th>Progress</th><th>Attempts</th><th>Actions</th></tr></thead>
            <tbody>
              {jobs.map((j) => (
                <tr key={j.id}>
                  <td><strong>{j.job_type}</strong><div className="muted">{j.current_stage}</div>{j.waiting_reason && <div className="muted" style={{ color: '#fbbf24' }}>{j.waiting_reason}</div>}{j.error_message && <div className="muted" style={{ color: '#fb7185' }}>{j.error_message}</div>}</td>
                  <td>P{j.priority}</td>
                  <td><span className={`badge ${statusBadge(j.status)}`}>{j.status}</span></td>
                  <td style={{ minWidth: 120 }}><div className="progress-bar"><div className="progress-fill" style={{ width: `${j.progress_pct}%` }} /></div><div className="muted">{j.progress_pct}%</div></td>
                  <td>{j.attempts}/{j.max_attempts}</td>
                  <td className="row" style={{ gap: 6 }}>
                    <button className="btn sm" onClick={() => api.runJobNow(j.id).then(load)}><Play size={11} /> Run</button>
                    <button className="btn sm" onClick={() => api.retryJob(j.id).then(load)}>Retry</button>
                    <button className="btn sm danger" onClick={() => api.cancelJob(j.id).then(load)}><Square size={11} /></button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* 8. DATA ENGINEERING ACADEMY                                                */
/* -------------------------------------------------------------------------- */
export function AcademyView({ onProduced }: { onProduced: () => void }) {
  const [repos, setRepos] = useState<any[]>([]);
  const [courses, setCourses] = useState<any[]>([]);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState('');

  const load = useCallback(async () => {
    const [r, c] = await Promise.all([api.repos(), api.courses()]);
    setRepos(r.repos || []);
    setCourses(c.courses || []);
  }, []);
  useEffect(() => { load(); }, [load]);

  const syncRepo = async (id: string) => {
    setBusy(true); setMsg('Inspecting real GitHub repository...');
    const res = await api.syncRepo(id);
    setMsg(res.ok ? `Synced ${res.repo}: ${res.files_found} files found, ${res.files_analyzed} inspected.` : `Sync error: ${res.error}`);
    setBusy(false); await load();
  };

  const buildCourse = async (id: string) => {
    setBusy(true);
    const res = await api.buildCourse(id);
    setMsg(`Built course "${res.title}" (${res.modules_count} lessons, source-grounded: ${res.source_grounded ? 'Yes' : 'Sync repo first'}).`);
    setBusy(false); await load();
  };

  return (
    <div>
      <div className="card">
        <div className="row" style={{ justifyContent: 'space-between' }}>
          <h3>Connected Real GitHub Repositories</h3>
          <button className="btn sm primary" disabled={busy} onClick={async () => { setBusy(true); await api.syncAllRepos(); setBusy(false); await load(); }}>Sync All 4 Repos</button>
        </div>
        {msg && <div className="alert ok mt">{msg}</div>}
        <div className="grid-2 mt">
          {repos.map((r) => (
            <div key={r.id} className="card" style={{ background: 'var(--surface-2)' }}>
              <div className="row" style={{ justifyContent: 'space-between' }}>
                <strong>{r.full_name}</strong>
                <span className={`badge ${statusBadge(r.sync_status)}`}>{r.sync_status}</span>
              </div>
              <p className="muted">{r.description || 'Not synced yet — click Sync Repo to read README, tree, and real code.'}</p>
              {r.error_message && <div className="alert err">{r.error_message}</div>}
              <div className="row mb" style={{ gap: 6 }}>
                {(r.detected_stack || []).map((s: string) => <span key={s} className="badge info">{s}</span>)}
              </div>
              <div className="row">
                <button className="btn sm" disabled={busy} onClick={() => syncRepo(r.id)}>Sync Repo</button>
                <button className="btn sm primary" disabled={busy} onClick={() => buildCourse(r.id)}>Build Course</button>
                <a href={r.url} target="_blank" rel="noreferrer" className="btn sm">GitHub <ExternalLink size={12} /></a>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="card mt">
        <h3>Generated Source-Grounded Courses ({courses.length})</h3>
        {courses.length === 0 ? <p className="muted">Sync a repository and click &quot;Build Course&quot; to generate real lessons, code walkthroughs, quizzes, and interview prep.</p> : courses.map((c) => (
          <div key={c.id} className="card mt" style={{ background: 'var(--surface-2)' }}>
            <div className="row" style={{ justifyContent: 'space-between' }}>
              <strong>{c.title}</strong>
              <span className={`badge ${c.source_grounded ? 'ok' : 'warn'}`}>{c.source_grounded ? 'Source Grounded' : 'Pending Repo Sync'}</span>
            </div>
            <p className="muted">{c.description}</p>
            <div className="grid-2 mt">
              {c.lessons.map((l: any) => (
                <div key={l.id} className="card">
                  <div className="muted">{l.module_name}</div>
                  <strong>{l.title}</strong>
                  <p className="muted">{l.explanation.slice(0, 220)}</p>
                  {l.code_snippet && <div className="code-block mb">{l.code_snippet.slice(0, 420)}</div>}
                  <button className="btn sm primary" onClick={async () => { await api.produceLessonVideo(l.id); onProduced(); }}>Produce Animated Lecture Video</button>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* 9. PUBLISHING CENTRE                                                       */
/* -------------------------------------------------------------------------- */
export function PublishingView() {
  const [data, setData] = useState<any>(null);
  const [msg, setMsg] = useState('');
  const [errMsg, setErrMsg] = useState('');
  const [showAllQueue, setShowAllQueue] = useState(false);
  const [selectedAssetId, setSelectedAssetId] = useState('');
  const [selectedRecId, setSelectedRecId] = useState('');
  const load = useCallback(async () => { setData(await api.publishing()); }, []);
  useEffect(() => { load(); }, [load]);

  const connectYT = async () => {
    setErrMsg('');
    const res = await api.youtubeAuthUrl();
    if (res.ok) window.open(res.auth_url, '_blank');
    else setErrMsg(res.error);
  };

  if (!data) return <div className="card muted">Loading publishing status...</div>;

  const readyVideos: any[] = data.ready_videos || [];
  const recordsWithVideo: any[] = (data.records || []).filter((r: any) => r.video_url);
  const ytAcct = (data.accounts || []).find((a: any) => a.platform === 'youtube' && a.status === 'connected');

  const selectedReady = selectedAssetId ? readyVideos.find((v) => v.asset_id === selectedAssetId) : null;
  const selectedRec = selectedRecId ? recordsWithVideo.find((r) => r.id === selectedRecId) : null;
  const activePreview = selectedRec
    ? {
        key: `rec:${selectedRec.id}`,
        title: selectedRec.title,
        project_id: selectedRec.project_id,
        video_url: selectedRec.video_url,
        thumbnail_url: selectedRec.thumbnail_url,
        duration_sec: selectedRec.duration_sec,
        asset_role: selectedRec.asset_role || 'preview',
        provider: selectedRec.provider || '',
        width: null,
        height: null,
        size_bytes: 0,
        qa_score: null,
        staged_record_id: selectedRec.id,
        approval_status: selectedRec.approval_status,
        publish_status: selectedRec.publish_status,
        rejection_reason: selectedRec.rejection_reason || '',
      }
    : (selectedReady || readyVideos[0] || (recordsWithVideo[0] ? {
        key: `rec:${recordsWithVideo[0].id}`,
        title: recordsWithVideo[0].title,
        project_id: recordsWithVideo[0].project_id,
        video_url: recordsWithVideo[0].video_url,
        thumbnail_url: recordsWithVideo[0].thumbnail_url,
        duration_sec: recordsWithVideo[0].duration_sec,
        asset_role: recordsWithVideo[0].asset_role || 'preview',
        provider: recordsWithVideo[0].provider || '',
        width: null,
        height: null,
        size_bytes: 0,
        qa_score: null,
        staged_record_id: recordsWithVideo[0].id,
        approval_status: recordsWithVideo[0].approval_status,
        publish_status: recordsWithVideo[0].publish_status,
        rejection_reason: recordsWithVideo[0].rejection_reason || '',
      } : null));

  const activeRecord = activePreview?.staged_record_id
    ? (data.records || []).find((r: any) => r.id === activePreview.staged_record_id) || null
    : null;

  const stageYT = async (projectId: string) => {
    setErrMsg(''); setMsg('');
    try {
      const res = await api.stageYouTube(projectId);
      setMsg(`Staged "${activePreview?.title || 'video'}" for YouTube (Private, pending approval).`);
      if (res.record_id) { setSelectedRecId(res.record_id); setSelectedAssetId(''); }
      await load();
    } catch (e: any) {
      setErrMsg(e.message || 'Could not stage video for YouTube.');
    }
  };

  const approveRecord = async (recordId: string, title: string) => {
    setErrMsg(''); setMsg('');
    try {
      await api.approvePublish(recordId, { privacy_status: 'private', approve: true });
      setMsg(`Approved "${title}" for Private upload.`);
      await load();
    } catch (e: any) {
      setErrMsg(e.message || 'Could not approve video.');
    }
  };

  const rejectRecord = async (recordId: string, title: string) => {
    setErrMsg(''); setMsg('');
    const confirmed = window.confirm(
      `REJECT VIDEO: "${title}"?\n\nThis will:\n• Block publishing\n• Preserve the original video and all assets\n• Analyse your feedback across 10 quality dimensions\n• Queue a revision job to regenerate/edit & return for your approval`
    );
    if (!confirmed) return;
    const rawReason = window.prompt(
      'Optional rejection reason (mention animation, character, story, camera, lighting, voice, pronunciation, music, or editing — leave blank to skip, Cancel to abort):',
      ''
    );
    if (rawReason === null) return;
    try {
      const res = await api.rejectPublish(recordId, rawReason.trim(), true);
      const issues = (res.analysis?.detected_issues || []).join(', ');
      setMsg(
        `Rejected "${title}" — original video preserved.${issues ? ` Detected issues: ${issues}.` : ''}${res.revision_job_id ? ` Revision job queued (${String(res.revision_job_id).slice(0, 8)}).` : ''}`
      );
      await load();
    } catch (e: any) {
      setErrMsg(e.message || 'Could not reject video.');
    }
  };

  const reopenRecord = async (recordId: string, title: string) => {
    setErrMsg(''); setMsg('');
    const confirmed = window.confirm(`Reopen "${title}" for publishing review?`);
    if (!confirmed) return;
    try {
      await api.reopenPublish(recordId);
      setMsg(`Reopened "${title}" for review (pending approval).`);
      await load();
    } catch (e: any) {
      setErrMsg(e.message || 'Could not reopen video.');
    }
  };

  return (
    <div>
      {/* Inline Generated Video Preview Player (Always Visible Before Publish) */}
      <div className="card mb">
        <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
          <div>
            <h3 style={{ margin: 0 }}>Owner Video Review — Approve / Reject</h3>
            <div className="muted" style={{ fontSize: 12, marginTop: 3 }}>
              Only you (the Owner) can give final approval. QA agents can recommend approval but cannot override your decision. Public publishing remains subject to your explicit permission.
            </div>
          </div>
          <button className="btn sm" onClick={load}><RefreshCw size={13} /> Refresh</button>
        </div>

        {!activePreview ? (
          <div className="alert mt">
            <strong>No active playable video found in the library right now.</strong>
            {(data.archived_video_count || 0) > 0 && (
              <div className="muted" style={{ marginTop: 6 }}>
                You have <strong>{data.archived_video_count}</strong> video(s) safely stored in <strong>Video Library → Archive</strong> (moved by &quot;Clean Invalid Videos&quot;). Open Video Library and click <strong>Archive → Restore</strong> to preview them here again.
              </div>
            )}
          </div>
        ) : (
          <div className="mt">
            {readyVideos.length > 1 && (
              <div className="row mb" style={{ gap: 6, flexWrap: 'wrap' }}>
                {readyVideos.map((v) => {
                  const isSel = activePreview.video_url === v.video_url && !selectedRecId;
                  return (
                    <button
                      key={v.asset_id}
                      className={`btn sm ${isSel ? 'primary' : ''}`}
                      onClick={() => { setSelectedAssetId(v.asset_id); setSelectedRecId(''); }}
                    >
                      {v.title} ({v.duration_sec ? `${Number(v.duration_sec).toFixed(1)}s` : 'video'})
                    </button>
                  );
                })}
              </div>
            )}

            <div style={{ background: '#000', borderRadius: 10, overflow: 'hidden', border: '1px solid var(--border)' }}>
              <video
                key={activePreview.video_url}
                controls
                preload="metadata"
                playsInline
                poster={activePreview.thumbnail_url || undefined}
                src={activePreview.video_url}
                style={{ width: '100%', maxHeight: 440, display: 'block', background: '#000' }}
              >
                Your browser does not support inline video playback.
              </video>
            </div>

            <div className="row mt" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 10, alignItems: 'center' }}>
              <div>
                <strong style={{ fontSize: 15 }}>{activePreview.title}</strong>
                <div className="row mt" style={{ gap: 6, flexWrap: 'wrap' }}>
                  <span className={`badge ${activePreview.asset_role === 'final' ? 'ok' : 'warn'}`}>
                    {activePreview.asset_role === 'final' ? 'FINAL PRODUCTION' : 'PREVIEW CLIP'}
                  </span>
                  {activePreview.duration_sec && <span className="badge info">{Number(activePreview.duration_sec).toFixed(2)}s</span>}
                  {activePreview.width && activePreview.height && <span className="badge info">{activePreview.width}×{activePreview.height}</span>}
                  {activePreview.provider && <span className="badge info">{activePreview.provider}</span>}
                  {activePreview.size_bytes > 0 && <span className="muted" style={{ fontSize: 12 }}>{(activePreview.size_bytes / 1024).toFixed(1)} KB</span>}
                  {activePreview.qa_score !== null && activePreview.qa_score !== undefined && (
                    <span className="badge ok">QA {activePreview.qa_score}</span>
                  )}
                </div>
                {activePreview.rejection_reason && (activePreview.approval_status === 'rejected' || activePreview.publish_status === 'rejected') && (
                  <div className="muted mt" style={{ fontSize: 12, color: '#fb7185' }}>
                    Rejection reason: {activePreview.rejection_reason}
                  </div>
                )}
              </div>

              <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
                <a className="btn sm" href={activePreview.video_url} target="_blank" rel="noreferrer">
                  <ExternalLink size={12} /> Open Video File
                </a>
                <a className="btn sm" href={activePreview.video_url} download>
                  <Download size={12} /> Download MP4
                </a>
                {activePreview.project_id && !activePreview.staged_record_id && (
                  <button className="btn sm primary" onClick={() => stageYT(activePreview.project_id)}>
                    Stage for YouTube (Private)
                  </button>
                )}
                {activePreview.staged_record_id && activePreview.publish_status !== 'published' && (activePreview.approval_status === 'rejected' || activePreview.publish_status === 'rejected') && (
                  <>
                    <span className="badge danger">rejected</span>
                    {activeRecord?.regeneration_status && activeRecord.regeneration_status !== 'none' && (
                      <span className="badge warn">Revision: {activeRecord.regeneration_status}</span>
                    )}
                    <button
                      className="btn sm"
                      onClick={() => reopenRecord(activePreview.staged_record_id, activePreview.title)}
                    >
                      <RotateCcw size={12} /> Reopen for Review
                    </button>
                  </>
                )}
                {activePreview.staged_record_id && activePreview.publish_status !== 'published' && activePreview.approval_status !== 'approved' && activePreview.approval_status !== 'rejected' && activePreview.publish_status !== 'rejected' && (
                  <>
                    <button
                      className="btn sm primary"
                      onClick={() => approveRecord(activePreview.staged_record_id, activePreview.title)}
                    >
                      <CheckCircle2 size={12} /> APPROVE VIDEO
                    </button>
                    <button
                      className="btn sm danger"
                      onClick={() => rejectRecord(activePreview.staged_record_id, activePreview.title)}
                    >
                      <XCircle size={12} /> REJECT VIDEO
                    </button>
                  </>
                )}
                {activePreview.staged_record_id && activePreview.approval_status === 'approved' && activePreview.publish_status !== 'published' && activePreview.publish_status !== 'rejected' && (
                  <>
                    <button
                      className="btn sm primary"
                      onClick={() => api.uploadYouTube(activePreview.staged_record_id).then((res) => { if (!res.ok) setErrMsg(res.error); else setMsg('Uploaded privately to YouTube!'); return load(); }).catch((e: any) => setErrMsg(e.message || 'Upload failed.'))}
                    >
                      Upload Private to YouTube
                    </button>
                    <button
                      className="btn sm danger"
                      onClick={() => rejectRecord(activePreview.staged_record_id, activePreview.title)}
                    >
                      <XCircle size={12} /> REJECT VIDEO
                    </button>
                  </>
                )}
              </div>
            </div>

            {activeRecord && (
              <div className="grid-2 mt" style={{ gap: 12 }}>
                <div className="card" style={{ padding: 12 }}>
                  <div className="row" style={{ justifyContent: 'space-between' }}>
                    <strong style={{ fontSize: 13 }}>Version History ({(activeRecord.versions || []).length})</strong>
                    <span className="badge info">Production: {activeRecord.production_status}</span>
                  </div>
                  {(activeRecord.versions || []).length === 0 ? (
                    <div className="muted mt" style={{ fontSize: 12 }}>No preserved video files linked to this project.</div>
                  ) : (
                    <div className="table-wrap mt">
                      <table>
                        <thead><tr><th>Ver.</th><th>Role</th><th>Specs</th><th>Actions</th></tr></thead>
                        <tbody>
                          {(activeRecord.versions || []).map((v: any) => (
                            <tr key={v.asset_id}>
                              <td><strong>{v.version_id}</strong></td>
                              <td><span className={`badge ${v.asset_role === 'final' ? 'ok' : 'warn'}`}>{v.asset_role}</span></td>
                              <td className="muted" style={{ fontSize: 11 }}>{v.duration_sec ? `${Number(v.duration_sec).toFixed(1)}s` : '—'} · {v.width && v.height ? `${v.width}×${v.height}` : '—'}</td>
                              <td className="row" style={{ gap: 4 }}>
                                {v.video_url && <a className="btn sm" href={v.video_url} target="_blank" rel="noreferrer"><Play size={10} /> Watch</a>}
                                {v.video_url && <a className="btn sm" href={v.video_url} download><Download size={10} /> Save</a>}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>

                <div className="card" style={{ padding: 12 }}>
                  <div className="row" style={{ justifyContent: 'space-between' }}>
                    <strong style={{ fontSize: 13 }}>Approval / Rejection &amp; Revision History</strong>
                    <span className={`badge ${activeRecord.qa_recommendation === 'recommend_approve' ? 'ok' : 'warn'}`}>
                      QA: {activeRecord.qa_recommendation}
                    </span>
                  </div>
                  {(activeRecord.review_history || []).length === 0 ? (
                    <div className="muted mt" style={{ fontSize: 12 }}>No review decisions recorded yet.</div>
                  ) : (
                    <div className="mt" style={{ fontSize: 12, maxHeight: 160, overflowY: 'auto' }}>
                      {(activeRecord.review_history || []).slice().reverse().map((h: any, idx: number) => (
                        <div key={idx} style={{ borderBottom: '1px solid var(--border)', padding: '6px 0' }}>
                          <span className={`badge ${h.event === 'approved' ? 'ok' : (h.event === 'rejected' ? 'danger' : 'info')}`}>{h.event}</span>
                          {' '}<strong>{h.actor}</strong> <span className="muted">· {String(h.timestamp || '').slice(0, 19).replace('T', ' ')}</span>
                          {h.reason && <div className="muted" style={{ color: '#fb7185' }}>Reason: {h.reason}</div>}
                          {h.analysis?.detected_issues?.length > 0 && (
                            <div className="muted">Issues: {h.analysis.detected_issues.join(', ')} → {(h.analysis.targeted_agents || []).join(', ')}</div>
                          )}
                          {h.revision_job_id && <div className="muted">Revision Job: <code>{String(h.revision_job_id).slice(0, 8)}</code> ({activeRecord.regeneration_status})</div>}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}
            {!ytAcct && (
              <div className="muted mt" style={{ fontSize: 12 }}>
                YouTube `.env` credentials are saved — complete the 1-time Google login below before uploading.
              </div>
            )}
          </div>
        )}
      </div>

      {msg && <div className="alert ok mb">{msg}</div>}
      {errMsg && <div className="alert err mb">{errMsg}</div>}

      <div className="grid-2">
        <div className="card">
          <h3>YouTube Official API (Private-First)</h3>
          <p className="muted">Uses YouTube Data API v3 (`videos.insert` 100/day bucket). Refresh tokens expire every 7 days while Google OAuth consent screen is in Testing mode.</p>
          {ytAcct ? (
            <div className="row mt" style={{ gap: 8 }}>
              <span className="badge ok">Connected: {ytAcct.handle}</span>
              <button className="btn sm" onClick={connectYT}>Reconnect OAuth</button>
            </div>
          ) : (
            <button className="btn primary mt" onClick={connectYT}>Connect YouTube via OAuth 2.0</button>
          )}
        </div>
        <div className="card">
          <h3>Instagram Official API Eligibility</h3>
          <p className="muted">{data.instagram_eligibility.account_requirement}</p>
          {data.instagram_eligibility.official_api_ready ? (
            <span className="badge ok">API Configured</span>
          ) : (
            <div className="alert err mt">
              <strong>Not Ready for Direct API:</strong> Missing {data.instagram_eligibility.missing_requirements.join(', ')}. Compliant manual Export Pack ZIP is supported.
            </div>
          )}
        </div>
      </div>

      <div className="card mt">
        <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8, marginBottom: 8 }}>
          <h3 style={{ margin: 0 }}>
            Publishing Queue &amp; History ({showAllQueue ? data.records.length : data.records.filter((x: any) => Boolean(x.video_url)).length})
          </h3>
          <button className="btn sm" onClick={() => setShowAllQueue((v) => !v)}>
            {showAllQueue ? 'Show Final Available Only' : `Show All Incl. Archived/Tests (${data.records.length})`}
          </button>
        </div>
        {(showAllQueue ? data.records : data.records.filter((x: any) => Boolean(x.video_url))).length === 0 ? <p className="muted">No active final videos staged yet. Watch a video above and click &quot;Stage for YouTube (Private)&quot;.</p> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Title</th><th>Preview</th><th>Platform</th><th>Privacy</th><th>Approval</th><th>Status</th><th>Actions</th></tr></thead>
              <tbody>
                {(showAllQueue ? data.records : data.records.filter((x: any) => Boolean(x.video_url))).map((r: any) => (
                  <tr key={r.id}>
                    <td><strong>{r.title}</strong>{r.external_url && <div><a href={r.external_url} target="_blank" rel="noreferrer">{r.external_url}</a></div>}{r.error_message && <div className="muted" style={{ color: '#fb7185' }}>{r.error_message}</div>}</td>
                    <td>
                      {r.video_url ? (
                        <button className="btn sm" onClick={() => { setSelectedRecId(r.id); setSelectedAssetId(''); window.scrollTo({ top: 0, behavior: 'smooth' }); }}>
                          <Play size={11} /> Watch
                        </button>
                      ) : (
                        <span className="muted" style={{ fontSize: 11 }}>Archived / Missing</span>
                      )}
                    </td>
                    <td>{r.platform}</td>
                    <td><span className="badge info">{r.privacy_status}</span></td>
                    <td><span className={`badge ${statusBadge(r.approval_status)}`}>{r.approval_status}</span></td>
                    <td><span className={`badge ${statusBadge(r.publish_status)}`}>{r.publish_status}</span></td>
                    <td className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
                      {r.publish_status !== 'published' && (r.approval_status === 'rejected' || r.publish_status === 'rejected') && (
                        <button className="btn sm" onClick={() => reopenRecord(r.id, r.title)}>
                          <RotateCcw size={12} /> Reopen for Review
                        </button>
                      )}
                      {r.publish_status !== 'published' && r.approval_status !== 'approved' && r.approval_status !== 'rejected' && r.publish_status !== 'rejected' && (
                        <>
                          <button className="btn sm" onClick={() => approveRecord(r.id, r.title)}><CheckCircle2 size={12} /> Approve Private</button>
                          <button className="btn sm danger" onClick={() => rejectRecord(r.id, r.title)}><XCircle size={12} /> Reject</button>
                        </>
                      )}
                      {r.platform === 'youtube' && r.approval_status === 'approved' && r.publish_status !== 'published' && r.publish_status !== 'rejected' && (
                        <>
                          <button className="btn sm primary" onClick={() => api.uploadYouTube(r.id).then((res) => { if (!res.ok) setErrMsg(res.error); else setMsg('Uploaded privately to YouTube!'); load(); }).catch((e: any) => setErrMsg(e.message || 'Upload failed.'))}>Upload</button>
                          <button className="btn sm danger" onClick={() => rejectRecord(r.id, r.title)}><XCircle size={12} /> Reject</button>
                        </>
                      )}
                      {r.has_export_pack && <a className="btn sm" href={`/api/publishing/${r.id}/download-pack`}><Download size={12} /> Export ZIP</a>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* 10. ANALYTICS & GROWTH                                                     */
/* -------------------------------------------------------------------------- */
export function AnalyticsView() {
  const [data, setData] = useState<any>(null);
  const load = useCallback(async () => { setData(await api.analytics()); }, []);
  useEffect(() => { load(); }, [load]);

  if (!data) return <div className="card muted">Loading analytics...</div>;
  return (
    <div>
      <div className="card">
        <div className="row" style={{ justifyContent: 'space-between' }}>
          <h3>Growth Optimisation Recommendations (Real Data Only)</h3>
          <button className="btn sm primary" onClick={() => api.syncAnalytics().then(load)}>Sync YouTube Stats</button>
        </div>
        {data.recommendations.map((rec: string, i: number) => <div key={i} className="alert mt">{rec}</div>)}
      </div>
      <div className="card mt">
        <h3>Collected Metrics ({data.records.length})</h3>
        {data.records.length === 0 ? <p className="muted">Zero fabricated metrics. Connect and publish a YouTube video to pull real view/like/comment statistics.</p> : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Video ID</th><th>Platform</th><th>Views</th><th>Likes</th><th>Comments</th><th>Collected</th></tr></thead>
              <tbody>
                {data.records.map((r: any) => (
                  <tr key={r.id}><td>{r.external_video_id}</td><td>{r.platform}</td><td>{r.views}</td><td>{r.likes}</td><td>{r.comments}</td><td className="muted">{r.collected_at}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* 11. PROVIDERS & RESOURCE SETTINGS                                          */
/* -------------------------------------------------------------------------- */
export function ProvidersView({ overview, onRefresh, onNavigate }: { overview: OverviewData | null; onRefresh: () => void; onNavigate?: (t: TabId) => void }) {
  const [section, setSection] = useState<'keys' | 'routing' | 'usage'>('keys');
  const [providers, setProviders] = useState<ProviderInfo[]>([]);
  const [matrix, setMatrix] = useState<any[]>([]);
  const [research, setResearch] = useState<any[]>([]);
  const [usage, setUsage] = useState<any[]>([]);
  const [cloudVideo, setCloudVideo] = useState<any[]>([]);
  const [creds, setCreds] = useState<any[]>([]);
  const [draftKeys, setDraftKeys] = useState<Record<string, Record<string, string>>>({});
  const [credMsg, setCredMsg] = useState('');
  const [colabUrl, setColabUrl] = useState('');
  const [cloudMsg, setCloudMsg] = useState('');
  const [ollama, setOllama] = useState<any>({ online: false, models: [] });
  const [msg, setMsg] = useState('');

  const load = useCallback(async () => {
    const [r, u, m, cv, cr] = await Promise.all([
      api.resources(), api.providerUsage(), api.providerMatrix(), api.cloudVideoCandidates(), api.providerCredentials(),
    ]);
    setProviders(r.providers || []);
    setOllama(r.ollama || { online: false, models: [] });
    setUsage(u.usage || []);
    setMatrix(m.capabilities || []);
    setResearch(m.ecosystem_research || []);
    setCloudVideo(cv.candidates || []);
    setCreds(cr.credentials || []);
  }, []);
  useEffect(() => { load(); }, [load]);

  const evalAll = async () => {
    setMsg('Probing real local & free provider availability...');
    const res = await api.evaluateProviders();
    setMsg(`Evaluated ${res.evaluated_count} provider capability entries (₹0 paid calls made).`);
    await load();
  };

  return (
    <div>
      <div className="card compact mb">
        <div className="row" style={{ justifyContent: 'space-between' }}>
          <div className="row">
            <span className="badge ok"><ShieldAlert size={11} /> Paid APIs Hard-Blocked</span>
            <span className={`badge ${ollama.online ? 'ok' : 'warn'}`}>Ollama: {ollama.online ? `Online (${ollama.models.length})` : 'Offline'}</span>
            {overview && (
              <label className="row muted" style={{ cursor: 'pointer', fontSize: 12 }}>
                <input type="checkbox" checked={overview.workspace.monetized_channel} onChange={(e) => api.updateWorkspace({ monetized_channel: e.target.checked }).then(onRefresh)} />
                Monetized Channel Mode
              </label>
            )}
          </div>
          <div className="row">
            <button className="btn sm primary" onClick={evalAll}>Re-evaluate</button>
            {onNavigate && <button className="btn sm" onClick={() => onNavigate('resources')}>Hardware &amp; Cleanup →</button>}
            <button className="btn sm ghost" onClick={() => { load(); onRefresh(); }} title="Refresh"><RefreshCw size={12} /></button>
          </div>
        </div>
        {msg && <div className="alert ok mt" style={{ marginBottom: 0 }}>{msg}</div>}
      </div>

      <div className="tab-bar" role="tablist">
        <button className={`tab-item ${section === 'keys' ? 'active' : ''}`} onClick={() => setSection('keys')}>API Keys &amp; Eligibility ({providers.length})</button>
        <button className={`tab-item ${section === 'routing' ? 'active' : ''}`} onClick={() => setSection('routing')}>Cloud GPU &amp; Routing Matrix</button>
        <button className={`tab-item ${section === 'usage' ? 'active' : ''}`} onClick={() => setSection('usage')}>Usage &amp; Quotas ({usage.length})</button>
      </div>

      {section === 'keys' && (
        <div>
          {creds.length > 0 && (
            <div className="card mb">
              <h3>Encrypted API Key Manager (Local Fernet Store, ₹0)</h3>
              <p className="muted">Stored encrypted in <code>storage/secrets/provider_keys.enc</code>. Plaintext keys never leave the backend.</p>
              {credMsg && <div className="alert info mt">{credMsg}</div>}
              <div className="table-wrap mt">
                <table>
                  <thead><tr><th>Free Provider</th><th>Key Input</th><th>Status</th><th>Enabled</th><th>Actions</th></tr></thead>
                  <tbody>
                    {creds.map((c) => {
                      const fields = Object.keys(c.fields || {});
                      return (
                        <tr key={c.provider_id}>
                          <td>
                            <strong>{c.label}</strong>
                            <div className="muted" style={{ fontSize: 11 }}><a href={c.docs} target="_blank" rel="noreferrer">Official free portal</a></div>
                          </td>
                          <td>
                            <div style={{ display: 'grid', gap: 4 }}>
                              {fields.map((fname) => (
                                <input
                                  key={fname}
                                  className="input"
                                  type="password"
                                  autoComplete="off"
                                  placeholder={c.fields[fname].configured ? `${fname} (${c.fields[fname].masked_hint})` : `Paste ${fname}`}
                                  value={draftKeys[c.provider_id]?.[fname] || ''}
                                  onChange={(e) => setDraftKeys((prev) => ({
                                    ...prev,
                                    [c.provider_id]: { ...(prev[c.provider_id] || {}), [fname]: e.target.value },
                                  }))}
                                  style={{ minWidth: 190 }}
                                />
                              ))}
                            </div>
                          </td>
                          <td><span className={`badge ${c.configured ? 'ok' : 'info'}`}>{c.configured ? 'Configured' : 'Not set'}</span></td>
                          <td>
                            <input
                              type="checkbox"
                              checked={Boolean(c.enabled)}
                              onChange={async (e) => {
                                await api.saveProviderCredential({ provider_id: c.provider_id, enabled: e.target.checked });
                                setCredMsg(`${c.provider_id} ${e.target.checked ? 'enabled' : 'disabled'}.`);
                                await load();
                              }}
                            />
                          </td>
                          <td>
                            <div className="row" style={{ gap: 4 }}>
                              <button className="btn sm primary" onClick={async () => {
                                const vals = draftKeys[c.provider_id] || {};
                                try {
                                  await api.saveProviderCredential({ provider_id: c.provider_id, values: vals, enabled: true });
                                  setDraftKeys((prev) => ({ ...prev, [c.provider_id]: {} }));
                                  setCredMsg(`Encrypted & saved ${c.provider_id} locally.`);
                                  await load();
                                } catch (err: any) {
                                  setCredMsg(`Save failed: ${err.message}`);
                                }
                              }}>Save</button>
                              <button className="btn sm" onClick={async () => {
                                setCredMsg(`Testing ${c.provider_id}...`);
                                const r = await api.testProviderCredential(c.provider_id);
                                setCredMsg(r.ok ? `${c.provider_id} ONLINE (${r.model || r.message || 'ok'})` : `${c.provider_id} test failed: ${r.error}`);
                              }}>Test</button>
                              {c.configured && (
                                <button className="btn sm danger" onClick={async () => {
                                  await api.revokeProviderCredential(c.provider_id);
                                  setCredMsg(`Revoked local key for ${c.provider_id}.`);
                                  await load();
                                }}>Revoke</button>
                              )}
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          <div className="card">
            <h3>Provider Eligibility Registry ({providers.length})</h3>
            <div className="table-wrap">
              <table>
                <thead><tr><th>Provider</th><th>Capability</th><th>Tier</th><th>Billing</th><th>Status</th><th>Notes</th></tr></thead>
                <tbody>
                  {providers.map((p) => (
                    <tr key={p.provider_id}>
                      <td><strong>{p.name}</strong></td>
                      <td>{p.capability}</td>
                      <td><span className="badge info">{p.tier}</span></td>
                      <td>{p.requires_billing ? <span className="badge danger">Paid</span> : <span className="badge ok">Free</span>}</td>
                      <td><span className={`badge ${statusBadge(p.status)}`}>{p.status}</span></td>
                      <td className="muted">{p.unavailable_reason || p.notes}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {section === 'routing' && (
        <div>
          {cloudVideo.length > 0 && (
            <div className="card mb">
              <div className="row mb" style={{ justifyContent: 'space-between' }}>
                <h3 style={{ margin: 0 }}>Free Cloud GPU Video Workers (₹0)</h3>
                <button className="btn sm primary" onClick={async () => {
                  try {
                    const res = await api.exportCloudVideoPromptPack({});
                    setCloudMsg(`Exported ${res.scene_count} realistic scene prompts to ${res.saved_to}`);
                  } catch (e: any) {
                    setCloudMsg(`Prompt pack export failed: ${e.message}`);
                  }
                }}>Export Prompt Pack JSON</button>
              </div>
              <p className="muted">Connect a free Kaggle/Colab worker notebook (<code>notebooks/caif_free_gpu_video_worker.ipynb</code>) running Wan 2.2 / LTX-Video.</p>
              <div className="row mt" style={{ gap: 8 }}>
                <input className="input" placeholder="Paste trycloudflare URL from Colab/Kaggle (optional)" value={colabUrl} onChange={(e) => setColabUrl(e.target.value)} style={{ flex: 1, minWidth: 240 }} />
                <button className="btn sm" onClick={async () => {
                  setCloudMsg('Testing free cloud GPU endpoint...');
                  const res = await api.testCloudVideoEndpoint(colabUrl);
                  setCloudMsg(res.ok ? `Worker ONLINE: ${res.worker?.model} on ${res.worker?.gpu}` : `Not connected: ${res.error}`);
                }}>Test Endpoint</button>
              </div>
              {cloudMsg && <div className="alert info mt">{cloudMsg}</div>}
              <div className="table-wrap mt">
                <table>
                  <thead><tr><th>Free Option</th><th>License</th><th>Card?</th><th>Status</th><th>Notes</th></tr></thead>
                  <tbody>
                    {cloudVideo.map((c) => (
                      <tr key={c.id}>
                        <td><strong>{c.name}</strong></td>
                        <td className="muted">{c.license}</td>
                        <td><span className="badge ok">No</span></td>
                        <td><span className={`badge ${c.status === 'configured' ? 'ok' : 'info'}`}>{c.status}</span></td>
                        <td className="muted">{c.notes}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {matrix.length > 0 && (
            <div className="card mb">
              <h3>14-Capability Multi-Provider Selection Matrix</h3>
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Capability</th><th>Selected Best Free Provider</th><th>Eligible / Total</th><th>Status</th></tr></thead>
                  <tbody>
                    {matrix.map((c) => (
                      <tr key={c.capability_id}>
                        <td><strong>{c.capability_name}</strong></td>
                        <td>{c.selected_provider ? <code>{c.selected_provider}</code> : <span className="muted">None available (honestly queued)</span>}</td>
                        <td>{c.eligible_count} / {c.total_providers}</td>
                        <td><span className={`badge ${c.status === 'AVAILABLE' ? 'ok' : 'warn'}`}>{c.status}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {research.length > 0 && (
            <div className="card">
              <h3>Ecosystem Research Audit (2026)</h3>
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Platform / Model</th><th>Capabilities</th><th>Cost Tier</th><th>Hardware</th><th>License</th><th>Status</th></tr></thead>
                  <tbody>
                    {research.map((r) => (
                      <tr key={r.platform}>
                        <td><strong>{r.platform}</strong><div className="muted" style={{ fontSize: 11 }}>{r.integration}</div></td>
                        <td className="muted">{r.capabilities}</td>
                        <td>{r.cost_tier}</td>
                        <td className="muted">{r.hardware}</td>
                        <td className="muted">{r.license}</td>
                        <td><span className={`badge ${r.caif_status === 'WORKS_NOW' ? 'ok' : (r.caif_status === 'NEEDS_INTEGRATION' ? 'info' : (r.caif_status === 'PAID_DISABLED' ? 'danger' : 'warn'))}`}>{r.caif_status}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {section === 'usage' && (
        <div className="card">
          <h3>Daily Usage &amp; Cooldown Ledger</h3>
          {usage.length === 0 ? (
            <div className="empty-state">No external provider usage recorded yet today.</div>
          ) : (
            <div className="table-wrap">
              <table>
                <thead><tr><th>Provider</th><th>Date (UTC)</th><th>Requests</th><th>Errors</th><th>Cooldown</th></tr></thead>
                <tbody>
                  {usage.map((u, i) => (
                    <tr key={i}><td>{u.provider_id}</td><td>{u.usage_date}</td><td>{u.request_count}</td><td>{u.error_count}</td><td className="muted">{u.cooldown_until || 'None'}</td></tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

/* -------------------------------------------------------------------------- */
/* 12. PROJECT LIBRARY                                                        */
/* -------------------------------------------------------------------------- */
export function LibraryView() {
  const [assets, setAssets] = useState<any[]>([]);
  const [projects, setProjects] = useState<any[]>([]);
  const [audit, setAudit] = useState<any>(null);
  const [archived, setArchived] = useState<any[]>([]);
  const [showArchive, setShowArchive] = useState(false);
  const [showCharacters, setShowCharacters] = useState(false);
  const [showProjSummary, setShowProjSummary] = useState(false);
  const [cleaning, setCleaning] = useState(false);
  const [cleanupMsg, setCleanupMsg] = useState('');
  const [filter, setFilter] = useState('video');
  const [roleFilter, setRoleFilter] = useState('final');

  const load = useCallback(async () => {
    const [r, p, aud, arc] = await Promise.all([
      api.assets(filter || undefined, roleFilter || undefined),
      api.projects(),
      api.auditLibrary().catch(() => null),
      api.archivedVideos().catch(() => ({ archived: [] })),
    ]);
    setAssets(r.assets || []);
    setProjects(p.projects || []);
    if (aud) setAudit(aud);
    setArchived(arc.archived || []);
  }, [filter, roleFilter]);
  useEffect(() => { load(); }, [load]);

  const handleCleanInvalid = async () => {
    setCleaning(true);
    setCleanupMsg('');
    try {
      const res = await api.cleanInvalidVideos();
      setCleanupMsg(
        res.archived_count > 0
          ? `Moved ${res.archived_count} invalid video(s) into recoverable archive. Scripts, briefs, QA reports, and valid videos were kept untouched.${res.errors?.length ? ` (${res.errors.length} error(s))` : ''}`
          : 'No invalid videos found. Library is already clean.'
      );
      await load();
    } catch (e: any) {
      setCleanupMsg(`Cleanup failed: ${e.message || e}`);
    } finally {
      setCleaning(false);
    }
  };

  const handleRestore = async (id: string) => {
    try {
      await api.restoreArchivedVideo(id);
      setCleanupMsg('Restored video from archive.');
      await load();
    } catch (e: any) {
      setCleanupMsg(`Restore failed: ${e.message || e}`);
    }
  };

  const handlePermanentDelete = async (id: string, title: string) => {
    if (!window.confirm(`Permanently delete archived invalid video "${title}"? This cannot be undone.`)) return;
    try {
      await api.deleteArchivedVideo(id);
      setCleanupMsg(`Permanently deleted "${title}". QA reports remain preserved.`);
      await load();
    } catch (e: any) {
      setCleanupMsg(`Delete failed: ${e.message || e}`);
    }
  };

  const counts = audit?.counts || {
    total_projects: projects.length,
    validated_videos: 0,
    invalid_videos: 0,
    in_progress_projects: 0,
    queued_projects: 0,
    archived_videos: archived.length,
  };

  return (
    <div>
      {/* Accurate Production & Validation Counts + One-Click Cleanup */}
      <div className="card mb">
        <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 10, alignItems: 'center' }}>
          <div>
            <h3 style={{ margin: 0 }}>Library Health &amp; Validation</h3>
            <div className="muted" style={{ fontSize: 12, marginTop: 4 }}>
              Checked using live FFprobe duration/streams/sync and QualityReport records — never unvalidated status labels.
            </div>
          </div>
          <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
            <button
              className={`btn ${showCharacters ? 'primary' : ''}`}
              onClick={() => setShowCharacters((v) => !v)}
            >
              {showCharacters ? 'Hide Characters' : 'Characters (Rish & Ved)'}
            </button>
            <button className="btn" onClick={() => setShowArchive((v) => !v)}>
              {showArchive ? 'Hide Archive' : `Archive (${counts.archived_videos ?? archived.length})`}
            </button>
            <button
              className="btn danger"
              disabled={cleaning}
              onClick={handleCleanInvalid}
              title="Safely moves invalid, incomplete, preview, and failed videos to a recoverable archive without deleting scripts or QA reports."
            >
              {cleaning ? 'Scanning & Cleaning...' : `🧹 Clean Invalid Videos${counts.invalid_videos > 0 ? ` (${counts.invalid_videos})` : ''}`}
            </button>
          </div>
        </div>

        <div className="grid-5 mt" style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(135px, 1fr))', gap: 10 }}>
          <div className="card" style={{ background: 'var(--surface-2)', padding: 12 }}>
            <div className="muted" style={{ fontSize: 11 }}>Total Projects</div>
            <div style={{ fontSize: 22, fontWeight: 700 }}>{counts.total_projects}</div>
          </div>
          <div className="card" style={{ background: 'var(--surface-2)', padding: 12 }}>
            <div className="muted" style={{ fontSize: 11 }}>Validated Videos</div>
            <div style={{ fontSize: 22, fontWeight: 700, color: '#22c55e' }}>{counts.validated_videos}</div>
          </div>
          <div className="card" style={{ background: 'var(--surface-2)', padding: 12 }}>
            <div className="muted" style={{ fontSize: 11 }}>Invalid Videos</div>
            <div style={{ fontSize: 22, fontWeight: 700, color: counts.invalid_videos > 0 ? '#ef4444' : 'inherit' }}>{counts.invalid_videos}</div>
          </div>
          <div className="card" style={{ background: 'var(--surface-2)', padding: 12 }}>
            <div className="muted" style={{ fontSize: 11 }}>In Progress</div>
            <div style={{ fontSize: 22, fontWeight: 700, color: '#38bdf8' }}>{counts.in_progress_projects}</div>
          </div>
          <div className="card" style={{ background: 'var(--surface-2)', padding: 12 }}>
            <div className="muted" style={{ fontSize: 11 }}>Queued Projects</div>
            <div style={{ fontSize: 22, fontWeight: 700, color: '#f59e0b' }}>{counts.queued_projects}</div>
          </div>
        </div>

        {cleanupMsg && <div className="alert ok mt">{cleanupMsg}</div>}
      </div>

      {/* Recoverable Archive Panel */}
      {showCharacters && (
        <div className="mb">
          <CharactersGalleryPanel onOpenArchive={() => { setShowArchive(true); setShowCharacters(false); }} />
        </div>
      )}

      {showArchive && (
        <div className="card mb">
          <h3>Recoverable Cleanup Archive ({archived.length})</h3>
          <div className="muted" style={{ fontSize: 12 }}>
            Invalid videos moved here can be restored or permanently deleted individually. Scripts, story briefs, references, and failed QA reports are never deleted.
          </div>
          {archived.length === 0 ? <p className="muted mt">Archive is empty.</p> : (
            <div className="table-wrap mt">
              <table>
                <thead><tr><th>Video</th><th>Project</th><th>Duration</th><th>Detected Reasons</th><th>Actions</th></tr></thead>
                <tbody>
                  {archived.map((item) => (
                    <tr key={item.id}>
                      <td><strong>{item.title}</strong><div className="muted" style={{ fontSize: 11 }}>{item.provider} · {item.original_role}</div></td>
                      <td className="muted">{item.project_title || '—'}</td>
                      <td className="muted">{item.duration_sec ? `${Number(item.duration_sec).toFixed(1)}s` : '0s'}</td>
                      <td style={{ fontSize: 11 }}>
                        {(item.cleanup_reasons || []).map((r: string) => <span key={r} className="badge danger" style={{ marginRight: 4, marginBottom: 4 }}>{r}</span>)}
                      </td>
                      <td>
                        <div className="row" style={{ gap: 6 }}>
                          <button className="btn sm" onClick={() => handleRestore(item.id)}>Restore</button>
                          <button className="btn sm danger" onClick={() => handlePermanentDelete(item.id, item.title)}>Delete Permanently</button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {projects.length > 0 && (
        <div className="card mb" style={{ padding: '12px 16px' }}>
          <button type="button" className="accordion-toggle" style={{ width: '100%' }} onClick={() => setShowProjSummary((v) => !v)}>
            <span style={{ fontSize: 13 }}><strong>Projects Summary ({projects.length})</strong> <span className="muted">— open only if needed; full list lives in Projects tab</span></span>
            <span className="muted" style={{ fontSize: 12 }}>{showProjSummary ? 'Hide ▲' : 'Show ▼'}</span>
          </button>
          {showProjSummary && (
            <div className="table-wrap mt">
              <table>
                <thead><tr><th>Title</th><th>Category</th><th>Engine</th><th>Format</th><th>Status</th></tr></thead>
                <tbody>
                  {projects.map((p) => (
                    <tr key={p.id}>
                      <td><strong>{p.title}</strong></td>
                      <td className="muted">{p.category}</td>
                      <td><span className={`badge ${p.animation_mode === 'blender_bpy' || p.animation_mode === '3d_blender' ? 'ok' : 'info'}`}>{p.animation_mode}</span></td>
                      <td className="muted">{p.aspect_ratio} · {p.language}</td>
                      <td><span className={`badge ${statusBadge(p.status)}`}>{p.status}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
      <div className="card">
      <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
        <h3>Video Library &amp; Asset Provenance ({assets.length})</h3>
        <div className="row" style={{ gap: 8 }}>
          <select className="select" style={{ width: 190 }} value={roleFilter} onChange={(e) => setRoleFilter(e.target.value)}>
            <option value="final">Final Production Only</option>
            <option value="preview">Preview Renders</option>
            <option value="intermediate">Intermediate Assets</option>
            <option value="superseded">Superseded / Legacy</option>
            <option value="failed">Failed Renders</option>
            <option value="archived">Archived Invalid</option>
            <option value="">All Active Roles</option>
          </select>
          <select className="select" style={{ width: 180 }} value={filter} onChange={(e) => setFilter(e.target.value)}>
            <option value="">All Asset Types</option>
            <option value="video">Videos</option>
            <option value="thumbnail">Thumbnails</option>
            <option value="audio">Narration / TTS</option>
            <option value="music">Music</option>
            <option value="sfx">SFX</option>
            <option value="blender_script">Blender 3D Scripts</option>
          </select>
        </div>
      </div>
      {assets.length === 0 ? <p className="muted mt">No assets match this filter.</p> : (
        <div className="grid-3 mt">
          {assets.map((a) => (
            <div key={a.id} className="card" style={{ background: 'var(--surface-2)' }}>
              <strong>{a.title || a.asset_type}</strong>
              <div className="muted mb" style={{ fontSize: 11.5 }}>
                Actual engine: <code>{a.provider}</code>
                {a.project_selected_engine ? ` · Selected: ${a.project_selected_engine}` : ''}
                {a.job_id ? ` · Job: ${a.job_id.slice(0, 8)}` : ''}
                {a.version_id ? ` · ${a.version_id}` : ''}
              </div>
              <div className="muted mb" style={{ fontSize: 11 }}>
                {a.project_title ? `${a.project_title} · ` : ''}{a.license_type} · {a.duration_sec ? `${a.duration_sec}s · ` : ''}{(a.size_bytes / 1024).toFixed(1)} KB
              </div>
              {a.engine_mismatch && (
                <div className="alert err" style={{ padding: '6px 8px', marginBottom: 8 }}>
                  ENGINE MISMATCH: selected <code>{a.project_selected_engine}</code> but rendered with <code>{a.provider}</code>
                </div>
              )}
              {a.asset_type === 'video' && a.url && <video className="preview" controls src={a.url} />}
              {a.asset_type === 'thumbnail' && a.url && <img className="thumb" src={a.url} alt={a.title} />}
              {['audio', 'music', 'sfx'].includes(a.asset_type) && a.url && <audio className="preview" controls src={a.url} />}
              <div className="row mt" style={{ gap: 6 }}>
                <span className={`badge ${a.asset_role === 'final' ? 'ok' : (a.asset_role === 'superseded' || a.asset_role === 'failed' ? 'danger' : 'warn')}`}>{a.asset_role}</span>
                <span className="badge info">{a.asset_type}</span>
                <span className={`badge ${a.commercial_safe ? 'ok' : 'warn'}`}>{a.commercial_safe ? 'Commercial Safe' : 'Non-Commercial'}</span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
    </div>
  );
}
