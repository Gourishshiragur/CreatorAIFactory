import { Users } from 'lucide-react';

const STYLES = [
  { key: 'realistic_3d', label: 'Realistic 3D', hasTurntable: true, hasViseme: false },
  { key: 'stylized_3d', label: 'Stylised 3D', hasTurntable: true, hasViseme: false },
  { key: 'clay_3d', label: 'Clay 3D', hasTurntable: true, hasViseme: false },
  { key: '2d', label: '2D Cartoon', hasTurntable: false, hasViseme: true },
];

const CHARACTERS = [
  {
    prefix: 'father',
    id: 'rish_father',
    name: 'Rish (Indian Father, 35)',
    desc: 'Warm everyday Indian father — collared shirt, beige chinos, neat beard/stubble, 163 bones, 41 shape keys.',
  },
  {
    prefix: 'son',
    id: 'ved_son',
    name: 'Ved (Indian Boy, 2, Autistic)',
    desc: 'Expressive toddler — respectful representation, curly hair, 163 bones, 43 shape keys, 11 transparent 2D layers.',
  },
];

const ANIM_TESTS = [
  { file: 'test_01_rish_walk.mp4', label: '01 · Rish Walk Cycle' },
  { file: 'test_02_rish_sit_chair.mp4', label: '02 · Rish Sit on Chair' },
  { file: 'test_03_rish_pickup_object.mp4', label: '03 · Rish Pickup Object' },
  { file: 'test_04_rish_hold_ved_hand.mp4', label: '04 · Rish & Ved Hold Hands' },
  { file: 'test_05_rish_hug_ved.mp4', label: '05 · Rish Hugs Ved' },
  { file: 'test_06_ved_walk_play_toy.mp4', label: '06 · Ved Walk & Play Toy' },
  { file: 'test_07_rish_ved_outdoors.mp4', label: '07 · Rish & Ved Outdoors' },
];

export function CharactersGalleryPanel({ onOpenArchive }: { onOpenArchive: () => void }) {
  return (
    <div style={{ display: 'grid', gap: 14 }}>
      {/* Autism Story Location Status Card */}
      <div className="card" style={{ borderColor: 'rgba(245,158,11,0.45)', background: 'rgba(245,158,11,0.06)' }}>
        <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
          <div>
            <h3 style={{ margin: 0, fontSize: 14.5 }}>Autism Story — पिता की ख़ामोश जंग (Where It Is)</h3>
            <div className="muted" style={{ fontSize: 12, marginTop: 4 }}>
              • <strong>3D Preview (48s, 7.23 MB):</strong> Stored safely in <strong>Video Library → Archive</strong> (<code>99457482_father_autism_3d_preview_hindi.mp4</code>). Click <strong>Archive → Restore</strong> to preview it in the main library.<br />
              • <strong>4-Bus Hindi Audio Master (42.2 MB):</strong> <code>storage\productions\father_autism_story\master_father_hindi_4bus.wav</code>.<br />
              • <strong>Old 2D Full Film (<code>father_autism_2d_hindi.mp4</code>):</strong> Permanently deleted earlier per your previous cleanup instruction; thumbnails remain under <code>media\images\father_autism_*_thumb.jpg</code>.
            </div>
          </div>
          <button className="btn sm primary" onClick={onOpenArchive}>Open Archive to Restore</button>
        </div>
      </div>

      {/* Honest Quality Note */}
      <div className="card" style={{ borderColor: 'rgba(56,189,248,0.4)', background: 'rgba(56,189,248,0.06)' }}>
        <div style={{ fontSize: 12.5 }}>
          <strong>Exact Character Identity Targets (Your Reference Board):</strong> Each style card below leads with the <strong>exact cropped hero portrait, 4 expressions, and front/back standing panels</strong> from your Rish &amp; Ved reference image (preserving real hair strands, beards, eyes, and realistic faces). Local Blender CPU meshes remain available inside each card under <em>&ldquo;Local CPU Rig Prototype&rdquo;</em> — they are used for rigging/pose tests, not presented as final photoreal faces.
        </div>
      </div>

      {/* Permanent Characters: Rish & Ved × 4 Styles */}
      {CHARACTERS.map((ch) => (
        <div key={ch.id} className="card">
          <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
            <div>
              <h3 style={{ margin: 0, display: 'flex', alignItems: 'center', gap: 8 }}>
                <Users size={16} color="#38bdf8" /> {ch.name}
              </h3>
              <p className="muted" style={{ margin: '3px 0 0', fontSize: 12 }}>
                ID: <code>{ch.id}</code> · {ch.desc}
              </p>
            </div>
            <span className="badge ok">4 / 4 Exact Refs Ready</span>
          </div>

          <div className="grid-2 mt" style={{ gap: 12 }}>
            {STYLES.map((st) => {
              const base = `/media-files/character_previews/${ch.prefix}_${st.key}`;
              const exactBase = `/media-files/character_previews/exact_ref`;
              return (
                <div key={st.key} className="card" style={{ background: 'var(--surface-2)', padding: 12, display: 'grid', gap: 8 }}>
                  <div className="row" style={{ justifyContent: 'space-between' }}>
                    <strong>{st.label}</strong>
                    <span className="badge ok">Exact Identity Target</span>
                  </div>
                  <img
                    src={`${exactBase}/${st.key}_hero_pair.jpg`}
                    alt={`${ch.name} ${st.label} exact reference portrait`}
                    style={{ width: '100%', borderRadius: 6, objectFit: 'contain', background: '#0f172a', maxHeight: 220 }}
                  />
                  <img
                    src={`${exactBase}/${ch.prefix}_${st.key}_exact_expr.jpg`}
                    alt={`${ch.name} ${st.label} exact expressions`}
                    style={{ width: '100%', borderRadius: 6, background: '#0f172a' }}
                  />
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6 }}>
                    <img
                      src={`${exactBase}/${st.key}_fullbody_front.jpg`}
                      alt={`${ch.name} ${st.label} full body front`}
                      style={{ width: '100%', borderRadius: 6, objectFit: 'contain', background: '#0f172a', maxHeight: 210 }}
                    />
                    <img
                      src={`${exactBase}/${st.key}_fullbody_back.jpg`}
                      alt={`${ch.name} ${st.label} full body back`}
                      style={{ width: '100%', borderRadius: 6, objectFit: 'contain', background: '#0f172a', maxHeight: 210 }}
                    />
                  </div>
                  <details style={{ marginTop: 4 }}>
                    <summary style={{ cursor: 'pointer', fontSize: 11.5, color: 'var(--muted)' }}>
                      Local CPU Rig Prototype ({st.hasTurntable ? 'Blender 5.3 Mesh + Turntable' : '2D Layers + Visemes'} — lower face/hair detail)
                    </summary>
                    <div style={{ display: 'grid', gap: 6, marginTop: 8 }}>
                      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 6 }}>
                        <img
                          src={`${base}_front.png`}
                          alt={`${ch.name} ${st.label} local rig front`}
                          style={{ width: '100%', borderRadius: 6, objectFit: 'contain', background: '#0f172a', maxHeight: 190 }}
                        />
                        <img
                          src={`${base}_three_quarter.png`}
                          alt={`${ch.name} ${st.label} local rig three quarter`}
                          style={{ width: '100%', borderRadius: 6, objectFit: 'contain', background: '#0f172a', maxHeight: 190 }}
                        />
                      </div>
                      <img
                        src={`${base}_expression_sheet.png`}
                        alt={`${ch.name} ${st.label} local expressions`}
                        style={{ width: '100%', borderRadius: 6, background: '#0f172a' }}
                      />
                      {st.hasViseme && (
                        <img
                          src={`${base}_mouth_viseme_sheet.png`}
                          alt={`${ch.name} mouth visemes`}
                          style={{ width: '100%', borderRadius: 6, background: '#0f172a' }}
                        />
                      )}
                      {st.hasTurntable && (
                        <video
                          src={`${base}_turntable.mp4`}
                          controls
                          preload="metadata"
                          style={{ width: '100%', borderRadius: 6, background: '#000', maxHeight: 190 }}
                        />
                      )}
                    </div>
                  </details>
                </div>
              );
            })}
          </div>
        </div>
      ))}

      {/* 7 Skeletal Animation Tests */}
      <div className="card">
        <div className="row" style={{ justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
          <h3 style={{ margin: 0, fontSize: 14.5 }}>7 Skeletal Animation Tests (Blender 5.3 · <code>media\characters\animation_tests\</code>)</h3>
          <span className="badge info">Kept Separate from Final Videos</span>
        </div>
        <div className="grid-3 mt" style={{ gap: 10 }}>
          {ANIM_TESTS.map((t) => (
            <div key={t.file} className="card" style={{ background: 'var(--surface-2)', padding: 10 }}>
              <strong style={{ fontSize: 12 }}>{t.label}</strong>
              <video
                src={`/media-files/characters/animation_tests/${t.file}`}
                controls
                preload="metadata"
                style={{ width: '100%', borderRadius: 6, marginTop: 6, background: '#000', maxHeight: 170 }}
              />
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
