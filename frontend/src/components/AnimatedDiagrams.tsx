import { useEffect, useState } from 'react';
import { AlertTriangle, Pause, Play, RotateCcw, SkipForward } from 'lucide-react';

interface FlowStep {
  label: string;
  desc: string;
  activeNodes: number[];
  failNode?: number;
  metric: string;
}

interface DiagramSpec {
  id: string;
  title: string;
  domain: string;
  nodes: { id: number; title: string; sub: string; x: number; y: number }[];
  edges: [number, number][];
  steps: FlowStep[];
  failureNote: string;
}

const DIAGRAMS: DiagramSpec[] = [
  {
    id: 'lakehouse',
    title: 'End-to-End Medallion Lakehouse (Multi-Source → Gold)',
    domain: 'Data Engineering',
    nodes: [
      { id: 0, title: 'Sources', sub: 'SQL/API/Kafka', x: 10, y: 70 },
      { id: 1, title: 'Ingestion', sub: 'ADF / CDC', x: 145, y: 70 },
      { id: 2, title: 'Bronze', sub: 'Raw Delta', x: 280, y: 70 },
      { id: 3, title: 'Silver', sub: 'Clean/SCD2', x: 415, y: 70 },
      { id: 4, title: 'Gold', sub: 'BI / ML Ready', x: 550, y: 70 },
    ],
    edges: [[0, 1], [1, 2], [2, 3], [3, 4]],
    steps: [
      { label: 'Extract', desc: 'Incremental pull via watermark/CDC from OLTP, REST APIs, and Kafka.', activeNodes: [0, 1], metric: '12,400 rows/s' },
      { label: 'Land Raw (Bronze)', desc: 'Append-only immutable Parquet + _delta_log preserving replayability.', activeNodes: [1, 2], metric: 'Schema-on-read' },
      { label: 'Clean & Dedupe (Silver)', desc: 'Enforce data contracts, dedupe late events, apply ACID SCD2 MERGE.', activeNodes: [2, 3], metric: '0.02% dupes dropped' },
      { label: 'Aggregate (Gold)', desc: 'Star-schema facts/dimensions optimized with Liquid Clustering.', activeNodes: [3, 4], metric: 'p95 query 140 ms' },
    ],
    failureNote: 'Failure injection: ADF watermark advances past a failed Silver MERGE → silent data loss! Fix: gate watermark strictly On Success after row-count reconciliation.',
  },
  {
    id: 'spark_skew',
    title: 'PySpark Shuffle, Data Skew & AQE Recovery',
    domain: 'PySpark',
    nodes: [
      { id: 0, title: 'Driver', sub: 'DAG / Plan', x: 10, y: 70 },
      { id: 1, title: 'Exec 1', sub: 'Key A (2M)', x: 175, y: 20 },
      { id: 2, title: 'Exec 2', sub: 'Key NULL (28M)', x: 175, y: 120 },
      { id: 3, title: 'Shuffle', sub: 'Network Spill', x: 365, y: 70 },
      { id: 4, title: 'Output', sub: 'Balanced AQE', x: 530, y: 70 },
    ],
    edges: [[0, 1], [0, 2], [1, 3], [2, 3], [3, 4]],
    steps: [
      { label: 'DAG Submit', desc: 'Driver builds physical plan with SortMergeJoin across partitions.', activeNodes: [0], metric: '200 tasks' },
      { label: 'Map / Shuffle', desc: 'Rows hashed by customer_id across executors; Exec 1 finishes in 11s.', activeNodes: [1, 3], metric: 'Exec 1: 11s ✓' },
      { label: 'Skew Bottleneck!', desc: 'NULL/GUEST hot keys hit Exec 2 → 41 GB Shuffle Spill & OOM Exit 137.', activeNodes: [2, 3], failNode: 2, metric: 'Task 142: 2,640s!' },
      { label: 'AQE + Split NULL', desc: 'Split NULL keys + enable AQE skewJoin → balanced stages, zero OOM.', activeNodes: [1, 2, 4], metric: 'Stage done: 94s ✓' },
    ],
    failureNote: 'Failure injection: single hot key starves 199 finished tasks. Fix: split NULL/default keys + enable adaptive.skewJoin.enabled.',
  },
  {
    id: 'streaming_kafka',
    title: 'Kafka Structured Streaming, Checkpoints & DLQ',
    domain: 'Streaming',
    nodes: [
      { id: 0, title: 'Producers', sub: 'Events', x: 10, y: 70 },
      { id: 1, title: 'Kafka Topic', sub: 'Offsets/Parts', x: 150, y: 70 },
      { id: 2, title: 'Stream Engine', sub: 'Watermark', x: 300, y: 70 },
      { id: 3, title: 'DLQ', sub: 'Poison Events', x: 300, y: 155 },
      { id: 4, title: 'Sink + Ckpt', sub: 'Delta + Offset', x: 470, y: 70 },
    ],
    edges: [[0, 1], [1, 2], [2, 4], [2, 3]],
    steps: [
      { label: 'Append Event', desc: 'Producers push timestamped JSON events into partitioned Kafka topic.', activeNodes: [0, 1], metric: 'Offset +420/s' },
      { label: 'Event-Time Window', desc: 'Watermark tracks late arrivals (e.g., 10 min) inside state store.', activeNodes: [1, 2], metric: 'Lag: 1.2s' },
      { label: 'Poison Payload!', desc: 'Malformed JSON blocks partition offset indefinitely until isolated.', activeNodes: [2, 3], failNode: 2, metric: 'Lag rising!' },
      { label: 'DLQ & Checkpoint', desc: 'Bad event routed to DLQ; valid offsets committed atomically.', activeNodes: [2, 3, 4], metric: 'Lag: 0.9s ✓' },
    ],
    failureNote: 'Failure injection: retry-forever deserialization loop stalls partition. Fix: schema contract + DLQ isolation.',
  },
  {
    id: 'rag_hybrid',
    title: 'Enterprise RAG Hybrid Retrieval & Grounded Citations',
    domain: 'GenAI / RAG',
    nodes: [
      { id: 0, title: 'Docs', sub: 'Active v2026', x: 10, y: 70 },
      { id: 1, title: 'Chunk+Embed', sub: 'Metadata Tag', x: 150, y: 70 },
      { id: 2, title: 'Hybrid Index', sub: 'BM25 + Vector', x: 300, y: 70 },
      { id: 3, title: 'Reranker', sub: 'Top-20 → Top-5', x: 440, y: 70 },
      { id: 4, title: 'LLM Answer', sub: 'Cited Output', x: 565, y: 70 },
    ],
    edges: [[0, 1], [1, 2], [2, 3], [3, 4]],
    steps: [
      { label: 'Ingest & Tag', desc: 'Structure-aware chunking tags is_active=True and effective_year=2026.', activeNodes: [0, 1], metric: '512 tok/chunk' },
      { label: 'Hybrid Search', desc: 'BM25 captures exact codes (ERR-4092); vectors capture semantics.', activeNodes: [1, 2], metric: 'Recall@20: 0.94' },
      { label: 'Rerank', desc: 'Cross-encoder trims noisy hits and enforces active-version filter.', activeNodes: [2, 3], metric: 'Recall@5: 0.89' },
      { label: 'Cited Response', desc: 'LLM answers strictly from verified top-5 chunks with source links.', activeNodes: [3, 4], metric: 'Faithfulness 0.93' },
    ],
    failureNote: 'Failure injection: superseded 2023 PDFs + dense-only search cause wrong citations. Fix: metadata lifecycle filter + BM25 hybrid + rerank.',
  },
  {
    id: 'langgraph_mcp',
    title: 'LangGraph + MCP Multi-Agent State & Loop Guard',
    domain: 'Agentic AI',
    nodes: [
      { id: 0, title: 'Supervisor', sub: 'StateGraph', x: 10, y: 70 },
      { id: 1, title: 'MCP Client', sub: 'Scoped Token', x: 160, y: 70 },
      { id: 2, title: 'MCP Server', sub: 'Tool Exec', x: 310, y: 70 },
      { id: 3, title: 'Guardrail', sub: 'Cycle/Quota', x: 310, y: 155 },
      { id: 4, title: 'Checkpoint', sub: 'SQLite WAL', x: 470, y: 70 },
    ],
    edges: [[0, 1], [1, 2], [2, 4], [2, 3]],
    steps: [
      { label: 'Plan & Route', desc: 'Supervisor reads typed state and delegates to specialist node.', activeNodes: [0, 1], metric: 'recursion <= 25' },
      { label: 'MCP Tool Call', desc: 'Read-only least-privilege token invokes declared MCP tool.', activeNodes: [1, 2], metric: 'HTTP 200' },
      { label: 'Loop Detected!', desc: 'Repeated failing 404 call hashes match → circuit breaker halts loop.', activeNodes: [2, 3], failNode: 2, metric: 'Halted @ retry 2!' },
      { label: 'Persist State', desc: 'Clean checkpoint saved to SQLite WAL; owner alerted if waiting.', activeNodes: [0, 3, 4], metric: 'Crash-safe ✓' },
    ],
    failureNote: 'Failure injection: missing recursion_limit + retry on 404 drains daily quota. Fix: classify errors, hash tool calls, least-privilege scopes.',
  },
];

export function AnimatedDiagramsPanel({ defaultDiagramId }: { defaultDiagramId?: string } = {}) {
  const [selectedId, setSelectedId] = useState(defaultDiagramId || DIAGRAMS[0].id);
  const [stepIdx, setStepIdx] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [injectFail, setInjectFail] = useState(false);

  useEffect(() => {
    if (defaultDiagramId && DIAGRAMS.some((d) => d.id === defaultDiagramId)) {
      setSelectedId(defaultDiagramId);
      setStepIdx(0);
      setInjectFail(false);
      setPlaying(true);
    }
  }, [defaultDiagramId]);

  const spec = DIAGRAMS.find((d) => d.id === selectedId) || DIAGRAMS[0];
  const step = spec.steps[Math.min(stepIdx, spec.steps.length - 1)];

  useEffect(() => {
    if (!playing) return;
    const t = setInterval(() => setStepIdx((i) => (i + 1) % spec.steps.length), 2400);
    return () => clearInterval(t);
  }, [playing, spec.steps.length]);

  const changeDiagram = (id: string) => {
    setSelectedId(id);
    setStepIdx(0);
    setInjectFail(false);
    setPlaying(true);
  };

  return (
    <div className="card">
      <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
        <div>
          <h3 style={{ margin: 0 }}>Interactive Animated Architecture &amp; Failure Flow</h3>
          <p className="muted" style={{ fontSize: 12, margin: '4px 0 0' }}>
            Step-by-step live state transitions showing data movement, bottlenecks, failure injection, and recovery.
          </p>
        </div>
        <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}>
          {DIAGRAMS.map((d) => (
            <button key={d.id} className={`btn sm ${selectedId === d.id ? 'primary' : ''}`} onClick={() => changeDiagram(d.id)}>
              {d.domain}
            </button>
          ))}
        </div>
      </div>

      <div className="card mt" style={{ background: '#0b1220', padding: 14 }}>
        <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8, marginBottom: 10 }}>
          <strong>{spec.title}</strong>
          <div className="row" style={{ gap: 6 }}>
            <button className="btn sm" onClick={() => setPlaying((p) => !p)}>{playing ? <><Pause size={12} /> Pause</> : <><Play size={12} /> Play</>}</button>
            <button className="btn sm" onClick={() => setStepIdx((i) => (i + 1) % spec.steps.length)}><SkipForward size={12} /> Step</button>
            <button className={`btn sm ${injectFail ? 'danger' : ''}`} onClick={() => { setInjectFail((f) => !f); setStepIdx(2); setPlaying(false); }}>
              <AlertTriangle size={12} /> {injectFail ? 'Clear Failure' : 'Inject Failure'}
            </button>
            <button className="btn sm" onClick={() => { setStepIdx(0); setInjectFail(false); setPlaying(true); }}><RotateCcw size={12} /> Reset</button>
          </div>
        </div>

        <svg viewBox="0 0 680 215" style={{ width: '100%', height: 'auto', display: 'block' }}>
          <defs>
            <marker id="arr" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
              <path d="M0,0 L8,4 L0,8 Z" fill="#38bdf8" />
            </marker>
          </defs>
          {spec.edges.map(([a, b], idx) => {
            const n1 = spec.nodes.find((n) => n.id === a)!;
            const n2 = spec.nodes.find((n) => n.id === b)!;
            const active = step.activeNodes.includes(a) || step.activeNodes.includes(b);
            return (
              <line
                key={idx}
                x1={n1.x + 108} y1={n1.y + 26}
                x2={n2.x} y2={n2.y + 26}
                stroke={active ? '#38bdf8' : '#334155'}
                strokeWidth={active ? 3 : 2}
                strokeDasharray={active ? '8 5' : undefined}
                markerEnd="url(#arr)"
              />
            );
          })}
          {spec.nodes.map((n) => {
            const isActive = step.activeNodes.includes(n.id);
            const isFail = (injectFail || step.failNode === n.id) && step.failNode === n.id;
            const stroke = isFail ? '#ef4444' : (isActive ? '#38bdf8' : '#475569');
            const fill = isFail ? 'rgba(239,68,68,0.18)' : (isActive ? 'rgba(56,189,248,0.14)' : '#1e293b');
            return (
              <g key={n.id}>
                <rect x={n.x} y={n.y} width={108} height={52} rx={8} fill={fill} stroke={stroke} strokeWidth={isActive || isFail ? 2.5 : 1.5} />
                <text x={n.x + 54} y={n.y + 22} textAnchor="middle" fill="#f8fafc" fontSize="11.5" fontWeight="700">{n.title}</text>
                <text x={n.x + 54} y={n.y + 38} textAnchor="middle" fill="#94a3b8" fontSize="9.5">{n.sub}</text>
              </g>
            );
          })}
        </svg>

        <div className="row mt" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8, borderTop: '1px solid #1e293b', paddingTop: 10 }}>
          <div style={{ fontSize: 12.5 }}>
            <span className="badge info" style={{ marginRight: 8 }}>Step {stepIdx + 1}/{spec.steps.length}: {step.label}</span>
            <span>{step.desc}</span>
          </div>
          <span className={`badge ${step.failNode !== undefined ? 'danger' : 'ok'}`}>{step.metric}</span>
        </div>
        {injectFail && <div className="alert err mt" style={{ marginBottom: 0 }}>{spec.failureNote}</div>}
      </div>
    </div>
  );
}
