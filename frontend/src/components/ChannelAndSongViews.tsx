import React, { useCallback, useEffect, useState } from 'react';
import { ChevronDown, ChevronUp, ExternalLink, Music2, RefreshCw, Sliders, Sparkles } from 'lucide-react';
import { api } from '../api';
import type { CategoryInfo } from '../types';

export function ChannelsView() {
  const [data, setData] = useState<any>({ channels: [] });
  const [msg, setMsg] = useState('');

  const load = useCallback(async () => {
    const r = await api.channels();
    setData(r);
  }, []);
  useEffect(() => { load(); }, [load]);

  const channels = data.channels || [];

  const regen = async (key: string) => {
    setMsg(`Regenerating original PNG branding assets for ${key}...`);
    await api.regenerateBranding(key);
    setMsg(`Updated logo, banner & watermark for ${key}.`);
    await load();
  };

  const connectPrimary = async () => {
    const res = await api.youtubeAuthUrl();
    if (res.ok) window.open(res.auth_url, '_blank');
    else setMsg(res.error);
  };

  return (
    <div>
      <div className="card mb">
        <div className="row" style={{ justifyContent: 'space-between' }}>
          <h3>Primary Existing YouTube Channel + 3 Playlist Sections</h3>
          <button className="btn primary sm" onClick={connectPrimary}>Connect &amp; Inspect Existing YouTube Channel</button>
        </div>
        <p className="muted">CAIF uses your <strong>existing YouTube channel</strong> as the primary channel and organizes content into 3 playlists (future multi-channel split recommended only when real analytics justify it).</p>
        <div className="row mt" style={{ gap: 16 }}>
          <label className="row muted" style={{ cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={Boolean(data.autonomous_production_enabled)}
              onChange={(e) => api.updateWorkspace({ autonomous_production_enabled: e.target.checked }).then(load)}
            />
            Autonomous Production (no routine approvals)
          </label>
          <label className="row muted" style={{ cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={Boolean(data.auto_publish_enabled)}
              onChange={(e) => api.updateWorkspace({ auto_publish_enabled: e.target.checked }).then(load)}
            />
            Auto-Publish (private-first)
          </label>
          <label className="row muted" style={{ cursor: 'pointer' }}>
            <input
              type="checkbox"
              checked={Boolean(data.autonomous_public_publish_authorized)}
              disabled={!data.auto_publish_enabled}
              onChange={(e) => api.updateWorkspace({ autonomous_public_publish_authorized: e.target.checked, default_publish_privacy: e.target.checked ? 'public' : 'private' }).then(load)}
            />
            Explicitly Authorize Autonomous PUBLIC Publishing
          </label>
        </div>
      </div>
      {msg && <div className="alert ok">{msg}</div>}
      <div className="grid-3">
        {channels.map((ch: any) => (
          <div key={ch.channel_key} className="card">
            {ch.banner_url && <img src={ch.banner_url} alt={ch.name} className="thumb mb" style={{ height: 120 }} />}
            <div className="row" style={{ gap: 10, alignItems: 'center' }}>
              {ch.logo_url && <img src={ch.logo_url} alt={`${ch.name} logo`} style={{ width: 52, height: 52, borderRadius: 12, border: '1px solid var(--border)' }} />}
              <div>
                <div className="muted">Playlist Section {ch.slot_number}</div>
                <strong>{ch.playlist_name || ch.name}</strong>
              </div>
            </div>
            <p className="muted mt">{ch.tagline}</p>
            <div className="row mb" style={{ gap: 6 }}>
              <span className={`badge ${ch.oauth_connected ? 'ok' : 'warn'}`}>{ch.oauth_connected ? 'OAuth Connected' : 'OAuth Not Connected'}</span>
              <span className={`badge ${ch.made_for_kids_default ? 'info' : ''}`}>{ch.made_for_kids_default ? 'Made for Kids Default' : 'General Audience'}</span>
              <span className="badge info">{ch.projects_count} project(s)</span>
            </div>
            <div className="row mb" style={{ gap: 4 }}>
              {(ch.brand_colors || []).map((c: string) => (
                <span key={c} title={c} style={{ width: 22, height: 14, borderRadius: 4, background: c, border: '1px solid var(--border)' }} />
              ))}
            </div>
            <div className="muted mb"><strong>Names:</strong> {(ch.name_suggestions || []).join(' · ')}</div>
            <div className="muted mb"><strong>Keywords:</strong> {(ch.seo_keywords || []).slice(0, 6).join(', ')}</div>
            <div className="mt">
              <div className="kpi-lbl mb">Setup Checklist</div>
              {(ch.setup_checklist || []).map((s: any, idx: number) => (
                <div key={idx} className="muted" style={{ fontSize: 11.5 }}>{s.done ? '✓' : '○'} {s.step}</div>
              ))}
            </div>
            <div className="row mt">
              <button className="btn sm" onClick={() => regen(ch.channel_key)}><RefreshCw size={12} /> Regenerate Branding</button>
              <label className="row muted" style={{ fontSize: 11.5, cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={ch.auto_publish_enabled}
                  onChange={(e) => api.updateChannel(ch.channel_key, { auto_publish_enabled: e.target.checked }).then(load)}
                />
                Auto-Publish
              </label>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

export function KidsSongStudioView() {
  const [songs, setSongs] = useState<any[]>([]);
  const [svsOptions, setSvsOptions] = useState<any[]>([]);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [showProviderTable, setShowProviderTable] = useState(false);
  const [title, setTitle] = useState('Sparkle Counting Stars');
  const [theme, setTheme] = useState('counting 1 to 10 with dancing stars');
  const [language, setLanguage] = useState('en');
  const [ageGroup, setAgeGroup] = useState('3-7');
  const [bpm, setBpm] = useState(112);
  const [madeForKids, setMadeForKids] = useState(true);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState('');

  const load = useCallback(async () => {
    const [r, svs] = await Promise.all([api.songs(), api.svsOptions()]);
    setSongs(r.songs || []);
    setSvsOptions(svs.providers || []);
  }, []);
  useEffect(() => { load(); }, [load]);

  const compose = async () => {
    setBusy(true); setMsg('');
    try {
      const res = await api.composeSong({ title, theme, language, target_age_group: ageGroup, bpm, made_for_kids: madeForKids });
      setMsg(
        `Saved instrumental draft "${res.song.title}" (${res.song.melody_notes_count} MIDI notes, ${res.song.duration_sec}s backing track). Vocal stage pending a verified singing provider.`
      );
      await load();
    } catch (e: any) {
      setMsg(`Error: ${e.message}`);
    } finally {
      setBusy(false);
    }
  };

  const statusBadgeClass = (s: string) => {
    if (s === 'tested_singing' || s === 'installed_operational') return 'ok';
    if (s === 'hardware_blocked' || s === 'unavailable_under_zero_budget') return 'danger';
    if (s === 'compatible_score_only') return 'info';
    return 'warn';
  };

  return (
    <div>
      {/* Clean Main Song Creation Card */}
      <div className="card">
        <h3>Create Original Kids Song</h3>
        <div className="grid-3 mt">
          <label className="field">Song Title<input className="input" value={title} onChange={(e) => setTitle(e.target.value)} /></label>
          <label className="field">Theme / Learning Goal<input className="input" value={theme} onChange={(e) => setTheme(e.target.value)} /></label>
          <label className="field">Language
            <select className="select" value={language} onChange={(e) => setLanguage(e.target.value)}>
              <option value="en">English</option>
              <option value="hi">Hindi (हिन्दी)</option>
              <option value="kn">Kannada (ಕನ್ನಡ)</option>
            </select>
          </label>
          <label className="field">Target Age Group<input className="input" value={ageGroup} onChange={(e) => setAgeGroup(e.target.value)} /></label>
          <label className="field">Tempo (BPM)<input className="input" type="number" min={80} max={160} value={bpm} onChange={(e) => setBpm(Number(e.target.value))} /></label>
          <label className="row muted" style={{ alignSelf: 'end', paddingBottom: 8 }}>
            <input type="checkbox" checked={madeForKids} onChange={(e) => setMadeForKids(e.target.checked)} />
            Made for Kids
          </label>
        </div>

        {/* Simple 3-Stage Production Status */}
        <div className="grid-3 mt" style={{ gap: 10 }}>
          <div className="card" style={{ background: 'var(--surface-2)', padding: '10px 12px' }}>
            <div className="kpi-lbl">Original Lyrics &amp; Melody</div>
            <div className="mt"><span className="badge ok">Ready</span></div>
          </div>
          <div className="card" style={{ background: 'var(--surface-2)', padding: '10px 12px' }}>
            <div className="kpi-lbl">Instrumental Backing Track</div>
            <div className="mt"><span className="badge ok">Ready</span></div>
          </div>
          <div className="card" style={{ background: 'var(--surface-2)', padding: '10px 12px' }}>
            <div className="kpi-lbl">Actual Sung Vocals</div>
            <div className="mt"><span className="badge warn">Waiting for a verified singing provider</span></div>
          </div>
        </div>

        <p className="muted mt" style={{ fontSize: 12.5, lineHeight: 1.5 }}>
          CAIF can currently compose original lyrics, melody, MIDI and instrumental backing. Actual singing is not yet available through a verified free provider. Spoken narration will never be substituted for singing.
        </p>

        <div className="row mt" style={{ gap: 12, flexWrap: 'wrap' }}>
          <button className="btn primary" disabled={busy} onClick={compose}>
            <Music2 size={14} /> {busy ? 'Composing...' : 'Compose Original Song'}
          </button>
          {msg && <span className="muted" style={{ fontSize: 12.5 }}>{msg}</span>}
        </div>

        {/* Collapsible Advanced Settings -> Singing Engine -> Provider Compatibility */}
        <div className="mt" style={{ borderTop: '1px solid var(--border)', paddingTop: 12 }}>
          <button type="button" className="accordion-toggle" onClick={() => setShowAdvanced((v) => !v)}>
            <span className="row" style={{ gap: 7 }}><Sliders size={14} /> Advanced Settings (Singing Engine)</span>
            {showAdvanced ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
          </button>

          {showAdvanced && (
            <div className="card mt" style={{ background: 'var(--surface-2)' }}>
              <div className="row" style={{ justifyContent: 'space-between', alignItems: 'center' }}>
                <div>
                  <strong>Singing Engine</strong>
                  <div className="muted" style={{ fontSize: 12 }}>
                    An engine is marked operational only after a real test generates sung vocals that pass validation and listening review.
                  </div>
                </div>
                <button type="button" className="btn sm" onClick={() => setShowProviderTable((v) => !v)}>
                  {showProviderTable ? 'Hide' : 'Show'} Provider Compatibility
                </button>
              </div>

              {showProviderTable && svsOptions.length > 0 && (
                <div className="table-wrap mt">
                  <table>
                    <thead>
                      <tr>
                        <th>Engine</th>
                        <th>License / Cost</th>
                        <th>Languages</th>
                        <th>Installed</th>
                        <th>Tested Singing</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {svsOptions.map((o) => (
                        <tr key={o.id}>
                          <td><strong>{o.name}</strong><div className="muted">{o.note}</div></td>
                          <td>{o.license}<div className="muted">{o.cost}</div></td>
                          <td className="muted">{o.languages}</td>
                          <td><span className={`badge ${o.installed ? 'ok' : 'warn'}`}>{o.installed ? 'Yes' : 'No'}</span></td>
                          <td><span className={`badge ${o.tested_singing ? 'ok' : 'warn'}`}>{o.tested_singing ? 'Verified' : 'No'}</span></td>
                          <td><span className={`badge ${statusBadgeClass(o.status)}`}>{o.status_label || o.status}</span></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* Saved Instrumental Drafts */}
      {songs.length > 0 && (
        <div className="grid-2 mt">
          {songs.map((s) => (
            <div key={s.id} className="card">
              <div className="row" style={{ justifyContent: 'space-between', gap: 8 }}>
                <strong>{s.title}</strong>
                <span className={`badge ${s.singing_status === 'singing_verified' ? 'ok' : 'warn'}`}>
                  {s.singing_status === 'singing_verified' ? 'Singing Verified' : 'Instrumental Draft — Vocal Stage Pending'}
                </span>
              </div>
              <div className="muted mb">{s.language.toUpperCase()} · {s.bpm} BPM · {s.key_signature} · {s.melody_notes_count} MIDI notes · {s.duration_sec}s · Age {s.target_age_group}</div>
              {s.backing_track_url && (
                <div>
                  <div className="kpi-lbl">Instrumental Backing Track (Lead + Chords + Bass + Drums)</div>
                  <audio className="preview" controls src={s.backing_track_url} />
                  <div className="row mt" style={{ gap: 8, flexWrap: 'wrap' }}>
                    {s.midi_url && <a className="btn sm" href={s.midi_url} download>Download .MID</a>}
                    {s.musicxml_url && <a className="btn sm" href={s.musicxml_url} download>Download .MusicXML</a>}
                  </div>
                </div>
              )}
              <div className="code-block mt">
                {Object.entries(s.lyrics_structured || {}).map(([sec, txt]) => `[${sec.toUpperCase()}]\n${txt}\n`).join('\n')}
              </div>
              {s.blocked_reason && <div className="muted mt" style={{ color: '#fbbf24' }}>{s.blocked_reason}</div>}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function MusicIntelligenceView() {
  const [trends, setTrends] = useState<any[]>([]);
  const [query, setQuery] = useState('kids song OR nursery rhyme OR music trend');
  const [msg, setMsg] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    const r = await api.musicIntel();
    setTrends(r.trends || []);
  }, []);
  useEffect(() => { load(); }, [load]);

  const scan = async () => {
    setBusy(true); setMsg('');
    const r = await api.scanMusicIntel({ query });
    setMsg(r.ok ? `Added ${r.added} live music trend signal(s) from ${r.source}.` : `Live API unavailable: ${r.error}`);
    setBusy(false); await load();
  };

  return (
    <div className="card">
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <h3>Music &amp; Song Trend Intelligence (Copyright-Safe)</h3>
        <div className="row">
          <input className="input" style={{ width: 280 }} value={query} onChange={(e) => setQuery(e.target.value)} />
          <button className="btn primary sm" disabled={busy} onClick={scan}>{busy ? 'Scanning...' : 'Scan Live GDELT'}</button>
        </div>
      </div>
      {msg && <div className="alert mt">{msg}</div>}
      <div className="table-wrap mt">
        <table>
          <thead><tr><th>Trend / Format</th><th>Lang / Genre</th><th>Direction</th><th>Copyright / License</th><th>Data Type</th></tr></thead>
          <tbody>
            {trends.map((t) => (
              <tr key={t.id}>
                <td><strong>{t.title}</strong><div className="muted">{t.evidence}</div><div className="muted" style={{ color: '#38bdf8' }}>Opportunity: {t.original_opportunity}</div>{t.source_url && <a href={t.source_url} target="_blank" rel="noreferrer" className="muted">Source <ExternalLink size={10} /></a>}</td>
                <td>{t.language.toUpperCase()} · {t.genre}</td>
                <td><span className="badge info">{t.trend_direction}</span></td>
                <td><div className="badge warn">{t.copyright_status}</div><div className="muted">{t.licensing_status}</div></td>
                <td><span className={`badge ${t.is_live_api ? 'ok' : ''}`}>{t.is_live_api ? 'Live API' : 'Baseline Pattern'}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function StoryStudioView({ categories, onCreated }: { categories: CategoryInfo[]; onCreated: () => void }) {
  const storyCats = categories.filter((c) => c.group === 'Fiction & Drama' || c.id === 'entertainment');
  const [title, setTitle] = useState('The Last Signal at Platform 9 — Ep 1');
  const [category, setCategory] = useState('horror');
  const [language, setLanguage] = useState('en');
  const [animationMode, setAnimationMode] = useState('blender_bpy');
  const [brief, setBrief] = useState('A late-night station guard receives a radio call from his own voice warning him not to open door 4.');
  const [screenplay, setScreenplay] = useState('');
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState('');

  const launch = async () => {
    setBusy(true); setMsg('');
    try {
      const r = await api.createProject({
        title,
        topic: brief,
        screenplay_text: screenplay,
        category,
        language,
        format_profile: 'youtube_long',
        duration_mode: 'ai_decide',
        animation_mode: animationMode,
        auto_produce: true,
      });
      setMsg(`Story routed to Channel 2 with engine ${r.project?.animation_mode || animationMode} and queued: ${r.job?.id?.slice(0, 8)}.`);
      onCreated();
    } catch (e: any) {
      setMsg(`Error: ${e.message}`);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="card">
      <h3>Story Studio — Channel 2 (Horror, Thriller, Mystery, Suspense &amp; Series)</h3>
      <p className="muted">Builds original stories with atmospheric dark palettes, recurring character continuity, suspense pacing, procedural horror/mystery soundscapes, and real animated scenes. Defaults to Blender 3D (<code>blender_bpy</code>); 2D remains available explicitly.</p>
      <div className="grid-4 mt">
        <label className="field">Episode / Story Title<input className="input" value={title} onChange={(e) => setTitle(e.target.value)} /></label>
        <label className="field">Genre<select className="select" value={category} onChange={(e) => setCategory(e.target.value)}>{storyCats.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></label>
        <label className="field">Language<select className="select" value={language} onChange={(e) => setLanguage(e.target.value)}><option value="en">English</option><option value="hi">Hindi</option><option value="kn">Kannada</option></select></label>
        <label className="field">Animation Engine
          <select className="select" value={animationMode} onChange={(e) => setAnimationMode(e.target.value)}>
            <option value="blender_bpy">Blender 3D (blender_bpy — Default)</option>
            <option value="2d_procedural">2D Procedural Character Rig (Explicit)</option>
          </select>
        </label>
      </div>
      <label className="field mt">Original Story Premise<textarea className="textarea" value={brief} onChange={(e) => setBrief(e.target.value)} /></label>
      <label className="field mt">Complete Screenplay / Dialogue / Scenes (Optional — Unlimited Length, Preserved Verbatim)<textarea className="textarea" style={{ minHeight: 130 }} placeholder="Paste full scene-by-scene screenplay, Hindi/Kannada/English dialogue, twists, and ending..." value={screenplay} onChange={(e) => setScreenplay(e.target.value)} /></label>
      <div className="row mt">
        <button className="btn primary" disabled={busy} onClick={launch}><Sparkles size={14} /> Produce Animated Story (Channel 2)</button>
        {msg && <span className="muted">{msg}</span>}
      </div>
    </div>
  );
}
