import { useEffect, useState } from 'react';
import {
  Activity,
  Award,
  Bot,
  Briefcase,
  CheckCircle2,
  Clock,
  Cloud,
  Database,
  ExternalLink,
  Layers,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Timer,
} from 'lucide-react';
import { api } from '../api';

export function LearningPathPanel({
  data,
  onOpenModule,
  onOpenCloudMatrix,
}: {
  data: any;
  onOpenModule: (moduleNumber: number, track: string) => void;
  onOpenCloudMatrix: () => void;
}) {
  if (!data) {
    return <div className="card muted">Loading Levels 1–6 Data Engineering &amp; Solution Architect learning path...</div>;
  }
  return (
    <div style={{ display: 'grid', gap: 14 }}>
      <div className="card">
        <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
          <div>
            <h3 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
              <Layers size={16} color="#38bdf8" /> Complete Learning Journey: Foundations to Solution Architect
            </h3>
            <p className="muted" style={{ margin: '4px 0 0', fontSize: 12 }}>
              6 structured progression levels mapped directly over your existing 24 modules (58 lessons A–G). All progress stays intact and zero modules are locked.
            </p>
          </div>
          <button className="btn sm" onClick={onOpenCloudMatrix}>
            <Cloud size={13} /> Cloud Matrix &amp; Official Docs
          </button>
        </div>

        <div className="grid-2 mt" style={{ gap: 12 }}>
          {(data.levels || []).map((lv: any) => (
            <div key={lv.slug} className="card" style={{ background: 'var(--surface-2)', padding: 14, display: 'grid', gap: 8 }}>
              <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 6 }}>
                <span className="badge info">Level {lv.level_number}</span>
                <span className="badge ok">{lv.target_role}</span>
              </div>
              <strong style={{ fontSize: 14 }}>{lv.title}</strong>
              <ul style={{ margin: 0, paddingLeft: 18, fontSize: 12, color: 'var(--muted)', display: 'grid', gap: 3 }}>
                {(lv.core_topics || []).map((t: string) => (
                  <li key={t}>{t}</li>
                ))}
              </ul>
              <div style={{ fontSize: 11.5, background: 'rgba(15,23,42,0.45)', padding: '6px 8px', borderRadius: 6 }}>
                <strong>Milestone:</strong> {lv.practical_milestone}
                <div className="muted" style={{ fontSize: 11, marginTop: 2 }}>{lv.cloud_execution_note}</div>
              </div>
              <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
                {(lv.modules || []).map((m: any) => (
                  <button
                    key={m.id}
                    className="btn sm"
                    style={{ fontSize: 11 }}
                    onClick={() => onOpenModule(m.module_number, m.track)}
                  >
                    M{m.module_number}: {m.title.length > 26 ? `${m.title.slice(0, 26)}…` : m.title} ({m.lessons_count}L)
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="card">
        <h3 style={{ margin: 0, fontSize: 14 }}>Specialist AI Tracks (Preserved &amp; Connected)</h3>
        <div className="grid-2 mt" style={{ gap: 10 }}>
          {(data.specialist_tracks || []).map((tr: any) => (
            <div key={tr.slug} className="card" style={{ background: 'var(--surface-2)', padding: 12 }}>
              <strong>{tr.title}</strong>
              <div className="row mt" style={{ gap: 6, flexWrap: 'wrap' }}>
                {(tr.modules || []).map((m: any) => (
                  <button
                    key={m.id}
                    className="btn sm"
                    style={{ fontSize: 11 }}
                    onClick={() => onOpenModule(m.module_number, m.track)}
                  >
                    M{m.module_number}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export function CloudMatrixPanel({ data }: { data: any }) {
  if (!data) {
    return <div className="card muted">Loading cross-cloud equivalence matrix &amp; official documentation catalog...</div>;
  }
  return (
    <div style={{ display: 'grid', gap: 14 }}>
      <div className="card">
        <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
          <h3 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
            <Cloud size={16} color="#38bdf8" /> Cross-Cloud Equivalence Matrix (Azure ↔ AWS ↔ GCP ↔ Open Source)
          </h3>
          <span className="badge warn">CONCEPTUAL LEARNING ONLY</span>
        </div>
        <p className="muted" style={{ fontSize: 12, marginTop: 6 }}>
          ₹0 policy: Zero paid Azure, AWS, or GCP subscriptions are connected. Open-source local equivalents (DuckDB, FastAPI, SQLite WAL, Fernet) are marked where genuinely runnable locally.
        </p>
        <div className="table-wrap mt">
          <table>
            <thead>
              <tr>
                <th>Capability</th>
                <th>Azure</th>
                <th>AWS</th>
                <th>GCP</th>
                <th>Open Source</th>
                <th>Local Reality</th>
              </tr>
            </thead>
            <tbody>
              {(data.cloud_equivalence || []).map((row: any) => (
                <tr key={row.capability}>
                  <td><strong>{row.capability}</strong></td>
                  <td>{row.azure}</td>
                  <td>{row.aws}</td>
                  <td>{row.gcp}</td>
                  <td><code>{row.open_source}</code></td>
                  <td className="muted" style={{ fontSize: 11 }}>{row.execution_note}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <h3 style={{ margin: 0, fontSize: 14 }}>Industry Official Documentation Catalog (2026-Q4 References)</h3>
        <div className="table-wrap mt">
          <table>
            <thead>
              <tr><th>Topic</th><th>Vendor</th><th>Version</th><th>Checked</th><th>Status</th><th>Reference</th></tr>
            </thead>
            <tbody>
              {(data.industry_docs || []).map((d: any) => (
                <tr key={d.topic}>
                  <td><strong>{d.topic}</strong></td>
                  <td>{d.vendor}</td>
                  <td><code>{d.version}</code></td>
                  <td className="muted">{d.verified_date}</td>
                  <td><span className={`badge ${d.status === 'local_verified' ? 'ok' : 'info'}`}>{d.status}</span></td>
                  <td>
                    <a href={d.url} target="_blank" rel="noreferrer" className="btn sm" style={{ fontSize: 11 }}>
                      Docs <ExternalLink size={11} />
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

export function CaifLiveExplorerPanel({
  data,
  onRefresh,
}: {
  data: any;
  onRefresh: () => void;
}) {
  if (!data) {
    return <div className="card muted">Inspecting live read-only CAIF SQLite tables...</div>;
  }
  const counts = data.counts || {};
  return (
    <div style={{ display: 'grid', gap: 14 }}>
      <div className="card">
        <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
          <div>
            <h3 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
              <Activity size={16} color="#22c55e" /> Live CAIF Production Data Explorer (Read-Only)
            </h3>
            <p className="muted" style={{ fontSize: 12, margin: '4px 0 0' }}>
              <code>{data.storage_engine}</code> · Captured: {String(data.captured_at || '').slice(0, 19)} UTC
            </p>
          </div>
          <div className="row" style={{ gap: 6 }}>
            <span className="badge ok">ACTUAL SQLITE DATA</span>
            <button className="btn sm" onClick={onRefresh}><RefreshCw size={12} /> Refresh</button>
          </div>
        </div>

        <div className="grid-4 mt" style={{ gap: 10 }}>
          <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}>
            <div className="kpi-lbl">Trend Ideas</div>
            <div className="kpi-val">{counts.trend_ideas ?? 0}</div>
          </div>
          <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}>
            <div className="kpi-lbl">Projects / Jobs</div>
            <div className="kpi-val">{counts.projects ?? 0} / {counts.production_jobs ?? 0}</div>
          </div>
          <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}>
            <div className="kpi-lbl">Agent Executions</div>
            <div className="kpi-val">{counts.agent_executions ?? 0}</div>
          </div>
          <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}>
            <div className="kpi-lbl">QA / Publish / Analytics</div>
            <div className="kpi-val">{counts.quality_reports ?? 0}/{counts.publishing_records ?? 0}/{counts.analytics_records ?? 0}</div>
          </div>
        </div>

        <h4 className="mt" style={{ marginBottom: 6, fontSize: 13 }}>8-Stage Real Data Lineage</h4>
        <div className="table-wrap">
          <table>
            <thead><tr><th>Pipeline Stage</th><th>SQLite Table</th><th>Rows</th><th>Data Engineering Concept</th><th>Status</th></tr></thead>
            <tbody>
              {(data.pipeline_stages || []).map((s: any) => (
                <tr key={s.stage}>
                  <td><strong>{s.stage}</strong></td>
                  <td><code>{s.table}</code></td>
                  <td>{s.rows}</td>
                  <td className="muted" style={{ fontSize: 11.5 }}>{s.de_concept}</td>
                  <td>
                    <span className={`badge ${s.status === 'live_data' ? 'ok' : 'warn'}`}>
                      {s.status === 'live_data' ? 'LIVE DATA' : 'EMPTY GAP'}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="card mt" style={{ background: 'rgba(245,158,11,0.08)', borderColor: 'rgba(245,158,11,0.35)', padding: 12 }}>
          <strong style={{ fontSize: 12.5, display: 'flex', alignItems: 'center', gap: 6 }}>
            <ShieldAlert size={14} color="#f59e0b" /> Honest Observability &amp; Infrastructure Gaps
          </strong>
          <ul style={{ margin: '6px 0 0', paddingLeft: 18, fontSize: 12 }}>
            {(data.honest_gaps || []).map((g: string) => <li key={g}>{g}</li>)}
          </ul>
        </div>
      </div>

      <div className="grid-2" style={{ gap: 12 }}>
        <div className="card">
          <h4 style={{ marginTop: 0, fontSize: 13 }}>Recent Production Jobs (Redacted)</h4>
          <div className="table-wrap">
            <table>
              <thead><tr><th>ID</th><th>Type</th><th>Status</th><th>Tries</th><th>Error (Truncated)</th></tr></thead>
              <tbody>
                {(data.samples?.jobs || []).map((j: any) => (
                  <tr key={j.id}>
                    <td><code>{j.id}</code></td>
                    <td style={{ fontSize: 11 }}>{j.job_type}</td>
                    <td><span className={`badge ${j.status === 'failed' ? 'danger' : (j.status === 'completed' ? 'ok' : 'info')}`}>{j.status}</span></td>
                    <td>{j.attempts}</td>
                    <td className="muted" style={{ fontSize: 11 }}>{j.error || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card">
          <h4 style={{ marginTop: 0, fontSize: 13 }}>Recent Agent Executions (Redacted)</h4>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Agent</th><th>Provider</th><th>Status</th><th>ms</th></tr></thead>
              <tbody>
                {(data.samples?.agent_executions || []).map((e: any, i: number) => (
                  <tr key={`${e.agent}-${i}`}>
                    <td style={{ fontSize: 11.5 }}>{e.agent}</td>
                    <td><code>{e.provider}</code></td>
                    <td><span className={`badge ${e.status === 'failed' ? 'danger' : 'ok'}`}>{e.status}</span></td>
                    <td>{e.ms}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}

export function CaseStudiesPanel({
  caseStudies,
  onOpenInWorkshop,
}: {
  caseStudies: any[];
  onOpenInWorkshop: (cs: any) => void;
}) {
  const [selectedKey, setSelectedKey] = useState<string>('');
  const active = caseStudies.find((c) => c.key === selectedKey) || caseStudies[0] || null;

  return (
    <div className="card">
      <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
        <div>
          <h3 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
            <Briefcase size={16} color="#38bdf8" /> 8 Complete Industry Architecture Case Studies
          </h3>
          <p className="muted" style={{ margin: '4px 0 0', fontSize: 12 }}>
            End-to-end NFRs, HLD/LLD, Azure/AWS/GCP mapping, security, failure/DR, FinOps trade-offs, and architect interview prompts.
          </p>
        </div>
        <span className="badge info">{caseStudies.length} Blueprints</span>
      </div>

      <div className="grid-2 mt" style={{ gap: 12, alignItems: 'start' }}>
        <div style={{ display: 'grid', gap: 8 }}>
          {caseStudies.map((cs) => (
            <div
              key={cs.key}
              className="card"
              style={{
                background: active?.key === cs.key ? 'rgba(56,189,248,0.1)' : 'var(--surface-2)',
                borderColor: active?.key === cs.key ? 'rgba(56,189,248,0.5)' : undefined,
                padding: 11,
                cursor: 'pointer',
              }}
              onClick={() => setSelectedKey(cs.key)}
            >
              <strong style={{ fontSize: 13 }}>{cs.title}</strong>
              <div className="row mt" style={{ gap: 6, flexWrap: 'wrap' }}>
                <span className="badge">{cs.industry}</span>
                <span className="badge info">{cs.domain}</span>
                <span className="badge warn">{cs.difficulty}</span>
              </div>
            </div>
          ))}
        </div>

        {active && (
          <div className="card" style={{ background: 'var(--surface-2)', fontSize: 12.5, display: 'grid', gap: 10 }}>
            <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
              <h4 style={{ margin: 0 }}>{active.title}</h4>
              <button className="btn sm primary" onClick={() => onOpenInWorkshop(active)}>
                Practice in Workshop
              </button>
            </div>
            <p style={{ margin: 0 }}><strong>Requirements:</strong> {active.requirements}</p>
            <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
              {Object.entries(active.nfrs || {}).map(([k, v]) => (
                <span key={k} className="badge">{k}: {String(v)}</span>
              ))}
            </div>
            <div><strong>HLD (High-Level Design):</strong> <div className="muted" style={{ marginTop: 2 }}>{active.hld}</div></div>
            <div><strong>LLD (Low-Level Design):</strong> <div className="muted" style={{ marginTop: 2 }}>{active.lld}</div></div>
            <div><strong>Azure / AWS / GCP Mapping:</strong> <div className="muted" style={{ marginTop: 2 }}>{active.azure_aws_gcp}</div></div>
            <div><strong>Security &amp; Governance:</strong> <div className="muted" style={{ marginTop: 2 }}>{active.security_governance}</div></div>
            <div><strong>Failure Handling &amp; DR:</strong> <div className="muted" style={{ marginTop: 2 }}>{active.failure_dr}</div></div>
            <div><strong>Cost &amp; Trade-offs:</strong> <div className="muted" style={{ marginTop: 2 }}>{active.cost_tradeoffs}</div></div>
            <div>
              <strong>Interview Questions:</strong>
              <ul style={{ margin: '4px 0 0', paddingLeft: 18 }}>
                {(active.interview_questions || []).map((q: string) => <li key={q}>{q}</li>)}
              </ul>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export function ArchitectMentorPanel({ roles }: { roles: any[] }) {
  const [role, setRole] = useState('solution_architect');
  const [topic, setTopic] = useState('');
  const [question, setQuestion] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const [answer, setAnswer] = useState<any>(null);

  const ask = async () => {
    setBusy(true);
    setErr('');
    try {
      const res = await api.academyAskMentor({ role, question, context_topic: topic });
      setAnswer(res);
    } catch (e: any) {
      setErr(e?.message || 'Mentor request failed.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="card">
      <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
        <div>
          <h3 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
            <Bot size={16} color="#38bdf8" /> 11-Role AI Architect Mentor
          </h3>
          <p className="muted" style={{ margin: '4px 0 0', fontSize: 12 }}>
            Reuses CAIF's existing free <code>ProviderRegistry</code> (Ollama / free tier) with a deterministic ₹0 offline Socratic fallback when no LLM is reachable.
          </p>
        </div>
        <span className="badge ok">₹0 Mentor</span>
      </div>

      <div className="row mt" style={{ gap: 6, flexWrap: 'wrap' }}>
        {roles.map((r) => (
          <button
            key={r.id}
            className={`btn sm ${role === r.id ? 'primary' : ''}`}
            onClick={() => setRole(r.id)}
            title={r.focus}
          >
            {r.label}
          </button>
        ))}
      </div>
      {roles.find((r) => r.id === role) && (
        <div className="muted mt" style={{ fontSize: 12 }}>
          <strong>Active lens:</strong> {roles.find((r) => r.id === role).focus}
        </div>
      )}

      <div style={{ display: 'grid', gap: 8 }} className="mt">
        <input
          className="input"
          placeholder="Optional topic focus (e.g., SCD2 MERGE, Azure Private Endpoints, Spark Skew)..."
          value={topic}
          onChange={(e) => setTopic(e.target.value)}
        />
        <textarea
          className="input"
          rows={4}
          placeholder="Ask a question, paste your architecture assumptions, or request an interview drill..."
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
        />
        <div className="row" style={{ gap: 8 }}>
          <button className="btn sm primary" disabled={busy || !question.trim()} onClick={ask}>
            <Sparkles size={13} /> {busy ? 'Thinking...' : 'Ask Mentor'}
          </button>
        </div>
      </div>

      {err && <div className="alert err mt">{err}</div>}
      {answer && (
        <div className="card mt" style={{ background: '#0f172a', borderColor: 'rgba(56,189,248,0.4)' }}>
          <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 6, marginBottom: 8 }}>
            <strong>{answer.role_label}</strong>
            <span className={`badge ${String(answer.mode).startsWith('live') ? 'ok' : 'warn'}`}>{answer.mode}</span>
          </div>
          <div style={{ whiteSpace: 'pre-wrap', fontSize: 12.5, lineHeight: 1.55 }}>{answer.answer}</div>
        </div>
      )}
    </div>
  );
}

export function InterviewsPanel({
  questions,
  onSubmitted,
}: {
  questions: any[];
  onSubmitted: () => void;
}) {
  const [selectedId, setSelectedId] = useState('');
  const active = questions.find((q) => q.id === selectedId) || questions[0] || null;
  const [answer, setAnswer] = useState('');
  const [result, setResult] = useState<any>(null);
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  const [secsLeft, setSecsLeft] = useState(0);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    if (!running || secsLeft <= 0) return;
    const t = window.setInterval(() => setSecsLeft((s) => (s > 0 ? s - 1 : 0)), 1000);
    return () => window.clearInterval(t);
  }, [running, secsLeft]);

  const startTimer = () => {
    if (!active) return;
    setSecsLeft((active.time_limit_min || 5) * 60);
    setRunning(true);
  };

  const fmt = (s: number) => `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;

  return (
    <div className="card">
      <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
        <div>
          <h3 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
            <Timer size={16} color="#f59e0b" /> Timed Technical Interview Practice Bank
          </h3>
          <p className="muted" style={{ margin: '4px 0 0', fontSize: 12 }}>
            Rubric keywords stay hidden until submission. Every graded attempt saves honestly to your Portfolio history.
          </p>
        </div>
        <span className="badge info">{questions.length} Questions</span>
      </div>

      <div className="grid-2 mt" style={{ gap: 12, alignItems: 'start' }}>
        <div style={{ display: 'grid', gap: 8 }}>
          {questions.map((q) => (
            <div
              key={q.id}
              className="card"
              style={{
                background: active?.id === q.id ? 'rgba(56,189,248,0.1)' : 'var(--surface-2)',
                padding: 11,
                cursor: 'pointer',
              }}
              onClick={() => {
                setSelectedId(q.id);
                setAnswer('');
                setResult(null);
                setErr('');
                setRunning(false);
                setSecsLeft(0);
              }}
            >
              <div className="row" style={{ justifyContent: 'space-between', gap: 6 }}>
                <span className="badge info">{q.level}</span>
                <span className="badge"><Clock size={10} /> {q.time_limit_min} min</span>
              </div>
              <div style={{ fontSize: 12.5, marginTop: 6 }}>{q.question}</div>
            </div>
          ))}
        </div>

        {active && (
          <div className="card" style={{ background: 'var(--surface-2)', display: 'grid', gap: 10 }}>
            <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 6 }}>
              <span className="badge warn">{active.domain} · {active.level}</span>
              <div className="row" style={{ gap: 6 }}>
                <span className={`badge ${running && secsLeft < 60 ? 'danger' : 'info'}`} style={{ fontFamily: 'monospace' }}>
                  {secsLeft > 0 ? fmt(secsLeft) : `${active.time_limit_min}:00`}
                </span>
                <button className="btn sm" onClick={running ? () => setRunning(false) : startTimer}>
                  {running ? 'Pause' : 'Start Timer'}
                </button>
              </div>
            </div>
            <p style={{ margin: 0, fontSize: 13.5 }}><strong>Prompt:</strong> {active.question}</p>
            <textarea
              className="input"
              rows={7}
              placeholder="Structure: 1) Clarify NFRs -> 2) Core mechanism -> 3) Failure mode -> 4) Trade-offs..."
              value={answer}
              onChange={(e) => setAnswer(e.target.value)}
            />
            {err && <div className="alert err">{err}</div>}
            <button
              className="btn sm primary"
              disabled={busy}
              onClick={async () => {
                setBusy(true);
                setErr('');
                try {
                  const out = await api.academySubmitInterview({ question_id: active.id, answer_text: answer });
                  setResult(out);
                  setRunning(false);
                  onSubmitted();
                } catch (e: any) {
                  setErr(e?.message || 'Could not grade answer.');
                } finally {
                  setBusy(false);
                }
              }}
            >
              {busy ? 'Grading...' : 'Submit & Grade Answer'}
            </button>

            {result && (
              <div className="card" style={{ background: '#0f172a', borderColor: result.score >= 70 ? '#22c55e' : '#f59e0b' }}>
                <strong>Score: {result.score}/100</strong>
                <p style={{ fontSize: 12.5, margin: '6px 0' }}>{result.interviewer_note}</p>
                <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
                  {(result.concepts_covered || []).map((k: string) => <span key={k} className="badge ok">✓ {k}</span>)}
                  {(result.concepts_missing || []).map((k: string) => <span key={k} className="badge danger">Missing: {k}</span>)}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

export function PortfolioPanel({ data }: { data: any }) {
  if (!data) {
    return <div className="card muted">Loading honest learner portfolio &amp; readiness axes...</div>;
  }
  const s = data.summary || {};
  return (
    <div style={{ display: 'grid', gap: 14 }}>
      <div className="card">
        <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
          <h3 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
            <Award size={16} color="#22c55e" /> Unified Honest Learner Portfolio
          </h3>
          <span className="badge ok">EVIDENCE-ONLY SCORING</span>
        </div>
        <div className="alert ok mt" style={{ fontSize: 12 }}>{data.honest_policy}</div>

        <div className="grid-4 mt" style={{ gap: 10 }}>
          <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}>
            <div className="kpi-lbl">Lessons Opened</div>
            <div className="kpi-val">{s.lessons_opened ?? 0}/{s.lessons_total ?? 58}</div>
          </div>
          <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}>
            <div className="kpi-lbl">Quizzes Passed</div>
            <div className="kpi-val">{s.quizzes_passed ?? 0}</div>
          </div>
          <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}>
            <div className="kpi-lbl">Labs Validated</div>
            <div className="kpi-val">{s.labs_validated ?? 0}</div>
          </div>
          <div className="card" style={{ background: 'var(--surface-2)', padding: 10 }}>
            <div className="kpi-lbl">Practical Artifacts</div>
            <div className="kpi-val">{(s.incidents_solved ?? 0) + (s.designs_submitted ?? 0) + (s.interviews_practiced ?? 0)}</div>
          </div>
        </div>

        <h4 className="mt" style={{ marginBottom: 8, fontSize: 13 }}>5-Axis Demonstrated Readiness</h4>
        <div style={{ display: 'grid', gap: 10 }}>
          {(data.readiness_axes || []).map((ax: any) => (
            <div key={ax.skill} style={{ background: 'var(--surface-2)', padding: '8px 12px', borderRadius: 8 }}>
              <div className="row" style={{ justifyContent: 'space-between', fontSize: 12.5 }}>
                <strong>{ax.skill}</strong>
                <span className="muted">{ax.evidence} · <strong>{ax.score}%</strong></span>
              </div>
              <div style={{ height: 6, background: 'rgba(148,163,184,0.2)', borderRadius: 99, marginTop: 6, overflow: 'hidden' }}>
                <div style={{ width: `${Math.min(100, Number(ax.score) || 0)}%`, height: '100%', background: Number(ax.score) >= 75 ? '#22c55e' : (Number(ax.score) >= 35 ? '#38bdf8' : '#f59e0b') }} />
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="card">
        <h4 style={{ marginTop: 0, fontSize: 13, display: 'flex', alignItems: 'center', gap: 6 }}>
          <Database size={14} /> Saved Practical Artifact Log
        </h4>
        {(data.portfolio_artifacts || []).length === 0 ? (
          <div className="muted" style={{ fontSize: 12 }}>
            No scored simulations, design reviews, or interviews submitted yet. Complete an exercise to populate your evidence log.
          </div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead><tr><th>Type</th><th>Target</th><th>Domain</th><th>Score</th><th>Timestamp</th></tr></thead>
              <tbody>
                {(data.portfolio_artifacts || []).map((a: any) => (
                  <tr key={a.id}>
                    <td><span className="badge info">{a.type}</span></td>
                    <td><code>{a.target}</code></td>
                    <td>{a.domain}</td>
                    <td><span className={`badge ${a.score >= 75 ? 'ok' : 'warn'}`}>{a.score}%</span></td>
                    <td className="muted" style={{ fontSize: 11 }}>{a.created_at}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <div className="muted mt" style={{ fontSize: 11, display: 'flex', alignItems: 'center', gap: 6 }}>
          <CheckCircle2 size={12} /> Reading modules alone never increases any readiness axis above.
        </div>
      </div>
    </div>
  );
}
