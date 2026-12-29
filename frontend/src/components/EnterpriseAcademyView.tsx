import { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  Bookmark,
  BookOpen,
  CheckCircle2,
  Code2,
  Cpu,
  Database,
  FileText,
  FolderGit2,
  GraduationCap,
  Layers,
  RefreshCw,
  Search,
  ShieldCheck,
} from 'lucide-react';
import { api } from '../api';
import {
  ArchitectMentorPanel,
  CaifLiveExplorerPanel,
  CaseStudiesPanel,
  CloudMatrixPanel,
  InterviewsPanel,
  LearningPathPanel,
  PortfolioPanel,
} from './AcademyArchitectPanels';
import { AcademyLessonViewer } from './AcademyLessonViewer';
import { LiveProductionExperiencePanel, RealProductionIncidentsPanel } from './AcademyProductionPanel';
import { EngineeringEvaluationCard, HandsOnWorkbenchPanel } from './AcademyWorkbenchPanel';
import { AnimatedDiagramsPanel } from './AnimatedDiagrams';
import { AcademyView } from './StudioViews';

type AcademySection =
  | 'path'
  | 'home'
  | 'cloud_matrix'
  | 'de'
  | 'genai'
  | 'agentic'
  | 'animations'
  | 'sql_lab'
  | 'coverage'
  | 'caif_live'
  | 'live_prod'
  | 'workbench'
  | 'real_prod_incidents'
  | 'case_studies'
  | 'incidents'
  | 'simulator'
  | 'design'
  | 'journal'
  | 'adrs'
  | 'source'
  | 'github_cases'
  | 'mentor'
  | 'interviews'
  | 'portfolio'
  | 'progress'
  | 'competencies';

const TOP_TABS: { id: string; label: string; defaultSection: AcademySection; items: { id: AcademySection; label: string }[] }[] = [
  {
    id: 'learn',
    label: 'Learning Path',
    defaultSection: 'path',
    items: [
      { id: 'path', label: 'Levels 1–6' },
      { id: 'home', label: 'Start & 2h Guide' },
      { id: 'cloud_matrix', label: 'Cloud Matrix & Docs' },
    ],
  },
  {
    id: 'curriculum',
    label: 'Curriculum',
    defaultSection: 'de',
    items: [
      { id: 'de', label: 'Data Eng (1–13)' },
      { id: 'genai', label: 'GenAI (14–17)' },
      { id: 'agentic', label: 'Agentic AI (18–24)' },
      { id: 'animations', label: 'Diagrams' },
    ],
  },
  {
    id: 'labs',
    label: 'Labs & Engines',
    defaultSection: 'sql_lab',
    items: [
      { id: 'sql_lab', label: 'DuckDB & Python Labs' },
      { id: 'coverage', label: 'Engines & Coverage' },
    ],
  },
  {
    id: 'live_caif',
    label: 'Live CAIF Data',
    defaultSection: 'live_prod',
    items: [
      { id: 'live_prod', label: 'Live Production Experience' },
      { id: 'workbench', label: 'Hands-on Workbench' },
      { id: 'caif_live', label: 'DB Lineage Explorer' },
      { id: 'journal', label: 'Agent Logs' },
      { id: 'adrs', label: 'Decisions (ADRs)' },
      { id: 'source', label: 'Source Code' },
    ],
  },
  {
    id: 'architecture',
    label: 'Architecture',
    defaultSection: 'case_studies',
    items: [
      { id: 'case_studies', label: '8 Case Studies' },
      { id: 'design', label: 'Design Workshop' },
      { id: 'github_cases', label: 'GitHub Repos' },
    ],
  },
  {
    id: 'incidents',
    label: 'Incidents',
    defaultSection: 'real_prod_incidents',
    items: [
      { id: 'real_prod_incidents', label: 'Live CAIF Incidents' },
      { id: 'incidents', label: 'Incident Library' },
      { id: 'simulator', label: 'Simulator' },
    ],
  },
  {
    id: 'mentor_portfolio',
    label: 'Mentor & Portfolio',
    defaultSection: 'mentor',
    items: [
      { id: 'mentor', label: '11-Role AI Mentor' },
      { id: 'interviews', label: 'Timed Interviews' },
      { id: 'portfolio', label: 'Portfolio' },
      { id: 'competencies', label: 'Skills Matrix' },
      { id: 'progress', label: 'Saved & Done' },
    ],
  },
];

export function EnterpriseAcademyView({ onProduced }: { onProduced: () => void }) {
  const [section, setSection] = useState<AcademySection>('path');
  const [learningPath, setLearningPath] = useState<any>(null);
  const [labDatasets, setLabDatasets] = useState<any[]>([]);
  const [activeDataset, setActiveDataset] = useState('orders');
  const [caifExplorer, setCaifExplorer] = useState<any>(null);
  const [caseStudies, setCaseStudies] = useState<any[]>([]);
  const [mentorRoles, setMentorRoles] = useState<any[]>([]);
  const [interviews, setInterviews] = useState<any[]>([]);
  const [portfolio, setPortfolio] = useState<any>(null);
  const [critiqueOut, setCritiqueOut] = useState<any>(null);
  const [traceJobId, setTraceJobId] = useState('');
  const [overview, setOverview] = useState<any>(null);
  const [modules, setModules] = useState<any[]>([]);
  const [selectedMod, setSelectedMod] = useState<any>(null);
  const [incidents, setIncidents] = useState<any[]>([]);
  const [selectedInc, setSelectedInc] = useState<any>(null);
  const [domainFilter, setDomainFilter] = useState('');
  const [search, setSearch] = useState('');
  const [journal, setJournal] = useState<any[]>([]);
  const [adrs, setAdrs] = useState<any[]>([]);
  const [sourceIndex, setSourceIndex] = useState<any[]>([]);
  const [sourceFile, setSourceFile] = useState<any>(null);
  const [sims, setSims] = useState<any[]>([]);
  const [activeSim, setActiveSim] = useState<any>(null);
  const [unlockedClues, setUnlockedClues] = useState<string[]>([]);
  const [simForm, setSimForm] = useState({ hypothesis: '', l1: '', l2: '', l3: '' });
  const [simResult, setSimResult] = useState<any>(null);
  const [challenges, setChallenges] = useState<any[]>([]);
  const [activeCh, setActiveCh] = useState<any>(null);
  const [chForm, setChForm] = useState({ response: '', tradeoffs: '' });
  const [chResult, setChResult] = useState<any>(null);
  const [compData, setCompData] = useState<any>(null);
  const [coverageData, setCoverageData] = useState<any>(null);
  const [capData, setCapData] = useState<any>(null);
  const [guided, setGuided] = useState<any>(null);
  const [sqlQuery, setSqlQuery] = useState(
    "SELECT COALESCE(customer_id, 'NULL') AS key_id, COUNT(*) AS order_cnt, ROUND(SUM(amount), 2) AS total_amt\nFROM orders\nGROUP BY 1\nORDER BY order_cnt DESC"
  );
  const [sqlOut, setSqlOut] = useState<any>(null);
  const [pyCode, setPyCode] = useState(
    "# Deduplicate sample `events` by id and aggregate paid total (NULL-safe)\nseen = set()\ndedup = []\nfor e in events:\n    if e['id'] not in seen:\n        seen.add(e['id'])\n        dedup.append(e)\nnull_cnt = sum(1 for e in dedup if e['cust'] is None)\nresult = {'dedup_count': len(dedup), 'null_customers': null_cnt, 'total_amt': sum(e['amt'] for e in dedup)}\nprint('Processed:', result)"
  );
  const [pyOut, setPyOut] = useState<any>(null);
  const [simType, setSimType] = useState('spark_skew_aqe');
  const [pipeSimOut, setPipeSimOut] = useState<any>(null);
  const [msg, setMsg] = useState('');
  const [busy, setBusy] = useState(false);

  const loadSection = useCallback(async () => {
    try {
      if (section === 'path' || section === 'cloud_matrix') {
        setLearningPath(await api.academyLearningPath());
      } else if (section === 'home') {
        const [ov, gs] = await Promise.all([api.academyOverview(), api.academyGuidedSession(120).catch(() => null)]);
        setOverview(ov);
        if (gs) setGuided(gs);
      } else if (section === 'sql_lab') {
        if (labDatasets.length === 0) {
          const ds = await api.academyLabDatasets();
          setLabDatasets(ds.datasets || []);
        }
      } else if (section === 'caif_live') {
        setCaifExplorer(await api.academyCaifLiveExplorer());
      } else if (section === 'case_studies') {
        const r = await api.academyCaseStudies();
        setCaseStudies(r.case_studies || []);
      } else if (section === 'mentor') {
        if (mentorRoles.length === 0) {
          const r = await api.academyMentorRoles();
          setMentorRoles(r.roles || []);
        }
      } else if (section === 'interviews') {
        const r = await api.academyInterviews();
        setInterviews(r.questions || []);
      } else if (section === 'portfolio') {
        setPortfolio(await api.academyPortfolio());
      } else if (section === 'de' || section === 'genai' || section === 'agentic' || section === 'progress') {
        const track = section === 'de' ? 'data_engineering' : section === 'genai' ? 'genai' : section === 'agentic' ? 'agentic_ai' : undefined;
        const r = await api.academyModules(track, search || undefined);
        setModules(r.modules || []);
      } else if (section === 'incidents') {
        const r = await api.academyIncidents(domainFilter || undefined, search || undefined);
        setIncidents(r.incidents || []);
      } else if (section === 'journal') {
        const r = await api.academyJournal(search || undefined);
        setJournal(r.entries || []);
      } else if (section === 'adrs') {
        const r = await api.academyAdrs();
        setAdrs(r.adrs || []);
      } else if (section === 'source') {
        const r = await api.academySource('');
        setSourceIndex(r.files || []);
      } else if (section === 'simulator') {
        const r = await api.academySimulations();
        setSims(r.simulations || []);
      } else if (section === 'design') {
        const [r, csRes] = await Promise.all([api.academyDesignChallenges(), api.academyCaseStudies().catch(() => ({ case_studies: [] }))]);
        const base = r.challenges || [];
        const existingKeys = new Set(base.map((x: any) => x.key));
        const extra = (csRes.case_studies || []).filter((x: any) => !existingKeys.has(x.key));
        setChallenges([...base, ...extra]);
      } else if (section === 'competencies') {
        setCompData(await api.academyCompetencies());
      } else if (section === 'coverage') {
        const [cov, cap] = await Promise.all([api.academyCoverageMatrix(), api.academyCapabilities(true)]);
        setCoverageData(cov);
        setCapData(cap);
      }
    } catch (e: any) {
      setMsg(e?.message || 'Failed loading Academy data.');
    }
  }, [section, domainFilter, search, labDatasets.length, mentorRoles.length]);

  useEffect(() => {
    loadSection();
  }, [loadSection]);

  const toggleProgress = async (mod: any, field: 'completed' | 'saved') => {
    try {
      const nextVal = !mod[field];
      await api.saveAcademyProgress({ item_type: 'module', item_id: mod.id, [field]: nextVal });
      setModules((prev) => prev.map((m) => (m.id === mod.id ? { ...m, [field]: nextVal } : m)));
      if (selectedMod?.id === mod.id) setSelectedMod({ ...selectedMod, [field]: nextVal });
    } catch (e: any) {
      setMsg(e?.message || 'Could not save progress.');
    }
  };

  const runCapture = async () => {
    setBusy(true);
    setMsg('');
    try {
      const res = await api.captureAcademyJournal();
      setMsg(`Captured ${res.added} new experience(s), merged ${res.deduplicated_updates} duplicate(s) from live CAIF execution tables (total: ${res.total_journal_entries}).`);
      await loadSection();
    } catch (e: any) {
      setMsg(e?.message || 'Capture failed.');
    } finally {
      setBusy(false);
    }
  };

  const openSourceFile = async (p: string) => {
    try {
      const r = await api.academySource(p);
      setSourceFile(r);
    } catch (e: any) {
      setMsg(e?.message || 'Cannot open file.');
    }
  };

  return (
    <div>
      {/* Academy Header & Organized Navigation */}
      <div className="card mb">
        <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 10 }}>
          <div>
            <h3 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
              <GraduationCap size={18} color="#38bdf8" /> Architect Academy
            </h3>
            <p className="muted" style={{ margin: '4px 0 0', fontSize: 12.5 }}>
              Learn Data Engineering, Azure, ADF, Databricks, GenAI &amp; Agentic AI at your own pace — start with any module, no locks.
            </p>
          </div>
          <span className="badge ok">₹0 Local Academy</span>
        </div>

        {(() => {
          const activeGroup = TOP_TABS.find((t) => t.items.some((i) => i.id === section)) || TOP_TABS[0];
          return (
            <div className="mt" style={{ display: 'grid', gap: 8 }}>
              <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
                {TOP_TABS.map((t) => (
                  <button
                    key={t.id}
                    className={`btn ${activeGroup.id === t.id ? 'primary' : ''}`}
                    onClick={() => { setSection(t.defaultSection); setSelectedMod(null); setSelectedInc(null); setSearch(''); }}
                  >
                    {t.label}
                  </button>
                ))}
              </div>
              {activeGroup.items.length > 1 && (
                <div className="row" style={{ gap: 6, flexWrap: 'wrap', paddingTop: 4, borderTop: '1px solid rgba(148,163,184,0.18)' }}>
                  {activeGroup.items.map((it) => (
                    <button
                      key={it.id}
                      className={`btn sm ${section === it.id ? 'primary' : ''}`}
                      onClick={() => { setSection(it.id); setSelectedMod(null); setSelectedInc(null); setSearch(''); }}
                    >
                      {it.label}
                    </button>
                  ))}
                </div>
              )}
            </div>
          );
        })()}
        {msg && <div className="alert ok mt">{msg}</div>}
      </div>

      {/* NEW: LEVELS 1–6 LEARNING PATH */}
      {section === 'path' && (
        <LearningPathPanel
          data={learningPath}
          onOpenModule={async (moduleNumber, track) => {
            const target: AcademySection = track === 'data_engineering' ? 'de' : track === 'genai' ? 'genai' : 'agentic';
            setSection(target);
            try {
              const r = await api.academyModules(track);
              const list = r.modules || [];
              setModules(list);
              const found = list.find((m: any) => m.module_number === moduleNumber);
              if (found) setSelectedMod(found);
            } catch {
              /* fallback handled by loadSection */
            }
          }}
          onOpenCloudMatrix={() => setSection('cloud_matrix')}
        />
      )}

      {/* NEW: CROSS-CLOUD EQUIVALENCE & OFFICIAL DOCS */}
      {section === 'cloud_matrix' && <CloudMatrixPanel data={learningPath} />}

      {/* NEW: AUTOMATIC LIVE PRODUCTION EXPERIENCE */}
      {section === 'live_prod' && (
        <LiveProductionExperiencePanel
          initialJobId={traceJobId}
          onOpenWorkbench={(jobId) => {
            setTraceJobId(jobId);
            setSection('workbench');
          }}
        />
      )}

      {/* NEW: HANDS-ON PRODUCTION ENGINEERING WORKBENCH */}
      {section === 'workbench' && <HandsOnWorkbenchPanel initialJobId={traceJobId} />}

      {/* NEW: REAL CAIF PRODUCTION INCIDENTS */}
      {section === 'real_prod_incidents' && (
        <RealProductionIncidentsPanel
          onTraceJob={(jobId) => {
            setTraceJobId(jobId);
            setSection('live_prod');
          }}
        />
      )}

      {/* NEW: READ-ONLY LIVE CAIF PIPELINE EXPLORER */}
      {section === 'caif_live' && <CaifLiveExplorerPanel data={caifExplorer} onRefresh={loadSection} />}

      {/* NEW: 8 COMPLETE INDUSTRY ARCHITECTURE CASE STUDIES */}
      {section === 'case_studies' && (
        <CaseStudiesPanel
          caseStudies={caseStudies}
          onOpenInWorkshop={(cs) => {
            setActiveCh(cs);
            setChResult(null);
            setCritiqueOut(null);
            setChForm({ response: '', tradeoffs: '' });
            setSection('design');
          }}
        />
      )}

      {/* NEW: 7-ROLE AI ARCHITECT MENTOR */}
      {section === 'mentor' && <ArchitectMentorPanel roles={mentorRoles} />}

      {/* NEW: TIMED INTERVIEWS */}
      {section === 'interviews' && <InterviewsPanel questions={interviews} onSubmitted={loadSection} />}

      {/* NEW: UNIFIED HONEST LEARNER PORTFOLIO */}
      {section === 'portfolio' && (
        <>
          <PortfolioPanel data={portfolio} />
          <EngineeringEvaluationCard />
        </>
      )}

      {/* ACADEMY HOME */}
      {section === 'home' && overview && (
        <div>
          <div className="grid-4 mb">
            <div className="card" style={{ background: 'var(--surface-2)' }}>
              <div className="kpi-lbl">Structured Modules</div>
              <div className="kpi-val">{overview.modules_total}</div>
              <div className="muted" style={{ fontSize: 11 }}>DE {overview.modules_by_track?.data_engineering} · GenAI {overview.modules_by_track?.genai} · Agentic {overview.modules_by_track?.agentic_ai}</div>
            </div>
            <div className="card" style={{ background: 'var(--surface-2)' }}>
              <div className="kpi-lbl">Production Incidents</div>
              <div className="kpi-val">{overview.incidents_total}</div>
              <div className="muted" style={{ fontSize: 11 }}>Verified industry + real CAIF fixes</div>
            </div>
            <div className="card" style={{ background: 'var(--surface-2)' }}>
              <div className="kpi-lbl">Experience Journal</div>
              <div className="kpi-val">{overview.journal_total}</div>
              <div className="muted" style={{ fontSize: 11 }}>Live from CAIF agent execution tables</div>
            </div>
            <div className="card" style={{ background: 'var(--surface-2)' }}>
              <div className="kpi-lbl">Modules Completed</div>
              <div className="kpi-val">{overview.completed_modules}/{overview.modules_total}</div>
              <div className="muted" style={{ fontSize: 11 }}>Saved lessons: {overview.saved_items}</div>
            </div>
          </div>

          <div className="grid-2">
            <div className="card">
              <h3><BookOpen size={15} style={{ verticalAlign: -2 }} /> Recommended Next Lesson</h3>
              {overview.recommended_next ? (
                <div className="mt">
                  <div className="row" style={{ gap: 6, marginBottom: 6 }}>
                    <span className="badge info">Module {overview.recommended_next.module_number}</span>
                    <span className="badge ok">{overview.recommended_next.level}</span>
                  </div>
                  <strong style={{ fontSize: 15 }}>{overview.recommended_next.title}</strong>
                  <div className="mt">
                    <button className="btn sm primary" onClick={() => setSection(overview.recommended_next.track === 'data_engineering' ? 'de' : overview.recommended_next.track === 'genai' ? 'genai' : 'agentic')}>
                      Open Track
                    </button>
                  </div>
                </div>
              ) : <p className="muted">All modules completed!</p>}
            </div>

            <div className="card">
              <h3><AlertTriangle size={15} style={{ verticalAlign: -2 }} /> Latest Production Incidents</h3>
              <div style={{ display: 'grid', gap: 6 }} className="mt">
                {(overview.recent_incidents || []).map((i: any) => (
                  <div key={i.id} className="row" style={{ justifyContent: 'space-between', fontSize: 12.5 }}>
                    <span>{i.title}</span>
                    <span className={`badge ${i.source_type === 'actual_caif_execution' ? 'info' : 'warn'}`}>{i.domain}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className="card mt">
            <h3 style={{ margin: 0 }}>Step-by-Step Architect Path (Jump Anywhere — Zero Locks)</h3>
            <p className="muted" style={{ fontSize: 12, marginTop: 4 }}>
              Follow this recommended sequence from fundamentals to Enterprise Solution Architect, OR click any track below to jump directly to the topic you need right now.
            </p>
            <div className="grid-4 mt">
              <div className="card" style={{ background: 'var(--surface-2)', cursor: 'pointer' }} onClick={() => setSection('de')}>
                <span className="badge info">Step 1 · M1–M5</span>
                <div className="mt"><strong>Foundations &amp; Azure</strong></div>
                <div className="muted" style={{ fontSize: 11.5 }}>OLTP/OLAP, SQL, Python, Architecture, ADLS &amp; RBAC</div>
              </div>
              <div className="card" style={{ background: 'var(--surface-2)', cursor: 'pointer' }} onClick={() => setSection('de')}>
                <span className="badge info">Step 2 · M6–M10</span>
                <div className="mt"><strong>Core Pipelines &amp; Spark</strong></div>
                <div className="muted" style={{ fontSize: 11.5 }}>ADF, Databricks, PySpark Skew, Delta ACID, Kafka DLQ</div>
              </div>
              <div className="card" style={{ background: 'var(--surface-2)', cursor: 'pointer' }} onClick={() => setSection('de')}>
                <span className="badge ok">Step 3 · M11–M13</span>
                <div className="mt"><strong>Enterprise Architect</strong></div>
                <div className="muted" style={{ fontSize: 11.5 }}>Parquet, Observability, DataOps, Sizing &amp; RPO/RTO</div>
              </div>
              <div className="card" style={{ background: 'var(--surface-2)', cursor: 'pointer' }} onClick={() => setSection('agentic')}>
                <span className="badge warn">Step 4 · M14–M24</span>
                <div className="mt"><strong>GenAI, RAG &amp; Agents</strong></div>
                <div className="muted" style={{ fontSize: 11.5 }}>LLMs, Hybrid RAG, LangGraph, MCP, Multi-Agent &amp; Security</div>
              </div>
            </div>
          </div>

          {guided?.ok && (
            <div className="card mt">
              <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
                <h3 style={{ margin: 0 }}>2-Hour Guided Learning Session ({guided.session_minutes} min)</h3>
                <div className="row" style={{ gap: 6 }}>
                  <span className="badge ok">Passed: {guided.lessons_passed}/{guided.lessons_total}</span>
                  <span className="badge info">Logged: {guided.total_time_logged_minutes} min</span>
                  <span className="badge warn">{guided.selected_lesson?.execution_mode_label}</span>
                </div>
              </div>
              <p className="muted mt" style={{ fontSize: 12.5 }}>
                Recommended Focus: <strong>M{guided.selected_lesson?.module_number}.{guided.selected_lesson?.lesson_number} {guided.selected_lesson?.title}</strong>
              </p>
              <div className="table-wrap mt">
                <table>
                  <thead><tr><th>Window</th><th>Phase</th><th>Tab</th><th>Goal</th></tr></thead>
                  <tbody>
                    {(guided.blocks || []).map((blk: any) => (
                      <tr key={blk.window}>
                        <td><code>{blk.window}</code></td>
                        <td><strong>{blk.phase}</strong></td>
                        <td><span className="badge">{blk.tab}</span></td>
                        <td className="muted" style={{ fontSize: 11.5 }}>{blk.goal}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <div className="mt">
                <button className="btn sm primary" onClick={() => {
                  const mn = guided.selected_lesson?.module_number || 1;
                  setSection(mn <= 13 ? 'de' : (mn <= 17 ? 'genai' : 'agentic'));
                }}>
                  Start Guided Session
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* CURRICULUM MODULES (DE / GenAI / Agentic AI / Progress) */}
      {(section === 'de' || section === 'genai' || section === 'agentic' || section === 'progress') && (
        <div className="card">
          <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
            <h3>
              {section === 'de' && <><Database size={15} style={{ verticalAlign: -2 }} /> Data Engineering Academy (Modules 1–13)</>}
              {section === 'genai' && <><Cpu size={15} style={{ verticalAlign: -2 }} /> Generative AI Academy (Modules 14–17)</>}
              {section === 'agentic' && <><Layers size={15} style={{ verticalAlign: -2 }} /> Agentic AI &amp; MCP Academy (Modules 18–24)</>}
              {section === 'progress' && <><CheckCircle2 size={15} style={{ verticalAlign: -2 }} /> My Learning Progress &amp; Saved Lessons</>}
            </h3>
            <div className="row" style={{ gap: 6 }}>
              <Search size={14} className="muted" />
              <input className="input" style={{ width: 220 }} placeholder="Search modules or topics..." value={search} onChange={(e) => setSearch(e.target.value)} />
            </div>
          </div>

          <div className="grid-2 mt">
            <div style={{ display: 'grid', gap: 10 }}>
              {(section === 'progress' ? modules.filter((m) => m.completed || m.saved) : modules).map((m) => (
                <div
                  key={m.id}
                  className="card"
                  style={{ background: selectedMod?.id === m.id ? 'rgba(56,189,248,0.08)' : 'var(--surface-2)', cursor: 'pointer', padding: 12 }}
                  onClick={() => setSelectedMod(m)}
                >
                  <div className="row" style={{ justifyContent: 'space-between', gap: 6 }}>
                    <strong>Module {m.module_number}: {m.title}</strong>
                    <span className="badge info">{m.level}</span>
                  </div>
                  <p className="muted" style={{ fontSize: 12, margin: '6px 0' }}>{m.summary}</p>
                  <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
                    {(m.topics || []).slice(0, 4).map((t: string) => <span key={t} className="badge">{t}</span>)}
                    {m.completed && <span className="badge ok">Completed</span>}
                    {m.saved && <span className="badge warn">Saved</span>}
                  </div>
                </div>
              ))}
              {section === 'progress' && modules.filter((m) => m.completed || m.saved).length === 0 && (
                <p className="muted">No saved or completed lessons yet. Open any track and mark progress.</p>
              )}
            </div>

            <div>
              {selectedMod ? (
                <div style={{ display: 'grid', gap: 10 }}>
                  <div className="row" style={{ justifyContent: 'flex-end', gap: 6 }}>
                    <button className={`btn sm ${selectedMod.saved ? 'primary' : ''}`} onClick={() => toggleProgress(selectedMod, 'saved')}>
                      <Bookmark size={12} /> {selectedMod.saved ? 'Saved Module' : 'Save Module'}
                    </button>
                  </div>
                  <AcademyLessonViewer
                    moduleNumber={selectedMod.module_number}
                    moduleTitle={selectedMod.title}
                    onProgressChanged={loadSection}
                  />
                </div>
              ) : (
                <div className="card muted" style={{ background: 'var(--surface-2)' }}>Select any module (1–24) on the left to open its full interactive Lessons A–G teaching workspace, runnable labs, real CAIF source excerpts, AI Tutor, and validated knowledge checks.</div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* PRODUCTION INCIDENT LIBRARY */}
      {section === 'incidents' && (
        <div className="card">
          <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
            <h3><AlertTriangle size={15} style={{ verticalAlign: -2 }} /> Production Incident Library ({incidents.length})</h3>
            <div className="row" style={{ gap: 8 }}>
              <select className="select" style={{ width: 150 }} value={domainFilter} onChange={(e) => setDomainFilter(e.target.value)}>
                <option value="">All Domains</option>
                <option value="ingestion">Ingestion</option>
                <option value="adf">ADF</option>
                <option value="spark">Spark</option>
                <option value="delta">Delta Lake</option>
                <option value="sql">SQL</option>
                <option value="streaming">Streaming</option>
                <option value="genai">GenAI / RAG</option>
                <option value="agentic">Agentic AI / MCP</option>
                <option value="ops">CAIF Ops</option>
              </select>
              <input className="input" style={{ width: 200 }} placeholder="Search incidents..." value={search} onChange={(e) => setSearch(e.target.value)} />
            </div>
          </div>

          <div className="grid-2 mt">
            <div style={{ display: 'grid', gap: 8 }}>
              {incidents.map((inc) => (
                <div
                  key={inc.id}
                  className="card"
                  style={{ background: selectedInc?.id === inc.id ? 'rgba(56,189,248,0.08)' : 'var(--surface-2)', cursor: 'pointer', padding: 12 }}
                  onClick={() => setSelectedInc(inc)}
                >
                  <strong>{inc.title}</strong>
                  <div className="row mt" style={{ gap: 6 }}>
                    <span className="badge info">{inc.domain}</span>
                    <span className={`badge ${inc.severity === 'critical' ? 'danger' : 'warn'}`}>{inc.severity}</span>
                    <span className={`badge ${inc.source_type === 'actual_caif_execution' ? 'ok' : ''}`}>{inc.source_type}</span>
                    <span className="badge">{inc.confidence}</span>
                  </div>
                </div>
              ))}
            </div>
            <div>
              {selectedInc ? (
                <div className="card" style={{ background: 'var(--surface-2)', fontSize: 12.5 }}>
                  <h4 style={{ marginTop: 0 }}>{selectedInc.title}</h4>
                  <div className="row" style={{ gap: 6, flexWrap: 'wrap', marginBottom: 8 }}>
                    {selectedInc.details?.lifecycle_state && <span className="badge info">State: {selectedInc.details.lifecycle_state}</span>}
                    {selectedInc.details?.evidence_level && <span className="badge ok">{selectedInc.details.evidence_level}</span>}
                    {selectedInc.details?.regression_test_path && <span className="badge ok">Test: {selectedInc.details.regression_test_path}</span>}
                    {selectedInc.details?.version_history && <span className="badge">v{selectedInc.details.version_history.length}</span>}
                  </div>
                  <p><strong>What happened:</strong> {selectedInc.details?.what_happened}</p>
                  <p><strong>Why it happens:</strong> {selectedInc.details?.why}</p>
                  <p><strong>Symptoms:</strong> {selectedInc.details?.symptoms}</p>
                  <p><strong>Root cause:</strong> {selectedInc.details?.root_cause}</p>
                  <p><strong>Evidence:</strong> {selectedInc.details?.evidence}</p>
                  <p><strong>Resolution:</strong> {selectedInc.details?.resolution_options}</p>
                  <pre style={{ background: '#0f172a', padding: 10, borderRadius: 6, overflowX: 'auto' }}>{selectedInc.details?.code_example}</pre>
                  <p><strong>Validation:</strong> {selectedInc.details?.validation}</p>
                  <p><strong>Prevention:</strong> {selectedInc.details?.prevention}</p>
                  <p><strong>Cost impact:</strong> {selectedInc.details?.cost_implications}</p>
                  <p><strong>Architect lesson:</strong> {selectedInc.details?.architect_lessons}</p>
                </div>
              ) : (
                <div className="card muted" style={{ background: 'var(--surface-2)' }}>Select an incident to walk through symptoms, evidence, root cause, fix code, prevention, and architect lessons.</div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* AUTONOMOUS ENGINEERING EXPERIENCE JOURNAL */}
      {section === 'journal' && (
        <div className="card">
          <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
            <h3><FileText size={15} style={{ verticalAlign: -2 }} /> Engineering Experience Journal ({journal.length})</h3>
            <div className="row" style={{ gap: 8 }}>
              <input className="input" style={{ width: 200 }} placeholder="Search journal..." value={search} onChange={(e) => setSearch(e.target.value)} />
              <button className="btn sm primary" disabled={busy} onClick={runCapture}>
                <RefreshCw size={12} /> {busy ? 'Capturing...' : 'Capture From CAIF Agents'}
              </button>
            </div>
          </div>
          <p className="muted" style={{ fontSize: 12 }}>Reads directly from CAIF's existing <code>agent_executions</code>, <code>quality_reports</code>, and <code>production_jobs</code> tables — deduplicated and secret-redacted.</p>
          {journal.length === 0 ? <p className="muted mt">Click "Capture From CAIF Agents" to import real verified execution experiences.</p> : (
            <div className="table-wrap mt">
              <table>
                <thead><tr><th>Experience</th><th>Agent / Tech</th><th>Outcome / Confidence</th><th>Evidence</th><th>Hits</th></tr></thead>
                <tbody>
                  {journal.map((e) => (
                    <tr key={e.id}>
                      <td><strong>{e.title}</strong><div className="muted" style={{ fontSize: 11 }}>{e.lessons}</div></td>
                      <td className="muted" style={{ fontSize: 11.5 }}>{e.agent_or_component}<div>{e.technology}</div></td>
                      <td><span className={`badge ${e.outcome === 'failure' ? 'danger' : 'ok'}`}>{e.outcome}</span> <span className="badge">{e.confidence}</span></td>
                      <td className="muted" style={{ fontSize: 11.5 }}>{e.evidence}</td>
                      <td>
                        <div>{e.occurrences}</div>
                        <button className="btn sm" style={{ marginTop: 4 }} onClick={async () => {
                          const res = await api.academyDraftIncident(e.id);
                          setMsg(res.created ? `Created draft incident '${res.incident_key}' (state: detected).` : `Draft incident already exists (${res.incident_key}).`);
                        }}>Draft Incident</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* ADRs */}
      {section === 'adrs' && (
        <div className="card">
          <h3><ShieldCheck size={15} style={{ verticalAlign: -2 }} /> Architecture Decision Records ({adrs.length})</h3>
          <div style={{ display: 'grid', gap: 10 }} className="mt">
            {adrs.map((a) => (
              <div key={a.id} className="card" style={{ background: 'var(--surface-2)', fontSize: 12.5 }}>
                <div className="row" style={{ justifyContent: 'space-between' }}>
                  <strong>{a.adr_code}: {a.title}</strong>
                  <span className="badge ok">{a.status}</span>
                </div>
                <p><strong>Problem:</strong> {a.problem}</p>
                <p><strong>Decision:</strong> {a.decision}</p>
                <p><strong>Reasoning:</strong> {a.reasoning}</p>
                <p><strong>Trade-offs:</strong> {a.trade_offs}</p>
                <div className="muted" style={{ fontSize: 11 }}>Code: {(a.code_refs || []).map((c: string) => <code key={c} style={{ marginRight: 6 }}>{c}</code>)}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* CAIF SOURCE CODE EXPLORER (Safe read-only) */}
      {section === 'source' && (
        <div className="card">
          <h3><Code2 size={15} style={{ verticalAlign: -2 }} /> CAIF Source Code Explorer (Read-Only: backend/app &amp; frontend/src)</h3>
          <div className="grid-2 mt">
            <div style={{ maxHeight: 480, overflowY: 'auto', display: 'grid', gap: 4 }}>
              {sourceIndex.map((f) => (
                <button key={f.path} className={`btn sm ${sourceFile?.path === f.path ? 'primary' : ''}`} style={{ justifyContent: 'space-between', textAlign: 'left' }} onClick={() => openSourceFile(f.path)}>
                  <code style={{ fontSize: 11 }}>{f.path}</code>
                  <span className="muted" style={{ fontSize: 10 }}>{(f.size_bytes / 1024).toFixed(1)} KB</span>
                </button>
              ))}
            </div>
            <div>
              {sourceFile ? (
                <div>
                  <div className="muted" style={{ fontSize: 11.5, marginBottom: 6 }}>
                    <code>{sourceFile.path}</code> · {sourceFile.line_count} lines {sourceFile.truncated ? '(first 350 lines shown)' : ''}
                  </div>
                  <pre style={{ background: '#0f172a', padding: 12, borderRadius: 8, maxHeight: 460, overflow: 'auto', fontSize: 11.5 }}>{sourceFile.content}</pre>
                </div>
              ) : (
                <div className="card muted" style={{ background: 'var(--surface-2)' }}>Select a source file to inspect CAIF's actual implementation safely (secrets, <code>.env</code>, and databases are hard-blocked).</div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* INTERACTIVE PRODUCTION INCIDENT SIMULATOR */}
      {section === 'simulator' && (
        <div className="card">
          <h3>Interactive Production Incident Simulator (Progressive Investigation)</h3>
          <p className="muted" style={{ fontSize: 12 }}>Root causes stay hidden until you unlock evidence, propose your hypothesis, and submit all 3 resolution levels (Immediate Recovery, Engineering Fix, Architect Prevention).</p>
          <div className="grid-2 mt">
            <div style={{ display: 'grid', gap: 8 }}>
              {sims.map((s) => (
                <div
                  key={s.key}
                  className="card"
                  style={{ background: activeSim?.key === s.key ? 'rgba(56,189,248,0.08)' : 'var(--surface-2)', cursor: 'pointer', padding: 12 }}
                  onClick={() => { setActiveSim(s); setUnlockedClues([]); setSimResult(null); setSimForm({ hypothesis: '', l1: '', l2: '', l3: '' }); }}
                >
                  <strong>{s.title}</strong>
                  <div className="row mt" style={{ gap: 6, flexWrap: 'wrap' }}>
                    <span className="badge info">{s.domain}</span>
                    <span className="badge warn">{s.difficulty}</span>
                    <span className="badge">{s.provenance_label}</span>
                    {s.best_score !== null && <span className="badge ok">Best: {s.best_score}%</span>}
                  </div>
                </div>
              ))}
            </div>
            <div>
              {activeSim ? (
                <div className="card" style={{ background: 'var(--surface-2)', fontSize: 12.5 }}>
                  <h4 style={{ marginTop: 0 }}>{activeSim.title}</h4>
                  <p>{activeSim.brief}</p>
                  <div className="row mt" style={{ gap: 6, flexWrap: 'wrap' }}>
                    {(activeSim.clues || []).map((c: any) => {
                      const open = unlockedClues.includes(c.id);
                      return (
                        <button key={c.id} className={`btn sm ${open ? 'primary' : ''}`} onClick={() => setUnlockedClues((p) => (p.includes(c.id) ? p : [...p, c.id]))}>
                          {open ? `✓ ${c.label}` : `Inspect ${c.label}`}
                        </button>
                      );
                    })}
                  </div>
                  {(activeSim.clues || []).filter((c: any) => unlockedClues.includes(c.id)).map((c: any) => (
                    <pre key={c.id} style={{ background: '#0f172a', padding: 10, borderRadius: 6, overflowX: 'auto', marginTop: 8 }}><strong>{c.label}:</strong>{'\n'}{c.content}</pre>
                  ))}
                  <div className="mt" style={{ display: 'grid', gap: 8 }}>
                    <textarea className="input" rows={2} placeholder="Your root-cause hypothesis..." value={simForm.hypothesis} onChange={(e) => setSimForm({ ...simForm, hypothesis: e.target.value })} />
                    <textarea className="input" rows={2} placeholder="Level 1 — Immediate Recovery (restore SLA safely)..." value={simForm.l1} onChange={(e) => setSimForm({ ...simForm, l1: e.target.value })} />
                    <textarea className="input" rows={2} placeholder="Level 2 — Engineering Fix (code, test, validation)..." value={simForm.l2} onChange={(e) => setSimForm({ ...simForm, l2: e.target.value })} />
                    <textarea className="input" rows={2} placeholder="Level 3 — Architect Prevention (design controls, monitoring)..." value={simForm.l3} onChange={(e) => setSimForm({ ...simForm, l3: e.target.value })} />
                    <button className="btn sm primary" onClick={async () => {
                      const out = await api.submitAcademySimulation({
                        target_key: activeSim.key, unlocked_clues: unlockedClues,
                        hypothesis: simForm.hypothesis, level1_immediate: simForm.l1,
                        level2_engineering: simForm.l2, level3_architect: simForm.l3,
                      });
                      setSimResult(out);
                      const fresh = await api.academySimulations();
                      setSims(fresh.simulations || []);
                    }}>Submit Investigation &amp; Reveal Expert Review</button>
                  </div>
                  {simResult && (
                    <div className="card mt" style={{ borderColor: '#22c55e', background: '#0f172a' }}>
                      <strong>Score: {simResult.score}/100</strong>
                      <p><strong>Expert Root Cause:</strong> {simResult.feedback?.expert_root_cause}</p>
                      <p><strong>L1:</strong> {simResult.feedback?.expert_levels?.level1_immediate}</p>
                      <p><strong>L2:</strong> {simResult.feedback?.expert_levels?.level2_engineering}</p>
                      <p><strong>L3:</strong> {simResult.feedback?.expert_levels?.level3_architect}</p>
                      <p><strong>Senior Engineer:</strong> {simResult.feedback?.senior_perspective}</p>
                      <p><strong>Solution Architect:</strong> {simResult.feedback?.architect_perspective}</p>
                    </div>
                  )}
                </div>
              ) : <div className="card muted" style={{ background: 'var(--surface-2)' }}>Select an incident simulation to investigate evidence progressively.</div>}
            </div>
          </div>
        </div>
      )}

      {/* ARCHITECT-LEVEL DESIGN CHALLENGES */}
      {section === 'design' && (
        <div className="card">
          <h3>Architect-Level Enterprise Design Challenges</h3>
          <div className="grid-2 mt">
            <div style={{ display: 'grid', gap: 8 }}>
              {challenges.map((ch) => (
                <div key={ch.key} className="card" style={{ background: activeCh?.key === ch.key ? 'rgba(56,189,248,0.08)' : 'var(--surface-2)', cursor: 'pointer', padding: 12 }} onClick={() => { setActiveCh(ch); setChResult(null); setCritiqueOut(null); setChForm({ response: '', tradeoffs: '' }); }}>
                  <strong>{ch.title}</strong>
                  <div className="row mt" style={{ gap: 6 }}>
                    <span className="badge info">{ch.domain}</span>
                    <span className="badge warn">{ch.difficulty}</span>
                  </div>
                </div>
              ))}
            </div>
            <div>
              {activeCh ? (
                <div className="card" style={{ background: 'var(--surface-2)', fontSize: 12.5 }}>
                  <h4 style={{ marginTop: 0 }}>{activeCh.title}</h4>
                  <p><strong>Requirements:</strong> {activeCh.requirements}</p>
                  <p className="muted">{activeCh.prompt}</p>
                  <textarea className="input mt" rows={5} placeholder="Architecture, data/state modeling, failure handling, security & governance..." value={chForm.response} onChange={(e) => setChForm({ ...chForm, response: e.target.value })} />
                  <textarea className="input mt" rows={3} placeholder="Cost estimation, alternatives & architectural trade-offs..." value={chForm.tradeoffs} onChange={(e) => setChForm({ ...chForm, tradeoffs: e.target.value })} />
                  <div className="row mt" style={{ gap: 8, flexWrap: 'wrap' }}>
                    <button className="btn sm" onClick={async () => {
                      setCritiqueOut(await api.academyArchitectureCritique({
                        design_text: chForm.response,
                        tradeoffs_text: chForm.tradeoffs,
                        case_key: activeCh.key,
                      }));
                    }}>Get Socratic Critique</button>
                    <button className="btn sm primary" onClick={async () => {
                      setChResult(await api.submitAcademyDesignChallenge({ target_key: activeCh.key, domain: activeCh.domain, response_text: chForm.response, tradeoffs_text: chForm.tradeoffs }));
                    }}>Submit Architecture Review</button>
                  </div>
                  {critiqueOut && (
                    <div className="card mt" style={{ background: '#0f172a', borderColor: 'rgba(56,189,248,0.45)' }}>
                      <strong>Socratic Architect Critique — Pillars Covered: {critiqueOut.score}%</strong>
                      <div className="row mt" style={{ gap: 6, flexWrap: 'wrap' }}>
                        {Object.entries(critiqueOut.pillars_covered || {}).map(([k, v]) => (
                          <span key={k} className={`badge ${v ? 'ok' : 'warn'}`}>{k}: {v ? 'addressed' : 'missing'}</span>
                        ))}
                      </div>
                      {(critiqueOut.guiding_questions || []).length > 0 && (
                        <ul style={{ margin: '8px 0 0', paddingLeft: 18, fontSize: 12 }}>
                          {critiqueOut.guiding_questions.map((q: string) => <li key={q}>{q}</li>)}
                        </ul>
                      )}
                      {critiqueOut.case_hint && <div className="muted mt" style={{ fontSize: 11.5 }}><strong>Trade-off lens:</strong> {critiqueOut.case_hint}</div>}
                    </div>
                  )}
                  {chResult && (
                    <div className="alert ok mt">
                      <strong>Rubric Coverage Score: {chResult.score}/100</strong>
                      <div className="row mt" style={{ gap: 6, flexWrap: 'wrap' }}>
                        {Object.entries(chResult.rubric_coverage || {}).map(([k, v]) => (
                          <span key={k} className={`badge ${v ? 'ok' : 'danger'}`}>{k}: {v ? 'covered' : 'missing'}</span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              ) : <div className="card muted" style={{ background: 'var(--surface-2)' }}>Select an architecture challenge to design and defend an enterprise system.</div>}
            </div>
          </div>
        </div>
      )}

      {/* INTERACTIVE ANIMATED TEACHING DIAGRAMS */}
      {section === 'animations' && <AnimatedDiagramsPanel />}

      {/* EXECUTABLE LABS (DuckDB SQL + Python DE + Local Pipeline Simulators) */}
      {section === 'sql_lab' && (
        <div style={{ display: 'grid', gap: 16 }}>
          <div className="card">
            <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
              <h3 style={{ margin: 0 }}>Executable Data Engineering SQL Lab (In-Memory DuckDB, Read-Only, ₹0)</h3>
              <span className="badge ok">ACTUAL EXECUTION</span>
            </div>
            <p className="muted" style={{ fontSize: 12, marginTop: 6 }}>
              Switch across 4 real domain datasets (<code>orders</code>, <code>banking</code>, <code>iot</code>, <code>healthcare</code>). Write/DDL/file statements are blocked safely.
            </p>
            <div className="row mt" style={{ gap: 6, flexWrap: 'wrap' }}>
              {(labDatasets.length > 0 ? labDatasets : [{ id: 'orders', label: 'Retail Orders & SCD2 Customers', presets: [] }]).map((ds: any) => (
                <button
                  key={ds.id}
                  className={`btn sm ${activeDataset === ds.id ? 'primary' : ''}`}
                  onClick={() => {
                    setActiveDataset(ds.id);
                    if (ds.presets?.[0]?.sql) setSqlQuery(ds.presets[0].sql);
                    setSqlOut(null);
                  }}
                >
                  {ds.label.split('(')[0].trim()}
                </button>
              ))}
            </div>
            <div className="row mt" style={{ gap: 6, flexWrap: 'wrap' }}>
              {((labDatasets.find((d: any) => d.id === activeDataset)?.presets) || [
                { title: 'Skew Check', level: 'L2', sql: "SELECT COALESCE(customer_id, 'NULL') AS key_id, COUNT(*) AS order_cnt, ROUND(SUM(amount), 2) AS total_amt\nFROM orders\nGROUP BY 1\nORDER BY order_cnt DESC" },
                { title: 'SCD2 History', level: 'L4', sql: "SELECT c.name, c.segment, c.is_current, c.valid_from\nFROM customers c\nWHERE c.customer_id = 'C002'\nORDER BY c.valid_from DESC" },
                { title: 'EXPLAIN Plan', level: 'L2', sql: "EXPLAIN SELECT customer_id, SUM(amount) FROM orders WHERE status = 'PAID' GROUP BY 1" },
              ]).map((p: any) => (
                <button key={p.title} className="btn sm" style={{ fontSize: 11 }} onClick={() => setSqlQuery(p.sql)}>
                  [{p.level}] {p.title}
                </button>
              ))}
            </div>
            <textarea className="input mt" rows={5} style={{ fontFamily: 'monospace' }} value={sqlQuery} onChange={(e) => setSqlQuery(e.target.value)} />
            <div className="mt">
              <button className="btn sm primary" onClick={async () => setSqlOut(await api.academyRunSqlLab(sqlQuery, activeDataset))}>Run SQL Query</button>
            </div>
            {sqlOut && (
              sqlOut.ok ? (
                <div className="mt">
                  <div className="muted" style={{ fontSize: 11.5 }}>
                    <span className="badge ok" style={{ marginRight: 6 }}>{sqlOut.execution_mode_label || 'ACTUAL EXECUTION'}</span>
                    {sqlOut.engine} · Dataset: <code>{sqlOut.dataset || activeDataset}</code> · {sqlOut.row_count} row(s) · {sqlOut.elapsed_ms} ms
                  </div>
                  {(sqlOut.tables || []).length > 0 && (
                    <div className="row mt" style={{ gap: 6, flexWrap: 'wrap', fontSize: 11 }}>
                      {sqlOut.tables.map((tb: any) => (
                        <span key={tb.name} className="badge">
                          <strong>{tb.name}</strong>: {(tb.columns || []).map((c: any) => `${c.name}:${c.type}`).join(', ')}
                        </span>
                      ))}
                    </div>
                  )}
                  <div className="table-wrap mt">
                    <table>
                      <thead><tr>{(sqlOut.columns || []).map((c: string) => <th key={c}>{c}</th>)}</tr></thead>
                      <tbody>{(sqlOut.rows || []).map((r: any[], i: number) => <tr key={i}>{r.map((v, j) => <td key={j}>{v === null ? <em className="muted">NULL</em> : v}</td>)}</tr>)}</tbody>
                    </table>
                  </div>
                </div>
              ) : <div className="alert err mt">{sqlOut.error}</div>
            )}
          </div>

          <div className="card">
            <h3>Executable Python 3.12 Data Engineering Lab (Restricted Sandbox, ₹0)</h3>
            <p className="muted" style={{ fontSize: 12 }}>
              Preloaded with <code>events</code> list (contains duplicate <code>id=2</code> and <code>cust=None</code>). Imports, file I/O, and dunder access are AST-blocked.
            </p>
            <textarea className="input mt" rows={7} style={{ fontFamily: 'monospace' }} value={pyCode} onChange={(e) => setPyCode(e.target.value)} />
            <div className="mt">
              <button className="btn sm primary" onClick={async () => setPyOut(await api.academyRunPythonLab(pyCode))}>Run Python Snippet</button>
            </div>
            {pyOut && (
              pyOut.ok ? (
                <div className="mt">
                  <div className="muted" style={{ fontSize: 11.5 }}>{pyOut.engine} · {pyOut.elapsed_ms} ms</div>
                  <pre style={{ background: '#0f172a', padding: 10, borderRadius: 6, overflowX: 'auto', marginTop: 6 }}>{pyOut.stdout || '(no stdout)'}{pyOut.result ? `\nresult = ${pyOut.result}` : ''}</pre>
                </div>
              ) : <div className="alert err mt">{pyOut.error}</div>
            )}
          </div>

          <div className="card">
            <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
              <h3 style={{ margin: 0 }}>Cloud &amp; Spark Pipeline Simulators</h3>
              <span className="badge warn">SIMULATION</span>
            </div>
            <p className="muted" style={{ fontSize: 12, marginTop: 6 }}>
              Functional local simulations for cloud/Spark technologies where Azure subscriptions or PySpark runtimes are not installed locally. Clearly labeled <code>SIMULATION</code>.
            </p>
            <div className="row mt" style={{ gap: 8, flexWrap: 'wrap' }}>
              <select className="select" style={{ width: 280 }} value={simType} onChange={(e) => setSimType(e.target.value)}>
                <option value="spark_skew_aqe">Apache Spark Skew vs AQE Split (200 tasks)</option>
                <option value="adf_watermark_partial_load">Azure Data Factory Watermark Partial Load</option>
                <option value="delta_scd2_merge">Databricks Delta SCD2 MERGE &amp; Time Travel</option>
              </select>
              <button className="btn sm primary" onClick={async () => setPipeSimOut(await api.academySimulatePipeline(simType))}>Run Simulation</button>
            </div>
            {pipeSimOut && (
              <div className="mt">
                <div className="row" style={{ gap: 6, marginBottom: 6 }}>
                  <span className="badge warn">{pipeSimOut.mode}</span>
                  <span className="muted" style={{ fontSize: 11.5 }}>{pipeSimOut.note || pipeSimOut.time_travel_note}</span>
                </div>
                <pre style={{ background: '#0f172a', padding: 10, borderRadius: 6, overflowX: 'auto', fontSize: 11.5 }}>{JSON.stringify(pipeSimOut, null, 2)}</pre>
              </div>
            )}
          </div>
        </div>
      )}

      {/* COMPLETE 14-DOMAIN LIFECYCLE COVERAGE MATRIX + 10-ENGINE CAPABILITY REGISTRY */}
      {section === 'coverage' && coverageData && (
        <div style={{ display: 'grid', gap: 16 }}>
          {capData && (
            <div className="card">
              <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
                <h3 style={{ margin: 0 }}>Multi-Engine Capability Registry ({capData.summary?.total_engines} Engines)</h3>
                <div className="row" style={{ gap: 6 }}>
                  <span className="badge ok">Actual: {capData.summary?.actual_execution}</span>
                  <span className="badge warn">Simulated: {capData.summary?.local_simulation}</span>
                  <span className="badge danger">External Req: {capData.summary?.external_platform_required}</span>
                </div>
              </div>
              <p className="muted" style={{ fontSize: 12, marginTop: 6 }}>
                Strict honesty rule: <strong>DuckDB is NEVER treated as a universal replacement</strong> for PySpark, Delta Lake, Azure Data Factory, Databricks, or Kafka.
              </p>
              <div className="table-wrap mt">
                <table>
                  <thead><tr><th>Engine</th><th>Mode</th><th>Version / Status</th><th>Hardware / Requirements</th><th>Honesty Guard &amp; Missing</th></tr></thead>
                  <tbody>
                    {(capData.engines || []).map((e: any) => (
                      <tr key={e.engine_id}>
                        <td><strong>{e.required_engine}</strong><div className="muted" style={{ fontSize: 10.5 }}>{e.installed_engine}</div></td>
                        <td><span className={`badge ${e.execution_mode_label === 'ACTUAL EXECUTION' ? 'ok' : (e.execution_mode_label === 'LOCAL SIMULATION' ? 'warn' : 'danger')}`}>{e.execution_mode_label}</span></td>
                        <td style={{ fontSize: 11.5 }}>{e.available_version}</td>
                        <td className="muted" style={{ fontSize: 11 }}>{e.hardware_requirements}</td>
                        <td className="muted" style={{ fontSize: 11 }}>
                          <div>{e.never_substitute_note}</div>
                          {(e.missing_capabilities || []).length > 0 && <div style={{ color: '#f59e0b', marginTop: 2 }}>Missing: {e.missing_capabilities[0]}</div>}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
          <div className="card">
          <h3>Engineering Lifecycle Coverage Matrix ({coverageData.total_domains} Domains)</h3>
          <div className="row mt" style={{ gap: 6, flexWrap: 'wrap' }}>
            <span className="badge ok">Live CAIF Sources: {(coverageData.caif_live_sources_connected || []).join(', ')}</span>
            <span className="badge warn">External Logs Not Connected: {(coverageData.external_sources_not_connected || []).join(' · ')}</span>
          </div>
          <div className="table-wrap mt">
            <table>
              <thead><tr><th>Lifecycle Domain</th><th>Theory</th><th>Animation</th><th>Incident</th><th>Lab/Ch</th><th>Real CAIF</th><th>Status</th></tr></thead>
              <tbody>
                {(coverageData.matrix || []).map((r: any) => (
                  <tr key={r.domain}>
                    <td><strong>{r.domain}</strong><div className="muted" style={{ fontSize: 10.5 }}>{r.observability_note}</div></td>
                    <td>{r.theory_covered ? '✓' : '—'}</td>
                    <td>{r.animated_explanation ? '✓' : '—'}</td>
                    <td>{r.incident_available ? '✓' : '—'}</td>
                    <td>{r.practical_lab_or_challenge ? '✓' : '—'}</td>
                    <td>{r.actual_caif_experience ? '✓' : '—'}</td>
                    <td><span className={`badge ${r.actual_caif_experience ? 'ok' : 'info'}`}>{r.honest_status}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
        </div>
      )}

      {/* DEMONSTRATED COMPETENCIES */}
      {section === 'competencies' && compData && (
        <div className="card">
          <h3>Demonstrated Engineering Competencies</h3>
          <p className="muted" style={{ fontSize: 12 }}>{compData.note}</p>
          <div className="row mt" style={{ gap: 8 }}>
            <span className="badge info">Practical Attempts: {compData.total_practical_attempts}</span>
            <span className="badge">Modules Marked Read: {compData.modules_marked_read}</span>
            <span className="badge warn">Recommended Next: {compData.recommended_next_challenge}</span>
          </div>
          <div className="table-wrap mt">
            <table>
              <thead><tr><th>Engineering Area</th><th>Attempts</th><th>Avg Score</th><th>Demonstrated Level</th></tr></thead>
              <tbody>
                {(compData.matrix || []).map((m: any) => (
                  <tr key={m.domain}>
                    <td><strong>{m.label}</strong></td>
                    <td>{m.attempts}</td>
                    <td>{m.attempts ? `${m.avg_score}%` : '—'}</td>
                    <td><span className={`badge ${m.level.includes('Architect') ? 'ok' : (m.level === 'Practitioner' ? 'info' : 'warn')}`}>{m.level}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* EXISTING GITHUB REPO CASE STUDIES (reused untouched!) */}
      {section === 'github_cases' && (
        <div>
          <div className="card mb">
            <h3><FolderGit2 size={15} style={{ verticalAlign: -2 }} /> Existing GitHub Project Case Studies</h3>
            <p className="muted" style={{ fontSize: 12 }}>Reuses CAIF's existing <code>GitHubAcademyService</code> inspecting your 4 repositories.</p>
          </div>
          <AcademyView onProduced={onProduced} />
        </div>
      )}
    </div>
  );
}
