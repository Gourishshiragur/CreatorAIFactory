import { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  Award,
  CheckCircle2,
  Database,
  FileCode2,
  FlaskConical,
  Lock,
  Play,
  ShieldCheck,
  Wrench,
} from 'lucide-react';
import { api } from '../api';

export function HandsOnWorkbenchPanel({
  initialJobId = '',
}: {
  initialJobId?: string;
}) {
  const [jobs, setJobs] = useState<any[]>([]);
  const [jobId, setJobId] = useState(initialJobId);
  const [wb, setWb] = useState<any>(null);
  const [sql, setSql] = useState('');
  const [sqlOut, setSqlOut] = useState<any>(null);
  const [replay, setReplay] = useState<any>(null);
  const [diagnosis, setDiagnosis] = useState('');
  const [customCode, setCustomCode] = useState('');
  const [testCode, setTestCode] = useState('');
  const [proposal, setProposal] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  useEffect(() => {
    api.academyProductionObservations('', 60)
      .then((r) => {
        const list = r.observations || [];
        setJobs(list);
        if (!jobId && list.length > 0) {
          const pref =
            list.find((o: any) => o.status === 'failed') ||
            list.find((o: any) => o.job_type === 'full_production' && o.status === 'completed') ||
            list[0];
          setJobId(pref.job_id);
        }
      })
      .catch((e: any) => setErr(e?.message || 'Could not load observed jobs.'));
  }, [jobId]);

  useEffect(() => {
    if (initialJobId) setJobId(initialJobId);
  }, [initialJobId]);

  const loadJob = useCallback(async (jid: string) => {
    if (!jid) return;
    setErr('');
    setMsg('');
    setProposal(null);
    setSqlOut(null);
    try {
      const data = await api.academyWorkbenchJob(jid);
      setWb(data);
      if (data.sql_presets?.[0]?.sql) setSql(data.sql_presets[0].sql);
      if (data.replays?.length > 0) {
        const latest = data.replays[0];
        setReplay(latest);
        setCustomCode(latest.custom_code || '');
        setTestCode(latest.test_code || '');
        setDiagnosis(latest.learner_diagnosis || '');
      } else {
        setReplay(null);
        setCustomCode('');
        setTestCode('');
        setDiagnosis('');
      }
    } catch (e: any) {
      setErr(e?.message || 'Failed loading workbench data.');
    }
  }, []);

  useEffect(() => {
    if (jobId) loadJob(jobId);
  }, [jobId, loadJob]);

  const startReplay = async () => {
    if (!jobId) return;
    setBusy(true);
    setErr('');
    setMsg('');
    try {
      const res = await api.academyWorkbenchCreateReplay(jobId);
      setReplay(res.replay);
      setCustomCode(res.replay.custom_code || '');
      setTestCode(res.replay.test_code || '');
      setDiagnosis('');
      setProposal(null);
      setMsg('Created isolated replay workspace from captured production inputs. Live job untouched.');
    } catch (e: any) {
      setErr(e?.message || 'Cannot create replay workspace.');
    } finally {
      setBusy(false);
    }
  };

  const submitDiagnosis = async () => {
    if (!replay) return;
    setBusy(true);
    setErr('');
    try {
      const res = await api.academyWorkbenchDiagnose(replay.id, diagnosis, true);
      setReplay(res.replay);
      setMsg(`Diagnosis scored ${res.replay.diagnosis_score}%! Suggested reference solution unlocked.`);
    } catch (e: any) {
      setErr(e?.message || 'Could not submit diagnosis.');
    } finally {
      setBusy(false);
    }
  };

  const runReplay = async () => {
    if (!replay) return;
    setBusy(true);
    setErr('');
    try {
      const res = await api.academyWorkbenchExecuteReplay(replay.id, customCode, testCode);
      setReplay(res.replay);
      setMsg(
        res.comparison?.after_isolated_replay?.tests_passed
          ? 'ISOLATED REPLAY PASSED! Compare Before vs After below.'
          : 'Replay executed — fix assertions and re-run.'
      );
    } catch (e: any) {
      setErr(e?.message || 'Replay execution failed.');
    } finally {
      setBusy(false);
    }
  };

  const comp = replay?.last_replay_result || {};
  const before = comp.before_live_baseline;
  const after = comp.after_isolated_replay;

  return (
    <div style={{ display: 'grid', gap: 14 }}>
      {/* Header & Safety Banner */}
      <div className="card">
        <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
          <div>
            <h3 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
              <Wrench size={16} color="#f59e0b" /> Hands-On Production Engineering Workbench
            </h3>
            <p className="muted" style={{ margin: '4px 0 0', fontSize: 12 }}>
              Trace real data, execute read-only SQLite diagnostics, diagnose root causes before seeing answers, patch logic + write tests in an isolated replay sandbox, and compare Before vs After.
            </p>
          </div>
          <span className="badge warn"><Lock size={11} /> ISOLATED REPLAY SANDBOX</span>
        </div>

        <div className="row mt" style={{ gap: 8, flexWrap: 'wrap' }}>
          <select className="select" style={{ minWidth: 280, maxWidth: 460 }} value={jobId} onChange={(e) => setJobId(e.target.value)}>
            {wb?.job && !jobs.some((j) => j.job_id === wb.job.id) && (
              <option value={wb.job.id}>
                [{wb.job.status}] {wb.job.title} ({wb.job.id.slice(0, 8)})
              </option>
            )}
            {jobs.map((j) => (
              <option key={j.job_id} value={j.job_id}>
                [{j.status}] {j.title} ({j.job_id.slice(0, 8)})
              </option>
            ))}
          </select>
          <button className="btn sm primary" disabled={busy || !wb?.eligible_for_replay} onClick={startReplay}>
            <FlaskConical size={12} /> {replay ? 'New Isolated Replay' : 'Create Isolated Replay'}
          </button>
          {wb?.job?.status === 'running' && (
            <span className="badge danger">Blocked: Active running job cannot be replayed</span>
          )}
        </div>
        {msg && <div className="alert ok mt" style={{ fontSize: 12 }}>{msg}</div>}
        {err && <div className="alert err mt" style={{ fontSize: 12 }}>{err}</div>}
      </div>

      {wb && (
        <>
          {/* 1. End-to-End Data Lineage & Performance Bottlenecks */}
          <div className="grid-2" style={{ gap: 14, alignItems: 'start' }}>
            <div className="card">
              <h4 style={{ marginTop: 0, fontSize: 13, display: 'flex', alignItems: 'center', gap: 6 }}>
                <Activity size={14} color="#38bdf8" /> 1. End-to-End Data Trace (Source → Final Output)
              </h4>
              <div style={{ display: 'grid', gap: 8 }}>
                {(wb.data_lineage || []).map((hop: any) => (
                  <div key={hop.hop} className="card" style={{ background: 'var(--surface-2)', padding: 9, fontSize: 11.5 }}>
                    <div className="row" style={{ justifyContent: 'space-between' }}>
                      <strong>{hop.hop}</strong>
                      <span className="badge info">{hop.store} · {hop.record_count} row(s)</span>
                    </div>
                    <pre style={{ background: '#0f172a', padding: 6, borderRadius: 4, overflowX: 'auto', fontSize: 10.5, maxHeight: 90, margin: '5px 0 0' }}>
                      {JSON.stringify(hop.snapshot, null, 2)}
                    </pre>
                  </div>
                ))}
              </div>
            </div>

            <div className="card">
              <h4 style={{ marginTop: 0, fontSize: 13 }}>2. Performance Bottlenecks &amp; Reliability Hotspots</h4>
              {(wb.bottlenecks || []).length === 0 ? (
                <div className="muted" style={{ fontSize: 12 }}>No per-agent timings recorded on this job.</div>
              ) : (
                <div style={{ display: 'grid', gap: 8 }}>
                  {wb.bottlenecks.slice(0, 8).map((b: any) => (
                    <div key={`${b.stage_key}-${b.duration_ms}`} style={{ background: 'var(--surface-2)', padding: '7px 10px', borderRadius: 6, fontSize: 12 }}>
                      <div className="row" style={{ justifyContent: 'space-between', gap: 6 }}>
                        <span><strong>{b.stage_key}</strong> <span className="muted" style={{ fontSize: 11 }}>({b.provider_used})</span></span>
                        <span className="row" style={{ gap: 6 }}>
                          {b.retry_count > 0 && <span className="badge warn">retries: {b.retry_count}</span>}
                          <span className={`badge ${b.status === 'failed' ? 'danger' : 'ok'}`}>{b.duration_ms} ms ({b.pct_of_total}%)</span>
                        </span>
                      </div>
                      <div style={{ height: 5, background: 'rgba(148,163,184,0.2)', borderRadius: 99, marginTop: 5, overflow: 'hidden' }}>
                        <div style={{ width: `${Math.min(100, b.pct_of_total)}%`, height: '100%', background: b.status === 'failed' ? '#ef4444' : '#38bdf8' }} />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* 3. Live Read-Only SQLite Diagnostics */}
          <div className="card">
            <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
              <h4 style={{ margin: 0, fontSize: 13.5, display: 'flex', alignItems: 'center', gap: 6 }}>
                <Database size={14} color="#22c55e" /> 3. Live Read-Only SQLite Diagnostic Queries
              </h4>
              <span className="badge ok">READ-ONLY · SECRET-REDACTED</span>
            </div>
            <div className="row mt" style={{ gap: 6, flexWrap: 'wrap' }}>
              {(wb.sql_presets || []).map((p: any) => (
                <button key={p.title} className="btn sm" style={{ fontSize: 11 }} onClick={() => setSql(p.sql)}>
                  {p.title}
                </button>
              ))}
            </div>
            <textarea className="input mt" rows={4} style={{ fontFamily: 'monospace', fontSize: 12 }} value={sql} onChange={(e) => setSql(e.target.value)} />
            <div className="mt">
              <button className="btn sm primary" onClick={async () => setSqlOut(await api.academyWorkbenchRunSql(sql))}>
                <Play size={12} /> Run Diagnostic SQL
              </button>
            </div>
            {sqlOut && (
              sqlOut.ok ? (
                <div className="mt">
                  <div className="muted" style={{ fontSize: 11.5 }}>{sqlOut.mode} · {sqlOut.row_count} row(s) · {sqlOut.elapsed_ms} ms</div>
                  <div className="table-wrap mt">
                    <table>
                      <thead><tr>{(sqlOut.columns || []).map((c: string) => <th key={c}>{c}</th>)}</tr></thead>
                      <tbody>{(sqlOut.rows || []).map((r: any[], i: number) => <tr key={i}>{r.map((v, j) => <td key={j} style={{ fontSize: 11 }}>{v === null ? <em className="muted">NULL</em> : v}</td>)}</tr>)}</tbody>
                    </table>
                  </div>
                </div>
              ) : <div className="alert err mt" style={{ fontSize: 12 }}>{sqlOut.error}</div>
            )}
          </div>

          {/* 4. Independent Root-Cause Diagnosis + 5. Isolated Code Fix & Test Replay */}
          {replay && (
            <div className="card" style={{ display: 'grid', gap: 12 }}>
              <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
                <div>
                  <h4 style={{ margin: 0, fontSize: 14, display: 'flex', alignItems: 'center', gap: 6 }}>
                    <FileCode2 size={15} color="#f59e0b" /> 4. Isolated Replay Workspace — Stage: <code>{replay.focus_stage}</code>
                  </h4>
                  <div className="muted" style={{ fontSize: 12, marginTop: 3 }}>{replay.problem_brief}</div>
                </div>
                <span className="badge info">Replays run: {replay.replay_count} · Live untouched</span>
              </div>

              {/* Independent Root-Cause Gate */}
              <div className="card" style={{ background: 'var(--surface-2)', display: 'grid', gap: 8 }}>
                <strong style={{ fontSize: 12.5 }}>Step A: Identify Root Cause Independently (Solution Stays Hidden Until Submitted)</strong>
                <textarea
                  className="input"
                  rows={3}
                  placeholder="Write your own root-cause diagnosis & impact analysis based on the trace and SQL evidence above..."
                  value={diagnosis}
                  onChange={(e) => setDiagnosis(e.target.value)}
                />
                <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
                  <button className="btn sm primary" disabled={busy} onClick={submitDiagnosis}>
                    Submit Diagnosis &amp; Unlock Reference Solution
                  </button>
                  {replay.diagnosis_submitted && (
                    <span className="badge ok">Diagnosis Score: {replay.diagnosis_score}%</span>
                  )}
                </div>
                {replay.solution_revealed && (
                  <div className="card" style={{ background: '#0f172a', borderColor: 'rgba(34,197,94,0.4)', fontSize: 12 }}>
                    <div><strong>Reference Root Cause:</strong> {replay.suggested_root_cause}</div>
                    <div className="mt"><strong>Recommended Fix Pattern:</strong> {replay.suggested_fix_notes}</div>
                    {replay.sample_solution_hint && <div className="muted mt"><strong>Hint:</strong> {replay.sample_solution_hint}</div>}
                  </div>
                )}
              </div>

              {/* Code Patch & Test Editor */}
              <div className="grid-2" style={{ gap: 12 }}>
                <div>
                  <strong style={{ fontSize: 12.5 }}>Step B: Modify Stage Fix Code (AST-Guarded Sandbox)</strong>
                  <textarea className="input mt" rows={9} style={{ fontFamily: 'monospace', fontSize: 12 }} value={customCode} onChange={(e) => setCustomCode(e.target.value)} />
                </div>
                <div>
                  <strong style={{ fontSize: 12.5 }}>Step C: Write Assertions / Unit Tests</strong>
                  <textarea className="input mt" rows={9} style={{ fontFamily: 'monospace', fontSize: 12 }} value={testCode} onChange={(e) => setTestCode(e.target.value)} />
                </div>
              </div>

              <div className="row" style={{ gap: 8, flexWrap: 'wrap' }}>
                <button className="btn sm primary" disabled={busy} onClick={runReplay}>
                  <Play size={12} /> Run Isolated Replay &amp; Tests
                </button>
                <button
                  className="btn sm"
                  disabled={busy}
                  onClick={async () => setProposal(await api.academyWorkbenchProposal(replay.id))}
                >
                  <ShieldCheck size={12} /> Export Safe Fix Proposal (PR Checklist)
                </button>
              </div>

              {/* Before vs After Comparison */}
              {before && after && (
                <div className="grid-2" style={{ gap: 10 }}>
                  <div className="card" style={{ background: 'rgba(239,68,68,0.08)', borderColor: 'rgba(239,68,68,0.4)', fontSize: 12 }}>
                    <strong>BEFORE — {before.mode}</strong>
                    <div className="mt">Status: <span className="badge danger">{before.status}</span> · Attempts: {before.attempts}</div>
                    <div className="muted mt">{before.defect}</div>
                  </div>
                  <div className="card" style={{ background: after.tests_passed ? 'rgba(34,197,94,0.08)' : 'rgba(245,158,11,0.08)', borderColor: after.tests_passed ? 'rgba(34,197,94,0.4)' : 'rgba(245,158,11,0.4)', fontSize: 12 }}>
                    <strong>AFTER — {after.mode}</strong>
                    <div className="mt">
                      Tests: <span className={`badge ${after.tests_passed ? 'ok' : 'danger'}`}>{after.tests_passed ? 'PASS' : 'FAIL'}</span> · {after.elapsed_ms} ms · Live mutated: <code>{String(comp.live_production_mutated)}</code>
                    </div>
                    {after.stdout && <pre style={{ background: '#0f172a', padding: 6, borderRadius: 4, fontSize: 11, margin: '6px 0 0' }}>{after.stdout}</pre>}
                    {after.error && <div style={{ color: '#f87171', marginTop: 6 }}>{after.error}</div>}
                  </div>
                </div>
              )}

              {proposal && (
                <div className="card" style={{ background: '#0f172a', fontSize: 12 }}>
                  <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 6 }}>
                    <strong>Safe Deployment Proposal — Auto-Deployed: {String(proposal.auto_deployed)}</strong>
                    <span className={`badge ${proposal.ready_for_pr_review ? 'ok' : 'warn'}`}>
                      {proposal.ready_for_pr_review ? 'READY FOR PR REVIEW' : 'COMPLETE CHECKLIST FIRST'}
                    </span>
                  </div>
                  <div className="muted mt" style={{ fontSize: 11.5 }}>{proposal.workflow}</div>
                  <ul style={{ margin: '6px 0 0', paddingLeft: 18 }}>
                    {(proposal.checklist || []).map((c: string) => <li key={c} style={{ fontFamily: 'monospace', fontSize: 11 }}>{c}</li>)}
                  </ul>
                </div>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}

export function EngineeringEvaluationCard() {
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    api.academyEngineeringEvaluation().then(setData).catch(() => setData(null));
  }, []);

  if (!data) return null;
  return (
    <div className="card mt">
      <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
        <h3 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: 8, fontSize: 14 }}>
          <Award size={15} color="#38bdf8" /> 9-Axis Practical Engineering Evaluation
        </h3>
        <span className="badge info">Overall Readiness: {data.overall_readiness}%</span>
      </div>
      <div className="alert ok mt" style={{ fontSize: 11.5 }}>{data.honest_policy}</div>
      <div style={{ display: 'grid', gap: 8 }} className="mt">
        {(data.axes || []).map((ax: any) => (
          <div key={ax.skill} style={{ background: 'var(--surface-2)', padding: '7px 11px', borderRadius: 6 }}>
            <div className="row" style={{ justifyContent: 'space-between', fontSize: 12 }}>
              <strong>{ax.skill}</strong>
              <span className="muted">{ax.evidence} · <strong>{ax.score}%</strong></span>
            </div>
            <div style={{ height: 5, background: 'rgba(148,163,184,0.2)', borderRadius: 99, marginTop: 5, overflow: 'hidden' }}>
              <div style={{ width: `${Math.min(100, Number(ax.score) || 0)}%`, height: '100%', background: Number(ax.score) >= 75 ? '#22c55e' : (Number(ax.score) >= 35 ? '#38bdf8' : '#f59e0b') }} />
            </div>
          </div>
        ))}
      </div>
      <div className="muted mt" style={{ fontSize: 11, display: 'flex', alignItems: 'center', gap: 6 }}>
        <CheckCircle2 size={12} /> Practical scores update only after real sandbox runs, diagnoses, quizzes, interviews, or design reviews.
      </div>
    </div>
  );
}
