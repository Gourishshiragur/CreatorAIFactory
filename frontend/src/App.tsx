import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  BarChart3,
  BookOpen,
  Bot,
  CalendarClock,
  Cpu,
  Film,
  FolderOpen,
  GraduationCap,
  HardDrive,
  Home,
  Music2,
  Send,
  Settings,
  ShieldCheck,
  Sparkles,
  Tv,
  Wand2,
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
  label?: string;
  items: { id: TabId; label: string; icon: React.ReactNode }[];
}

const NAV_GROUPS: NavGroup[] = [
  {
    items: [
      { id: 'overview', label: 'Home', icon: <Home size={15} /> },
    ],
  },
  {
    label: '🎬 CREATE',
    items: [
      { id: 'create_tech', label: 'Technology & Data', icon: <Wand2 size={15} /> },
      { id: 'stories', label: 'Stories & Entertainment', icon: <BookOpen size={15} /> },
      { id: 'kids_songs', label: 'Kids Songs & Music', icon: <Music2 size={15} /> },
      { id: 'create_other', label: 'Other Videos', icon: <Film size={15} /> },
    ],
  },
  {
    label: '📚 MY CONTENT',
    items: [
      { id: 'production', label: 'Projects', icon: <Film size={15} /> },
      { id: 'academy', label: 'Architect Academy', icon: <GraduationCap size={15} /> },
      { id: 'library', label: 'Video Library', icon: <FolderOpen size={15} /> },
    ],
  },
  {
    label: '📤 PUBLISH & GROW',
    items: [
      { id: 'channels', label: 'YouTube Channel', icon: <Tv size={15} /> },
      { id: 'publishing', label: 'Publishing', icon: <Send size={15} /> },
      { id: 'analytics', label: 'Analytics & Growth', icon: <BarChart3 size={15} /> },
    ],
  },
  {
    label: '⚙️ FACTORY',
    items: [
      { id: 'agents', label: 'AI Agents', icon: <Bot size={15} /> },
      { id: 'scheduler', label: 'Job Scheduler', icon: <CalendarClock size={15} /> },
      { id: 'providers', label: 'Provider Management', icon: <Cpu size={15} /> },
      { id: 'resources', label: 'Resource Manager', icon: <HardDrive size={15} /> },
      { id: 'settings', label: 'Settings', icon: <Settings size={15} /> },
    ],
  },
];

const ALL_NAV_ITEMS = NAV_GROUPS.flatMap((g) => g.items);

export default function App() {
  const [tab, setTab] = useState<TabId>('overview');
  const [techSub, setTechSub] = useState<'animation' | 'studio' | 'trends' | 'courses'>('animation');
  const [kidsSub, setKidsSub] = useState<'songs' | 'trends' | 'audio' | 'animation'>('songs');
  const [otherSub, setOtherSub] = useState<'studio' | 'trends' | 'animation' | 'audio'>('studio');
  const [overview, setOverview] = useState<OverviewData | null>(null);
  const [categories, setCategories] = useState<CategoryInfo[]>([]);
  const [formats, setFormats] = useState<any[]>([]);
  const [languages, setLanguages] = useState<any[]>([]);
  const [backendOk, setBackendOk] = useState<boolean>(false);
  const [connError, setConnError] = useState<string>('');
  const [ytConnected, setYtConnected] = useState<boolean>(false);
  const [readyNotice, setReadyNotice] = useState<{ id: string; title: string; url: string } | null>(null);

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
      // Show one-time notification banner whenever a newly completed video project is ready
      const readyProj = (ov?.recent_projects || []).find((p: any) => Boolean(p.final_video_url));
      if (readyProj) {
        let seen: string[] = [];
        try { seen = JSON.parse(localStorage.getItem('caif_seen_ready_videos') || '[]'); } catch { seen = []; }
        if (!seen.includes(readyProj.id)) {
          setReadyNotice({ id: readyProj.id, title: readyProj.title, url: readyProj.final_video_url });
        }
      }
      setBackendOk(true);
      setConnError('');
    } catch (e: any) {
      setBackendOk(false);
      setConnError(e?.message || 'Backend API unreachable at http://127.0.0.1:8000');
    }
  }, []);

  const dismissNotice = () => {
    if (readyNotice) {
      try {
        const seen: string[] = JSON.parse(localStorage.getItem('caif_seen_ready_videos') || '[]');
        if (!seen.includes(readyNotice.id)) localStorage.setItem('caif_seen_ready_videos', JSON.stringify([...seen, readyNotice.id].slice(-50)));
      } catch { /* ignore */ }
    }
    setReadyNotice(null);
  };

  useEffect(() => {
    loadCore();
    const timer = setInterval(loadCore, 6000);
    return () => clearInterval(timer);
  }, [loadCore]);

  // Map legacy/shortcut tab ids seamlessly into the clean grouped navigation
  const navigate = (next: TabId) => {
    if (next === 'animation') { setTechSub('animation'); setTab('create_tech'); return; }
    if (next === 'discovery') { setOtherSub('trends'); setTab('create_other'); return; }
    if (next === 'music_intel') { setKidsSub('trends'); setTab('kids_songs'); return; }
    if (next === 'audio') { setOtherSub('audio'); setTab('create_other'); return; }
    setTab(next);
  };

  const currentLabel = ALL_NAV_ITEMS.find((n) => n.id === tab)?.label || 'Home';

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <h1><Sparkles size={17} color="#38bdf8" /> Creator AI Factory</h1>
          <span><ShieldCheck size={12} style={{ verticalAlign: -2 }} /> ₹0 Mode · Primary Channel</span>
        </div>

        {NAV_GROUPS.map((group, gi) => (
          <div key={group.label || gi} className={group.label ? 'nav-group' : ''}>
            {group.label && <div className="nav-group-label">{group.label}</div>}
            {group.items.map((item) => (
              <button
                key={item.id}
                className={`nav-btn ${tab === item.id ? 'active' : ''}`}
                onClick={() => navigate(item.id)}
              >
                {item.icon}
                <span>{item.label}</span>
              </button>
            ))}
          </div>
        ))}
      </aside>

      <div className="main-col">
        <header className="topbar">
          <h2 className="topbar-title">{currentLabel}</h2>
          <div className="topbar-badges">
            <span className={`badge ${backendOk ? 'ok' : 'danger'}`}>
              <Activity size={11} /> {backendOk ? 'API Connected' : 'API Offline'}
            </span>
            <span className="badge info">Python 3.12 · FastAPI · LangGraph</span>
            <span className="badge ok">Paid APIs: DISABLED</span>
          </div>
        </header>

        <main className="content">
          {connError && (
            <div className="alert err">
              <strong>Backend offline:</strong> {connError}. Start with <code>scripts\start_caif.ps1</code>.
            </div>
          )}

          {readyNotice && (
            <div className="alert ok mb" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
              <div>
                <strong>Video Ready!</strong> <span>"{readyNotice.title}" finished rendering — </span>
                <span className="muted">{ytConnected ? 'YouTube connected (ready for private-first publish).' : 'YouTube .env credentials saved — complete 1-time Google login once inside Publishing to save your upload token.'}</span>
              </div>
              <div className="row" style={{ gap: 6 }}>
                <button className="btn sm primary" onClick={() => { dismissNotice(); navigate('publishing'); }}>Open Ready Video to Publish</button>
                <button className="btn sm" onClick={dismissNotice}>Dismiss</button>
              </div>
            </div>
          )}

          {tab === 'overview' && <OverviewView overview={overview} onNavigate={navigate} onRefresh={loadCore} />}

          {tab === 'create_tech' && (
            <div>
              <div className="subtabs">
                <button className={`btn sm ${techSub === 'animation' ? 'primary' : ''}`} onClick={() => setTechSub('animation')}>Animation Studio (2D / Blender 3D)</button>
                <button className={`btn sm ${techSub === 'studio' ? 'primary' : ''}`} onClick={() => setTechSub('studio')}>Content Studio</button>
                <button className={`btn sm ${techSub === 'trends' ? 'primary' : ''}`} onClick={() => setTechSub('trends')}>Trend Discovery</button>
                <button className={`btn sm ${techSub === 'courses' ? 'primary' : ''}`} onClick={() => setTechSub('courses')}>DE Academy Repos</button>
              </div>
              {techSub === 'animation' && <AnimationView categories={categories} formats={formats} />}
              {techSub === 'studio' && <ProductionView categories={categories} formats={formats} languages={languages} onRefresh={loadCore} />}
              {techSub === 'trends' && <DiscoveryView categories={categories} languages={languages} onPromoted={() => { loadCore(); setTab('production'); }} />}
              {techSub === 'courses' && <AcademyView onProduced={() => { loadCore(); setTab('scheduler'); }} />}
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
              <div className="subtabs">
                <button className={`btn sm ${kidsSub === 'songs' ? 'primary' : ''}`} onClick={() => setKidsSub('songs')}>Kids Song Studio</button>
                <button className={`btn sm ${kidsSub === 'trends' ? 'primary' : ''}`} onClick={() => setKidsSub('trends')}>Music Intelligence</button>
                <button className={`btn sm ${kidsSub === 'audio' ? 'primary' : ''}`} onClick={() => setKidsSub('audio')}>Audio &amp; Music</button>
                <button className={`btn sm ${kidsSub === 'animation' ? 'primary' : ''}`} onClick={() => setKidsSub('animation')}>Animation Studio</button>
              </div>
              {kidsSub === 'songs' && <KidsSongStudioView />}
              {kidsSub === 'trends' && <MusicIntelligenceView />}
              {kidsSub === 'audio' && <AudioView />}
              {kidsSub === 'animation' && <AnimationView categories={categories} formats={formats} />}
            </div>
          )}

          {tab === 'create_other' && (
            <div>
              <div className="subtabs">
                <button className={`btn sm ${otherSub === 'studio' ? 'primary' : ''}`} onClick={() => setOtherSub('studio')}>Content Studio</button>
                <button className={`btn sm ${otherSub === 'trends' ? 'primary' : ''}`} onClick={() => setOtherSub('trends')}>Content Discovery</button>
                <button className={`btn sm ${otherSub === 'animation' ? 'primary' : ''}`} onClick={() => setOtherSub('animation')}>Animation Studio</button>
                <button className={`btn sm ${otherSub === 'audio' ? 'primary' : ''}`} onClick={() => setOtherSub('audio')}>Audio &amp; SFX</button>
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
          {tab === 'channels' && <ChannelsView />}
          {tab === 'publishing' && <PublishingView />}
          {tab === 'analytics' && <AnalyticsView />}
          {tab === 'agents' && <AgentsView />}
          {tab === 'scheduler' && <SchedulerView />}
          {tab === 'providers' && <ProvidersView overview={overview} onRefresh={loadCore} />}
          {tab === 'resources' && <ResourceManagerView />}
          {tab === 'settings' && <SettingsView overview={overview} onRefresh={loadCore} />}
        </main>
      </div>
    </div>
  );
}
