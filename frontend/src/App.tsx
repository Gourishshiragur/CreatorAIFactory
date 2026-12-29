import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  BarChart3,
  BookOpen,
  Bot,
  CalendarClock,
  ChevronDown,
  ChevronRight,
  Clapperboard,
  Cpu,
  Film,
  FolderOpen,
  GraduationCap,
  HardDrive,
  LayoutDashboard,
  Menu,
  Music2,
  RefreshCw,
  Send,
  Settings,
  ShieldCheck,
  Sparkles,
  Tv,
  X,
} from 'lucide-react';
import { api } from './api';
import type { CategoryInfo, OverviewData, TabId } from './types';
import {
  AcademyView,
  AgentsView,
  AnalyticsView,
  AnimationView,
  AudioView,
  DiscoveryView,
  LibraryView,
  OverviewView,
  ProductionView,
  ProvidersView,
  PublishingView,
  SchedulerView,
} from './components/StudioViews';
import {
  ChannelsView,
  KidsSongStudioView,
  MusicIntelligenceView,
} from './components/ChannelAndSongViews';
import { ResourceManagerView, SettingsView } from './components/ResourceAndSettingsViews';
import { UnifiedStoryWorkspace } from './components/UnifiedStoryWorkspace';
import { EnterpriseAcademyView } from './components/EnterpriseAcademyView';

interface NavGroup {
  key: string;
  label?: string;
  items: { id: TabId; label: string; icon: React.ReactNode }[];
}

const NAV_GROUPS: NavGroup[] = [
  {
    key: 'home',
    items: [
      { id: 'overview', label: 'Dashboard', icon: <LayoutDashboard size={14} /> },
    ],
  },
  {
    key: 'create',
    label: 'CREATE',
    items: [
      { id: 'create_tech', label: 'Technology & Data Stories', icon: <Clapperboard size={14} /> },
      { id: 'stories', label: 'Stories & Entertainment', icon: <BookOpen size={14} /> },
      { id: 'kids_songs', label: 'Kids Songs & Music', icon: <Music2 size={14} /> },
      { id: 'create_other', label: 'Other Videos', icon: <Film size={14} /> },
    ],
  },
  {
    key: 'workspace',
    label: 'WORKSPACE',
    items: [
      { id: 'production', label: 'Projects', icon: <Clapperboard size={14} /> },
      { id: 'library', label: 'Video Library', icon: <FolderOpen size={14} /> },
      { id: 'academy', label: 'Architect Academy', icon: <GraduationCap size={14} /> },
    ],
  },
  {
    key: 'publish',
    label: 'PUBLISH & GROW',
    items: [
      { id: 'channels', label: 'YouTube Channels', icon: <Tv size={14} /> },
      { id: 'publishing', label: 'Publishing', icon: <Send size={14} /> },
      { id: 'analytics', label: 'Analytics & Growth', icon: <BarChart3 size={14} /> },
    ],
  },
  {
    key: 'system',
    label: 'AUTOMATION & SYSTEM',
    items: [
      { id: 'agents', label: 'AI Agents', icon: <Bot size={14} /> },
      { id: 'scheduler', label: 'Job Scheduler', icon: <CalendarClock size={14} /> },
      { id: 'providers', label: 'Provider Management', icon: <Cpu size={14} /> },
      { id: 'resources', label: 'Resource Managers', icon: <HardDrive size={14} /> },
      { id: 'settings', label: 'Settings', icon: <Settings size={14} /> },
    ],
  },
];

const GROUP_BY_TAB: Record<string, string> = {};
NAV_GROUPS.forEach((g) => g.items.forEach((it) => { GROUP_BY_TAB[it.id] = g.label || 'Overview'; }));
const ALL_NAV_ITEMS = NAV_GROUPS.flatMap((g) => g.items);

export default function App() {
  const [tab, setTab] = useState<TabId>('overview');
  const [techSub, setTechSub] = useState<'animation' | 'studio' | 'trends' | 'courses'>('animation');
  const [kidsSub, setKidsSub] = useState<'songs' | 'trends' | 'audio' | 'animation'>('songs');
  const [otherSub, setOtherSub] = useState<'studio' | 'trends' | 'animation' | 'audio'>('studio');
  const [collapsedGroups, setCollapsedGroups] = useState<Record<string, boolean>>(() => {
    try { return JSON.parse(localStorage.getItem('caif_nav_collapsed') || '{}'); } catch { return {}; }
  });
  const [mobileOpen, setMobileOpen] = useState(false);

  const [overview, setOverview] = useState<OverviewData | null>(null);
  const [categories, setCategories] = useState<CategoryInfo[]>([]);
  const [formats, setFormats] = useState<any[]>([]);
  const [languages, setLanguages] = useState<any[]>([]);
  const [backendOk, setBackendOk] = useState<boolean>(false);
  const [connError, setConnError] = useState<string>('');
  const [ytConnected, setYtConnected] = useState<boolean>(false);
  const [readyNotice, setReadyNotice] = useState<{ id: string; title: string; url: string; durationSec: number } | null>(null);

  const readDismissedIds = (): Set<string> => {
    const out = new Set<string>();
    for (const store of [localStorage, sessionStorage]) {
      try {
        const raw = JSON.parse(store.getItem('caif_seen_ready_videos') || '[]');
        if (Array.isArray(raw)) raw.forEach((id) => { if (typeof id === 'string') out.add(id); });
      } catch { /* ignore storage errors */ }
    }
    return out;
  };
  const dismissedIdsRef = useRef<Set<string>>(readDismissedIds());

  const persistDismissedId = (id: string) => {
    dismissedIdsRef.current.add(id);
    const list = Array.from(dismissedIdsRef.current).slice(-100);
    for (const store of [localStorage, sessionStorage]) {
      try { store.setItem('caif_seen_ready_videos', JSON.stringify(list)); } catch { /* ignore */ }
    }
  };

  const loadCore = useCallback(async () => {
    try {
      const [ov, cat, pub] = await Promise.all([
        api.overview(),
        api.catalog(),
        api.publishing().catch(() => null),
      ]);
      setOverview(ov);
      setCategories(cat.categories || []);
      setFormats(cat.format_profiles || []);
      setLanguages(cat.languages || []);
      const ytAcct = (pub?.accounts || []).find((a: any) => a.platform === 'youtube' && a.status === 'connected');
      setYtConnected(Boolean(ytAcct));
      const seen = readDismissedIds();
      seen.forEach((id) => dismissedIdsRef.current.add(id));
      const readyProj = (ov?.recent_projects || []).find((p: any) => (
        p.status === 'ready_to_publish'
        && p.raw_db_status !== 'archived'
        && !p.is_test_run
        && Boolean(p.final_video_url)
        && Number(p.final_video_duration_sec || 0) >= 45
        && Number(p.jobs_count || 0) > 0
        && !dismissedIdsRef.current.has(p.id)
      ));
      if (readyProj) {
        setReadyNotice({
          id: readyProj.id,
          title: readyProj.title,
          url: readyProj.final_video_url,
          durationSec: Number(readyProj.final_video_duration_sec || 0),
        });
      } else {
        setReadyNotice(null);
      }
      setBackendOk(true);
      setConnError('');
    } catch (e: any) {
      setBackendOk(false);
      setConnError(e?.message || 'Backend API unreachable at http://127.0.0.1:8000');
    }
  }, []);

  const dismissNotice = () => {
    if (readyNotice) persistDismissedId(readyNotice.id);
    setReadyNotice(null);
  };

  useEffect(() => {
    loadCore();
    const timer = setInterval(loadCore, 8000);
    return () => clearInterval(timer);
  }, [loadCore]);

  const toggleGroup = (key: string) => {
    setCollapsedGroups((prev) => {
      const next = { ...prev, [key]: !prev[key] };
      try { localStorage.setItem('caif_nav_collapsed', JSON.stringify(next)); } catch { /* ignore */ }
      return next;
    });
  };

  // Preserve every legacy/shortcut tab id seamlessly inside the consolidated grouped navigation
  const navigate = (next: TabId) => {
    if (next === 'animation') { setTechSub('animation'); setTab('create_tech'); setMobileOpen(false); return; }
    if (next === 'discovery') { setOtherSub('trends'); setTab('create_other'); setMobileOpen(false); return; }
    if (next === 'music_intel') { setKidsSub('trends'); setTab('kids_songs'); setMobileOpen(false); return; }
    if (next === 'audio') { setOtherSub('audio'); setTab('create_other'); setMobileOpen(false); return; }
    setTab(next);
    setMobileOpen(false);
  };

  const currentLabel = ALL_NAV_ITEMS.find((n) => n.id === tab)?.label || 'Dashboard';
  const currentGroup = GROUP_BY_TAB[tab] || 'Overview';

  return (
    <div className="app-shell">
      <div className={`sidebar-backdrop ${mobileOpen ? 'open' : ''}`} onClick={() => setMobileOpen(false)} />
      <aside className={`sidebar ${mobileOpen ? 'open' : ''}`} aria-label="Primary navigation">
        <div className="brand">
          <div className="brand-inner">
            <h1><Sparkles size={15} color="#38bdf8" /> Creator AI Factory</h1>
            <span className="brand-sub"><ShieldCheck size={10} /> ₹0 Zero-Budget Studio</span>
          </div>
          <button className="mobile-close-btn" aria-label="Close navigation" onClick={() => setMobileOpen(false)}>
            <X size={15} />
          </button>
        </div>

        {NAV_GROUPS.map((group) => {
          const isCollapsed = Boolean(group.label && collapsedGroups[group.key]);
          return (
            <div key={group.key} className={group.label ? 'nav-group' : ''}>
              {group.label && (
                <button
                  type="button"
                  className="nav-group-toggle"
                  onClick={() => toggleGroup(group.key)}
                  aria-expanded={!isCollapsed}
                >
                  <span>{group.label}</span>
                  {isCollapsed ? <ChevronRight size={12} /> : <ChevronDown size={12} />}
                </button>
              )}
              {!isCollapsed && group.items.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  className={`nav-btn ${tab === item.id ? 'active' : ''}`}
                  onClick={() => navigate(item.id)}
                  title={item.label}
                >
                  {item.icon}
                  <span>{item.label}</span>
                </button>
              ))}
            </div>
          );
        })}

        <div className="sidebar-footer">
          <div className="row" style={{ gap: 6 }}>
            <span className={`status-dot ${backendOk ? 'ok' : 'err'}`} />
            <span>{backendOk ? 'Backend Online' : 'Backend Offline'}</span>
          </div>
          <span>Local-first · Paid APIs Off</span>
        </div>
      </aside>

      <div className="main-col">
        <header className="topbar">
          <div className="topbar-left">
            <button className="mobile-menu-btn" aria-label="Open navigation" onClick={() => setMobileOpen(true)}>
              <Menu size={16} />
            </button>
            <span className="topbar-crumb">{currentGroup}</span>
            <span className="topbar-sep">/</span>
            <h2 className="topbar-title">{currentLabel}</h2>
          </div>
          <div className="topbar-badges">
            <span className={`badge ${backendOk ? 'ok' : 'danger'}`}>
              <span className={`status-dot ${backendOk ? 'ok' : 'err'}`} />
              {backendOk ? 'API Live' : 'Offline'}
            </span>
            <span className="badge ok hide-mobile">₹0 Mode</span>
            <button className="btn sm ghost" onClick={loadCore} title="Refresh status">
              <RefreshCw size={12} />
            </button>
          </div>
        </header>

        <main className="content">
          {connError && (
            <div className="alert err">
              <strong>Backend offline:</strong> {connError}. Start with <code>scripts\start_caif.ps1</code>.
            </div>
          )}

          {tab === 'overview' && readyNotice && (
            <div className="alert ok mb" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
              <div>
                <strong>Video Ready:</strong> <span>"{readyNotice.title}"</span>
                {readyNotice.durationSec > 0 && <span className="muted"> ({Math.floor(readyNotice.durationSec / 60)}m {Math.round(readyNotice.durationSec % 60)}s)</span>}
                <span className="muted"> — {ytConnected ? 'Ready for private-first review & publish.' : 'Open Publishing to review and complete OAuth when ready.'}</span>
              </div>
              <div className="row" style={{ gap: 6 }}>
                <button className="btn sm primary" onClick={() => { dismissNotice(); navigate('publishing'); }}>Review Video</button>
                <button className="btn sm" onClick={dismissNotice}>Dismiss</button>
              </div>
            </div>
          )}

          {tab === 'overview' && <OverviewView overview={overview} onNavigate={navigate} onRefresh={loadCore} />}

          {tab === 'create_tech' && (
            <div>
              <div className="tab-bar" role="tablist">
                <button className={`tab-item ${techSub === 'animation' ? 'active' : ''}`} onClick={() => setTechSub('animation')}>Animation Studio</button>
                <button className={`tab-item ${techSub === 'studio' ? 'active' : ''}`} onClick={() => setTechSub('studio')}>Project Composer</button>
                <button className={`tab-item ${techSub === 'trends' ? 'active' : ''}`} onClick={() => setTechSub('trends')}>Trends &amp; Research</button>
                <button className={`tab-item ${techSub === 'courses' ? 'active' : ''}`} onClick={() => setTechSub('courses')}>Repo Course Builder</button>
              </div>
              {techSub === 'animation' && <AnimationView categories={categories} formats={formats} />}
              {techSub === 'studio' && <ProductionView categories={categories} formats={formats} languages={languages} onRefresh={loadCore} />}
              {techSub === 'trends' && <DiscoveryView categories={categories} languages={languages} onPromoted={() => { loadCore(); setTab('production'); }} />}
              {techSub === 'courses' && (
                <div>
                  <div className="alert mb" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                    <span className="muted">Converts synced GitHub repositories into lecture video scripts. For interactive SQL/Python labs and architecture modules, use <strong>Architect Academy</strong>.</span>
                    <button className="btn sm" onClick={() => navigate('academy')}>Open Architect Academy →</button>
                  </div>
                  <AcademyView onProduced={() => { loadCore(); setTab('scheduler'); }} />
                </div>
              )}
            </div>
          )}

          {tab === 'stories' && (
            <UnifiedStoryWorkspace
              categories={categories}
              onNavigate={navigate}
              onProjectChange={loadCore}
            />
          )}

          {tab === 'kids_songs' && (
            <div>
              <div className="tab-bar" role="tablist">
                <button className={`tab-item ${kidsSub === 'songs' ? 'active' : ''}`} onClick={() => setKidsSub('songs')}>Song Studio</button>
                <button className={`tab-item ${kidsSub === 'trends' ? 'active' : ''}`} onClick={() => setKidsSub('trends')}>Music Trends</button>
                <button className={`tab-item ${kidsSub === 'audio' ? 'active' : ''}`} onClick={() => setKidsSub('audio')}>Audio &amp; SFX</button>
                <button className={`tab-item ${kidsSub === 'animation' ? 'active' : ''}`} onClick={() => setKidsSub('animation')}>Animation Studio</button>
              </div>
              {kidsSub === 'songs' && <KidsSongStudioView />}
              {kidsSub === 'trends' && <MusicIntelligenceView />}
              {kidsSub === 'audio' && <AudioView />}
              {kidsSub === 'animation' && <AnimationView categories={categories} formats={formats} />}
            </div>
          )}

          {tab === 'create_other' && (
            <div>
              <div className="tab-bar" role="tablist">
                <button className={`tab-item ${otherSub === 'studio' ? 'active' : ''}`} onClick={() => setOtherSub('studio')}>Project Composer</button>
                <button className={`tab-item ${otherSub === 'trends' ? 'active' : ''}`} onClick={() => setOtherSub('trends')}>Trends &amp; Research</button>
                <button className={`tab-item ${otherSub === 'animation' ? 'active' : ''}`} onClick={() => setOtherSub('animation')}>Animation Studio</button>
                <button className={`tab-item ${otherSub === 'audio' ? 'active' : ''}`} onClick={() => setOtherSub('audio')}>Audio &amp; SFX</button>
              </div>
              {otherSub === 'studio' && <ProductionView categories={categories} formats={formats} languages={languages} onRefresh={loadCore} />}
              {otherSub === 'trends' && <DiscoveryView categories={categories} languages={languages} onPromoted={() => { loadCore(); setTab('production'); }} />}
              {otherSub === 'animation' && <AnimationView categories={categories} formats={formats} />}
              {otherSub === 'audio' && <AudioView />}
            </div>
          )}

          {tab === 'production' && <ProductionView categories={categories} formats={formats} languages={languages} onRefresh={loadCore} />}
          {tab === 'academy' && <EnterpriseAcademyView onProduced={() => { loadCore(); setTab('scheduler'); }} />}
          {tab === 'library' && <LibraryView />}
          {tab === 'channels' && <ChannelsView onNavigate={navigate} />}
          {tab === 'publishing' && <PublishingView />}
          {tab === 'analytics' && <AnalyticsView />}
          {tab === 'agents' && <AgentsView />}
          {tab === 'scheduler' && <SchedulerView />}
          {tab === 'providers' && <ProvidersView overview={overview} onRefresh={loadCore} onNavigate={navigate} />}
          {tab === 'resources' && <ResourceManagerView onNavigate={navigate} />}
          {tab === 'settings' && <SettingsView overview={overview} onRefresh={loadCore} />}
        </main>
      </div>
    </div>
  );
}
