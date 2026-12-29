import { useCallback, useEffect, useState } from 'react';
import { HardDrive, RefreshCw, ShieldCheck, Trash2 } from 'lucide-react';
import { api } from '../api';
import type { OverviewData } from '../types';

export function ResourceManagerView() {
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
      <div className="card mb">
        <div className="row" style={{ justifyContent: 'space-between' }}>
          <h3><HardDrive size={15} style={{ verticalAlign: -2 }} /> Local Hardware &amp; Media Tool Resources</h3>
          <div className="row">
            <button className="btn sm" disabled={busy} onClick={cleanup}><Trash2 size={13} /> Clean Temp Files</button>
            <button className="btn sm primary" disabled={busy} onClick={() => load(true)}><RefreshCw size={13} /> Recheck Tools</button>
          </div>
        </div>
        {msg && <div className="alert ok mt">{msg}</div>}
        {hw && (
          <div className="grid-4 mt">
            <div className="card" style={{ background: 'var(--surface-2)' }}>
              <div className="kpi-lbl">CPU Threads</div>
              <div className="kpi-val">{hw.cpu_count}</div>
              <div className="muted">{hw.os}</div>
            </div>
            <div className="card" style={{ background: 'var(--surface-2)' }}>
              <div className="kpi-lbl">Free / Total RAM</div>
              <div className="kpi-val">{Math.round(hw.free_ram_mb)} MB</div>
              <div className="muted">{Math.round(hw.total_ram_mb)} MB total ({hw.used_ram_pct}% used)</div>
            </div>
            <div className="card" style={{ background: 'var(--surface-2)' }}>
              <div className="kpi-lbl">D:\ Free Disk</div>
              <div className="kpi-val">{Number(hw.disk_d_free_gb || 0).toFixed(1)} GB</div>
              <div className="muted">C:\ free: {Number(hw.disk_c_free_gb || 0).toFixed(1)} GB</div>
            </div>
            <div className="card" style={{ background: 'var(--surface-2)' }}>
              <div className="kpi-lbl">GPU / Acceleration</div>
              <div className="kpi-val" style={{ fontSize: 16 }}>{hw.has_cuda ? 'CUDA GPU' : 'CPU / UHD'}</div>
              <div className="muted">{hw.gpu_summary || 'Integrated Graphics'}</div>
            </div>
          </div>
        )}
      </div>

      <div className="grid-2">
        <div className="card">
          <h3>Verified Rendering Executables</h3>
          {tools ? (
            <div style={{ display: 'grid', gap: 10 }}>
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
              <div className="muted mt" style={{ fontSize: 12 }}>
                Recommended heavy concurrency: <strong>{res.recommended_concurrency ?? 1}</strong> (protects 16 GB RAM from OOM).
              </div>
            </div>
          ) : <div className="muted">Loading Ollama status...</div>}
        </div>
      </div>

      {res?.jobs_summary && (
        <div className="grid-2 mt">
          <div className="card">
            <h3>Active, Queued &amp; Blocked Jobs</h3>
            <div className="row" style={{ gap: 8, marginBottom: 8 }}>
              <span className="badge info">Active: {res.jobs_summary.active?.length || 0}</span>
              <span className="badge warn">Queued: {res.jobs_summary.queued?.length || 0}</span>
              <span className="badge danger">Blocked/Failed: {res.jobs_summary.blocked?.length || 0}</span>
            </div>
            {(res.jobs_summary.blocked || []).length > 0 ? (
              <div style={{ display: 'grid', gap: 6 }}>
                {res.jobs_summary.blocked.slice(0, 6).map((j: any) => (
                  <div key={j.id} className="muted" style={{ fontSize: 12, borderLeft: '2px solid #f59e0b', paddingLeft: 8 }}>
                    <strong>{j.type}</strong> ({j.status}): {j.reason}
                  </div>
                ))}
              </div>
            ) : <div className="muted">No blocked or waiting jobs right now.</div>}
          </div>

          <div className="card">
            <h3>Free Cloud GPU &amp; API Quota Health</h3>
            <div style={{ display: 'grid', gap: 6 }}>
              {(res.cloud_gpu || []).map((c: any) => (
                <div key={c.id} className="row" style={{ justifyContent: 'space-between', fontSize: 12.5 }}>
                  <span>{c.name}</span>
                  <span className={`badge ${c.status === 'available' ? 'ok' : (c.status === 'configured' ? 'info' : 'warn')}`}>{c.status}</span>
                </div>
              ))}
            </div>
            {(res.quota_usage || []).length > 0 && (
              <div className="muted mt" style={{ fontSize: 12 }}>
                Tracked API quotas today: {res.quota_usage.slice(0, 4).map((q: any) => `${q.provider_id} (${q.request_count} req)`).join(' · ')}
              </div>
            )}
          </div>
        </div>
      )}
      {adaptive && (
        <div className="card mt" style={{ borderColor: adaptive.paused_for_safety ? '#f59e0b' : '#22c55e' }}>
          <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
            <h3 style={{ margin: 0 }}>Adaptive Compute Manager Decision (Pre-Flight Protection)</h3>
            <div className="row" style={{ gap: 6 }}>
              <span className="badge info">Demand: {adaptive.demand?.demand_class}</span>
              <span className={`badge ${adaptive.execution_mode === 'local_cpu' || adaptive.execution_mode === 'free_cloud_compute' ? 'ok' : 'warn'}`}>Mode: {adaptive.execution_mode}</span>
              <span className={`badge ${adaptive.cloud_auth_configured ? 'ok' : 'warn'}`}>{adaptive.cloud_auth_configured ? 'Cloud Auth Ready' : 'HF_TOKEN Missing'}</span>
            </div>
          </div>
          <p className="mt" style={{ marginBottom: 4, fontSize: 12.5 }}>{adaptive.user_message}</p>
          <div className="muted" style={{ fontSize: 11.5 }}>
            Hysteresis Thresholds: pause &lt; {adaptive.thresholds?.pause_ram_mb} MB · resume &gt; {adaptive.thresholds?.resume_ram_mb} MB · min disk {adaptive.thresholds?.min_free_disk_gb} GB ·
            Switching Reason: <code>{adaptive.switch_reason}</code> · Paid Activated: <strong>{adaptive.paid_service_activated ? 'YES' : 'NO (₹0)'}</strong>
          </div>
        </div>
      )}
      {hybridBench && (
        <div className="card mt">
          <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
            <h3>Autonomous Hybrid Animation Workloads &amp; ₹0 Budget</h3>
            <div className="row" style={{ gap: 6 }}>
              <span className="badge ok">Actual Cost: ₹{hybridBench.budget_policy?.actual_cost_inr ?? 0}</span>
              <span className="badge info">Paid Blocked: {hybridBench.budget_policy?.blocked_provider_count ?? 0}</span>
              {hybridBench.ffmpeg_encode_fps_est && <span className="badge ok">FFmpeg H.264: ~{hybridBench.ffmpeg_encode_fps_est} fps</span>}
            </div>
          </div>
          <div className="table-wrap mt">
            <table>
              <thead><tr><th>Workload</th><th>Local?</th><th>Quality Tier</th><th>Status</th><th>Notes</th></tr></thead>
              <tbody>
                {(hybridBench.workloads || []).map((w: any) => (
                  <tr key={w.workload}>
                    <td><strong>{w.label}</strong></td>
                    <td>{w.runs_locally ? <span className="badge ok">Yes</span> : <span className="badge warn">Cloud</span>}</td>
                    <td className="muted" style={{ fontSize: 11.5 }}>{w.quality_tier}</td>
                    <td>
                      <span className={`badge ${w.status === 'local_ready' ? 'ok' : (w.status === 'gpu_unavailable' ? 'danger' : 'warn')}`}>
                        {w.status === 'local_ready' ? 'Local resource ready' : (w.status === 'gpu_unavailable' ? 'GPU unavailable' : 'Authentication required')}
                      </span>
                    </td>
                    <td className="muted" style={{ fontSize: 11.5 }}>{w.notes}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {hybridStatus?.resources && (
        <div className="card mt">
          <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
            <h3>Free Cloud GPU, Inference &amp; Human-Character Resources</h3>
            <button className="btn sm" disabled={busy} onClick={() => load(true)}>Probe Live Cloud Status</button>
          </div>
          <div className="table-wrap mt">
            <table>
              <thead><tr><th>Resource</th><th>GPU / Limits</th><th>Auto?</th><th>License</th><th>Status</th></tr></thead>
              <tbody>
                {hybridStatus.resources.map((c: any) => (
                  <tr key={c.id}>
                    <td><strong>{c.name}</strong><div className="muted" style={{ fontSize: 11 }}>{c.notes}</div></td>
                    <td className="muted" style={{ fontSize: 11.5 }}>{c.gpu}<div style={{ fontSize: 10.5 }}>{c.session_limits}</div></td>
                    <td>{c.unattended_automation ? <span className="badge ok">Yes</span> : <span className="badge warn">Manual</span>}</td>
                    <td className="muted" style={{ fontSize: 11 }}>{c.license}</td>
                    <td>
                      <span className={`badge ${c.status === 'free_cloud_available' ? 'ok' : (c.status === 'resource_temporarily_exhausted' ? 'danger' : 'warn')}`}>
                        {c.status_label}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {ownerCtrl && (
        <div className="card mt" style={{ border: '1px solid rgba(56,189,248,0.3)' }}>
          <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
            <h3>Owner Control Centre &amp; Independent Review Agent</h3>
            <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
              <span className={`badge ${ownerCtrl.workers?.local_worker_online ? 'ok' : 'warn'}`}>
                Local Worker: {ownerCtrl.workers?.local_worker_online ? 'ONLINE' : 'OFFLINE'}
              </span>
              <span className={`badge ${ownerCtrl.workers?.cloud_or_external_online ? 'ok' : 'warn'}`}>
                Cloud/External: {ownerCtrl.workers?.cloud_or_external_online ? 'ONLINE' : 'STANDBY'}
              </span>
            </div>
          </div>
          <div className="grid-4 mt">
            <div className="card" style={{ background: 'var(--surface-2)' }}><div className="kpi-lbl">Running Agents</div><div className="kpi-val">{ownerCtrl.counts?.running_autonomous_agents ?? 0}</div></div>
            <div className="card" style={{ background: 'var(--surface-2)' }}><div className="kpi-lbl">Auto-Approved / Passed</div><div className="kpi-val">{ownerCtrl.counts?.tasks_auto_approved_passed ?? 0}</div></div>
            <div className="card" style={{ background: 'var(--surface-2)' }}><div className="kpi-lbl">Rejected / Escalated</div><div className="kpi-val">{(ownerCtrl.counts?.tasks_rejected_by_review ?? 0) + (ownerCtrl.counts?.tasks_escalated_for_correction ?? 0)}</div></div>
            <div className="card" style={{ background: 'var(--surface-2)' }}><div className="kpi-lbl">Needs Owner Approval</div><div className="kpi-val">{ownerCtrl.counts?.tasks_requiring_owner_approval ?? 0}</div></div>
          </div>
          {(ownerCtrl.workers?.cloud_hosting_matrix || []).length > 0 && (
            <div className="table-wrap mt">
              <table>
                <thead><tr><th>Cloud Layer</th><th>Free Provider</th><th>Card?</th><th>Limits / Sleep</th><th>Verdict</th></tr></thead>
                <tbody>
                  {ownerCtrl.workers.cloud_hosting_matrix.map((h: any, idx: number) => (
                    <tr key={idx}>
                      <td className="muted" style={{ fontSize: 11 }}>{h.layer}</td>
                      <td><strong>{h.provider}</strong></td>
                      <td>{h.card_required ? <span className="badge danger">Required</span> : <span className="badge ok">No</span>}</td>
                      <td className="muted" style={{ fontSize: 11 }}>{h.limits}</td>
                      <td><span className={`badge ${h.card_required ? 'danger' : 'ok'}`}>{h.verdict}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {(ownerCtrl.recent_reviews || []).length > 0 && (
            <div className="mt" style={{ fontSize: 12 }}>
              <strong>Recent Independent Reviews:</strong>{' '}
              {ownerCtrl.recent_reviews.slice(0, 5).map((r: any) => (
                <span key={r.id} className={`badge ${r.verdict === 'PASS' ? 'ok' : 'danger'}`} style={{ marginLeft: 6 }}>
                  {r.task_kind}:{r.verdict}
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      {computeMatrix && (
        <div className="card mt">
          <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
            <h3>Hybrid Compute Matrix &amp; Job Queue (₹{Number(computeMatrix.zero_budget_policy?.actual_cost_inr || 0).toFixed(2)} Actual Spend)</h3>
            <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
              <button className="btn sm" disabled={busy} onClick={async () => {
                setBusy(true);
                try {
                  const r = await api.resumeWaitingJobs();
                  setMsg(`Resumed ${r.resumed_count} waiting job(s) (${r.still_waiting_count} still waiting for free GPU).`);
                  await load(true);
                } catch (e: any) { setMsg(e?.message || 'Resume failed.'); } finally { setBusy(false); }
              }}>Resume Eligible Jobs</button>
              <button className="btn sm" disabled={busy} onClick={async () => {
                setBusy(true);
                try {
                  const b = await api.benchmarkHindiVoices({ try_gemini: true });
                  setMsg(`Hindi voice benchmark done — winner: ${b.winner_by_availability || 'none'} (${(b.results || []).length} tested).`);
                } catch (e: any) { setMsg(e?.message || 'Voice benchmark failed.'); } finally { setBusy(false); }
              }}>Benchmark Hindi Voices</button>
            </div>
          </div>
          <div className="row mt" style={{ gap: 6, flexWrap: 'wrap' }}>
            {Object.entries(computeMatrix.job_queue_summary || {}).map(([lbl, cnt]: [string, any]) => (
              <span key={lbl} className={`badge ${lbl === 'COMPLETED' ? 'ok' : (lbl === 'FAILED' ? 'danger' : (lbl === 'RUNNING' ? 'info' : 'warn'))}`}>
                {lbl}: {cnt}
              </span>
            ))}
          </div>
          <div className="table-wrap mt">
            <table>
              <thead><tr><th>External Provider</th><th>GPU / Limits</th><th>Card?</th><th>Cost</th><th>Status</th></tr></thead>
              <tbody>
                {(computeMatrix.external_compute_providers || []).map((p: any) => (
                  <tr key={p.id}>
                    <td><strong>{p.name}</strong><div className="muted" style={{ fontSize: 11 }}>{p.last_message || p.error || (p.configured ? 'Configured' : 'Not configured')}</div></td>
                    <td className="muted" style={{ fontSize: 11.5 }}>{p.gpu_type}<div style={{ fontSize: 10.5 }}>{p.limits}</div></td>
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

      {filmModels?.models && (
        <div className="card mt" style={{ border: '1px solid rgba(52,211,153,0.3)' }}>
          <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
            <h3>AI Resource Center &amp; Reference Studio (Internet-Connected, ₹0)</h3>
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
            <div className="row mt" style={{ gap: 6, flexWrap: 'wrap' }}>
              {Object.entries(extDisc.by_bucket).map(([b, c]: [string, any]) => (
                <span key={b} className={`badge ${b === 'FREE_AND_USABLE_NOW' ? 'ok' : (b === 'REQUIRES_PAID_API' ? 'danger' : 'info')}`}>
                  {b}: {c}
                </span>
              ))}
            </div>
          )}
          <div className="row mt" style={{ gap: 8, flexWrap: 'wrap' }}>
            <input
              className="input"
              style={{ flex: 1, minWidth: 240 }}
              placeholder="Paste YouTube / Instagram Reel URL or local MP4 path for Reference Blueprint..."
              value={refUrl}
              onChange={(e) => setRefUrl(e.target.value)}
            />
            <select className="select" value={refStyle} onChange={(e) => setRefStyle(e.target.value)}>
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
            <div className="mt" style={{ fontSize: 12, borderTop: '1px solid var(--border)', paddingTop: 8 }}>
              <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
                <span className="badge ok">Visual Engine: {refResult.blueprint.engine_matching.selected_visual_engine?.name || 'Queued'}</span>
                <span className="badge info">Voice Engine: {refResult.blueprint.engine_matching.selected_voice_engine?.name || 'Queued'}</span>
              </div>
              <div className="muted mt" style={{ fontSize: 11 }}>{refResult.blueprint.originality_policy}</div>
            </div>
          )}
        </div>
      )}

      {filmModels?.models && (
        <div className="card mt">
          <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
            <h3>2026 Filmmaking Model Registry ({filmModels.models.length} Evaluated · i5-8350U / 16GB / UHD 620)</h3>
            <span className="badge ok">Researched: {filmModels.research_date}</span>
          </div>
          <div className="table-wrap mt">
            <table>
              <thead><tr><th>Model</th><th>Domain</th><th>Size / VRAM</th><th>License</th><th>Laptop Fit</th><th>Status</th></tr></thead>
              <tbody>
                {filmModels.models.map((m: any) => (
                  <tr key={m.key}>
                    <td><strong>{m.name}</strong><div className="muted" style={{ fontSize: 11 }}>{m.notes}</div></td>
                    <td className="muted" style={{ fontSize: 11 }}>{m.domain}</td>
                    <td className="muted" style={{ fontSize: 11.5 }}>{m.model_size_gb} GB / {m.vram_required_gb} GB VRAM</td>
                    <td className="muted" style={{ fontSize: 11 }}>{m.license}</td>
                    <td><span className={`badge ${m.laptop_fit === 'LOCAL_CPU_OK' ? 'ok' : (m.laptop_fit === 'HIGH_VRAM_ENTERPRISE_ONLY' ? 'danger' : 'warn')}`}>{m.laptop_fit}</span></td>
                    <td className="muted" style={{ fontSize: 11 }}>{m.readiness}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {toolReg?.tools && (
        <div className="card mt">
          <div className="row" style={{ justifyContent: 'space-between' }}>
            <h3>Open-Source Tool Registry (CPU-First, ₹0)</h3>
            <div className="row" style={{ gap: 6 }}>
              <span className="badge ok">Operational: {toolReg.operational_count}</span>
              <span className="badge info">Installed: {toolReg.installed_count}</span>
              <span className="badge warn">Deferred: {toolReg.deferred_count}</span>
            </div>
          </div>
          <div className="table-wrap mt">
            <table>
              <thead><tr><th>Tool</th><th>Category</th><th>Agents</th><th>License / Hardware</th><th>Health</th><th>Actions</th></tr></thead>
              <tbody>
                {toolReg.tools.map((t: any) => (
                  <tr key={t.tool_id}>
                    <td><strong>{t.name}</strong><div className="muted">{t.deferred_reason || t.purpose}</div></td>
                    <td className="muted">{t.category}</td>
                    <td className="muted">{(t.agent_access || []).join(', ') || '—'}</td>
                    <td className="muted">{t.license}<div style={{ fontSize: 11 }}>{t.hardware_req} · ~{t.ram_estimate_mb} MB RAM</div></td>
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
  );
}

export function SettingsView({ overview, onRefresh }: { overview: OverviewData | null; onRefresh: () => void }) {
  const ws: any = overview?.workspace;
  const [name, setName] = useState(ws?.name || 'Creator AI Factory');
  const [lang, setLang] = useState(ws?.default_language || 'hi');
  const [dailyLimit, setDailyLimit] = useState<number>(ws?.daily_publish_limit || 2);
  const [autoProd, setAutoProd] = useState<boolean>(ws?.autonomous_production_enabled ?? true);
  const [autoPub, setAutoPub] = useState<boolean>(ws?.auto_publish_enabled ?? false);
  const [privacy, setPrivacy] = useState<string>(ws?.default_publish_privacy || 'private');
  const [msg, setMsg] = useState('');

  useEffect(() => {
    if (!ws) return;
    setName(ws.name || 'Creator AI Factory');
    setLang(ws.default_language || 'hi');
    setDailyLimit(ws.daily_publish_limit || 2);
    setAutoProd(ws.autonomous_production_enabled ?? true);
    setAutoPub(ws.auto_publish_enabled ?? false);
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
        <div className="row mt" style={{ gap: 16 }}>
          <label className="row" style={{ cursor: 'pointer', fontSize: 13 }}>
            <input type="checkbox" checked={autoProd} onChange={(e) => setAutoProd(e.target.checked)} /> Autonomous Production
          </label>
          <label className="row" style={{ cursor: 'pointer', fontSize: 13 }}>
            <input type="checkbox" checked={autoPub} onChange={(e) => setAutoPub(e.target.checked)} /> Auto-Publish Approved Videos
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
        <ul className="muted" style={{ lineHeight: 1.8, paddingLeft: 18 }}>
          <li>Paid APIs, billing activation, and paid fallbacks are hard-disabled at runtime.</li>
          <li>Genuine singing is required for Kids Songs &amp; Music videos (spoken TTS is blocked).</li>
          <li>Primary YouTube channel mode keeps one connected channel organized into 3 playlist sections.</li>
          <li>Secrets remain strictly inside backend <code>.env</code> and are never sent to the browser.</li>
        </ul>
      </div>
    </div>
  );
}
