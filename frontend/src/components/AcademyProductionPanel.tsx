import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Code2,
  Cpu,
  Database,
  Film,
  Layers,
  RefreshCw,
  ShieldCheck,
} from 'lucide-react';
import { api } from '../api';

const TAG_COLORS: Record<string, string> = {
  IMPLEMENTED_IN_CAIF: 'ok',
  OBSERVED_IN_CAIF: 'info',
  INDEPENDENT_EXAMPLE: 'warn',
  PROPOSED_IMPROVEMENT: 'danger',
};

const TAG_LABELS: Record<string, string> = {
  IMPLEMENTED_IN_CAIF: 'Implemented in CAIF',
  OBSERVED_IN_CAIF: 'Observed in CAIF',
  INDEPENDENT_EXAMPLE: 'Independent Example',
  PROPOSED_IMPROVEMENT: 'Proposed Improvement',
};

function statusBadge(st: string) {
  if (st === 'completed' || st === 'passed') return 'ok';
  if (st === 'failed' || st === 'error') return 'danger';
  if (st === 'waiting_for_provider' || st === 'waiting_for_quota' || st === 'waiting') return 'warn';
  if (st === 'running' || st === 'pending') return 'info';
  return '';
}

export function LiveProductionExperiencePanel({
  initialJobId = '',
  onOpenWorkbench,
}: {
  initialJobId?: string;
  onOpenWorkbench?: (jobId: string) => void;
}) {
  const [statusFilter, setStatusFilter] = useState('');
  const [listData, setListData] = useState<any>(null);
  const [selectedId, setSelectedId] = useState(initialJobId);
  const [detail, setDetail] = useState<any>(null);
  const [activeStageKey, setActiveStageKey] = useState('');
  const [loadingList, setLoadingList] = useState(false);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [err, setErr] = useState('');

  const loadList = useCallback(async () => {
    setLoadingList(true);
    setErr('');
    try {
      const res = await api.academyProductionObservations(statusFilter, 40);
      setListData(res);
      if (!selectedId && res.observations?.length > 0) {
        const preferred =
          res.observations.find((o: any) => o.job_type === 'full_production' && o.status === 'completed') ||
          res.observations[0];
        setSelectedId(preferred.job_id);
      }
    } catch (e: any) {
      setErr(e?.message || 'Failed loading production observations.');
    } finally {
      setLoadingList(false);
    }
  }, [statusFilter, selectedId]);

  useEffect(() => {
    loadList();
  }, [loadList]);

  useEffect(() => {
    if (initialJobId) setSelectedId(initialJobId);
  }, [initialJobId]);

  useEffect(() => {
    if (!selectedId) return;
    let alive = true;
    setLoadingDetail(true);
    api.academyProductionObservationDetail(selectedId)
      .then((res) => {
        if (!alive) return;
        setDetail(res);
        if (res.stages?.length > 0) {
          const failedStage = res.stages.find((s: any) => s.status === 'failed');
          setActiveStageKey((failedStage || res.stages[0]).stage_key);
        }
      })
      .catch((e: any) => {
        if (alive) setErr(e?.message || 'Failed loading job details.');
      })
      .finally(() => {
        if (alive) setLoadingDetail(false);
      });
    return () => { alive = false; };
  }, [selectedId]);

  const counts = listData?.counts || {};
  const stages: any[] = detail?.stages || [];
  const activeStage = stages.find((s) => s.stage_key === activeStageKey) || stages[0] || null;

  return (
    <div style={{ display: 'grid', gap: 14 }}>
      {/* Header & KPI Bar */}
      <div className="card">
        <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
          <div>
            <h3 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
              <Activity size={16} color="#22c55e" /> Live Production Experience (Auto-Observed CAIF Pipeline)
            </h3>
            <p className="muted" style={{ margin: '4px 0 0', fontSize: 12 }}>
              Automatically observes every actual CAIF job via non-blocking daemon hooks. Read-only — cannot pause, modify, or slow video production.
            </p>
          </div>
          <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
            <span className="badge ok">AUTO-OBSERVED</span>
            <span className="badge info">READ-ONLY</span>
            <button className="btn sm" disabled={loadingList} onClick={loadList}>
              <RefreshCw size={12} /> Refresh
            </button>
          </div>
        </div>

        <div className="grid-4 mt" style={{ gap: 10 }}>
          <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}>
            <div className="kpi-lbl">Observed Jobs</div>
            <div className="kpi-val">{counts.total ?? 0}</div>
          </div>
          <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}>
            <div className="kpi-lbl">Completed / Running</div>
            <div className="kpi-val">{counts.completed ?? 0} / {counts.running ?? 0}</div>
          </div>
          <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}>
            <div className="kpi-lbl">Waiting Quota/Provider</div>
            <div className="kpi-val">{counts.waiting_for_provider ?? 0}</div>
          </div>
          <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}>
            <div className="kpi-lbl">Real Failed Jobs</div>
            <div className="kpi-val" style={{ color: (counts.failed ?? 0) > 0 ? '#f87171' : undefined }}>{counts.failed ?? 0}</div>
          </div>
        </div>

        <div className="row mt" style={{ gap: 6, flexWrap: 'wrap' }}>
          {['', 'completed', 'running', 'waiting_for_provider', 'failed', 'cancelled'].map((st) => (
            <button
              key={st || 'all'}
              className={`btn sm ${statusFilter === st ? 'primary' : ''}`}
              onClick={() => setStatusFilter(st)}
            >
              {st ? st.replace(/_/g, ' ') : 'All Jobs'}
            </button>
          ))}
        </div>
        {err && <div className="alert err mt">{err}</div>}
      </div>

      {/* Main Split: Observed Jobs List + Selected Job Deep Dive */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(310px, 1fr))', gap: 14, alignItems: 'start' }}>
        <div className="card" style={{ maxHeight: 760, overflowY: 'auto', display: 'grid', gap: 8 }}>
          <h4 style={{ margin: 0, fontSize: 13 }}>Actual Production Runs ({(listData?.observations || []).length})</h4>
          {(listData?.observations || []).map((obs: any) => (
            <div
              key={obs.job_id}
              className="card"
              style={{
                padding: 10,
                cursor: 'pointer',
                background: selectedId === obs.job_id ? 'rgba(56,189,248,0.12)' : 'var(--surface-2)',
                borderColor: selectedId === obs.job_id ? 'rgba(56,189,248,0.55)' : undefined,
              }}
              onClick={() => setSelectedId(obs.job_id)}
            >
              <div className="row" style={{ justifyContent: 'space-between', gap: 6 }}>
                <strong style={{ fontSize: 12.5 }}>{obs.title}</strong>
                <span className={`badge ${statusBadge(obs.status)}`}>{obs.status}</span>
              </div>
              <div className="muted" style={{ fontSize: 11, marginTop: 4 }}>
                <code>{obs.job_id.slice(0, 8)}</code> · {obs.job_type} · {obs.stages_count} stages · {obs.assets_count} assets
              </div>
              <div className="row mt" style={{ gap: 6, flexWrap: 'wrap' }}>
                <span className="badge">{obs.engine_name}</span>
                {obs.qa_score !== null && obs.qa_score !== undefined && (
                  <span className={`badge ${obs.qa_passed ? 'ok' : 'warn'}`}>QA {obs.qa_score}</span>
                )}
                {obs.observed_failures_count > 0 && (
                  <span className="badge danger">{obs.observed_failures_count} error(s)</span>
                )}
              </div>
            </div>
          ))}
        </div>

        <div style={{ display: 'grid', gap: 14 }}>
          {loadingDetail && <div className="card muted">Loading observed execution journey &amp; live code snippets...</div>}
          {!loadingDetail && detail && (
            <>
              {/* Job Summary & Learning Report */}
              <div className="card">
                <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
                  <div>
                    <h4 style={{ margin: 0, fontSize: 15 }}>{detail.title}</h4>
                    <div className="muted" style={{ fontSize: 11.5, marginTop: 3 }}>
                      Job <code>{detail.job_id}</code> · Type: <code>{detail.job_type}</code> · Engine: <code>{detail.engine_name}</code> · Cache FP: <code>{detail.code_fingerprint}</code>
                    </div>
                  </div>
                  <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
                    <span className={`badge ${statusBadge(detail.status)}`}>{detail.status}</span>
                    <span className="badge">Observer: {detail.learning_report?.observer_latency_ms ?? 0} ms</span>
                    {onOpenWorkbench && detail.status !== 'running' && (
                      <button className="btn sm primary" onClick={() => onOpenWorkbench(detail.job_id)}>
                        Debug in Workbench
                      </button>
                    )}
                  </div>
                </div>
                <p style={{ fontSize: 12.5, margin: '8px 0' }}>{detail.learning_report?.architecture_summary}</p>
                <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
                  {(detail.learning_report?.de_concepts_demonstrated || []).map((c: any) => (
                    <span key={c.concept} className={`badge ${TAG_COLORS[c.tag] || ''}`} style={{ whiteSpace: 'normal', lineHeight: 1.3 }}>
                      {c.concept} · {TAG_LABELS[c.tag] || c.tag}
                    </span>
                  ))}
                </div>
                {(detail.observation_events || []).length > 0 && (
                  <div className="mt" style={{ fontSize: 11, display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                    <strong className="muted">Timeline:</strong>
                    {detail.observation_events.slice(-8).map((ev: any, idx: number) => (
                      <span key={idx} className="badge">
                        {ev.event} → {ev.stage || ev.status} ({String(ev.timestamp || '').slice(11, 19)})
                      </span>
                    ))}
                  </div>
                )}
              </div>

              {/* Interactive Architecture Stage Diagram */}
              <div className="card">
                <h4 style={{ margin: '0 0 8px', fontSize: 13, display: 'flex', alignItems: 'center', gap: 6 }}>
                  <Layers size={14} color="#38bdf8" /> Interactive Production Architecture Flow (Click Any Stage to Inspect Code &amp; 3-Level Guide)
                </h4>
                <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', alignItems: 'center' }}>
                  {stages.map((st, idx) => (
                    <div key={`${st.stage_key}-${idx}`} style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
                      <button
                        className={`btn sm ${activeStage?.stage_key === st.stage_key ? 'primary' : ''}`}
                        style={{
                          fontSize: 11,
                          borderColor:
                            st.status === 'failed'
                              ? '#ef4444'
                              : st.status === 'completed'
                              ? 'rgba(34,197,94,0.55)'
                              : undefined,
                        }}
                        onClick={() => setActiveStageKey(st.stage_key)}
                      >
                        {idx + 1}. {st.label}
                      </button>
                      {idx < stages.length - 1 && <ArrowRight size={12} className="muted" />}
                    </div>
                  ))}
                </div>
              </div>

              {/* Selected Stage Deep Dive — 3 Engineering Levels + Live Code Snippet */}
              {activeStage && (
                <div className="card" style={{ display: 'grid', gap: 12 }}>
                  <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
                    <div>
                      <h4 style={{ margin: 0, fontSize: 14.5 }}>
                        Stage: {activeStage.label} (<code>{activeStage.stage_key}</code>)
                      </h4>
                      <div className="muted" style={{ fontSize: 11.5 }}>
                        Provider: <code>{activeStage.execution?.provider_used || 'n/a'}</code> · Duration: {activeStage.execution?.duration_ms ?? 0} ms · Retries: {activeStage.execution?.retry_count ?? 0}
                      </div>
                    </div>
                    <span className={`badge ${statusBadge(activeStage.execution?.status || activeStage.status)}`}>
                      {activeStage.execution?.status || activeStage.status}
                    </span>
                  </div>

                  {activeStage.execution?.error_message && (
                    <div className="alert err" style={{ fontSize: 12 }}>
                      <strong>Actual Error:</strong> {activeStage.execution.error_message}
                    </div>
                  )}

                  <div className="grid-2" style={{ gap: 10, fontSize: 12 }}>
                    <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}>
                      <strong>What It Does &amp; Why Required</strong>
                      <div className="muted" style={{ marginTop: 4 }}>{activeStage.purpose}</div>
                      <div className="muted" style={{ marginTop: 4 }}><em>Why:</em> {activeStage.why_required}</div>
                    </div>
                    <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}>
                      <strong>Schema, DB Tables &amp; Dependencies</strong>
                      <div className="muted" style={{ marginTop: 4 }}><strong>Tables:</strong> {activeStage.tables_rw}</div>
                      <div className="muted" style={{ marginTop: 3 }}><strong>In:</strong> {activeStage.inputs_schema}</div>
                      <div className="muted" style={{ marginTop: 3 }}><strong>Out:</strong> {activeStage.outputs_schema}</div>
                    </div>
                  </div>

                  {/* 3-Level Engineering Explanation (Mandatory Core Feature) */}
                  <div className="grid-3" style={{ gap: 10 }}>
                    <div className="card" style={{ background: 'rgba(56,189,248,0.06)', borderColor: 'rgba(56,189,248,0.35)', padding: 11, fontSize: 12 }}>
                      <strong style={{ color: '#38bdf8' }}>1. Developer Level</strong>
                      <div className="muted" style={{ fontSize: 11, marginBottom: 4 }}>What does this code do?</div>
                      <div>{activeStage.three_levels?.developer}</div>
                    </div>
                    <div className="card" style={{ background: 'rgba(245,158,11,0.06)', borderColor: 'rgba(245,158,11,0.35)', padding: 11, fontSize: 12 }}>
                      <strong style={{ color: '#f59e0b' }}>2. Senior Engineer Level</strong>
                      <div className="muted" style={{ fontSize: 11, marginBottom: 4 }}>Why designed this way? Limits &amp; failures</div>
                      <div>{activeStage.three_levels?.senior_engineer}</div>
                    </div>
                    <div className="card" style={{ background: 'rgba(34,197,94,0.06)', borderColor: 'rgba(34,197,94,0.35)', padding: 11, fontSize: 12 }}>
                      <strong style={{ color: '#22c55e' }}>3. Solution Architect Level</strong>
                      <div className="muted" style={{ fontSize: 11, marginBottom: 4 }}>Enterprise scale, security, reliability &amp; cost</div>
                      <div>{activeStage.three_levels?.solution_architect}</div>
                    </div>
                  </div>

                  {/* DE Concept Badges */}
                  <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
                    {(activeStage.de_concepts || []).map((dc: any) => (
                      <span key={dc.concept} className={`badge ${TAG_COLORS[dc.tag] || ''}`} style={{ whiteSpace: 'normal', lineHeight: 1.3 }}>
                        {dc.concept} ({TAG_LABELS[dc.tag] || dc.tag})
                      </span>
                    ))}
                  </div>

                  {/* Live Verified Source Code Snippet */}
                  <div>
                    <div className="row" style={{ justifyContent: 'space-between', marginBottom: 6, fontSize: 12 }}>
                      <span style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                        <Code2 size={14} color="#38bdf8" />
                        <strong>Actual Source Code:</strong> <code>{activeStage.code_ref?.path}</code>
                        {activeStage.code_ref?.start_line > 0 && (
                          <span className="muted">lines {activeStage.code_ref.start_line}–{activeStage.code_ref.end_line}</span>
                        )}
                      </span>
                      <span className={`badge ${activeStage.code_ref?.verified ? 'ok' : 'warn'}`}>
                        {activeStage.code_ref?.verified ? 'VERIFIED ON DISK' : 'UNVERIFIED'}
                      </span>
                    </div>
                    <pre style={{ background: '#0f172a', padding: 10, borderRadius: 6, overflowX: 'auto', fontSize: 11, maxHeight: 280 }}>
                      {activeStage.code_ref?.snippet || '# No snippet mapped.'}
                    </pre>
                  </div>

                  {/* Actual Redacted Input / Output Data */}
                  <div className="grid-2" style={{ gap: 10 }}>
                    <div>
                      <strong style={{ fontSize: 11.5 }}>Actual Input (Redacted)</strong>
                      <pre style={{ background: '#0f172a', padding: 8, borderRadius: 6, overflowX: 'auto', fontSize: 10.5, maxHeight: 150, marginTop: 4 }}>
                        {JSON.stringify(activeStage.execution?.input_summary || {}, null, 2)}
                      </pre>
                    </div>
                    <div>
                      <strong style={{ fontSize: 11.5 }}>Actual Output (Redacted)</strong>
                      <pre style={{ background: '#0f172a', padding: 8, borderRadius: 6, overflowX: 'auto', fontSize: 10.5, maxHeight: 150, marginTop: 4 }}>
                        {JSON.stringify(activeStage.execution?.output_summary || {}, null, 2)}
                      </pre>
                    </div>
                  </div>
                </div>
              )}

              {/* Linked Assets, QA & Architecture Improvements */}
              <div className="grid-2" style={{ gap: 12 }}>
                <div className="card">
                  <h4 style={{ marginTop: 0, fontSize: 13, display: 'flex', alignItems: 'center', gap: 6 }}>
                    <Film size={14} /> Linked Media Assets ({(detail.linked_assets || []).length})
                  </h4>
                  {(detail.linked_assets || []).length === 0 ? (
                    <div className="muted" style={{ fontSize: 12 }}>No media assets recorded for this job.</div>
                  ) : (
                    <div className="table-wrap">
                      <table>
                        <thead><tr><th>Type</th><th>Role</th><th>Dur</th><th>Size</th><th>Provider</th></tr></thead>
                        <tbody>
                          {detail.linked_assets.slice(0, 8).map((a: any) => (
                            <tr key={a.id}>
                              <td><code>{a.asset_type}</code></td>
                              <td style={{ fontSize: 11 }}>{a.asset_role}</td>
                              <td>{a.duration_sec ? `${a.duration_sec.toFixed(1)}s` : '—'}</td>
                              <td>{a.size_bytes ? `${(a.size_bytes / 1024).toFixed(0)} KB` : '—'}</td>
                              <td style={{ fontSize: 11 }}>{a.provider_used}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>

                <div className="card">
                  <h4 style={{ marginTop: 0, fontSize: 13, display: 'flex', alignItems: 'center', gap: 6 }}>
                    <Cpu size={14} /> QA, Publishing &amp; Proposed Improvements
                  </h4>
                  <div className="row" style={{ gap: 6, flexWrap: 'wrap', marginBottom: 8 }}>
                    {detail.qa_summary?.overall_score !== undefined ? (
                      <span className={`badge ${detail.qa_summary.passed ? 'ok' : 'danger'}`}>
                        QA {detail.qa_summary.overall_score} ({detail.qa_summary.passed ? 'passed' : 'failed'})
                      </span>
                    ) : (
                      <span className="badge">No QA report</span>
                    )}
                    {detail.publishing_summary?.approval_status && (
                      <span className="badge info">
                        Publish: {detail.publishing_summary.approval_status} / {detail.publishing_summary.publish_status}
                      </span>
                    )}
                    <span className="badge warn">Analytics rows: {detail.publishing_summary?.analytics_rows ?? 0}</span>
                  </div>
                  <ul style={{ margin: 0, paddingLeft: 18, fontSize: 12 }}>
                    {(detail.learning_report?.improvements || []).map((imp: string) => (
                      <li key={imp}>{imp}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

export function RealProductionIncidentsPanel({
  onTraceJob,
}: {
  onTraceJob: (jobId: string) => void;
}) {
  const [data, setData] = useState<any>(null);
  const [err, setErr] = useState('');

  useEffect(() => {
    api.academyRealIncidents(20)
      .then(setData)
      .catch((e: any) => setErr(e?.message || 'Failed loading real incidents.'));
  }, []);

  if (err) return <div className="alert err">{err}</div>;
  if (!data) return <div className="card muted">Loading real CAIF production incidents...</div>;

  return (
    <div className="card">
      <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
        <div>
          <h3 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
            <AlertTriangle size={16} color="#f87171" /> Real CAIF Production Incidents ({data.total})
          </h3>
          <p className="muted" style={{ margin: '4px 0 0', fontSize: 12 }}>{data.source}</p>
        </div>
        <span className="badge ok"><ShieldCheck size={12} /> Evidence-Backed Only</span>
      </div>

      {(data.incidents || []).length === 0 ? (
        <div className="muted mt" style={{ fontSize: 12.5 }}>No failed or waiting production jobs currently recorded in SQLite.</div>
      ) : (
        <div style={{ display: 'grid', gap: 12 }} className="mt">
          {data.incidents.map((inc: any) => (
            <div key={inc.job_id} className="card" style={{ background: 'var(--surface-2)', fontSize: 12.5, display: 'grid', gap: 8 }}>
              <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
                <div>
                  <strong>{inc.title}</strong>
                  <div className="muted" style={{ fontSize: 11 }}>
                    Job <code>{inc.job_id}</code> · Stage: <code>{inc.stage}</code> · Attempts: {inc.attempts} · {inc.updated_at}
                  </div>
                </div>
                <div className="row" style={{ gap: 6 }}>
                  <span className={`badge ${statusBadge(inc.status)}`}>{inc.status}</span>
                  <button className="btn sm primary" onClick={() => onTraceJob(inc.job_id)}>
                    <Database size={12} /> Trace Full Job
                  </button>
                </div>
              </div>
              <div className="alert err" style={{ fontSize: 12, padding: '8px 10px' }}>
                <strong>Actual Error / Wait Reason:</strong> {inc.error || '(no error text recorded)'}
              </div>
              <div><strong>Root Cause Status:</strong> <span className="muted">{inc.root_cause_status}</span></div>
              <div><strong>Downstream Impact:</strong> <span className="muted">{inc.downstream_impact}</span></div>
              {inc.code_ref?.snippet && (
                <pre style={{ background: '#0f172a', padding: 8, borderRadius: 6, overflowX: 'auto', fontSize: 10.5, margin: 0 }}>
                  # {inc.code_ref.path}:{inc.code_ref.start_line}–{inc.code_ref.end_line}{'\n'}{inc.code_ref.snippet}
                </pre>
              )}
              <div>
                <strong>Engineer Investigation Steps:</strong>
                <ul style={{ margin: '4px 0 0', paddingLeft: 18, fontSize: 12 }}>
                  {(inc.investigation_steps || []).map((st: string) => <li key={st}>{st}</li>)}
                </ul>
              </div>
              <div><strong>Prevention Recommendation:</strong> <span className="muted">{inc.prevention_recommendations}</span></div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
