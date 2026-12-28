import { useCallback, useEffect, useState } from 'react';
import {
  ArrowLeft,
  ArrowRight,
  Bot,
  CheckCircle2,
  Code2,
  Copy,
  Play,
  ShieldAlert,
} from 'lucide-react';
import { api } from '../api';
import { AnimatedDiagramsPanel } from './AnimatedDiagrams';

type LessonTab = 'A' | 'B' | 'C' | 'D' | 'E' | 'F' | 'G' | 'source';

const STATUS_BADGE: Record<string, { cls: string; label: string }> = {
  not_started: { cls: '', label: 'Not started' },
  in_progress: { cls: 'info', label: 'In progress' },
  completed: { cls: 'ok', label: 'Completed' },
  assessment_passed: { cls: 'ok', label: 'Assessment passed' },
  revision_required: { cls: 'warn', label: 'Revision required' },
};

const diagramForModule = (m: number): string => {
  if (m === 8) return 'spark_skew';
  if (m === 10) return 'streaming_kafka';
  if (m >= 14 && m <= 17) return 'rag_hybrid';
  if (m >= 18) return 'langgraph_mcp';
  return 'lakehouse';
};

export function AcademyLessonViewer({
  moduleNumber,
  moduleTitle,
  onProgressChanged,
}: {
  moduleNumber: number;
  moduleTitle: string;
  onProgressChanged?: () => void;
}) {
  const [lessons, setLessons] = useState<any[]>([]);
  const [activeSlug, setActiveSlug] = useState<string>('');
  const [detail, setDetail] = useState<any>(null);
  const [tab, setTab] = useState<LessonTab>('A');
  const [codeDraft, setCodeDraft] = useState('');
  const [showSolution, setShowSolution] = useState(false);
  const [labOut, setLabOut] = useState<any>(null);
  const [labBusy, setLabBusy] = useState(false);
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [quizResult, setQuizResult] = useState<any>(null);
  const [tutorQ, setTutorQ] = useState('');
  const [tutorLvl, setTutorLvl] = useState('beginner');
  const [tutorRes, setTutorRes] = useState<any>(null);
  const [tutorBusy, setTutorBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  const [showAnim, setShowAnim] = useState(true);
  const [err, setErr] = useState('');

  const loadModuleLessons = useCallback(async () => {
    setErr('');
    try {
      const r = await api.academyModuleLessons(moduleNumber);
      const list = r.lessons || [];
      setLessons(list);
      if (list.length > 0) {
        setActiveSlug((prev) => (prev && list.some((x: any) => x.slug === prev) ? prev : list[0].slug));
      } else {
        setActiveSlug('');
        setDetail(null);
      }
    } catch (e: any) {
      setErr(e?.message || 'Failed loading lessons.');
    }
  }, [moduleNumber]);

  useEffect(() => {
    loadModuleLessons();
  }, [loadModuleLessons]);

  const openLesson = useCallback(async (slug: string) => {
    if (!slug) return;
    setErr('');
    setLabOut(null);
    setQuizResult(null);
    setTutorRes(null);
    setShowSolution(false);
    setAnswers({});
    setTab('A');
    try {
      await api.academyOpenLesson(slug);
      const d = await api.academyLessonDetail(slug);
      setDetail(d);
      setCodeDraft(d.lesson_c_handson?.starter_code || d.lesson_c_handson?.code || '');
      const r = await api.academyModuleLessons(d.module_number || moduleNumber);
      setLessons(r.lessons || []);
    } catch (e: any) {
      setErr(e?.message || 'Failed opening lesson.');
    }
  }, [moduleNumber]);

  useEffect(() => {
    if (activeSlug) openLesson(activeSlug);
  }, [activeSlug, openLesson]);

  const copyCode = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1200);
    } catch {
      setCopied(false);
    }
  };

  const runLab = async () => {
    if (!detail) return;
    const runner = detail.lesson_c_handson?.lab_runner || 'manual';
    setLabBusy(true);
    setLabOut(null);
    try {
      let out: any;
      if (runner === 'sql') {
        out = await api.academyRunSqlLab(codeDraft);
      } else if (runner === 'python') {
        out = await api.academyRunPythonLab(codeDraft);
      } else if (runner === 'simulation') {
        out = await api.academySimulatePipeline(detail.lesson_c_handson?.sim_type || 'delta_scd2_merge');
      } else {
        out = { ok: true, note: 'Manual review exercise — compare your YAML/design with the Solution walkthrough.' };
      }
      setLabOut(out);
      if (out?.ok) {
        await api.academyValidateLessonLab(detail.slug);
        const r = await api.academyModuleLessons(moduleNumber);
        setLessons(r.lessons || []);
      }
    } catch (e: any) {
      setLabOut({ ok: false, error: e?.message || 'Lab execution failed.' });
    } finally {
      setLabBusy(false);
    }
  };

  const submitQuiz = async () => {
    if (!detail) return;
    try {
      const res = await api.academySubmitLessonQuiz(detail.slug, answers);
      setQuizResult(res);
      const r = await api.academyModuleLessons(moduleNumber);
      setLessons(r.lessons || []);
      if (onProgressChanged) onProgressChanged();
    } catch (e: any) {
      setErr(e?.message || 'Quiz submission failed.');
    }
  };

  const askTutor = async () => {
    if (!detail || !tutorQ.trim()) return;
    setTutorBusy(true);
    try {
      setTutorRes(await api.academyAskTutor(detail.slug, tutorQ, tutorLvl));
    } catch (e: any) {
      setTutorRes({ ok: false, error: e?.message || 'Tutor unavailable.' });
    } finally {
      setTutorBusy(false);
    }
  };

  const a = detail?.lesson_a_foundation || {};
  const b = detail?.lesson_b_internal || {};
  const c = detail?.lesson_c_handson || {};
  const d = detail?.lesson_d_enterprise || {};
  const eSec = detail?.lesson_e_troubleshooting || {};
  const f = detail?.lesson_f_architect || {};
  const g = detail?.lesson_g_assessment || {};

  return (
    <div className="card" style={{ background: 'var(--surface-2)' }}>
      <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
        <div>
          <strong style={{ fontSize: 15 }}>Module {moduleNumber}: {moduleTitle}</strong>
          <div className="muted" style={{ fontSize: 11.5 }}>{lessons.length} full structured lesson(s) · Lessons A–G teaching format · Validated assessments</div>
        </div>
        {detail?.progress && (
          <div className="row" style={{ gap: 6 }}>
            <span className={`badge ${STATUS_BADGE[detail.progress.status]?.cls || ''}`}>
              {STATUS_BADGE[detail.progress.status]?.label || detail.progress.status}
            </span>
            {detail.progress.lab_validated && <span className="badge ok">Lab passed</span>}
            {detail.progress.quiz_score !== null && <span className="badge info">Quiz: {detail.progress.quiz_score}%</span>}
          </div>
        )}
      </div>

      {err && <div className="alert err mt">{err}</div>}

      {/* Lesson selector strip */}
      <div className="row mt" style={{ gap: 6, flexWrap: 'wrap' }}>
        {lessons.map((l) => {
          const st = STATUS_BADGE[l.status] || STATUS_BADGE.not_started;
          return (
            <button
              key={l.slug}
              className={`btn sm ${activeSlug === l.slug ? 'primary' : ''}`}
              onClick={() => setActiveSlug(l.slug)}
            >
              L{l.lesson_number}: {l.title.slice(0, 34)}{l.title.length > 34 ? '…' : ''}
              {l.status === 'assessment_passed' ? ' ✓' : (l.status === 'revision_required' ? ' !' : '')}
              <span className="muted" style={{ fontSize: 10, marginLeft: 6 }}>({l.estimated_minutes}m · {st.label})</span>
            </button>
          );
        })}
      </div>

      {!detail ? (
        <p className="muted mt">No detailed lessons found for this module yet.</p>
      ) : (
        <div className="mt">
          <h4 style={{ margin: '8px 0' }}>
            Lesson {detail.module_number}.{detail.lesson_number}: {detail.title}
            <span className="badge info" style={{ marginLeft: 8 }}>{detail.difficulty}</span>
          </h4>

          {/* Lessons A–G Tab Strip */}
          <div className="row" style={{ gap: 4, flexWrap: 'wrap', marginBottom: 10 }}>
            {([
              ['A', 'A · Foundation'],
              ['B', 'B · Internals'],
              ['C', 'C · Hands-On Lab'],
              ['D', 'D · Enterprise'],
              ['E', 'E · Troubleshooting'],
              ['F', 'F · Architect'],
              ['G', 'G · Assessment'],
              ['source', 'CAIF Source'],
            ] as [LessonTab, string][]).map(([id, lbl]) => (
              <button key={id} className={`btn sm ${tab === id ? 'primary' : ''}`} onClick={() => setTab(id)}>
                {lbl}
              </button>
            ))}
          </div>

          <div className="card" style={{ background: '#0b1220', fontSize: 12.8, lineHeight: 1.55 }}>
            {tab === 'A' && (
              <div style={{ display: 'grid', gap: 10 }}>
                <div className="card" style={{ background: '#0f172a', borderLeft: '3px solid #38bdf8' }}>
                  <strong style={{ color: '#38bdf8' }}>Lecturer Briefing — Learn This Like an Architect</strong>
                  <p style={{ margin: '6px 0 0' }}>
                    Walk into this topic like I&apos;m mentoring you at a whiteboard: <em>{a.simple_explanation}</em>{' '}
                    {eSec.common_failures?.[0] ? (
                      <span>
                        In real production teams, this matters because at 2 AM engineers actually hit{' '}
                        <strong>{eSec.common_failures[0].error}</strong> ({eSec.common_failures[0].root_cause}).
                      </span>
                    ) : null}
                  </p>
                  <div className="muted mt" style={{ fontSize: 11.5 }}>
                    No locks — jump to any lesson or module (1–24) freely whenever you need this concept on the job!
                  </div>
                </div>
                <div><strong>Simple Explanation (Beginner):</strong><p style={{ margin: '4px 0' }}>{a.simple_explanation}</p></div>
                <div><strong>Technical Definition:</strong><p style={{ margin: '4px 0' }}>{a.technical_definition}</p></div>
                <div><strong>Why It Exists:</strong><p style={{ margin: '4px 0' }}>{a.why_it_exists}</p></div>
                <div className="alert ok"><strong>Real-World Analogy:</strong> {a.real_world_analogy}</div>
                <div><strong>Where Used:</strong><ul style={{ margin: '4px 0', paddingLeft: 18 }}>{(a.where_used || []).map((x: string) => <li key={x}>{x}</li>)}</ul></div>
                <div className="muted"><strong>Prerequisites:</strong> {(a.prerequisites || []).join(' · ')}</div>
              </div>
            )}

            {tab === 'B' && (
              <div style={{ display: 'grid', gap: 10 }}>
                <div><strong>Architecture:</strong><p style={{ margin: '4px 0' }}>{b.architecture}</p></div>
                <div><strong>Diagram:</strong><pre style={{ background: '#0f172a', padding: 10, borderRadius: 6, overflowX: 'auto', fontSize: 11.5 }}>{b.diagram}</pre></div>
                <div><strong>Components:</strong><ul style={{ margin: '4px 0', paddingLeft: 18 }}>{(b.components || []).map((x: string) => <li key={x}>{x}</li>)}</ul></div>
                <div><strong>Internal Execution:</strong><p style={{ margin: '4px 0' }}>{b.internal_execution}</p></div>
                <div><strong>Data Flow:</strong> <code>{b.data_flow}</code></div>
                <div><strong>Lifecycle:</strong><ul style={{ margin: '4px 0', paddingLeft: 18 }}>{(b.lifecycle || []).map((x: string) => <li key={x}>{x}</li>)}</ul></div>
                <div>
                  <button className="btn sm primary" onClick={() => setShowAnim((v) => !v)}>
                    {showAnim ? 'Hide Concept Animation' : 'Play Concept Animation (In-App)'}
                  </button>
                  {showAnim && <div className="mt"><AnimatedDiagramsPanel defaultDiagramId={diagramForModule(detail.module_number)} /></div>}
                </div>
              </div>
            )}

            {tab === 'C' && (
              <div style={{ display: 'grid', gap: 10 }}>
                <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 6 }}>
                  <strong>Hands-On Lab ({String(c.lab_runner || 'manual').toUpperCase()})</strong>
                  <div className="row" style={{ gap: 6 }}>
                    {detail.execution_badge?.execution_mode_label && (
                      <span className={`badge ${detail.execution_badge.execution_mode_label === 'ACTUAL EXECUTION' ? 'ok' : (detail.execution_badge.execution_mode_label === 'LOCAL SIMULATION' ? 'warn' : 'danger')}`}>
                        {detail.execution_badge.execution_mode_label}
                      </span>
                    )}
                    <span className="badge info">{c.language}</span>
                  </div>
                </div>
                {detail.execution_badge?.honesty_note && (
                  <div className="muted" style={{ fontSize: 11.5 }}>
                    <strong>Engine:</strong> {detail.execution_badge.engine} — {detail.execution_badge.honesty_note}
                  </div>
                )}
                <p style={{ margin: 0 }}><strong>Objective:</strong> {c.objective}</p>
                <p className="muted" style={{ margin: 0 }}><strong>Scenario:</strong> {c.scenario} · <strong>Input:</strong> {c.input_data}</p>
                <ol style={{ margin: '2px 0', paddingLeft: 18 }}>{(c.steps || []).map((s: string) => <li key={s}>{s}</li>)}</ol>

                <div>
                  <div className="row" style={{ justifyContent: 'space-between', marginBottom: 4 }}>
                    <span className="muted" style={{ fontSize: 11.5 }}>Interactive Lab Editor ({c.lab_runner})</span>
                    <div className="row" style={{ gap: 6 }}>
                      <button className="btn sm" onClick={() => copyCode(c.code || '')}><Copy size={11} /> {copied ? 'Copied!' : 'Copy Solution'}</button>
                      <button className="btn sm" onClick={() => { setShowSolution((p) => !p); if (!showSolution) setCodeDraft(c.code || ''); }}>
                        {showSolution ? 'Hide Explanation' : 'Load Solution'}
                      </button>
                      <button className="btn sm primary" disabled={labBusy} onClick={runLab}>
                        <Play size={11} /> {labBusy ? 'Running...' : (c.lab_runner === 'simulation' ? 'Run Simulation' : 'Run Lab')}
                      </button>
                    </div>
                  </div>
                  <textarea className="input" rows={9} style={{ fontFamily: 'monospace', fontSize: 12 }} value={codeDraft} onChange={(e) => setCodeDraft(e.target.value)} />
                </div>

                {labOut && (
                  labOut.ok ? (
                    <div className="card" style={{ borderColor: '#22c55e', background: '#0f172a' }}>
                      <div className="row" style={{ gap: 6 }}>
                        <span className="badge ok">Executed</span>
                        {labOut.engine && <span className="muted" style={{ fontSize: 11 }}>{labOut.engine} · {labOut.elapsed_ms} ms</span>}
                        {labOut.mode && <span className="badge warn">{labOut.mode}</span>}
                      </div>
                      {labOut.columns ? (
                        <div className="table-wrap mt">
                          <table>
                            <thead><tr>{labOut.columns.map((col: string) => <th key={col}>{col}</th>)}</tr></thead>
                            <tbody>{(labOut.rows || []).map((row: any[], ri: number) => <tr key={ri}>{row.map((v, ci) => <td key={ci}>{v === null ? <em className="muted">NULL</em> : v}</td>)}</tr>)}</tbody>
                          </table>
                        </div>
                      ) : (
                        <pre style={{ marginTop: 6, overflowX: 'auto', fontSize: 11.5 }}>{labOut.stdout || JSON.stringify(labOut, null, 2)}{labOut.result ? `\nresult = ${labOut.result}` : ''}</pre>
                      )}
                    </div>
                  ) : <div className="alert err">{labOut.error}</div>
                )}

                <div><strong>Expected Output:</strong> {c.expected_output}</div>
                <div><strong>Validation Rule:</strong> {c.validation}</div>

                {showSolution && (
                  <div className="card" style={{ background: '#0f172a' }}>
                    <strong>Line-by-Line Walkthrough</strong>
                    <div className="table-wrap mt">
                      <table>
                        <thead><tr><th>Code</th><th>Why It Matters</th></tr></thead>
                        <tbody>{(c.line_by_line || []).map((lb: any, i: number) => <tr key={i}><td><code>{lb.lines}</code></td><td>{lb.explanation}</td></tr>)}</tbody>
                      </table>
                    </div>
                    <p className="muted mt"><strong>Why this solution works:</strong> {c.solution_explanation}</p>
                  </div>
                )}
              </div>
            )}

            {tab === 'D' && (
              <div style={{ display: 'grid', gap: 8 }}>
                <div><strong>Enterprise Scenarios:</strong><ul style={{ margin: '4px 0', paddingLeft: 18 }}>{(d.scenarios || []).map((s: string) => <li key={s}>{s}</li>)}</ul></div>
                <p><strong>Production Architecture:</strong> {d.production_architecture}</p>
                <p><strong>Scalability:</strong> {d.scalability}</p>
                <p><strong>Reliability:</strong> {d.reliability}</p>
                <p><strong>Security:</strong> {d.security}</p>
                <p><strong>Governance:</strong> {d.governance}</p>
                <p><strong>Monitoring:</strong> {d.monitoring}</p>
                <p><strong>Cost Considerations:</strong> {d.cost}</p>
              </div>
            )}

            {tab === 'E' && (
              <div style={{ display: 'grid', gap: 10 }}>
                {(eSec.common_failures || []).map((fl: any, i: number) => (
                  <div key={i} className="card" style={{ background: '#0f172a', borderLeft: '3px solid #ef4444' }}>
                    <strong><ShieldAlert size={13} style={{ verticalAlign: -2 }} /> {fl.error}</strong>
                    <p className="mt"><strong>Symptom:</strong> {fl.symptom}</p>
                    <p><strong>Root Cause:</strong> {fl.root_cause}</p>
                    <p><strong>Investigation:</strong> {fl.investigation}</p>
                    <p><strong>Recovery:</strong> {fl.recovery}</p>
                    <p><strong>Permanent Prevention:</strong> {fl.prevention}</p>
                  </div>
                ))}
              </div>
            )}

            {tab === 'F' && (
              <div style={{ display: 'grid', gap: 10 }}>
                <div className="table-wrap">
                  <table>
                    <thead><tr><th>Option / Alternative</th><th>Pros</th><th>Cons</th></tr></thead>
                    <tbody>{(f.alternatives || []).map((alt: any, i: number) => <tr key={i}><td><strong>{alt.option}</strong></td><td>{alt.pros}</td><td>{alt.cons}</td></tr>)}</tbody>
                  </table>
                </div>
                <p><strong>Technology Selection Rule:</strong> {f.technology_selection}</p>
                <p><strong>Capacity Planning:</strong> {f.capacity_planning}</p>
                <p><strong>Performance Trade-offs:</strong> {f.performance_tradeoffs}</p>
                <div className="alert ok"><strong>ADR / Design Note:</strong> {f.adr_note}</div>
              </div>
            )}

            {tab === 'G' && (
              <div style={{ display: 'grid', gap: 12 }}>
                <div>
                  <strong>Knowledge Check (Server-Validated — Pass ≥ 70% to complete lesson)</strong>
                  <div style={{ display: 'grid', gap: 10 }} className="mt">
                    {(g.mcqs || []).map((q: any) => (
                      <div key={q.index} className="card" style={{ background: '#0f172a' }}>
                        <div><strong>Q{q.index + 1}. {q.question}</strong></div>
                        <div style={{ display: 'grid', gap: 4 }} className="mt">
                          {(q.options || []).map((opt: string, oi: number) => (
                            <label key={oi} className="row" style={{ gap: 8, cursor: 'pointer', fontSize: 12.2 }}>
                              <input
                                type="radio"
                                name={`q-${detail.slug}-${q.index}`}
                                checked={answers[String(q.index)] === oi}
                                onChange={() => setAnswers((p) => ({ ...p, [String(q.index)]: oi }))}
                              />
                              <span>{opt}</span>
                            </label>
                          ))}
                        </div>
                        {quizResult && (() => {
                          const fb = (quizResult.feedback || []).find((x: any) => x.index === q.index);
                          return fb ? (
                            <div className={`alert mt ${fb.is_correct ? 'ok' : 'err'}`} style={{ fontSize: 11.8 }}>
                              <strong>{fb.is_correct ? 'Correct!' : `Incorrect (correct option #${fb.correct_index + 1}).`}</strong> {fb.explanation}
                            </div>
                          ) : null;
                        })()}
                      </div>
                    ))}
                  </div>
                  <div className="mt">
                    <button className="btn sm primary" onClick={submitQuiz}>
                      <CheckCircle2 size={12} /> Submit Assessment
                    </button>
                    {quizResult && (
                      <span className={`badge ${quizResult.passed ? 'ok' : 'warn'}`} style={{ marginLeft: 8 }}>
                        Score: {quizResult.score}% ({quizResult.correct}/{quizResult.total}) — {quizResult.status}
                      </span>
                    )}
                  </div>
                </div>

                <div>
                  <strong>Practical Tasks &amp; Challenges</strong>
                  <p><strong>Coding Task:</strong> {g.coding_task}</p>
                  <p><strong>Debugging Challenge:</strong> {g.debugging_challenge}</p>
                  <p><strong>Scenario Question:</strong> {g.scenario_question}</p>
                  <p><strong>Architect Design Challenge:</strong> {g.design_challenge}</p>
                </div>

                <div>
                  <strong>Interview Questions &amp; Detailed Answers</strong>
                  <div style={{ display: 'grid', gap: 8 }} className="mt">
                    {(g.interview_qa || []).map((qa: any, i: number) => (
                      <details key={i} className="card" style={{ background: '#0f172a', padding: 10 }}>
                        <summary style={{ cursor: 'pointer', fontWeight: 600 }}>{qa.q}</summary>
                        <p className="muted mt" style={{ marginBottom: 0 }}>{qa.a}</p>
                      </details>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {tab === 'source' && (
              <div style={{ display: 'grid', gap: 10 }}>
                <strong>Verified CAIF Source References (Real Files Read Live)</strong>
                {(detail.caif_source_excerpts || []).length === 0 && <p className="muted">No source refs mapped for this lesson.</p>}
                {(detail.caif_source_excerpts || []).map((s: any) => (
                  <div key={s.path} className="card" style={{ background: '#0f172a' }}>
                    <div className="row" style={{ justifyContent: 'space-between' }}>
                      <code><Code2 size={12} style={{ verticalAlign: -2 }} /> {s.path}</code>
                      <span className={`badge ${s.verified_exists ? 'ok' : 'warn'}`}>{s.verified_exists ? `${s.line_count} lines (verified)` : 'not found'}</span>
                    </div>
                    <p className="muted" style={{ fontSize: 11.8, margin: '4px 0' }}>{s.why}</p>
                    {s.excerpt && <pre style={{ background: '#020617', padding: 8, borderRadius: 6, overflowX: 'auto', fontSize: 11, maxHeight: 240 }}>{s.excerpt}</pre>}
                  </div>
                ))}
                <div className="muted" style={{ fontSize: 11 }}>
                  <strong>Authoritative References:</strong>{' '}
                  {(detail.references || []).map((ref: any) => (
                    <span key={ref.url} style={{ marginRight: 10 }}>
                      <a href={ref.url} target="_blank" rel="noreferrer" style={{ color: '#38bdf8' }}>{ref.title}</a> ({ref.version}, verified {ref.verified})
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Ask AI Tutor (Lesson-grounded, works offline at ₹0!) */}
          <div className="card mt" style={{ background: '#0f172a' }}>
            <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 6 }}>
              <strong style={{ display: 'flex', alignItems: 'center', gap: 6 }}><Bot size={14} color="#38bdf8" /> Ask AI Tutor (Lesson-Grounded · ₹0)</strong>
              <select className="select" style={{ width: 150 }} value={tutorLvl} onChange={(e) => setTutorLvl(e.target.value)}>
                <option value="beginner">Beginner</option>
                <option value="intermediate">Intermediate</option>
                <option value="advanced">Advanced</option>
                <option value="architect">Architect</option>
              </select>
            </div>
            <div className="row mt" style={{ gap: 6 }}>
              <input
                className="input"
                style={{ flex: 1 }}
                placeholder="Ask why it exists, how it works internally, request a hint, or ask about trade-offs..."
                value={tutorQ}
                onChange={(e) => setTutorQ(e.target.value)}
              />
              <button className="btn sm primary" disabled={tutorBusy} onClick={askTutor}>{tutorBusy ? 'Thinking...' : 'Ask Tutor'}</button>
            </div>
            {tutorRes && (
              tutorRes.ok ? (
                <div className="mt" style={{ whiteSpace: 'pre-wrap', fontSize: 12.2, borderLeft: '3px solid #38bdf8', paddingLeft: 10 }}>
                  <div className="muted" style={{ fontSize: 10.5, marginBottom: 4 }}>Mode: {tutorRes.mode} · Level: {tutorRes.level}</div>
                  {tutorRes.answer}
                </div>
              ) : <div className="alert err mt">{tutorRes.error}</div>
            )}
          </div>

          {/* Prev / Next Lesson Navigation (free movement across all 24 modules — no locks!) */}
          <div className="row mt" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 6 }}>
            <button
              className="btn sm"
              disabled={!detail.prev_lesson}
              onClick={() => detail.prev_lesson && setActiveSlug(detail.prev_lesson.slug)}
            >
              <ArrowLeft size={12} /> {detail.prev_lesson ? `Prev: M${detail.prev_lesson.module_number}.${detail.prev_lesson.lesson_number}` : 'Start'}
            </button>
            <button
              className="btn sm primary"
              disabled={!detail.next_lesson}
              onClick={() => detail.next_lesson && setActiveSlug(detail.next_lesson.slug)}
            >
              {detail.next_lesson ? `Next: M${detail.next_lesson.module_number}.${detail.next_lesson.lesson_number}` : 'Finished'} <ArrowRight size={12} />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
