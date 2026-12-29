import { useCallback, useEffect, useState } from 'react';
import { HardDrive, RefreshCw, ShieldCheck, Trash2 } from 'lucide-react';
import { api } from '../api';
import type { OverviewData, TabId } from '../types';

export function ResourceManagerView({ onNavigate }: { onNavigate?: (t: TabId) => void } = {}) {
  const [section, setSection] = useState<'hardware' | 'compute' | 'discovery'>('hardware');
  const [res, setRes] = useState<any>(null);
  const [tools, setTools] = useState<any>(null);
  const [toolReg, setToolReg] = useState<any>(null);
  const [hybridBench, setHybridBench] = useState<any>(null);
  const [hybridStatus, setHybridStatus] = useState<any>(null);
  const [adaptive, setAdaptive] = useState<any>(null);
  const [computeMatrix, setComputeMatrix] = useState<any>(null);
  const [filmModels, setFilmModels] = useState<any>(null);
  const [ownerCtrl, setOwnerCtrl] = useState<any>(null);
  const [extDisc, setExtDisc] = useState<any>(null);
  const [refUrl, setRefUrl] = useState('');
  const [refStyle, setRefStyle] = useState('photorealistic');
  const [refResult, setRefResult] = useState<any>(null);
  const [msg, setMsg] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async (refresh = false) => {
    setBusy(true);
    try {
      const [r, t, tr, hb, hs, ad, cm, fm, oc] = await Promise.all([
        api.resources(),
        api.animationStatus(refresh),
        api.tools(),
        api.hybridBenchmark(refresh).catch(() => null),
        api.hybridStatus(refresh).catch(() => null),
        api.adaptiveDecision({ job_type: 'full_production', animation_mode: 'auto_best_quality', duration_sec: 120, live_probe: refresh }).catch(() => null),
        api.hybridComputeMatrix(refresh).catch(() => null),
        api.filmmakingModels().catch(() => null),
        api.ownerControlSummary().catch(() => null),
      ]);
      setRes(r);
      setTools(t);
      setToolReg(tr);
      if (hb) setHybridBench(hb);
      if (hs) setHybridStatus(hs);
      if (ad) setAdaptive(ad);
      if (cm) setComputeMatrix(cm);
      if (fm) setFilmModels(fm);
      if (oc) setOwnerCtrl(oc);
    } catch (e: any) {
      setMsg(e?.message || 'Unable to load hardware & tool diagnostics.');
    } finally {
      setBusy(false);
    }
  }, []);

  useEffect(() => { load(false); }, [load]);

  const cleanup = async () => {
    setBusy(true);
    try {
      const out = await api.cleanupTmp();
      setMsg(`Cleaned ${out.removed_files ?? out.cleaned ?? 0} temporary file(s) (${out.freed_mb ?? 0} MB freed).`);
      await load(false);
    } catch (e: any) {
      setMsg(e?.message || 'Cleanup failed.');
    } finally {
      setBusy(false);
    }
  };

  const hw = res?.hardware;
  return (
    <div>
      <div className="card compact mb">
        <div className="row" style={{ justifyContent: 'space-between' }}>
          <div className="row">
            <HardDrive size={15} />
            <strong>Resource Managers</strong>
            {hw && <span className="badge info">{hw.cpu_count}T · {Math.round(hw.free_ram_mb)} MB free · D:\ {Number(hw.disk_d_free_gb || 0).toFixed(1)} GB</span>}
          </div>
          <div className="row">
            <button className="btn sm" disabled={busy} onClick={cleanup}><Trash2 size={12} /> Clean Temp Files</button>
            <button className="btn sm primary" disabled={busy} onClick={() => load(true)}><RefreshCw size={12} /> Recheck</button>
            {onNavigate && <button className="btn sm" onClick={() => onNavigate('providers')}>API Keys →</button>}
          </div>
        </div>
        {msg && <div className="alert ok mt" style={{ marginBottom: 0 }}>{msg}</div>}
      </div>

      <div className="tab-bar" role="tablist">
        <button className={`tab-item ${section === 'hardware' ? 'active' : ''}`} onClick={() => setSection('hardware')}>Hardware &amp; Tools</button>
        <button className={`tab-item ${section === 'compute' ? 'active' : ''}`} onClick={() => setSection('compute')}>Compute &amp; Workers</button>
        <button className={`tab-item ${section === 'discovery' ? 'active' : ''}`} onClick={() => setSection('discovery')}>External Discovery &amp; Models</button>
      </div>

      {section === 'hardware' && (
        <div>
          {hw && (
            <div className="grid-4 mb">
              <div className="kpi-card">
                <div className="kpi-lbl">CPU Threads</div>
                <div className="kpi-val">{hw.cpu_count}</div>
                <div className="kpi-sub">{hw.os}</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-lbl">Free / Total RAM</div>
                <div className="kpi-val">{Math.round(hw.free_ram_mb)} MB</div>
                <div className="kpi-sub">{Math.round(hw.total_ram_mb)} MB ({hw.used_ram_pct}% used)</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-lbl">D:\ Free Disk</div>
                <div className="kpi-val">{Number(hw.disk_d_free_gb || 0).toFixed(1)} GB</div>
                <div className="kpi-sub">C:\ free: {Number(hw.disk_c_free_gb || 0).toFixed(1)} GB</div>
              </div>
              <div className="kpi-card">
                <div className="kpi-lbl">GPU</div>
                <div className="kpi-val" style={{ fontSize: 16 }}>{hw.has_cuda ? 'CUDA GPU' : 'CPU / UHD'}</div>
                <div className="kpi-sub">{hw.gpu_summary || 'Integrated Graphics'}</div>
              </div>
            </div>
          )}

          <div className="grid-2 mb">
            <div className="card">
              <h3>Verified Rendering Executables</h3>
              {tools ? (
                <div style={{ display: 'grid', gap: 8 }}>
                  <div className="row" style={{ justifyContent: 'space-between' }}>
                    <strong>Blender</strong>
                    <span className={`badge ${tools.blender_installed ? 'ok' : 'danger'}`}>{tools.blender_installed ? tools.blender_version : 'Missing'}</span>
                  </div>
                  <div className="muted"><code>{tools.blender_path || tools.blender_error || 'Not found'}</code></div>
                  <div className="row" style={{ justifyContent: 'space-between' }}>
                    <strong>FFmpeg</strong>
                    <span className={`badge ${tools.ffmpeg_installed ? 'ok' : 'danger'}`}>{tools.ffmpeg_installed ? tools.ffmpeg_version : 'Missing'}</span>
                  </div>
                  <div className="muted"><code>{tools.ffmpeg_path || tools.ffmpeg_error || 'Not found'}</code></div>
                  <div className="row" style={{ justifyContent: 'space-between' }}>
                    <strong>FFprobe</strong>
                    <span className={`badge ${tools.ffprobe_installed ? 'ok' : 'danger'}`}>{tools.ffprobe_installed ? tools.ffprobe_version : 'Missing'}</span>
                  </div>
                  <div className="muted"><code>{tools.ffprobe_path || tools.ffprobe_error || 'Not found'}</code></div>
                </div>
              ) : <div className="muted">Checking executables...</div>}
            </div>

            <div className="card">
              <h3>Local Ollama Runtime</h3>
              {res?.ollama ? (
                <div>
                  <span className={`badge ${res.ollama.online ? 'ok' : 'warn'}`}>{res.ollama.online ? 'Ollama ONLINE' : 'Ollama Offline'}</span>
                  {res.ollama.error && <div className="muted mt">{res.ollama.error}</div>}
                  <div className="row mt" style={{ gap: 6 }}>
                    {(res.ollama.models || []).length > 0
                      ? res.ollama.models.map((m: string) => <span key={m} className="badge info">{m}</span>)
                      : <span className="muted">No active models reported while Ollama server is stopped.</span>}
                  </div>
                  <div className="muted mt">Recommended heavy concurrency: <strong>{res.recommended_concurrency ?? 1}</strong> (protects 16 GB RAM).</div>
                </div>
              ) : <div className="muted">Loading Ollama status...</div>}
            </div>
          </div>

          {toolReg?.tools && (
            <div className="card">
              <div className="row mb" style={{ justifyContent: 'space-between' }}>
                <h3 style={{ margin: 0 }}>Open-Source Tool Registry (CPU-First, ₹0)</h3>
                <div className="row">
                  <span className="badge ok">Operational: {toolReg.operational_count}</span>
                  <span className="badge info">Installed: {toolReg.installed_count}</span>
                  <span className="badge warn">Deferred: {toolReg.deferred_count}</span>
                </div>
              </div>
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Tool</th><th>Category</th><th>Agents</th><th>License / Req</th><th>Health</th><th>Actions</th></tr></thead>
                  <tbody>
                    {toolReg.tools.map((t: any) => (
                      <tr key={t.tool_id}>
                        <td><strong>{t.name}</strong><div className="muted" style={{ fontSize: 11 }}>{t.deferred_reason || t.purpose}</div></td>
                        <td className="muted">{t.category}</td>
                        <td className="muted">{(t.agent_access || []).join(', ') || '—'}</td>
                        <td className="muted">{t.license}<div style={{ fontSize: 11 }}>{t.hardware_req} · ~{t.ram_estimate_mb} MB</div></td>
                        <td><span className={`badge ${t.runtime_health === 'operational' ? 'ok' : (t.runtime_health === 'failed_test' ? 'danger' : (t.runtime_health === 'deferred' ? '' : 'warn'))}`}>{t.runtime_health}</span></td>
                        <td>
                          {t.installed ? (
                            <div className="row" style={{ gap: 4 }}>
                              <button className="btn sm" onClick={async () => {
                                setMsg(`Testing ${t.name}...`);
                                const out = await api.testTool(t.tool_id);
                                setMsg(out.ok ? `${t.name}: OPERATIONAL (${out.elapsed_ms} ms)` : `${t.name} FAILED: ${out.error}`);
                                await load(false);
                              }}>Test</button>
                              <input type="checkbox" checked={Boolean(t.enabled)} onChange={async (e) => {
                                await api.toggleTool(t.tool_id, e.target.checked);
                                await load(false);
                              }} />
                            </div>
                          ) : <span className="muted">—</span>}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      {section === 'compute' && (
        <div>
          {adaptive && (
            <div className="card mb" style={{ borderColor: adaptive.paused_for_safety ? 'rgba(245,158,11,0.5)' : 'rgba(16,185,129,0.4)' }}>
              <div className="row" style={{ justifyContent: 'space-between' }}>
                <h3 style={{ margin: 0 }}>Adaptive Compute Manager Decision</h3>
                <div className="row">
                  <span className="badge info">Demand: {adaptive.demand?.demand_class}</span>
                  <span className={`badge ${adaptive.execution_mode === 'local_cpu' || adaptive.execution_mode === 'free_cloud_compute' ? 'ok' : 'warn'}`}>Mode: {adaptive.execution_mode}</span>
                  <span className={`badge ${adaptive.cloud_auth_configured ? 'ok' : 'warn'}`}>{adaptive.cloud_auth_configured ? 'Cloud Auth Ready' : 'HF_TOKEN Missing'}</span>
                </div>
              </div>
              <p className="mt" style={{ marginBottom: 4 }}>{adaptive.user_message}</p>
              <div className="muted" style={{ fontSize: 11 }}>
                Pause &lt; {adaptive.thresholds?.pause_ram_mb} MB · Resume &gt; {adaptive.thresholds?.resume_ram_mb} MB · Min disk {adaptive.thresholds?.min_free_disk_gb} GB · Paid: <strong>{adaptive.paid_service_activated ? 'YES' : 'NO (₹0)'}</strong>
              </div>
            </div>
          )}

          {computeMatrix && (
            <div className="card mb">
              <div className="row mb" style={{ justifyContent: 'space-between' }}>
                <h3 style={{ margin: 0 }}>Hybrid Compute Matrix (₹{Number(computeMatrix.zero_budget_policy?.actual_cost_inr || 0).toFixed(2)} Spend)</h3>
                <div className="row">
                  <button className="btn sm" disabled={busy} onClick={async () => {
                    setBusy(true);
                    try {
                      const r = await api.resumeWaitingJobs();
                      setMsg(`Resumed ${r.resumed_count} waiting job(s) (${r.still_waiting_count} still waiting).`);
                      await load(true);
                    } catch (e: any) { setMsg(e?.message || 'Resume failed.'); } finally { setBusy(false); }
                  }}>Resume Waiting Jobs</button>
                  <button className="btn sm" disabled={busy} onClick={async () => {
                    setBusy(true);
                    try {
                      const b = await api.benchmarkHindiVoices({ try_gemini: true });
                      setMsg(`Hindi voice benchmark done — winner: ${b.winner_by_availability || 'none'} (${(b.results || []).length} tested).`);
                    } catch (e: any) { setMsg(e?.message || 'Voice benchmark failed.'); } finally { setBusy(false); }
                  }}>Benchmark Hindi Voices</button>
                  {onNavigate && <button className="btn sm ghost" onClick={() => onNavigate('scheduler')}>Full Queue →</button>}
                </div>
              </div>
              <div className="row mb">
                {Object.entries(computeMatrix.job_queue_summary || {}).map(([lbl, cnt]: [string, any]) => (
                  <span key={lbl} className={`badge ${lbl === 'COMPLETED' ? 'ok' : (lbl === 'FAILED' ? 'danger' : (lbl === 'RUNNING' ? 'info' : 'warn'))}`}>{lbl}: {cnt}</span>
                ))}
              </div>
              <div className="table-wrap">
                <table>
                  <thead><tr><th>External Provider</th><th>GPU / Limits</th><th>Card?</th><th>Cost</th><th>Status</th></tr></thead>
                  <tbody>
                    {(computeMatrix.external_compute_providers || []).map((p: any) => (
                      <tr key={p.id}>
                        <td><strong>{p.name}</strong><div className="muted" style={{ fontSize: 11 }}>{p.last_message || p.error || (p.configured ? 'Configured' : 'Not configured')}</div></td>
                        <td className="muted">{p.gpu_type}<div style={{ fontSize: 10.5 }}>{p.limits}</div></td>
                        <td>{p.card_required ? <span className="badge danger">Required</span> : <span className="badge ok">No</span>}</td>
                        <td><strong>₹{Number(p.cost_inr || 0).toFixed(0)}</strong></td>
                        <td><span className={`badge ${p.status === 'READY' ? 'ok' : (p.status === 'UNAVAILABLE' ? 'danger' : 'warn')}`}>{p.status}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {hybridBench && (
            <div className="card mb">
              <div className="row mb" style={{ justifyContent: 'space-between' }}>
                <h3 style={{ margin: 0 }}>Hybrid Animation Workloads &amp; Local Fit</h3>
                <div className="row">
                  <span className="badge ok">Cost: ₹{hybridBench.budget_policy?.actual_cost_inr ?? 0}</span>
                  {hybridBench.ffmpeg_encode_fps_est && <span className="badge ok">FFmpeg H.264: ~{hybridBench.ffmpeg_encode_fps_est} fps</span>}
                </div>
              </div>
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Workload</th><th>Local?</th><th>Quality Tier</th><th>Status</th><th>Notes</th></tr></thead>
                  <tbody>
                    {(hybridBench.workloads || []).map((w: any) => (
                      <tr key={w.workload}>
                        <td><strong>{w.label}</strong></td>
                        <td>{w.runs_locally ? <span className="badge ok">Yes</span> : <span className="badge warn">Cloud</span>}</td>
                        <td className="muted">{w.quality_tier}</td>
                        <td><span className={`badge ${w.status === 'local_ready' ? 'ok' : (w.status === 'gpu_unavailable' ? 'danger' : 'warn')}`}>{w.status === 'local_ready' ? 'Ready' : (w.status === 'gpu_unavailable' ? 'GPU unavailable' : 'Auth required')}</span></td>
                        <td className="muted">{w.notes}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {ownerCtrl && (
            <div className="card">
              <div className="row mb" style={{ justifyContent: 'space-between' }}>
                <h3 style={{ margin: 0 }}>Owner Control &amp; Independent Review Agent</h3>
                <div className="row">
                  <span className={`badge ${ownerCtrl.workers?.local_worker_online ? 'ok' : 'warn'}`}>Local: {ownerCtrl.workers?.local_worker_online ? 'ONLINE' : 'OFFLINE'}</span>
                  <span className={`badge ${ownerCtrl.workers?.cloud_or_external_online ? 'ok' : 'warn'}`}>Cloud: {ownerCtrl.workers?.cloud_or_external_online ? 'ONLINE' : 'STANDBY'}</span>
                </div>
              </div>
              <div className="grid-4 mb">
                <div className="kpi-card"><div className="kpi-lbl">Running Agents</div><div className="kpi-val">{ownerCtrl.counts?.running_autonomous_agents ?? 0}</div></div>
                <div className="kpi-card"><div className="kpi-lbl">Passed</div><div className="kpi-val">{ownerCtrl.counts?.tasks_auto_approved_passed ?? 0}</div></div>
                <div className="kpi-card"><div className="kpi-lbl">Rejected / Escalated</div><div className="kpi-val">{(ownerCtrl.counts?.tasks_rejected_by_review ?? 0) + (ownerCtrl.counts?.tasks_escalated_for_correction ?? 0)}</div></div>
                <div className="kpi-card"><div className="kpi-lbl">Owner Approval</div><div className="kpi-val">{ownerCtrl.counts?.tasks_requiring_owner_approval ?? 0}</div></div>
              </div>
              {(ownerCtrl.workers?.cloud_hosting_matrix || []).length > 0 && (
                <div className="table-wrap">
                  <table>
                    <thead><tr><th>Cloud Layer</th><th>Free Provider</th><th>Card?</th><th>Limits</th><th>Verdict</th></tr></thead>
                    <tbody>
                      {ownerCtrl.workers.cloud_hosting_matrix.map((h: any, idx: number) => (
                        <tr key={idx}>
                          <td className="muted">{h.layer}</td>
                          <td><strong>{h.provider}</strong></td>
                          <td>{h.card_required ? <span className="badge danger">Required</span> : <span className="badge ok">No</span>}</td>
                          <td className="muted">{h.limits}</td>
                          <td><span className={`badge ${h.card_required ? 'danger' : 'ok'}`}>{h.verdict}</span></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {section === 'discovery' && (
        <div>
          <div className="card mb">
            <div className="row mb" style={{ justifyContent: 'space-between' }}>
              <h3 style={{ margin: 0 }}>External AI Discovery &amp; Reference Blueprint Studio</h3>
              <button className="btn sm primary" disabled={busy} onClick={async () => {
                setBusy(true);
                try {
                  const d = await api.discoverExternalResources();
                  setExtDisc(d);
                  setMsg(`Discovered ${d.total_discovered} live external resources across GitHub & HF Spaces (${d.inserted} new, ${d.updated} updated).`);
                } catch (e: any) { setMsg(e?.message || 'Discovery failed.'); } finally { setBusy(false); }
              }}>Discover External AI (GitHub + HF)</button>
            </div>
            {extDisc?.by_bucket && (
              <div className="row mb">
                {Object.entries(extDisc.by_bucket).map(([b, c]: [string, any]) => (
                  <span key={b} className={`badge ${b === 'FREE_AND_USABLE_NOW' ? 'ok' : (b === 'REQUIRES_PAID_API' ? 'danger' : 'info')}`}>{b}: {c}</span>
                ))}
              </div>
            )}
            <div className="row">
              <input className="input" style={{ flex: 1, minWidth: 240 }} placeholder="Paste YouTube / Reel URL or local MP4 path for Reference Blueprint..." value={refUrl} onChange={(e) => setRefUrl(e.target.value)} />
              <select className="select" style={{ width: 'auto' }} value={refStyle} onChange={(e) => setRefStyle(e.target.value)}>
                <option value="photorealistic">Photorealistic</option>
                <option value="3d">3D Animation</option>
                <option value="2d">2D / Anime</option>
                <option value="claymation">Claymation</option>
              </select>
              <button className="btn sm" disabled={busy || !refUrl.trim()} onClick={async () => {
                setBusy(true);
                try {
                  const q = refUrl.trim();
                  const isUrl = q.startsWith('http://') || q.startsWith('https://');
                  const out = isUrl
                    ? await api.analyzeReferenceUrl({ url: q, reference_style: refStyle })
                    : await api.analyzeReferenceUpload({ file_path: q, reference_style: refStyle });
                  setRefResult(out);
                  setMsg(out.ok ? 'Reference analyzed & 15-point original blueprint generated.' : (out.analysis?.error || 'Reference unavailable.'));
                } catch (e: any) { setMsg(e?.message || 'Reference analysis failed.'); } finally { setBusy(false); }
              }}>Analyze Reference</button>
            </div>
            {refResult?.blueprint?.engine_matching && (
              <div className="mt" style={{ borderTop: '1px solid var(--border)', paddingTop: 8 }}>
                <div className="row">
                  <span className="badge ok">Visual: {refResult.blueprint.engine_matching.selected_visual_engine?.name || 'Queued'}</span>
                  <span className="badge info">Voice: {refResult.blueprint.engine_matching.selected_voice_engine?.name || 'Queued'}</span>
                </div>
                <div className="muted mt" style={{ fontSize: 11 }}>{refResult.blueprint.originality_policy}</div>
              </div>
            )}
          </div>

          {hybridStatus?.resources && (
            <div className="card mb">
              <div className="row mb" style={{ justifyContent: 'space-between' }}>
                <h3 style={{ margin: 0 }}>Free Cloud GPU &amp; Character Resources</h3>
                <button className="btn sm" disabled={busy} onClick={() => load(true)}>Probe Live Cloud Status</button>
              </div>
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Resource</th><th>GPU / Limits</th><th>Auto?</th><th>License</th><th>Status</th></tr></thead>
                  <tbody>
                    {hybridStatus.resources.map((c: any) => (
                      <tr key={c.id}>
                        <td><strong>{c.name}</strong><div className="muted" style={{ fontSize: 11 }}>{c.notes}</div></td>
                        <td className="muted">{c.gpu}<div style={{ fontSize: 10.5 }}>{c.session_limits}</div></td>
                        <td>{c.unattended_automation ? <span className="badge ok">Yes</span> : <span className="badge warn">Manual</span>}</td>
                        <td className="muted">{c.license}</td>
                        <td><span className={`badge ${c.status === 'free_cloud_available' ? 'ok' : (c.status === 'resource_temporarily_exhausted' ? 'danger' : 'warn')}`}>{c.status_label}</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {filmModels?.models && (
            <div className="card">
              <div className="row mb" style={{ justifyContent: 'space-between' }}>
                <h3 style={{ margin: 0 }}>2026 Filmmaking Model Registry ({filmModels.models.length} Evaluated)</h3>
                <span className="badge ok">Researched: {filmModels.research_date}</span>
              </div>
              <div className="table-wrap">
                <table>
                  <thead><tr><th>Model</th><th>Domain</th><th>Size / VRAM</th><th>License</th><th>Laptop Fit</th><th>Status</th></tr></thead>
                  <tbody>
                    {filmModels.models.map((m: any) => (
                      <tr key={m.key}>
                        <td><strong>{m.name}</strong><div className="muted" style={{ fontSize: 11 }}>{m.notes}</div></td>
                        <td className="muted">{m.domain}</td>
                        <td className="muted">{m.model_size_gb} GB / {m.vram_required_gb} GB</td>
                        <td className="muted">{m.license}</td>
                        <td><span className={`badge ${m.laptop_fit === 'LOCAL_CPU_OK' ? 'ok' : (m.laptop_fit === 'HIGH_VRAM_ENTERPRISE_ONLY' ? 'danger' : 'warn')}`}>{m.laptop_fit}</span></td>
                        <td className="muted">{m.readiness}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export function SettingsView({ overview, onRefresh }: { overview: OverviewData | null; onRefresh: () => void }) {
  const ws: any = overview?.workspace;
  const [name, setName] = useState(ws?.name || 'Creator AI Factory');
  const [lang, setLang] = useState(ws?.default_language || 'hi');
  const [dailyLimit, setDailyLimit] = useState<number>(ws?.daily_publish_limit || 2);
  const [autoProd, setAutoProd] = useState<boolean>(ws?.autonomous_production_enabled ?? true);
  const [autoPub, setAutoPub] = useState<boolean>(ws?.auto_publish_enabled ?? false);
  const [allowPublicAuto, setAllowPublicAuto] = useState<boolean>(ws?.autonomous_public_publish_authorized ?? false);
  const [privacy, setPrivacy] = useState<string>(ws?.default_publish_privacy || 'private');
  const [msg, setMsg] = useState('');

  useEffect(() => {
    if (!ws) return;
    setName(ws.name || 'Creator AI Factory');
    setLang(ws.default_language || 'hi');
    setDailyLimit(ws.daily_publish_limit || 2);
    setAutoProd(ws.autonomous_production_enabled ?? true);
    setAutoPub(ws.auto_publish_enabled ?? false);
    setAllowPublicAuto(ws.autonomous_public_publish_authorized ?? false);
    setPrivacy(ws.default_publish_privacy || 'private');
  }, [ws?.id]);

  const save = async () => {
    setMsg('');
    try {
      await api.updateWorkspace({
        name,
        default_language: lang,
        daily_publish_limit: dailyLimit,
        autonomous_production_enabled: autoProd,
        auto_publish_enabled: autoPub,
        autonomous_public_publish_authorized: autoPub ? allowPublicAuto : false,
        default_publish_privacy: privacy,
      });
      setMsg('Workspace settings saved.');
      onRefresh();
    } catch (e: any) {
      setMsg(e?.message || 'Failed to save settings.');
    }
  };

  return (
    <div className="grid-2">
      <div className="card">
        <h3>Workspace &amp; Publishing Settings</h3>
        <div className="grid-2 mt">
          <label className="field">Workspace Name
            <input className="input" value={name} onChange={(e) => setName(e.target.value)} />
          </label>
          <label className="field">Default Language
            <select className="select" value={lang} onChange={(e) => setLang(e.target.value)}>
              <option value="en">English (en)</option>
              <option value="hi">Hindi (hi)</option>
              <option value="kn">Kannada (kn)</option>
            </select>
          </label>
          <label className="field">Default Upload Privacy
            <select className="select" value={privacy} onChange={(e) => setPrivacy(e.target.value)}>
              <option value="private">Private (Recommended First)</option>
              <option value="unlisted">Unlisted</option>
              <option value="public">Public (Explicit Owner Authorization)</option>
            </select>
          </label>
          <label className="field">Daily Publish Limit
            <input className="input" type="number" min={1} max={10} value={dailyLimit} onChange={(e) => setDailyLimit(Number(e.target.value))} />
          </label>
        </div>
        <div className="row mt" style={{ gap: 14 }}>
          <label className="row" style={{ cursor: 'pointer', fontSize: 12.5 }}>
            <input type="checkbox" checked={autoProd} onChange={(e) => setAutoProd(e.target.checked)} /> Autonomous Production
          </label>
          <label className="row" style={{ cursor: 'pointer', fontSize: 12.5 }}>
            <input type="checkbox" checked={autoPub} onChange={(e) => { setAutoPub(e.target.checked); if (!e.target.checked) setAllowPublicAuto(false); }} /> Auto-Publish (Private-First)
          </label>
          <label className="row" style={{ cursor: autoPub ? 'pointer' : 'not-allowed', fontSize: 12.5, opacity: autoPub ? 1 : 0.55 }}>
            <input type="checkbox" checked={allowPublicAuto} disabled={!autoPub} onChange={(e) => setAllowPublicAuto(e.target.checked)} /> Authorize Autonomous PUBLIC Publish
          </label>
        </div>
        <button className="btn primary mt" onClick={save}>Save Settings</button>
        {msg && <div className="alert ok mt">{msg}</div>}
      </div>

      <div className="card">
        <h3><ShieldCheck size={15} style={{ verticalAlign: -2 }} /> Strict ₹0 Policy Guardrails</h3>
        <div className="alert ok mt">
          <strong>Zero-Budget Mode:</strong> {overview?.zero_budget_mode ? 'ENFORCED (₹0)' : 'Check .env'}
        </div>
        <ul className="muted" style={{ lineHeight: 1.75, paddingLeft: 18, margin: '8px 0 0' }}>
          <li>Paid APIs, billing activation, and paid fallbacks are hard-disabled at runtime.</li>
          <li>Genuine singing is required for Kids Songs &amp; Music videos (spoken TTS is blocked).</li>
          <li>Primary YouTube channel mode keeps one connected channel organized into 3 playlist sections.</li>
          <li>Secrets remain strictly inside backend <code>.env</code> / Fernet store and are never sent to the browser.</li>
        </ul>
        <div className="row mt" style={{ borderTop: '1px solid var(--border)', paddingTop: 10 }}>
          <span className="badge info">Python 3.12 · FastAPI · LangGraph</span>
          <span className="badge ok">SQLite WAL · D:\ Only</span>
        </div>
      </div>
    </div>
  );
}
