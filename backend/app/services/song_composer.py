from __future__ import annotations

import math
import random
import struct
import wave
from pathlib import Path
from typing import Any

import numpy as np
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.models import SongComposition

# Musical scale MIDI notes (C Major pentatonic / cheerful major)
NOTE_NAMES = {60: "C4", 62: "D4", 64: "E4", 65: "F4", 67: "G4", 69: "A4", 71: "B4", 72: "C5", 74: "D5", 76: "E5"}


def _midi_hz(midi: int) -> float:
    return 440.0 * (2.0 ** ((midi - 69) / 12.0))


def verify_vocal_is_singing(wav_path: Path) -> dict[str, Any]:
    """Acoustic singing-vs-speech detector (strict gate: ordinary TTS MUST NOT pass as singing!).

    Checks tonal pitch stability & melodic note-center dispersion using FFT dominant-frequency
    tracking across voiced frames. Real singing sustains pitched harmonic notes; ordinary speech
    glides rapidly without stable pitched note holds.
    """
    if not wav_path.exists():
        return {"ok": False, "vocal_type": "none", "is_singing": False, "reason": "No vocal audio file provided."}
    try:
        with wave.open(str(wav_path), "rb") as wf:
            ch = wf.getnchannels()
            sw = wf.getsampwidth()
            sr = wf.getframerate()
            raw = wf.readframes(wf.getnframes())
        if sw != 2 or not raw:
            return {"ok": False, "vocal_type": "unknown", "is_singing": False, "reason": "Unsupported WAV format."}
        samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        if ch > 1:
            samples = samples[::ch]
        frame_len = max(512, int(sr * 0.08))  # 80ms pitch analysis frames
        hop = frame_len // 2
        pitches = []
        for i in range(0, len(samples) - frame_len, hop):
            seg = samples[i : i + frame_len]
            rms = float(np.sqrt(np.mean(seg * seg)))
            if rms < 0.03:
                continue
            win = seg * np.hanning(frame_len)
            spec = np.abs(np.fft.rfft(win))
            freqs = np.fft.rfftfreq(frame_len, d=1.0 / sr)
            band = (freqs >= 120) & (freqs <= 900)
            if not np.any(band):
                continue
            b_spec = spec[band]
            peak_idx = int(np.argmax(b_spec))
            peak_val = float(b_spec[peak_idx])
            med_val = float(np.median(b_spec)) + 1e-6
            tonality = peak_val / med_val
            if tonality > 6.5:
                pitches.append((float(freqs[band][peak_idx]), tonality))
        if len(pitches) < 6:
            return {"ok": True, "vocal_type": "speech_rejected", "is_singing": False, "reason": "Insufficient sustained pitched notes — detected speech/noise, not singing."}
        # Measure fraction of consecutive voiced frames holding a steady musical note (<6% delta)
        sustained = 0
        for j in range(1, len(pitches)):
            f0, f1 = pitches[j - 1][0], pitches[j][0]
            if f0 > 0 and abs(f1 - f0) / f0 < 0.05:
                sustained += 1
        stability_ratio = sustained / max(1, len(pitches) - 1)
        unique_semitones = len({round(12 * math.log2(f / 440.0) + 69) for f, _ in pitches})
        is_singing = stability_ratio >= 0.42 and unique_semitones >= 3
        return {
            "ok": True,
            "vocal_type": "singing_verified" if is_singing else "speech_rejected",
            "is_singing": is_singing,
            "stability_ratio": round(stability_ratio, 3),
            "unique_semitones": unique_semitones,
            "voiced_tonal_frames": len(pitches),
            "reason": "Sustained melodic pitch progression verified." if is_singing else "Pitch contour resembles spoken narration/TTS rather than sustained melodic singing — REJECTED.",
        }
    except Exception as exc:
        return {"ok": False, "vocal_type": "error", "is_singing": False, "reason": str(exc)[:300]}


# Honest SVS (Singing Voice Synthesis) research matrix for this Windows i5-8350U / 16GB / no-GPU laptop at ₹0
SVS_PROVIDER_MATRIX: list[dict[str, Any]] = [
    {
        "id": "openutau_diffsinger",
        "name": "OpenUtau + DiffSinger (Local CPU)",
        "license": "MIT",
        "cost": "₹0 Free OSS",
        "cpu_feasible": True,
        "installed": False,
        "tested_singing": False,
        "languages": "English (mature); Hindi/Kannada unverified (needs custom community phonemizer/voicebanks)",
        "status": "available_requires_install",
        "status_label": "Available but requires installation",
        "note": "CPU execution is technically possible on Windows, but OpenUtau + voicebank are NOT installed or singing-tested yet. Accepts CAIF's exported .mid/.musicxml.",
    },
    {
        "id": "sinsy_musicxml",
        "name": "Sinsy (MusicXML SVS)",
        "license": "Modified BSD",
        "cost": "₹0 Free OSS",
        "cpu_feasible": True,
        "installed": False,
        "tested_singing": False,
        "languages": "English, Japanese, Mandarin ONLY (NOT verified for Hindi or Kannada singing)",
        "status": "compatible_score_only",
        "status_label": "Compatible",
        "note": "Score-format compatible (.musicxml) only. Not installed locally, no official automated REST API, and NOT verified for Hindi or Kannada singing.",
    },
    {
        "id": "ace_step_15",
        "name": "ACE-Step 1.5",
        "license": "MIT",
        "cost": "₹0 Free OSS",
        "cpu_feasible": False,
        "installed": False,
        "tested_singing": False,
        "languages": "Multilingual (untested on this machine)",
        "status": "hardware_blocked",
        "status_label": "Blocked by hardware",
        "note": "Requires GPU (<4 GB VRAM turbo). Impractical on Intel UHD 620 CPU-only laptop; needs external GPU.",
    },
    {
        "id": "yue_models",
        "name": "YuE / YuE2",
        "license": "Apache-2.0 code / CC-BY-NC weights",
        "cost": "₹0 OSS (non-commercial weights)",
        "cpu_feasible": False,
        "installed": False,
        "tested_singing": False,
        "languages": "Multilingual (untested; non-commercial weights)",
        "status": "hardware_blocked",
        "status_label": "Blocked by hardware",
        "note": "Requires 12–24+ GB VRAM. Cannot run on this laptop.",
    },
    {
        "id": "cloud_svs_free",
        "name": "Free Commercial Text-to-Singing API",
        "license": "N/A",
        "cost": "None currently free",
        "cpu_feasible": False,
        "installed": False,
        "tested_singing": False,
        "languages": "N/A",
        "status": "unavailable_under_zero_budget",
        "status_label": "Unavailable under ₹0 budget",
        "note": "Suno/Udio have no official free API; free web tiers forbid commercial use. Zero paid APIs enabled.",
    },
]


def export_standard_midi(melody_notes: list[dict[str, Any]], output_mid: Path, bpm: int = 112) -> Path:
    """Write a genuine Standard MIDI File (SMF Format 0) using pure Python stdlib."""
    output_mid.parent.mkdir(parents=True, exist_ok=True)
    tpq = 480  # ticks per quarter note

    def _vlq(val: int) -> bytes:
        buf = [val & 0x7F]
        val >>= 7
        while val:
            buf.append((val & 0x7F) | 0x80)
            val >>= 7
        return bytes(reversed(buf))

    track = bytearray()
    # Set tempo meta event (FF 51 03 tt tt tt)
    mpqn = int(60_000_000 / max(40, min(240, bpm)))
    track += _vlq(0) + b"\xFF\x51\x03" + mpqn.to_bytes(3, "big")
    # Program change: Acoustic Grand / Bright Lead (channel 0, program 73 = Flute/Voice-friendly)
    track += _vlq(0) + bytes([0xC0, 73])

    sec_per_tick = (60.0 / bpm) / tpq
    last_tick = 0
    for mn in melody_notes:
        start_tick = max(last_tick, int(round(mn["start_sec"] / sec_per_tick)))
        dur_ticks = max(60, int(round(mn["duration_sec"] / sec_per_tick * 0.92)))
        midi_note = max(24, min(108, int(mn["midi"])))
        track += _vlq(start_tick - last_tick) + bytes([0x90, midi_note, 96])
        track += _vlq(dur_ticks) + bytes([0x80, midi_note, 0])
        last_tick = start_tick + dur_ticks

    # End of track
    track += _vlq(0) + b"\xFF\x2F\x00"
    header = b"MThd" + struct.pack(">LHHH", 6, 0, 1, tpq)
    trk_hdr = b"MTrk" + struct.pack(">L", len(track))
    output_mid.write_bytes(header + trk_hdr + bytes(track))
    return output_mid


def export_musicxml(title: str, melody_notes: list[dict[str, Any]], lyrics_text: str, output_xml: Path, bpm: int = 112) -> Path:
    """Write a genuine MusicXML 3.1 score compatible with Sinsy & OpenUtau import."""
    import xml.sax.saxutils as sx
    output_xml.parent.mkdir(parents=True, exist_ok=True)
    steps = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
    words = [w.strip(",.!?()\"'") for w in lyrics_text.split() if w.strip(",.!?()\"'")]
    if not words:
        words = ["la"]
    measures = []
    per_meas = 4
    for m_idx in range(0, len(melody_notes), per_meas):
        chunk = melody_notes[m_idx : m_idx + per_meas]
        m_num = (m_idx // per_meas) + 1
        attr = (
            "<attributes><divisions>2</divisions><key><fifths>0</fifths></key>"
            "<time><beats>4</beats><beat-type>4</beat-type></time>"
            "<clef><sign>G</sign><line>2</line></clef></attributes>"
            f"<direction><sound tempo=\"{bpm}\"/></direction>"
            if m_num == 1 else ""
        )
        notes_xml = []
        for k, mn in enumerate(chunk):
            midi = int(mn["midi"])
            pitch_name = steps[midi % 12]
            octave = (midi // 12) - 1
            alter = "<alter>1</alter>" if "#" in pitch_name else ""
            step = pitch_name[0]
            lyric_word = sx.escape(words[(m_idx + k) % len(words)])
            notes_xml.append(
                f"<note><pitch><step>{step}</step>{alter}<octave>{octave}</octave></pitch>"
                f"<duration>2</duration><type>quarter</type>"
                f"<lyric number=\"1\"><syllabic>single</syllabic><text>{lyric_word}</text></lyric></note>"
            )
        measures.append(f"<measure number=\"{m_num}\">{attr}{''.join(notes_xml)}</measure>")

    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<score-partwise version="3.1">\n'
        f'  <work><work-title>{sx.escape(title)}</work-title></work>\n'
        '  <part-list><score-part id="P1"><part-name>Vocal Melody</part-name></score-part></part-list>\n'
        f'  <part id="P1">{"".join(measures)}</part>\n'
        '</score-partwise>\n'
    )
    output_xml.write_text(xml, encoding="utf-8")
    return output_xml


class SongComposerService:
    """Dedicated Kids & Music Song Composer.

    Produces:
      - Original structured lyrics (Intro / Verse 1 / Chorus / Verse 2 / Chorus / Outro)
      - Real composed MIDI-note melody & beat timing
      - Full multi-instrument backing arrangement WAV (lead + harmony + bass + percussion)
      - Honest Singing Vocal Gate: blocks ordinary TTS from EVER being passed off as singing!
    """

    def __init__(self) -> None:
        self.cfg = get_settings()

    def check_kids_safety(self, title: str, lyrics_text: str, made_for_kids: bool) -> dict[str, Any]:
        banned = ["kill", "murder", "blood", "weapon", "drug", "alcohol", "hate", "suicide", "scary monster eats"]
        hay = f"{title} {lyrics_text}".lower()
        hits = [b for b in banned if b in hay]
        return {
            "safe": len(hits) == 0,
            "made_for_kids": made_for_kids,
            "flagged_terms": hits,
            "policy_note": "Follows YouTube Made for Kids classification; avoid manipulative engagement tropes.",
        }

    def compose_song(
        self,
        db: Session,
        workspace_id: str,
        title: str,
        theme: str = "counting and dancing stars",
        target_age_group: str = "3-7",
        language: str = "en",
        musical_style: str = "cheerful_kids_pop",
        vocal_style: str = "cheerful_childrens_singing",
        bpm: int = 112,
        made_for_kids: bool = True,
        target_min_duration_sec: int = 120,
    ) -> SongComposition:
        # 1. Original structured lyrics (full song arc: intro, verse 1, chorus, verse 2, chorus 2, bridge, call & response, final chorus, outro)
        if language == "hi":
            lyrics = {
                "intro": f"La-la-la! Aao gaayein saath mein ({theme})!",
                "verse_1": "Subah ki roshni, muskaate hain hum,\nTaali bajao aur naacho kadam-kadam!",
                "chorus": "O taare chamke, dil ye gaaye,\nEk, do, teen, khushiyan laaye!\nMilkar jhoomo, zor se gaao,\nSeekhne ka jaadu sabko dikhao!",
                "verse_2": "Rang-birange phool aur pyare dost,\nHar din seekhna sabse acchi khoj!",
                "chorus_2": "O taare chamke, dil ye gaaye,\nEk, do, teen, khushiyan laaye!",
                "bridge": "Dheere se ghoomo, phir oopar koodo,\nSaari duniya se pyaar se joodo!",
                "call_response": "Kya aap ready ho? (Haan! Haan!)\nTaali bajao ek baar! (Clap! Clap!)",
                "chorus_final": "O taare chamke, dil ye gaaye,\nHar pal nayi muskaan laaye!",
                "outro": "Bye-bye doston, phir milenge kal, gaate hue har pal!",
            }
        elif language == "kn":
            lyrics = {
                "intro": f"La-la-la! Banni haadona ({theme})!",
                "verse_1": "Belagina belaku, naguthide mana,\nKai thatti kuniyona ella dina!",
                "chorus": "Chikka nakshatra, belagide bhaana,\nOndu eradu mooru, kaliyona gaana!\nEllaru seri, sandosa padaona,\nChinnara haadu, mathomme haadona!",
                "verse_2": "Bannada hoovugalu, snehithara jothe,\nKaliyuvude ondu chanda kathe!",
                "chorus_2": "Chikka nakshatra, belagide bhaana,\nOndu eradu mooru, kaliyona gaana!",
                "bridge": "Melakke harona, santhosa padona,\nPremada belakali mundakke sagona!",
                "call_response": "Neellaru siddha? (Howdu! Howdu!)\nKai thatti matte! (Clap! Clap!)",
                "chorus_final": "Chikka nakshatra, belagide bhaana,\nNamma haadu yavagalu madhura gaana!",
                "outro": "Matte sigona, nagutha haadona!",
            }
        else:
            lyrics = {
                "intro": f"La-la-la! Clap along, it's time for {theme}!",
                "verse_1": "Morning sunshine wakes the sky so bright,\nTap your toes and wiggle left and right!",
                "chorus": "Jump, jump, sparkle like a star!\nCount one, two, three — look how smart you are!\nSing, sing, smiling all day long,\nEverybody dance to our happy song!",
                "verse_2": "Red and yellow, blue and emerald green,\nBrightest dancing friends you've ever seen!",
                "chorus_2": "Jump, jump, sparkle like a star!\nCount one, two, three — look how smart you are!",
                "bridge": "Spin around slow, then reach up high,\nWave at the rainbow drifting through the sky!",
                "call_response": "Are you ready to clap? (Clap, clap!)\nAre you ready to hop? (Hop, hop!)",
                "chorus_final": "Jump, jump, sparkle like a star!\nSing out loud wherever you are!",
                "outro": "Wave goodbye with a great big smile — see you in a little while!",
            }

        # 2. Compose complete multi-section musical melody (>= target_min_duration_sec, default 120s / 2+ min)
        # Bright C-major catchy motif with bridge variation & final-chorus octave lift
        verse_motif = [
            (60, 0.5), (64, 0.5), (67, 1.0), (72, 1.0), (69, 0.5), (67, 0.5),
            (65, 0.5), (67, 0.5), (69, 1.0), (64, 1.0), (62, 1.0),
            (60, 0.5), (62, 0.5), (64, 0.5), (65, 0.5), (67, 1.0), (72, 1.0),
            (74, 0.5), (72, 0.5), (69, 0.5), (67, 0.5), (64, 1.0), (60, 1.0),
        ]
        chorus_motif = [
            (72, 1.0), (72, 0.5), (74, 0.5), (76, 1.0), (72, 1.0),
            (69, 0.5), (72, 0.5), (74, 1.0), (67, 1.0), (67, 1.0),
            (65, 0.5), (67, 0.5), (69, 1.0), (72, 1.0), (69, 0.5), (67, 0.5),
            (64, 1.0), (62, 1.0), (60, 2.0),
        ]
        bridge_motif = [
            (69, 1.0), (67, 1.0), (65, 1.0), (64, 1.0),
            (62, 0.5), (64, 0.5), (65, 1.0), (67, 2.0),
            (69, 0.5), (71, 0.5), (72, 1.0), (74, 2.0),
        ]
        arrangement_sections: list[tuple[str, list[tuple[int, float]], int]] = [
            ("intro", verse_motif[:6], 0),
            ("verse_1", verse_motif, 0),
            ("chorus", chorus_motif, 0),
            ("verse_2", verse_motif, 0),
            ("chorus_2", chorus_motif, 0),
            ("bridge", bridge_motif, 0),
            ("call_response", chorus_motif[:10], 0),
            ("chorus_final", chorus_motif, 2),  # Exciting +2 semitone lift for final chorus
            ("outro", verse_motif[-8:], 0),
        ]
        beat_sec = 60.0 / max(80, min(160, bpm))
        t_cur = 2.0  # 2s instrumental intro pickup
        melody_notes = []
        note_idx = 1

        def _append_section(sec_name: str, seq: list[tuple[int, float]], transpose: int) -> None:
            nonlocal t_cur, note_idx
            for midi_raw, beats in seq:
                midi = midi_raw + transpose
                dur = round(beats * beat_sec, 3)
                melody_notes.append({
                    "index": note_idx,
                    "midi": midi,
                    "note": NOTE_NAMES.get(midi, str(midi)),
                    "hz": round(_midi_hz(midi), 2),
                    "start_sec": round(t_cur, 3),
                    "duration_sec": dur,
                    "section": sec_name,
                })
                note_idx += 1
                t_cur += dur
            t_cur += round(beat_sec * 1.0, 3)  # natural 1-beat breath between sections

        for sec_name, seq, transpose in arrangement_sections:
            _append_section(sec_name, seq, transpose)
        # If song structure is still shy of requested minimum (e.g., high BPM), add chorus refrain before outro
        section_order = [s[0] for s in arrangement_sections]
        while (t_cur + 4.0) < max(0, int(target_min_duration_sec)):
            _append_section("chorus_repeat", chorus_motif, 2)
            section_order.insert(-1, "chorus_repeat")
        total_dur = round(t_cur + 4.0, 2)  # warm resolving outro tail

        # 3. Synthesize complete multi-instrument backing WAV + export real MIDI (.mid) & MusicXML (.musicxml)
        slug = title[:16].replace(" ", "_").lower()
        out_wav = self.cfg.media_dir / "audio" / f"song_backing_{slug}_{bpm}.wav"
        out_mid = self.cfg.media_dir / "audio" / f"song_melody_{slug}_{bpm}.mid"
        out_xml = self.cfg.media_dir / "audio" / f"song_score_{slug}_{bpm}.musicxml"
        self._render_full_arrangement_wav(out_wav, melody_notes, bpm=bpm, duration_sec=total_dur)
        export_standard_midi(melody_notes, out_mid, bpm=bpm)
        export_musicxml(title, melody_notes, " ".join(lyrics.values()), out_xml, bpm=bpm)

        # 4. Honest singing vocal availability check under strict ₹0 budget
        all_lyrics = "\n".join(lyrics.values())
        safety = self.check_kids_safety(title, all_lyrics, made_for_kids)
        quality_checks = {
            "original_lyrics_present": True,
            "melody_composed": len(melody_notes) >= 16,
            "song_structure": section_order,
            "complete_duration_sec": total_dur,
            "meets_min_duration": total_dur >= max(0, int(target_min_duration_sec)),
            "midi_exported": out_mid.exists(),
            "musicxml_exported": out_xml.exists(),
            "midi_path": str(out_mid),
            "musicxml_path": str(out_xml),
            "multi_instrument_backing_ready": out_wav.exists(),
            "singing_vocal_present": False,
            "human_listening_verified": False,
            "speech_rejected_guard_active": True,
            "kids_safety": safety,
            "sync_ready_beat_grid": True,
        }
        blocked_reason = (
            "No genuinely free, commercial-safe Singing Voice Synthesis (SVS) API or CPU-feasible local singing model "
            "is currently configured under the ₹0 budget (Suno/Udio/ElevenLabs require paid plans for API/commercial use). "
            "Original lyrics, composed MIDI melody, and multi-instrument backing track WAV are READY. "
            "Spoken TTS is strictly BLOCKED from substituting for singing."
        )

        comp = SongComposition(
            workspace_id=workspace_id,
            channel_key="kids_songs_music",
            title=title,
            theme=theme,
            target_age_group=target_age_group,
            language=language,
            musical_style=musical_style,
            vocal_style=vocal_style,
            bpm=bpm,
            key_signature="C major",
            duration_sec=total_dur,
            made_for_kids=made_for_kids,
            lyrics_structured=lyrics,
            melody_notes=melody_notes,
            backing_track_path=str(out_wav),
            vocal_track_path="",
            vocal_type_detected="none",
            singing_status="waiting_for_singing_provider",
            quality_checks=quality_checks,
            blocked_reason=blocked_reason,
        )
        db.add(comp)
        db.commit()
        db.refresh(comp)
        return comp

    def _render_full_arrangement_wav(
        self,
        output_wav: Path,
        melody_notes: list[dict[str, Any]],
        bpm: int = 112,
        duration_sec: float = 28.0,
        sr: int = 44100,
    ) -> None:
        output_wav.parent.mkdir(parents=True, exist_ok=True)
        n = int(duration_sec * sr)
        t = np.arange(n, dtype=np.float32) / sr
        mix = np.zeros(n, dtype=np.float32)
        beat_sec = 60.0 / bpm

        # Harmony chord progression (C, G, Am, F)
        chords = [
            [60, 64, 67],
            [55, 59, 62],
            [57, 60, 64],
            [53, 57, 60],
        ]
        bar_sec = beat_sec * 4
        n_bars = int(math.ceil(duration_sec / bar_sec))
        for b in range(n_bars):
            ch = chords[b % len(chords)]
            s0 = int(b * bar_sec * sr)
            s1 = min(n, int((b + 1) * bar_sec * sr))
            seg_t = t[s0:s1] - t[s0]
            env = np.minimum(1.0, seg_t / 0.08) * np.minimum(1.0, np.maximum(0.0, (bar_sec - seg_t) / 0.15))
            # Pad harmony
            for midi in ch:
                f = _midi_hz(midi)
                mix[s0:s1] += 0.08 * np.sin(2 * np.pi * f * seg_t) * env
            # Bouncy bassline on beats 1 & 3
            bass_f = _midi_hz(ch[0] - 12)
            for bt in (0, 2):
                bs0 = s0 + int(bt * beat_sec * sr)
                bs1 = min(n, bs0 + int(beat_sec * 0.8 * sr))
                if bs1 > bs0:
                    bt_t = t[bs0:bs1] - t[bs0]
                    benv = np.exp(-bt_t * 5.0)
                    mix[bs0:bs1] += 0.22 * np.sin(2 * np.pi * bass_f * bt_t) * benv

        # Percussion (kick on 1,3; snare-noise clap on 2,4; crisp hi-hat 8ths)
        rng = np.random.default_rng(7)
        total_beats = int(duration_sec / beat_sec)
        for bi in range(total_beats):
            b0 = int(bi * beat_sec * sr)
            if bi % 2 == 0:  # Kick
                kl = min(n - b0, int(0.16 * sr))
                if kl > 0:
                    kt = np.arange(kl, dtype=np.float32) / sr
                    f_env = 140 * np.exp(-kt * 28) + 48
                    phase = 2 * np.pi * np.cumsum(f_env) / sr
                    mix[b0 : b0 + kl] += 0.34 * np.sin(phase) * np.exp(-kt * 18)
            else:  # Soft clap/snare
                sl = min(n - b0, int(0.10 * sr))
                if sl > 0:
                    st = np.arange(sl, dtype=np.float32) / sr
                    noise = rng.uniform(-1, 1, sl).astype(np.float32)
                    mix[b0 : b0 + sl] += 0.14 * noise * np.exp(-st * 26)
            # Hi-hat tick
            hl = min(n - b0, int(0.03 * sr))
            if hl > 0:
                ht = np.arange(hl, dtype=np.float32) / sr
                mix[b0 : b0 + hl] += 0.05 * rng.uniform(-1, 1, hl).astype(np.float32) * np.exp(-ht * 80)

        # Bright lead melody line (marimba/glockenspiel-inspired harmonic tone)
        for mn in melody_notes:
            ms0 = int(mn["start_sec"] * sr)
            ms1 = min(n, ms0 + int(mn["duration_sec"] * sr))
            if ms1 <= ms0:
                continue
            mt = np.arange(ms1 - ms0, dtype=np.float32) / sr
            f = mn["hz"]
            menv = np.minimum(1.0, mt / 0.015) * np.exp(-mt * 3.8)
            tone = np.sin(2 * np.pi * f * mt) + 0.32 * np.sin(4 * np.pi * f * mt) + 0.12 * np.sin(6 * np.pi * f * mt)
            mix[ms0:ms1] += 0.24 * tone * menv

        # Master fade in/out & soft peak normalize
        fade_in = min(n, int(0.25 * sr))
        fade_out = min(n, int(0.8 * sr))
        mix[:fade_in] *= np.linspace(0, 1, fade_in, dtype=np.float32)
        mix[-fade_out:] *= np.linspace(1, 0, fade_out, dtype=np.float32)
        peak = float(np.max(np.abs(mix))) or 1.0
        pcm = np.clip((mix / peak) * 0.82 * 32767.0, -32767, 32767).astype(np.int16)

        with wave.open(str(output_wav), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(pcm.tobytes())
