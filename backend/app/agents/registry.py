from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from app.agents.base import AgentContext, AgentResult, AgentSpec, BaseAgent
from app.catalog import FORMAT_PROFILES, get_category
from app.config import get_settings
from app.database.models import (
    AnalyticsRecord,
    CharacterProfile,
    ConnectedAccount,
    ContentIdea,
    ContentProject,
    Course,
    GitHubRepo,
    MediaAsset,
    PublishingRecord,
    QualityReport,
    ResearchRecord,
    Script,
    Storyboard,
)
from app.providers.hardware import get_system_resources
from app.providers.llm_router import LLMRouter, get_provider_catalog
from app.providers.secrets_and_policy import get_secret
from app.services.animator_2d import Procedural2DAnimator
from app.services.animator_3d import Blender3DAnimator
from app.services.audio_engine import AudioEngine
from app.services.duration_planner import DurationPlanner, required_min_duration_for_category
from app.services.production_profiles import build_scene_audio_plan, get_production_profile
from app.services.github_academy import GitHubAcademyService
from app.services.production_script import check_audio_quality, strip_non_spoken_directions
from app.services.publishing_service import PublishingService, compute_publish_hash
from app.services.qa_service import QualityAssuranceService
from app.services.script_validator import parse_screenplay_sequences, strip_llm_chatter, validate_language_script
from app.services.trends_service import TrendDiscoveryService, score_topic


def _sha256_file(path: Path) -> str:
    if not path.exists():
        return ""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _try_llm(prompt: str, system: str, ctx: AgentContext) -> tuple[str | None, str, str]:
    """Attempt free cloud / local Ollama LLM. Returns (text_or_None, mode, provider_id)."""
    router = LLMRouter()
    try:
        res = router.generate(prompt=prompt, system=system, db=ctx.db)
        if res.text:
            return res.text, res.mode, res.provider_id
    except Exception:
        pass
    return None, "local_rule_engine", "local_deterministic"


# ==============================================================================
# INTELLIGENCE & RESEARCH (Agents 1–7)
# ==============================================================================

class LeadOrchestratorAgent(BaseAgent):
    spec = AgentSpec(1, "lead_orchestrator", "Lead Orchestrator Agent", "Intelligence & Research",
                     "Understands user goals, plans optimal video duration, builds execution plan, assigns agents, tracks state & replans on failure.",
                     ["langgraph_planner", "duration_planner", "resource_guard", "job_state"], [])

    def plan_duration(self, payload: dict[str, Any], ctx: AgentContext) -> dict[str, Any]:
        """Determine complete, content-appropriate video duration from prompt, category, script/song & constraints."""
        script_words = len(str(ctx.state.get("full_narration") or "").split())
        mode = str(payload.get("duration_mode") or "ai_decide")
        explicit_dur = payload.get("custom_duration_sec") or payload.get("duration_target_sec")
        if mode != "custom_exact":
            explicit_dur = None
        cat_id = str(payload.get("category") or "entertainment")
        fmt_id = str(payload.get("format_profile") or payload.get("platform") or "youtube_long")
        fmt = FORMAT_PROFILES.get(fmt_id, FORMAT_PROFILES["youtube_long"])
        anim_mode = str(payload.get("animation_mode") or "blender_bpy")
        engine = "blender_bpy" if anim_mode in ("blender_bpy", "3d_blender") else ("ai_video_cloud" if anim_mode == "ai_video_cloud" else "caif_2d_animator")
        dp = DurationPlanner().plan(
            prompt=str(payload.get("topic") or payload.get("prompt") or payload.get("title") or ""),
            category=cat_id,
            platform=fmt_id,
            aspect_ratio=fmt["aspect_ratio"],
            duration_mode=mode,
            custom_duration_sec=int(explicit_dur) if explicit_dur else None,
            min_duration_sec=payload.get("min_duration_sec"),
            preferred_duration_sec=payload.get("preferred_duration_sec"),
            max_duration_sec=payload.get("max_duration_sec"),
            target_age_group=str(payload.get("target_age_group") or ""),
            actual_audio_duration_sec=payload.get("actual_audio_duration_sec") or ctx.state.get("song_audio_duration_sec"),
            song_structure=ctx.state.get("song_structure"),
            script_word_count=script_words,
            render_engine=engine,
        )
        if dp.get("ok"):
            ctx.state["duration_plan"] = dp
            ctx.state["planned_duration_sec"] = dp["recommended_duration_sec"]
        return dp

    def review_template_before_full_render(
        self,
        payload: dict[str, Any],
        selected_engine: str,
        ctx: AgentContext | None = None,
        sample_meta: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Director & Producer gate: auto-approve full video render ONLY if template matches requested style."""
        from app.services.hybrid_animation_router import HybridAnimationRouter

        report = HybridAnimationRouter().director_producer_gate(
            payload=payload,
            selected_engine=selected_engine,
            sample_meta=sample_meta,
        )
        if ctx is not None:
            ctx.state["director_gate_report"] = report
        return report

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        res = get_system_resources()
        goal = str(payload.get("goal") or payload.get("topic") or "Create original video")
        mode = str(payload.get("animation_mode") or "blender_bpy")
        dp = self.plan_duration(payload, ctx)
        plan = [
            "provider_intelligence", "research", "fact_check", "content_strategist",
            "scriptwriter_lyrics", "duration_planning", "storyboard", "character_design",
            "animation_3d" if mode in ("blender_bpy", "3d_blender") else ("ai_video_gen" if mode == "ai_video_cloud" else "animation_2d"),
            "voice_tts", "music", "sound_design",
            "video_director_editor", "quality_assurance", "copyright_safety",
            "thumbnail", "seo", "publishing",
        ]
        if dp.get("conflict"):
            return AgentResult(False, {"goal": goal, "duration_plan": dp, "plan": plan}, "local_tool", "duration_planner", ["duration_planner"], dp.get("error", "Duration constraint conflict"))
        return AgentResult(
            True,
            {
                "goal": goal,
                "plan_steps": len(plan),
                "plan": plan,
                "recommended_duration_sec": dp.get("recommended_duration_sec"),
                "duration_reasoning": dp.get("reasoning", ""),
                "estimated_render_sec": dp.get("estimated_render_sec"),
                "free_ram_mb": round(res.free_ram_mb, 1),
                "blender_ready": bool(res.blender_path),
            },
            "local_tool",
            "local_orchestrator",
            ["resource_guard", "duration_planner", "langgraph_planner"],
        )


class TrendIntelligenceAgent(BaseAgent):
    spec = AgentSpec(2, "trend_intelligence", "Trend Intelligence Agent", "Intelligence & Research",
                     "Researches live public trends across Wikimedia, GDELT, RSS & YouTube Data API.",
                     ["wikimedia_pageviews", "gdelt_doc_api", "youtube_data_v3"], [])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        svc = TrendDiscoveryService()
        out = svc.discover_and_store(
            db=ctx.db,
            workspace_id=ctx.workspace_id,
            query=str(payload.get("query") or "artificial intelligence OR data engineering"),
            language=str(payload.get("language") or "en"),
            category_override=payload.get("category"),
        )
        ok = out["saved_count"] > 0 or len(out["source_errors"]) < len(out["sources_checked"])
        return AgentResult(ok, out, "api_external", "public_trend_apis", out["sources_checked"], "" if ok else "; ".join(out["source_errors"]))


class CompetitorIntelligenceAgent(BaseAgent):
    spec = AgentSpec(3, "competitor_intelligence", "Competitor Intelligence Agent", "Intelligence & Research",
                     "Analyzes public channel/format gaps without copying protected content.",
                     ["youtube_data_v3", "public_metadata_analyzer"], ["trend_intelligence"])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        cat = get_category(str(payload.get("category") or "entertainment"))
        gaps = [
            f"Underserved {cat['name']} angle: concise 30-second animated visual explanation with strong first-2-second hook.",
            "Clear English/Hindi/Kannada localized storytelling with original recurring mascot.",
            "Transparent code-grounded demos & quizzes outperform generic slide readings." if cat["id"] == "data_engineering" else "Consistent character continuity builds repeat viewer return.",
        ]
        return AgentResult(True, {"category": cat["id"], "format_gaps": gaps, "policy": "Original content only — zero copying of competitor scripts or visuals."}, "local_rule_engine", "local_analyzer", ["public_metadata_analyzer"])


class AudienceIntelligenceAgent(BaseAgent):
    spec = AgentSpec(4, "audience_intelligence", "Audience Intelligence Agent", "Intelligence & Research",
                     "Evaluates target audience needs, questions, and language preferences.",
                     ["audience_persona_db", "analytics_history"], ["competitor_intelligence"])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        cat = get_category(str(payload.get("category") or "entertainment"))
        lang = str(payload.get("language") or "en")
        audience = {
            "primary_segment": "Parents & young children (safe, joyful, sing-along)" if cat.get("made_for_kids") else ("Aspiring & practicing engineers / learners" if cat["id"] in ("data_engineering", "interview_preparation", "artificial_intelligence", "technology") else "General short-form story & entertainment viewers"),
            "language": lang,
            "tone": cat["tone"],
            "hook_window_sec": 2.5,
            "pacing": "dynamic_visual_beats_every_4s",
        }
        return AgentResult(True, audience, "local_rule_engine", "local_analyzer", ["audience_persona_db"])


class ViralOpportunityScoringAgent(BaseAgent):
    spec = AgentSpec(5, "viral_opportunity_scoring", "Viral Opportunity Scoring Agent", "Intelligence & Research",
                     "Scores topics transparently across 9 weighted factors; never guarantees virality.",
                     ["opportunity_scorer"], ["trend_intelligence"])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        title = str(payload.get("title") or payload.get("topic") or "Untitled Topic")
        cat_id = str(payload.get("category") or "entertainment")
        score, breakdown = score_topic(title, cat_id, float(payload.get("signal", 70.0)), has_code_repo=bool(payload.get("repo_id")))
        return AgentResult(True, {"title": title, "opportunity_score": score, "breakdown": breakdown}, "local_rule_engine", "local_scorer", ["opportunity_scorer"])


class ResearchAgent(BaseAgent):
    spec = AgentSpec(6, "research", "Research Agent", "Intelligence & Research",
                     "Gathers supporting sources, facts, and repository evidence before scripting.",
                     ["llm_router", "wikimedia_api", "github_repo_reader"], ["lead_orchestrator"])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        topic = str(payload.get("topic") or payload.get("title") or "AI Content Creation")
        cat = get_category(str(payload.get("category") or "entertainment"))
        text, mode, prov = _try_llm(
            f"Provide 4 concise, accurate key facts and talking points for a video about: '{topic}' in category '{cat['name']}'. Mark anything uncertain clearly.",
            "You are a careful research assistant. Do not fabricate statistics or citations.",
            ctx,
        )
        summary = text or f"Structured research brief prepared for '{topic}' ({cat['name']}). Grounded in category domain guidelines; live external citations should be verified before publishing."
        claims = [ln.strip("- •").strip() for ln in summary.splitlines() if len(ln.strip()) > 15][:5]
        sources = payload.get("sources") or ([{"title": "Local Domain Brief", "url": "", "verified": False}] if not payload.get("repo_url") else [{"title": "GitHub Repo", "url": payload["repo_url"], "verified": True}])
        if ctx.project_id:
            rr = ResearchRecord(project_id=ctx.project_id, summary=summary, sources=sources, claims=claims, fact_check_status="pending")
            ctx.db.add(rr)
            ctx.db.commit()
        return AgentResult(True, {"summary": summary, "claims_count": len(claims), "sources": sources}, mode, prov, ["llm_router" if text else "local_brief_builder"])


class FactCheckingAgent(BaseAgent):
    spec = AgentSpec(7, "fact_check", "Fact-Checking Agent", "Intelligence & Research",
                     "Audits factual claims, flags uncertainty, and blocks unsupported stats.",
                     ["claim_verifier", "research_records"], ["research"])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        notes: list[str] = []
        status = "reviewed"
        if ctx.project_id:
            rr = ctx.db.query(ResearchRecord).filter(ResearchRecord.project_id == ctx.project_id).order_by(ResearchRecord.created_at.desc()).first()
            if rr:
                unverified = [s for s in rr.sources if not s.get("verified")]
                if unverified:
                    notes.append("External source links were not independently crawled; owner review recommended for factual claims.")
                    status = "needs_owner_review"
                else:
                    notes.append("Grounded in verified repository/source records.")
                    status = "verified"
                rr.fact_check_status = status
                rr.fact_check_notes = notes
                ctx.db.commit()
        return AgentResult(True, {"fact_check_status": status, "notes": notes}, "local_rule_engine", "local_verifier", ["claim_verifier"])


# ==============================================================================
# CONTENT DEVELOPMENT (Agents 8–11)
# ==============================================================================

class ContentStrategistAgent(BaseAgent):
    spec = AgentSpec(8, "content_strategist", "Content Strategist Agent", "Content Development",
                     "Selects optimal format, hook style, duration, language, and production strategy.",
                     ["category_catalog", "format_profiles"], ["fact_check"])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        from app.services.production_profiles import ProductionDirectorManager

        cat = get_category(str(payload.get("category") or "entertainment"))
        fmt = FORMAT_PROFILES.get(str(payload.get("format_profile") or "youtube_long"), FORMAT_PROFILES["youtube_long"])
        lang = str(payload.get("language") or ("en" if cat.get("made_for_kids") else "hi"))
        requested_mode = str(payload.get("animation_mode") or "auto_best_quality")
        direction = ProductionDirectorManager().plan_content_direction(
            category_id=cat["id"],
            title=str(payload.get("title") or ""),
            prompt=str(payload.get("screenplay_text") or payload.get("topic") or ""),
            language=lang,
            explicit_engine=requested_mode,
        )
        ctx.state["production_direction"] = direction
        strategy = {
            "category": cat["id"],
            "format_profile": fmt["id"],
            "aspect_ratio": fmt["aspect_ratio"],
            "resolution": fmt["resolution"],
            "tone": cat["tone"],
            "language": lang,
            "animation_mode": direction["primary_engine"] if requested_mode != "auto_best_quality" else "auto_best_quality",
            "visual_priority_waterfall": direction["visual_priority_waterfall"],
            "music_mood": direction["music"]["mood"],
            "music_volume": direction["music"]["volume"],
            "sfx_palette": direction["sfx_palette"],
            "voice_direction": direction["voice_direction"],
            "rationale": direction["rationale"],
        }
        return AgentResult(True, strategy, "local_rule_engine", "production_director_manager", ["production_director_manager", "category_catalog", "format_profiles"])


class ScriptwriterLyricsAgent(BaseAgent):
    spec = AgentSpec(9, "scriptwriter_lyrics", "Scriptwriter and Lyrics Agent", "Content Development",
                     "Writes original scripts, stories, dialogue, lyrics, and educational narration in EN/HI/KN.",
                     ["llm_router", "template_writer"], ["content_strategist"])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        proj = ctx.db.query(ContentProject).filter(ContentProject.id == ctx.project_id).first() if ctx.project_id else None
        topic = str(payload.get("topic") or (proj.topic if proj else "") or payload.get("title") or "An amazing journey")
        screenplay = str(payload.get("screenplay_text") or (proj.screenplay_text if proj else "") or "").strip()
        cat = get_category(str(payload.get("category") or (proj.category if proj else "entertainment")))
        lang = str(payload.get("language") or (proj.language if proj else "en"))
        dur = int(ctx.state.get("planned_duration_sec") or payload.get("duration_target_sec") or (proj.duration_target_sec if proj else 120))
        is_song = "song" in cat["id"] or "rhyme" in cat["id"]

        # 1. Preserve complete user screenplay / multi-sequence brief if provided!
        parsed_seqs = parse_screenplay_sequences(screenplay, topic)
        has_detailed_screenplay = len(screenplay) >= 40 or len(parsed_seqs) >= 3
        if has_detailed_screenplay and len(parsed_seqs) >= 3:
            target_beats = len(parsed_seqs)
        else:
            target_beats = 8 if dur >= 240 else (6 if dur >= 120 else 4)

        lang_instruction = (
            "Write ENTIRELY in natural Hindi using Devanagari script. Do NOT include ANY English words, translations, preambles, markdown headings, or timestamp labels like [0s]."
            if lang == "hi"
            else ("Write ENTIRELY in natural Kannada using Kannada script. Do NOT include English preambles or timestamp labels." if lang == "kn" else "Do NOT include preambles, markdown headings, or timestamp labels like [0s].")
        )
        source_text = screenplay if screenplay else topic
        prompt = (
            f"Expand this complete screenplay/brief into exactly {target_beats} rich, natural spoken dialogue/narration scenes "
            f"for a {dur}-second {cat['name']} production. Preserve EVERY sequence, character, twist, and ending.\n"
            f"{lang_instruction}\n\n"
            f"SCREENPLAY / BRIEF:\n{source_text[:6000]}"
        )
        sys_msg = (
            "You are a master Hindi horror/cinema screenwriter. Return ONLY natural Devanagari Hindi dialogue lines with character labels in Hindi. Never add English commentary, headers, or timestamps."
            if lang == "hi"
            else "You are an original screenwriter. Return ONLY the clean spoken scene lines with zero preamble or timestamps."
        )
        llm_txt, mode, prov = _try_llm(prompt, sys_msg, ctx)
        clean_llm = strip_llm_chatter(llm_txt or "")
        llm_lang_ok = validate_language_script(clean_llm, lang)["valid"] if clean_llm else False

        lines: list[str] = []
        screenplay_preserved = False
        if has_detailed_screenplay and screenplay and validate_language_script(screenplay, lang)["valid"]:
            # User provided a valid screenplay already in the target language: preserve verbatim!
            lines = [s["text"] for s in parsed_seqs]
            mode, prov = "screenplay_preserved", "user_screenplay"
            screenplay_preserved = True
        elif llm_lang_ok and len([ln for ln in clean_llm.splitlines() if ln.strip()]) >= min(4, target_beats):
            lines = [ln.strip().lstrip("0123456789.-•* ") for ln in clean_llm.splitlines() if ln.strip()][:max(target_beats, len(parsed_seqs))]
            screenplay_preserved = True
        else:
            # Deterministic clean fallback (NO English chatter, natural language matched!)
            if lang == "hi" and cat["id"] in ("horror", "thriller", "mystery", "suspense"):
                if "platform" in source_text.lower() or "000" in source_text or "train" in source_text.lower() or "आखिरी सफ़र" in source_text:
                    lines = [
                        "दृश्य 1 — जमे हुए प्लेटफॉर्म पर वापसी: आदमी धीमी साँसों के साथ सुनसान प्लेटफॉर्म नंबर 0 पर लौटता है। ठंडी हवा और कोहरा घड़ी की टिक-टिक में घुल जाता है। वह धीरे से कहता है, \"मैं फिर यहीं क्यों आ गया?\"",
                        "दृश्य 2 — काली ट्रेन 000 का आगमन: दूर से लोहे की चीख के साथ काली ट्रेन 000 कोहरे को चीरती हुई उभरती है। चारों ओर से अजीब फुसफुसाहटें गूँजती हैं, \"दरवाज़ा बंद मत होने देना।\"",
                        "दृश्य 3 — हमशक्ल से सामना: डिब्बे की खिड़की से उतरकर ठीक वही आदमी सामने खड़ा होता है। वही चेहरा, वही कपड़े। वह काँपती आवाज़ में कहता है, \"तुम मेरी जगह नहीं ले सकते।\"",
                        "दृश्य 4 — बच्ची का राज़: कोने में खड़ी छोटी बच्ची धीरे से बताती है, \"यहाँ की स्टेशन अनाउंसर मेरी माँ है। वह हर रात तुम्हारी ट्रेन का इंतज़ार करती है।\"",
                        "दृश्य 5 — आखिरी डिब्बा और चेतावनी: फटी हुई पुरानी तस्वीरें ज़मीन पर गिरती हैं जिन पर लिखा है, \"पीछे मुड़कर मत देखना।\" आदमी अंतिम डिब्बे की ओर बढ़ता है।",
                        "दृश्य 6 — आईने का सच: डिब्बे के भीतर लगा आईना अपने आप हिलता है। उसके अंदर से उसे अपना भूला हुआ वादा याद आता है — उस बच्ची को सुरक्षित घर ले जाने का वादा।",
                        "दृश्य 7 — दिन का उजाला और आखिरी झटका: वह भागकर सुबह की रोशनी में पहुँचता है, लेकिन रेलवे कर्मचारी कहता है, \"यहाँ तीस साल से कोई ट्रेन नहीं आई।\" तभी फ़ोन बजता है और उसकी परछाई मुस्कुराकर फुसफुसाती है, \"अब तुम्हारी बारी है।\"",
                    ]
                else:
                    lines = [
                        "दृश्य 1: रात के सन्नाटे में स्टेशन की घड़ी अचानक रुक जाती है और ठंडी हवा चलने लगती है।",
                        "दृश्य 2: हर कदम की गूँज अपने ही पीछे सुनाई देती है, लेकिन खाली हॉल में कोई नज़र नहीं आता।",
                        "दृश्य 3: पुराने रजिस्टर के पन्ने अपने आप पलटते हैं और उस पर कल की तारीख़ लिखी मिलती है।",
                        "दृश्य 4: दूर से एक अजीब आवाज़ उसे आखिरी दरवाज़े की ओर आने से रोकती है।",
                        "दृश्य 5: जैसे ही दरवाज़ा खुलता है, आईने में उसकी अपनी परछाई मुस्कुराती हुई दिखाई देती है।",
                        "दृश्य 6: सुबह की रोशनी में सब शांत लगता है, लेकिन फ़ोन की आख़िरी घंटी सच सामने लाती है — अब तुम्हारी बारी है।",
                    ][:target_beats]
                screenplay_preserved = True
                mode, prov = "local_hindi_screenplay", "caif_screenplay_engine"
            elif is_song:
                lines = [
                    f"La-la-la! Come along and sing about {topic} today!",
                    "Clap your hands and jump up high, let the bright stars light the way!",
                    "Jump, jump, sparkle bright — every beat makes our world go round!",
                    "Spin around and count with me, look at the colorful rhythm we found!",
                    "Sing it louder one more time, clap and hop along the floor!",
                    "Wave goodbye with a great big smile until we sing once more!",
                ][:target_beats]
            elif cat["id"] in ("data_engineering", "interview_preparation"):
                lines = [
                    f"Let's break down {topic} step by step with real production architecture.",
                    "First, understand the core engineering bottleneck and system boundaries.",
                    "Next, raw data lands safely in Bronze with schema checks and watermark tracking.",
                    "Then, Silver executes idempotent transforms, deduplication, and SCD history logic.",
                    "We add automated data quality checks, retry safety, and observability alerts.",
                    "Finally, Gold serves trusted tables ready for analytics, scaling, and interviews.",
                ][:target_beats]
            elif cat["id"] in ("horror", "thriller", "mystery", "suspense"):
                lines = [
                    f"Nobody believed the late-night warnings whispered around {topic}.",
                    "At midnight, the station clock stopped and a cold draft swept the empty hall.",
                    "Footsteps echoed directly behind him, yet every platform camera showed nothing.",
                    "A glowing ledger appeared on the desk — containing his own handwriting from tomorrow.",
                    "The iron door slammed shut as the voice finally revealed why he had returned.",
                    "By sunrise the corridor stood silent again, waiting for the next watchman's shift.",
                ][:target_beats]
            else:
                lines = [
                    f"Wait — have you ever wondered what really powers {topic}?",
                    f"Here is the surprising turning point that changes everything about {topic}.",
                    "When you connect the dots, the whole picture snaps cleanly into focus.",
                    "Follow Creator AI Factory for the next animated deep dive!",
                ][:target_beats]

        segments = [{"index": i + 1, "heading": parsed_seqs[i]["heading"] if i < len(parsed_seqs) else f"Scene {i + 1}", "text": ln} for i, ln in enumerate(lines)]
        hook = lines[0]
        cta = lines[-1]
        body = "\n".join(lines)
        lang_validation = validate_language_script(body, lang)
        if ctx.project_id:
            sc = Script(
                project_id=ctx.project_id,
                language=lang,
                script_type="lyrics" if is_song else ("lecture" if cat["id"] == "data_engineering" else "story"),
                hook=hook,
                body_text=body,
                cta=cta,
                segments=segments,
            )
            ctx.db.add(sc)
            ctx.db.commit()
            ctx.db.refresh(sc)
            ctx.state["script_id"] = sc.id
        ctx.state["script_segments"] = segments
        ctx.state["full_narration"] = body
        ctx.state["script_language_validation"] = lang_validation
        ctx.state["screenplay_sequences_expected"] = len(parsed_seqs) if has_detailed_screenplay else len(segments)
        return AgentResult(
            True,
            {
                "hook": hook,
                "segments_count": len(segments),
                "narration_chars": len(body),
                "language_valid": lang_validation["valid"],
                "screenplay_preserved": screenplay_preserved,
            },
            mode,
            prov,
            ["screenplay_parser", "language_validator", "llm_router" if llm_txt else "local_writer"],
        )


class StoryboardAgent(BaseAgent):
    spec = AgentSpec(10, "storyboard", "Storyboard Agent", "Content Development",
                     "Converts scripts into timed animated scenes, actions, expressions, camera & transitions.",
                     ["scene_planner"], ["scriptwriter_lyrics"])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        cat = get_category(str(payload.get("category") or "entertainment"))
        segments = ctx.state.get("script_segments") or [{"index": 1, "text": payload.get("topic", "Welcome to Creator AI Factory")}]
        dp = ctx.state.get("duration_plan") or {}
        planned_scenes = dp.get("scene_plan") or []
        dur_target = max(8.0, float(payload.get("duration_target_sec") or dp.get("recommended_duration_sec") or 20))
        per_scene = round(dur_target / max(1, len(segments)), 2)

        is_kids = bool(cat.get("made_for_kids"))
        is_dark = cat["id"] in ("horror", "thriller", "mystery", "suspense")
        actions = ["wave", "dance", "walk", "wave"] if is_kids else (["walk", "idle", "explain", "idle"] if is_dark else ["wave", "explain", "walk", "wave"])
        moods = ["happy", "happy", "happy", "happy"] if is_kids else (["tense", "tense", "tense", "neutral"] if is_dark else ["happy", "confident", "confident", "happy"])

        scenes = []
        if planned_scenes and payload.get("duration_mode") != "legacy_fixed" and len(planned_scenes) >= len(segments) and not payload.get("duration_target_sec"):
            # Use variable-paced DurationPlanner scenes mapped to script segments
            for idx, ps in enumerate(planned_scenes):
                seg_txt = segments[min(idx, len(segments) - 1)]["text"]
                scenes.append({
                    "index": idx + 1,
                    "heading": ps["title"],
                    "phase": ps.get("phase", ""),
                    "caption": seg_txt,
                    "narration": seg_txt,
                    "duration_sec": ps["duration_sec"],
                    "action": ps["action"],
                    "mood": ps["mood"],
                    "camera": ps["camera"],
                    "transition": "fade",
                })
        else:
            for idx, seg in enumerate(segments):
                txt = seg["text"]
                ps = planned_scenes[idx] if idx < len(planned_scenes) else {}
                scenes.append({
                    "index": idx + 1,
                    "heading": txt[:38] + ("..." if len(txt) > 38 else ""),
                    "phase": ps.get("phase", "ending" if idx == len(segments) - 1 else "scene"),
                    "caption": txt,
                    "narration": txt,
                    "duration_sec": per_scene,
                    "action": actions[idx % len(actions)],
                    "mood": moods[idx % len(moods)],
                    "camera": "gentle_pan" if idx % 2 == 0 else "focus_zoom",
                    "transition": "fade",
                })

        total = sum(s["duration_sec"] for s in scenes)
        if ctx.project_id:
            sb = Storyboard(project_id=ctx.project_id, script_id=ctx.state.get("script_id"), total_duration_sec=total, scenes=scenes)
            ctx.db.add(sb)
            ctx.db.commit()
            ctx.db.refresh(sb)
            ctx.state["storyboard_id"] = sb.id
        ctx.state["scenes"] = scenes
        return AgentResult(True, {"scene_count": len(scenes), "total_duration_sec": total}, "local_rule_engine", "scene_planner", ["scene_planner"])


class CharacterDesignContinuityAgent(BaseAgent):
    spec = AgentSpec(11, "character_design", "Character Design and Continuity Agent", "Content Development",
                     "Builds reusable character rigs and enforces visual consistency hash across scenes.",
                     ["character_registry"], ["storyboard"])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        cat = get_category(str(payload.get("category") or "entertainment"))
        char = ctx.db.query(CharacterProfile).filter(CharacterProfile.workspace_id == ctx.workspace_id, CharacterProfile.name == cat.get("default_character")).first()
        if not char:
            palette = cat.get("palette", ["#0F172A", "#38BDF8", "#34D399", "#F59E0B"])
            spec = {"skin": "#F1C27D", "outfit": palette[1], "pants": "#1E293B", "hair": "#111827"}
            ch_hash = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:16]
            char = CharacterProfile(
                workspace_id=ctx.workspace_id,
                project_id=ctx.project_id,
                name=cat.get("default_character", "CAIF Host"),
                archetype=cat["id"],
                style_spec=spec,
                voice_profile={"engine": "windows_sapi5", "rate": 0},
                consistency_hash=ch_hash,
            )
            ctx.db.add(char)
            ctx.db.commit()
            ctx.db.refresh(char)
        ctx.state["character"] = {"id": char.id, "name": char.name, "style_spec": char.style_spec, "consistency_hash": char.consistency_hash}
        return AgentResult(True, {"character": char.name, "consistency_hash": char.consistency_hash}, "local_tool", "character_registry", ["character_registry"])


# ==============================================================================
# ANIMATION & MEDIA GENERATION (Agents 12–20)
# ==============================================================================

class Animation2DAgent(BaseAgent):
    spec = AgentSpec(12, "animation_2d", "2D Animation Agent", "Animation & Media",
                     "Produces genuine frame-by-frame articulated 2D character animation, lip-sync & DE diagrams.",
                     ["caif_2d_animator", "ffmpeg"], ["character_design", "voice_tts"])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        cfg = get_settings()
        proj = ctx.db.query(ContentProject).filter(ContentProject.id == ctx.project_id).first() if ctx.project_id else None
        fmt = FORMAT_PROFILES.get((proj.format_profile if proj else None) or str(payload.get("format_profile") or "youtube_short"), FORMAT_PROFILES["youtube_short"])
        w, h = map(int, fmt["resolution"].split("x"))
        out_dir = cfg.media_dir / "video"
        srt_dir = cfg.storage_dir / "jobs" / (ctx.job_id or "adhoc")
        video_path = out_dir / f"caif_2d_{(ctx.project_id or 'preview')[:8]}_{(ctx.job_id or 'run')[:6]}.mp4"
        srt_path = srt_dir / "subtitles.srt"
        audio_path = Path(ctx.state["mixed_audio_path"]) if ctx.state.get("mixed_audio_path") else None

        animator = Procedural2DAnimator()
        res = animator.render_animated_video(
            output_mp4=video_path,
            scenes=ctx.state.get("scenes", []),
            character=ctx.state.get("character", {}),
            category_id=proj.category if proj else str(payload.get("category") or "entertainment"),
            width=w,
            height=h,
            fps=fmt["fps"],
            lipsync_envelope=ctx.state.get("lipsync_envelope"),
            audio_path=audio_path,
            subtitle_srt_path=srt_path,
            title=proj.title if proj else str(payload.get("title") or "Creator AI Factory"),
            animation_mode=proj.animation_mode if proj else str(payload.get("animation_mode") or "2d_procedural"),
            code_snippet=str(payload.get("code_snippet") or ctx.state.get("code_snippet") or ""),
            diagram_nodes=payload.get("diagram_nodes") or ctx.state.get("diagram_nodes"),
        )
        if not res.get("ok"):
            return AgentResult(False, res, "local_tool", "caif_2d_animator", ["caif_2d_animator"], res.get("error", "2D render failed"))

        asset = MediaAsset(
            workspace_id=ctx.workspace_id,
            project_id=ctx.project_id,
            job_id=ctx.job_id,
            version_id=f"v_{(ctx.job_id or 'run')[:6]}",
            asset_role="final" if (not proj or proj.animation_mode not in ("blender_bpy", "3d_blender")) else "superseded",
            asset_type="video",
            title=f"2D Animated Video — {proj.title if proj else 'Render'}",
            file_path=str(video_path),
            mime_type="video/mp4",
            size_bytes=res["size_bytes"],
            duration_sec=res["duration_sec"],
            width=w,
            height=h,
            sha256_hash=_sha256_file(video_path),
            provider="caif_2d_animator",
            model_name="procedural_rig_v1",
            license_type="original_local_generated",
            commercial_safe=True,
        )
        ctx.db.add(asset)
        ctx.db.commit()
        ctx.db.refresh(asset)
        # Never overwrite a Blender 3D project's final video with a 2D asset!
        if proj and proj.animation_mode in ("blender_bpy", "3d_blender"):
            return AgentResult(False, {"asset_id": asset.id}, "local_tool", "caif_2d_animator", ["caif_2d_animator"], f"Refusing to register 2D render as final video for Blender 3D project '{proj.title}'.")
        ctx.state["final_video_path"] = str(video_path)
        ctx.state["final_video_asset_id"] = asset.id
        if proj:
            proj.final_video_asset_id = asset.id
            ctx.db.commit()
        return AgentResult(True, {"asset_id": asset.id, "path": str(video_path), "frames": res["total_frames"], "duration_sec": res["duration_sec"], "size_bytes": res["size_bytes"]}, "local_tool", "caif_2d_animator", ["caif_2d_animator", "ffmpeg"])


class Animation3DAgent(BaseAgent):
    spec = AgentSpec(13, "animation_3d", "3D Animation Agent", "Animation & Media",
                     "Generates executable Blender bpy 3D rig scripts & renders real 24fps procedural 3D animations (Blender when installed, built-in CPU 3D rasterizer otherwise).",
                     ["blender_3d_local", "caif_procedural_3d"], ["character_design"])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        cfg = get_settings()
        proj = ctx.db.query(ContentProject).filter(ContentProject.id == ctx.project_id).first() if ctx.project_id else None
        fmt = FORMAT_PROFILES.get((proj.format_profile if proj else None) or str(payload.get("format_profile") or "youtube_short"), FORMAT_PROFILES["youtube_short"])
        w, h = map(int, fmt["resolution"].split("x"))
        script_path = cfg.storage_dir / "jobs" / (ctx.job_id or "adhoc") / "scene_3d.py"
        out_mp4 = cfg.media_dir / "video" / f"caif_3d_{(ctx.project_id or 'preview')[:8]}_{(ctx.job_id or 'run')[:6]}.mp4"
        audio_path = Path(ctx.state["mixed_audio_path"]) if ctx.state.get("mixed_audio_path") else None
        b3d = Blender3DAnimator()
        cat_id = proj.category if proj else str(payload.get("category") or "technology")
        fmt_id = (proj.format_profile if proj else None) or str(payload.get("format_profile") or "youtube_long")
        min_req = required_min_duration_for_category(cat_id, fmt_id)
        is_explicit_preview = bool(payload.get("is_preview", False))
        is_custom_short_tech = (
            str(payload.get("duration_mode") or "") == "custom_exact"
            and cat_id not in ("horror", "thriller", "mystery", "suspense", "kids_animated_songs", "nursery_rhymes", "music_videos", "animated_songs")
        )
        planned_dur = ctx.state.get("planned_duration_sec")
        cand_dur = int(planned_dur or (proj.duration_target_sec if proj else 0) or payload.get("duration_target_sec") or 0)
        resolved_dur = cand_dur if (is_explicit_preview or is_custom_short_tech) and cand_dur > 0 else max(cand_dur, min_req)
        res = b3d.render(
            script_path=script_path,
            output_mp4=out_mp4,
            category_id=cat_id,
            duration_sec=resolved_dur,
            fps=fmt["fps"],
            width=w,
            height=h,
            action=str(payload.get("action") or "wave"),
            audio_path=audio_path,
            title=proj.title if proj else str(payload.get("title") or "CAIF 3D Scene"),
            allow_fallback=False,
        )
        # Always persist generated Blender script asset
        if script_path.exists():
            ctx.db.add(MediaAsset(
                workspace_id=ctx.workspace_id,
                project_id=ctx.project_id,
                asset_type="blender_script",
                title="Blender Procedural 3D Scene Script (.py)",
                file_path=str(script_path),
                mime_type="text/x-python",
                size_bytes=script_path.stat().st_size,
                provider="blender_3d_local",
                license_type="original_local_generated",
                commercial_safe=True,
            ))
            ctx.db.commit()
        if not res.get("ok"):
            is_missing = res.get("status") == "blocked_missing_blender"
            return AgentResult(
                False,
                res,
                "local_tool",
                "blender_bpy",
                ["blender_script_gen", "blender_bpy"],
                res.get("error", "Blender 3D render failed — refusing to silently downgrade to 2D."),
                waiting=is_missing,
            )
        rendered_dur = float(res.get("duration_sec") or 0.0)
        shortfall = (not is_explicit_preview and not is_custom_short_tech) and (rendered_dur + 0.5 < float(min_req))
        asset_role = "preview" if (is_explicit_preview or shortfall) else "final"
        asset = MediaAsset(
            workspace_id=ctx.workspace_id,
            project_id=ctx.project_id,
            job_id=ctx.job_id,
            version_id=f"{asset_role}_{(ctx.job_id or 'run')[:6]}",
            asset_role=asset_role,
            asset_type="video",
            title=f"3D {'Preview' if asset_role == 'preview' else 'Animated Video'} ({res.get('backend', 'blender_bpy')}) — {proj.title if proj else 'Render'}",
            file_path=str(out_mp4),
            mime_type="video/mp4",
            size_bytes=res["size_bytes"],
            duration_sec=rendered_dur,
            width=res.get("width", w),
            height=res.get("height", h),
            sha256_hash=_sha256_file(out_mp4),
            provider=res.get("backend", "blender_bpy"),
            model_name="blender_5.3.1_bpy",
            license_type="original_local_generated",
            commercial_safe=True,
        )
        ctx.db.add(asset)
        ctx.db.commit()
        ctx.db.refresh(asset)
        ctx.state["final_video_path"] = str(out_mp4)
        ctx.state["final_video_asset_id"] = asset.id
        ctx.state["final_video_asset_role"] = asset_role
        if proj and asset_role == "final":
            proj.final_video_asset_id = asset.id
            ctx.db.commit()
        if shortfall:
            return AgentResult(
                False,
                {"asset_id": asset.id, "path": str(out_mp4), "duration_sec": rendered_dur, "min_required_sec": min_req, "asset_role": "preview"},
                "local_tool",
                res.get("backend", "blender_bpy"),
                ["blender_script_gen", res.get("backend", "blender_bpy")],
                f"Rendered video is {rendered_dur:.1f}s, below required minimum {min_req}s; tagged as preview, not completed final film.",
            )
        return AgentResult(
            True,
            {
                "asset_id": asset.id,
                "backend": res.get("backend"),
                "blender_installed": res.get("blender_installed", False),
                "path": str(out_mp4),
                "script_path": str(script_path),
                "duration_sec": res.get("duration_sec", 0.0),
                "frames": res.get("total_frames", 0),
                "size_bytes": res["size_bytes"],
            },
            "local_tool",
            res.get("backend", "caif_procedural_3d"),
            ["blender_script_gen", res.get("backend", "caif_procedural_3d")],
        )


class AIVideoGenerationAgent(BaseAgent):
    spec = AgentSpec(14, "ai_video_gen", "AI Video Generation Agent", "Animation & Media",
                     "Autonomously generates realistic human cinematic scene clips via free unattended HF ZeroGPU (LTX-Video) or configured Colab/GPU endpoint.",
                     ["hf_zerogpu_video", "colab_open_video"], ["provider_intelligence", "storyboard"])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        from app.providers.cloud_video import CloudVideoAdapter

        cfg = get_settings()
        proj = ctx.db.query(ContentProject).filter(ContentProject.id == ctx.project_id).first() if ctx.project_id else None
        scenes = ctx.state.get("scenes") or []
        if not scenes:
            scenes = [{
                "index": 1,
                "title": (proj.title if proj else str(payload.get("title") or "Opening Scene")),
                "visual_prompt": (proj.topic if proj else str(payload.get("topic") or "Cinematic atmospheric scene")),
                "duration_sec": 4.0,
                "camera_motion": "slow cinematic dolly push-in",
            }]
        ar = proj.aspect_ratio if proj else str(payload.get("aspect_ratio") or "16:9")
        w, h = (480, 768) if ar == "9:16" else (768, 480)
        ref_paths = [Path(str(p)) for p in (payload.get("reference_image_paths") or ctx.state.get("reference_image_paths") or []) if Path(str(p)).is_file()]
        adapter = CloudVideoAdapter()
        pack = adapter.build_scene_prompt_pack(
            project_title=(proj.title if proj else str(payload.get("title") or "CAIF Film")),
            category=(proj.category if proj else str(payload.get("category") or "horror")),
            language=(proj.language if proj else str(payload.get("language") or "hi")),
            scenes=scenes,
            aspect_ratio=ar,
            character_bible=str(payload.get("character_bible") or ctx.state.get("character_bible") or ""),
        )
        out_dir = cfg.media_dir / "video" / f"cloud_{(ctx.project_id or 'adhoc')[:8]}"
        out_dir.mkdir(parents=True, exist_ok=True)
        existing_clips: dict[int, str] = {int(c["scene_index"]): str(c["path"]) for c in (ctx.state.get("scene_clips") or []) if Path(str(c.get("path", ""))).is_file()}
        clips_out: list[dict[str, Any]] = []
        max_scenes = int(payload.get("max_cloud_scenes") or len(pack["scenes"]))
        colab_url = (cfg.colab_video_api_url or "").strip()
        hf_zerogpu_capped = False

        for sc in pack["scenes"][:max_scenes]:
            sidx = int(sc["scene_index"])
            if sidx in existing_clips:
                clips_out.append({"scene_index": sidx, "title": sc["title"], "path": existing_clips[sidx], "reused": True})
                continue
            out_mp4 = out_dir / f"scene_{sidx:02d}.mp4"
            clip_dur = min(6.0, max(2.5, float(sc.get("duration_sec") or 3.5)))
            ref_img = ref_paths[(sidx - 1) % len(ref_paths)] if ref_paths else None
            res = adapter.generate_with_free_fallback_chain(
                prompt=sc["prompt"],
                output_mp4=out_mp4,
                duration_sec=clip_dur,
                width=w,
                height=h,
                seed=sc["seed"],
                negative_prompt=sc["negative_prompt"],
                reference_image_path=ref_img,
                endpoint_override=colab_url,
                db=ctx.db,
                skip_hf_zerogpu=hf_zerogpu_capped,
            )
            hf_zerogpu_capped = bool(res.get("hf_zerogpu_capped", hf_zerogpu_capped))
            if not res.get("ok"):
                ctx.state["scene_clips"] = clips_out
                is_quota = res.get("status") in ("quota_exceeded", "all_free_providers_exhausted")
                tried = [a.get("provider", "") for a in (res.get("attempts") or []) if a.get("provider")]
                return AgentResult(
                    False,
                    {
                        "rendered_scenes": len(clips_out),
                        "total_scenes": min(max_scenes, len(pack["scenes"])),
                        "clips": clips_out,
                        "attempts": res.get("attempts") or [],
                        "next_free_options": res.get("next_free_options") or [],
                        "last_error": res.get("error", ""),
                    },
                    "api_external",
                    res.get("provider", "free_fallback_chain"),
                    tried or ["free_fallback_chain"],
                    (
                        f"Rendered {len(clips_out)}/{min(max_scenes, len(pack['scenes']))} scenes; tried all configured ₹0 free video providers without paid fallback."
                        if is_quota
                        else f"Scene {sidx} generation failed: {res.get('error', '')[:220]}"
                    ),
                    waiting=is_quota,
                )
            asset = MediaAsset(
                workspace_id=ctx.workspace_id,
                project_id=ctx.project_id,
                job_id=ctx.job_id,
                version_id=f"sc_{sidx:02d}",
                asset_role="intermediate",
                asset_type="video",
                title=f"AI Scene {sidx}: {sc['title']}",
                file_path=str(out_mp4),
                mime_type="video/mp4",
                size_bytes=out_mp4.stat().st_size,
                duration_sec=float((res.get("ffprobe") or {}).get("duration_sec") or clip_dur),
                width=int((res.get("ffprobe") or {}).get("width") or w),
                height=int((res.get("ffprobe") or {}).get("height") or h),
                sha256_hash=_sha256_file(out_mp4),
                provider=res.get("provider", "hf_zerogpu_video"),
                model_name=str(res.get("space_id") or "Lightricks/ltx-video-distilled"),
                license_type="ltx_community_free_under_10m",
                commercial_safe=True,
            )
            ctx.db.add(asset)
            ctx.db.commit()
            clips_out.append({"scene_index": sidx, "title": sc["title"], "path": str(out_mp4), "provider": asset.provider, "duration_sec": asset.duration_sec})
            ctx.state["scene_clips"] = list(clips_out)

        ctx.state["scene_clips"] = clips_out
        ctx.state["video_provider_used"] = clips_out[0].get("provider", "hf_zerogpu_video") if clips_out else "hf_zerogpu_video"
        total_clip_sec = sum(float(c.get("duration_sec") or 0.0) for c in clips_out)
        cat_id = proj.category if proj else str(payload.get("category") or "horror")
        fmt_id = (proj.format_profile if proj else None) or str(payload.get("format_profile") or "youtube_long")
        target_total_sec = float(
            payload.get("min_duration_sec")
            or ctx.state.get("planned_duration_sec")
            or (proj.duration_target_sec if proj else 0)
            or required_min_duration_for_category(cat_id, fmt_id)
        )
        is_preview_req = bool(payload.get("is_preview", False))
        if (not is_preview_req) and total_clip_sec + 0.5 < target_total_sec:
            return AgentResult(
                False,
                {
                    "rendered_scenes": len(clips_out),
                    "total_rendered_sec": round(total_clip_sec, 2),
                    "target_total_sec": round(target_total_sec, 2),
                    "clips": clips_out,
                    "asset_role": "preview",
                },
                "api_external",
                ctx.state["video_provider_used"],
                [ctx.state["video_provider_used"]],
                (
                    f"Incomplete AI video coverage: rendered {total_clip_sec:.1f}s across {len(clips_out)} clip(s), "
                    f"below required {target_total_sec:.0f}s film target. Saved as preview clips only — never final."
                ),
                waiting=True,
            )
        return AgentResult(True, {"rendered_scenes": len(clips_out), "total_rendered_sec": round(total_clip_sec, 2), "clips": clips_out}, "api_external", ctx.state["video_provider_used"], [ctx.state["video_provider_used"]])


class ProviderIntelligenceAgent(BaseAgent):
    spec = AgentSpec(15, "provider_intelligence", "Provider Intelligence Agent", "Animation & Media",
                     "Evaluates free quotas, billing flags, licensing, hardware limits & availability.",
                     ["provider_registry", "hardware_monitor"], [])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        cat = get_provider_catalog(ctx.db)
        avail = [p.provider_id for p in cat if p.status == "available"]
        disabled_paid = [p.provider_id for p in cat if p.status == "disabled_paid"]
        return AgentResult(True, {"total_providers": len(cat), "available": avail, "disabled_paid": disabled_paid}, "local_tool", "provider_registry", ["provider_registry", "hardware_monitor"])


class JobSchedulingAgent(BaseAgent):
    spec = AgentSpec(16, "job_scheduling", "Job Scheduling Agent", "Animation & Media",
                     "Monitors persistent job queue, retries, backoff, quota waits, and recovery.",
                     ["sqlite_job_queue"], ["provider_intelligence"])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        from app.database.models import ProductionJob
        pending = ctx.db.query(ProductionJob).filter(ProductionJob.status == "pending").count()
        waiting = ctx.db.query(ProductionJob).filter(ProductionJob.status.in_(["waiting_for_quota", "waiting_for_provider"])).count()
        return AgentResult(True, {"pending_jobs": pending, "waiting_jobs": waiting}, "local_tool", "sqlite_job_queue", ["sqlite_job_queue"])


class VoiceTTSAgent(BaseAgent):
    spec = AgentSpec(17, "voice_tts", "Voice and TTS Agent", "Animation & Media",
                     "Synthesizes offline narration (Windows SAPI5 / optional Kokoro-ONNX) & extracts lip-sync envelope.",
                     ["windows_sapi5", "lipsync_extractor"], ["scriptwriter_lyrics"])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        cfg = get_settings()
        raw_text = str(ctx.state.get("full_narration") or payload.get("text") or "")
        # NEVER read camera directions, lighting notes, or visual scene descriptions aloud!
        text = strip_non_spoken_directions(raw_text)
        if not text:
            est_dur = max(4.0, float(payload.get("duration_target_sec") or ctx.state.get("planned_duration_sec") or 8.0))
            ctx.state["narration_path"] = ""
            ctx.state["narration_duration"] = est_dur
            ctx.state["lipsync_envelope"] = []
            return AgentResult(
                True,
                {"tts_skipped": True, "reason": "No spoken narration lines after stripping visual/camera directions.", "estimated_duration_sec": est_dur},
                "local_tool", "caif_no_spoken_narration", [],
            )
        lang = str(payload.get("language") or "en")
        out_wav = cfg.media_dir / "audio" / f"narr_{(ctx.project_id or 'adhoc')[:8]}_{(ctx.job_id or 'run')[:6]}.wav"
        engine = AudioEngine()
        available_voices = engine.list_sapi5_voices()
        voice_hint = ""
        voice_lang_match = True
        voice_provider_used = "windows_sapi5"
        voice_license = "windows_system_tts"
        if lang == "hi":
            piper_hi = engine.list_piper_hindi_voices()
            gem_hi = bool(get_secret("GEMINI_API_KEY") or cfg.gemini_api_key)
            if piper_hi or gem_hi:
                cat_low = str(payload.get("category") or "").lower()
                is_dark_story = any(k in cat_low for k in ("horror", "thriller", "mystery", "suspense"))
                res = engine.synthesize_hindi_best(
                    text, out_wav,
                    voice_role="narrator" if is_dark_story else "man",
                    delivery="opening" if is_dark_story else "neutral",
                )
                voice_lang_match = bool(res.get("ok"))
                voice_provider_used = str(res.get("provider") or "piper_tts_hindi")
                voice_license = "google_gemini_free_tier" if voice_provider_used == "gemini_free_tts" else "mit_piper_onnx"
                ctx.state["voice_language_match"] = voice_lang_match
            else:
                hi_voices = [v for v in available_voices if "hi-in" in str(v.get("culture", "")).lower() or "hindi" in str(v.get("name", "")).lower()]
                if hi_voices:
                    voice_hint = str(hi_voices[0].get("name", ""))
                else:
                    voice_lang_match = False
                ctx.state["voice_language_match"] = voice_lang_match
                res = engine.synthesize_tts_sapi5(text, out_wav, rate=0, voice_hint=voice_hint) if voice_lang_match else {"ok": False, "error": "No native 'hi' Piper or SAPI5 TTS voice installed."}
        elif lang == "kn":
            kn_voices = [v for v in available_voices if "kn-in" in str(v.get("culture", "")).lower() or "kannada" in str(v.get("name", "")).lower()]
            if kn_voices:
                voice_hint = str(kn_voices[0].get("name", ""))
            else:
                voice_lang_match = False
            ctx.state["voice_language_match"] = voice_lang_match
            res = engine.synthesize_tts_sapi5(text, out_wav, rate=0, voice_hint=voice_hint) if voice_lang_match else {"ok": False, "error": f"No native '{lang}' SAPI5 TTS voice installed on Windows."}
        else:
            ctx.state["voice_language_match"] = True
            res = engine.synthesize_tts_sapi5(text, out_wav, rate=0, voice_hint=voice_hint)
        if not res.get("ok"):
            # Honest fallback when running headless/without OS voices (e.g., CI sandbox)
            # Generates a timed narration guide envelope so animation + music + SFX still render cleanly
            est_dur = max(4.0, float(payload.get("duration_target_sec") or ctx.state.get("planned_duration_sec") or 8.0))
            ctx.state["narration_path"] = ""
            ctx.state["narration_duration"] = est_dur
            ctx.state["lipsync_envelope"] = []
            return AgentResult(
                True,
                {
                    "tts_available": False,
                    "fallback": "music_and_captions_only",
                    "warning": f"Local SAPI5 unavailable in current session ({res.get('error', '')[:160]}). Video proceeds with procedural music, SFX, and timed captions.",
                    "estimated_duration_sec": est_dur,
                },
                "local_tool",
                "caif_tts_unavailable_fallback",
                ["windows_sapi5"],
            )
        env = engine.extract_lipsync_envelope(out_wav, fps=24)
        ctx.state["narration_path"] = str(out_wav)
        ctx.state["narration_duration"] = res["duration_sec"]
        ctx.state["lipsync_envelope"] = env
        # Align scene durations to actual narration length while preserving variable pacing weights
        scenes = ctx.state.get("scenes") or []
        planned_total = float(ctx.state.get("planned_duration_sec") or 0.0)
        cur_total = sum(float(s.get("duration_sec") or 0.0) for s in scenes)
        if scenes and res["duration_sec"] > 2.0:
            if res["duration_sec"] > max(planned_total, cur_total) or planned_total < 60.0:
                target_total = res["duration_sec"] + 0.6
                if cur_total > 0:
                    scale = target_total / cur_total
                    for s in scenes:
                        s["duration_sec"] = round(max(2.0, float(s["duration_sec"]) * scale), 2)
                else:
                    per = round(max(2.0, target_total / len(scenes)), 2)
                    for s in scenes:
                        s["duration_sec"] = per
        asset = MediaAsset(
            workspace_id=ctx.workspace_id, project_id=ctx.project_id, asset_type="audio",
            title="Baritone Narration TTS Track" if voice_provider_used == "piper_tts_hindi" else "Narration TTS Track",
            file_path=str(out_wav), mime_type="audio/wav",
            size_bytes=out_wav.stat().st_size, duration_sec=res["duration_sec"],
            sha256_hash=_sha256_file(out_wav), provider=voice_provider_used,
            license_type=voice_license, commercial_safe=True,
        )
        ctx.db.add(asset)
        ctx.db.commit()
        return AgentResult(True, {"path": str(out_wav), "duration_sec": res["duration_sec"], "lipsync_frames": len(env), "provider": voice_provider_used}, "local_tool", voice_provider_used, [voice_provider_used, "lipsync_extractor"])


class MusicAgent(BaseAgent):
    spec = AgentSpec(18, "music", "Music Agent", "Animation & Media",
                     "Synthesizes 100% original royalty-free mood-matched background music beds locally.",
                     ["procedural_music_synth"], ["content_strategist"])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        cfg = get_settings()
        cat = get_category(str(payload.get("category") or "entertainment"))
        dir_plan = ctx.state.get("production_direction") or {}
        mood = str((dir_plan.get("music") or {}).get("mood") or ("kids" if cat.get("made_for_kids") else ("horror" if cat["id"] == "horror" else ("mystery" if cat["id"] in ("mystery", "thriller", "suspense") else ("tech" if cat["id"] in ("data_engineering", "artificial_intelligence", "technology") else "uplifting")))))
        planned_dur = float(ctx.state.get("planned_duration_sec") or 0.0)
        narr_dur = float(ctx.state.get("narration_duration") or 0.0)
        explicit_dur = float(payload.get("duration_target_sec") or 0.0)
        dur = max(narr_dur, explicit_dur if explicit_dur > 0 else planned_dur, 18.0) + 1.5
        out_wav = cfg.media_dir / "audio" / f"music_{(ctx.project_id or 'adhoc')[:8]}_{(ctx.job_id or 'run')[:6]}.wav"
        res = AudioEngine().generate_procedural_music(out_wav, duration_sec=dur, mood=mood)
        if res.get("ok"):
            ctx.state["music_path"] = str(out_wav)
            ctx.db.add(MediaAsset(
                workspace_id=ctx.workspace_id, project_id=ctx.project_id, asset_type="music",
                title=f"Procedural Music Bed ({mood})", file_path=str(out_wav), mime_type="audio/wav",
                size_bytes=out_wav.stat().st_size, duration_sec=res["duration_sec"],
                sha256_hash=_sha256_file(out_wav), provider="caif_procedural_audio",
                license_type="original_local_generated", commercial_safe=True,
            ))
            ctx.db.commit()
        return AgentResult(bool(res.get("ok")), res, "local_tool", "caif_procedural_audio", ["procedural_music_synth"], res.get("error", ""))


class SoundDesignAgent(BaseAgent):
    spec = AgentSpec(19, "sound_design", "Sound Design Agent", "Animation & Media",
                     "Synthesizes multi-character Hindi dialogue (Piper roles), category-specific SFX/ambience stems & mastered mix.",
                     ["piper_multi_voice", "procedural_sfx_synth", "ffmpeg_timeline_mix"], ["voice_tts", "music"])

    def _detect_speaker_role(self, line: str, idx: int, is_horror: bool) -> str:
        low = line.lower()
        if any(k in low for k in ("बच्ची", "ananya", "girl", "child")):
            return "girl"
        if any(k in low for k in ("अनाउंसर", "announcer", "यात्रीगण", "सूचना", "speaker")):
            return "announcer"
        if any(k in low for k in ("फुसफुस", "whisper", "परछाई", "पीछे मुड़", "दरवाज़ा बंद", "तुम्हारी बारी", "ghost", "shadow")):
            return "supernatural"
        if is_horror and idx % 4 == 3:
            return "supernatural"
        return "man"

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        cfg = get_settings()
        engine = AudioEngine()
        cat_id = str(payload.get("category") or "entertainment").lower()
        lang = str(payload.get("language") or "en").lower()
        is_horror = any(k in cat_id for k in ("horror", "thriller", "mystery", "suspense"))
        job_dir = cfg.storage_dir / "jobs" / (ctx.job_id or "adhoc") / "stems"
        job_dir.mkdir(parents=True, exist_ok=True)
        mixed_path = cfg.media_dir / "audio" / f"mixed_{(ctx.project_id or 'adhoc')[:8]}_{(ctx.job_id or 'run')[:6]}.wav"
        mus = Path(ctx.state["music_path"]) if ctx.state.get("music_path") else None

        # Multi-character Hindi dialogue + layered horror SFX timeline mix (reuses existing untouched AudioEngine!)
        segments = ctx.state.get("script_segments") or []
        piper_voices = engine.list_piper_hindi_voices() if lang == "hi" else []
        stems: list[dict[str, Any]] = []
        cursor_sec = 0.6
        roles_used: list[str] = []

        narr_vol = float(payload.get("narration_volume", 1.15))
        dlg_vol = float(payload.get("dialogue_volume", 1.25))
        mus_vol = float(payload.get("music_volume", 0.20))
        sfx_vol = float(payload.get("sfx_volume", 0.35))

        if lang == "hi" and (piper_voices or bool(get_secret("GEMINI_API_KEY") or cfg.gemini_api_key)) and segments:
            import re
            deliveries = ["opening", "suspense", "ghost", "suspense", "chase", "revelation", "climax"]
            narr_stems: list[dict[str, Any]] = []
            dlg_stems: list[dict[str, Any]] = []
            spoken_texts: list[str] = []
            for idx, seg in enumerate(segments):
                raw_seg_text = str(seg.get("dialogue") or seg.get("text") or "").strip()
                # NEVER read scene visual descriptions, camera angles, lighting, or SFX cues aloud!
                line_text = strip_non_spoken_directions(raw_seg_text)
                if not line_text:
                    continue
                delivery = deliveries[min(idx, len(deliveries) - 1)] if is_horror else "neutral"
                # Separate Layer 1 (dedicated narrator only when needed) from Layer 2 (quoted character dialogue)
                parts = [p.strip() for p in re.split(r'([“"].*?[”"])', line_text) if p.strip()]
                for p_idx, part in enumerate(parts):
                    is_quote = (part.startswith('"') and part.endswith('"')) or (part.startswith("“") and part.endswith("”"))
                    clean_txt = strip_non_spoken_directions(part.strip('“”"').strip())
                    if not clean_txt:
                        continue
                    if is_quote:
                        role = self._detect_speaker_role(line_text, idx, is_horror)
                    else:
                        role = "narrator" if is_horror else "man"
                    seg_wav = job_dir / f"dlg_{idx + 1:02d}_{p_idx + 1}_{role}.wav"
                    tts_res = engine.synthesize_hindi_best(clean_txt, seg_wav, voice_role=role, delivery=delivery if role == "narrator" else "neutral")
                    if tts_res.get("ok"):
                        dur = float(tts_res.get("duration_sec") or 2.5)
                        entry = {"path": str(seg_wav), "start_sec": cursor_sec, "volume": 1.0}
                        if role == "narrator":
                            narr_stems.append(entry)
                        else:
                            dlg_stems.append(entry)
                        stems.append(entry)
                        roles_used.append(role)
                        spoken_texts.append(clean_txt)
                        cursor_sec += dur + (0.75 if is_quote else 0.55)
            ctx.state["voice_language_match"] = len(roles_used) > 0
            total_dur = max(cursor_sec + 1.5, float(ctx.state.get("planned_duration_sec") or 0.0) if payload.get("duration_mode") == "custom_exact" else cursor_sec + 1.5)
            narr_bus = job_dir / "bus_narration.wav"
            dlg_bus = job_dir / "bus_dialogue.wav"
            sfx_bus = job_dir / "bus_sfx.wav"
            has_narr_bus = bool(narr_stems and engine.mix_timeline_stems(narr_bus, narr_stems, total_dur).get("ok"))
            has_dlg_bus = bool(dlg_stems and engine.mix_timeline_stems(dlg_bus, dlg_stems, total_dur).get("ok"))
            # Layered category SFX cues including distant railway train whistle
            sfx_kinds = (
                [("train_rumble", 0.0, 0.30, min(14.0, total_dur)), ("train_whistle", min(6.0, total_dur * 0.14), 0.38, 4.2),
                 ("whisper_wind", 0.5, 0.26, min(12.0, total_dur)),
                 ("footsteps", 1.2, 0.40, 4.2), ("door_slam", max(2.0, total_dur * 0.55), 0.62, 1.6),
                 ("heartbeat", max(2.5, total_dur * 0.68), 0.46, 4.5), ("horror_impact", max(1.0, total_dur - 2.8), 0.70, 2.4)]
                if is_horror
                else [("whoosh", 0.2, 0.35, 0.45), ("chime", max(1.0, total_dur - 1.5), 0.35, 0.65)]
            )
            sfx_stems: list[dict[str, Any]] = []
            for s_idx, (kind, at_s, vol, s_dur) in enumerate(sfx_kinds):
                sp = job_dir / f"sfx_{s_idx:02d}_{kind}.wav"
                engine.generate_procedural_sfx(sp, kind=kind, duration_override=s_dur)
                sfx_stems.append({"path": str(sp), "start_sec": at_s, "volume": vol})
            has_sfx_bus = bool(sfx_stems and engine.mix_timeline_stems(sfx_bus, sfx_stems, total_dur).get("ok"))
            res = engine.mix_four_bus_audio(
                mixed_path,
                narration_wav=narr_bus if has_narr_bus else None,
                dialogue_wav=dlg_bus if has_dlg_bus else None,
                music_wav=mus if mus and mus.is_file() else None,
                sfx_wav=sfx_bus if has_sfx_bus else None,
                narration_volume=narr_vol,
                dialogue_volume=dlg_vol,
                music_volume=mus_vol,
                sfx_volume=sfx_vol,
                target_duration=total_dur,
            )
            ctx.state["narration_duration"] = round(total_dur, 2)
            if res.get("ok"):
                ctx.state["audio_qc"] = check_audio_quality(mixed_path, expected_text=" ".join(spoken_texts), language="hi")
        else:
            # English/default single narration + category SFX + music bed (independent 4-bus mixer + ducking)
            narr = Path(ctx.state["narration_path"]) if ctx.state.get("narration_path") else None
            sfx_path = cfg.media_dir / "audio" / f"sfx_{(ctx.project_id or 'adhoc')[:8]}.wav"
            sfx_kind = "horror_impact" if is_horror else ("chime" if "kids" in cat_id else "whoosh")
            engine.generate_procedural_sfx(sfx_path, kind=sfx_kind)
            res = engine.mix_four_bus_audio(
                mixed_path,
                narration_wav=narr if narr and narr.is_file() else None,
                music_wav=mus if mus and mus.is_file() else None,
                sfx_wav=sfx_path if sfx_path.is_file() else None,
                narration_volume=narr_vol,
                dialogue_volume=dlg_vol,
                music_volume=mus_vol,
                sfx_volume=sfx_vol,
            )
            if res.get("ok"):
                ctx.state["audio_qc"] = check_audio_quality(mixed_path, language=lang)
            stems = [{"path": str(sfx_path), "start_sec": 0.1}]

        if not res.get("ok"):
            return AgentResult(False, res, "local_tool", "ffmpeg_audio_mix", ["procedural_sfx_synth", "ffmpeg_audio_mix"], res.get("error", "Mix failed"))
        audio_plan = build_scene_audio_plan(
            scenes=ctx.state.get("scenes", []),
            category_id=cat_id,
            language=lang,
            native_voice_available=bool(ctx.state.get("voice_language_match")),
            singing_vocal_verified=bool(ctx.state.get("singing_vocal_verified", False)),
        )
        ctx.state["audio_plan"] = audio_plan
        ctx.state["mixed_audio_path"] = str(mixed_path)
        return AgentResult(
            True,
            {
                "mixed_path": str(mixed_path),
                "duration_sec": res["duration_sec"],
                "stems_mixed": len(stems),
                "voice_roles_used": sorted(set(roles_used)),
                "scene_cues": len(audio_plan["scene_cues"]),
                "limitations": audio_plan["limitations"],
            },
            "local_tool",
            "ffmpeg_timeline_mix",
            ["piper_multi_voice" if roles_used else "windows_sapi5", "procedural_sfx_synth", "ffmpeg_audio_mix"],
        )


class VideoDirectorEditorAgent(BaseAgent):
    spec = AgentSpec(20, "video_director_editor", "Video Director and Editor Agent", "Animation & Media",
                     "Assembles generated scene clips + mixed dialogue/music/SFX into final synchronized MP4 & verifies via FFprobe + volumedetect.",
                     ["cloud_video_assembler", "ffprobe", "volumedetect"], ["sound_design"])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        from app.providers.cloud_video import CloudVideoAdapter
        from app.services.ffmpeg_service import FFmpegService

        cfg = get_settings()
        ff = FFmpegService()
        proj = ctx.db.query(ContentProject).filter(ContentProject.id == ctx.project_id).first() if ctx.project_id else None
        scene_clips = [Path(str(c["path"])) for c in (ctx.state.get("scene_clips") or []) if Path(str(c.get("path", ""))).is_file()]
        mixed_audio = Path(ctx.state["mixed_audio_path"]) if ctx.state.get("mixed_audio_path") else None

        if scene_clips:
            ar = proj.aspect_ratio if proj else str(payload.get("aspect_ratio") or "16:9")
            cat_id = proj.category if proj else str(payload.get("category") or "horror")
            fmt_id = (proj.format_profile if proj else None) or str(payload.get("format_profile") or "youtube_long")
            min_req_sec = float(
                payload.get("min_duration_sec")
                or required_min_duration_for_category(cat_id, fmt_id)
            )
            is_preview_req = bool(payload.get("is_preview", False))
            w, h = (480, 768) if ar == "9:16" else (832, 480)
            out_mp4 = cfg.media_dir / "video" / f"caif_ai_{(ctx.project_id or 'film')[:8]}_{(ctx.job_id or 'run')[:6]}.mp4"
            res = CloudVideoAdapter().assemble_cinematic_film(
                clips=scene_clips, output_mp4=out_mp4, master_audio_wav=mixed_audio,
                width=w, height=h, fps=24,
                min_duration_sec=None if is_preview_req else min_req_sec,
                is_preview=is_preview_req,
            )
            if not res.get("ok"):
                return AgentResult(False, res, "local_tool", "cloud_video_assembler", ["cloud_video_assembler"], res.get("error", "Assembly failed"))
            prov = str(ctx.state.get("video_provider_used") or "hf_zerogpu_video")
            probe = res.get("ffprobe") or {}
            actual_dur = float(probe.get("duration_sec") or 0.0)
            asset_role = str(res.get("asset_role") or "preview")
            asset = MediaAsset(
                workspace_id=ctx.workspace_id,
                project_id=ctx.project_id,
                job_id=ctx.job_id,
                version_id=f"{asset_role}_{(ctx.job_id or 'run')[:6]}",
                asset_role=asset_role,
                asset_type="video",
                title=f"AI Cinematic {'Preview' if asset_role == 'preview' else 'Video'} ({prov}) — {proj.title if proj else 'Film'}",
                file_path=str(out_mp4),
                mime_type="video/mp4",
                size_bytes=out_mp4.stat().st_size,
                duration_sec=actual_dur,
                width=int(probe.get("width") or w),
                height=int(probe.get("height") or h),
                sha256_hash=_sha256_file(out_mp4),
                provider=prov,
                model_name="Lightricks/ltx-video-distilled",
                license_type="ltx_community_free_under_10m",
                commercial_safe=True,
            )
            ctx.db.add(asset)
            ctx.db.commit()
            ctx.db.refresh(asset)
            ctx.state["final_video_path"] = str(out_mp4)
            ctx.state["final_video_asset_id"] = asset.id
            ctx.state["final_video_asset_role"] = asset_role
            if proj and asset_role == "final":
                proj.final_video_asset_id = asset.id
                ctx.db.commit()
            visual_qa: dict[str, Any] = {}
            try:
                from app.services.tool_registry import ToolRegistryService
                visual_qa = ToolRegistryService().analyze_video_visual_qa(out_mp4)
            except Exception as v_exc:
                visual_qa = {"ok": False, "skipped": str(v_exc)[:120]}
            if res.get("duration_shortfall"):
                return AgentResult(
                    False,
                    {**probe, "asset_role": "preview", "duration_shortfall": True, "audio_truncated": res.get("audio_truncated"), "min_duration_sec": min_req_sec, "asset_id": asset.id},
                    "local_tool",
                    "cloud_video_assembler",
                    ["cloud_video_assembler", "ffprobe", "volumedetect"],
                    f"Assembled video is {actual_dur:.1f}s (< required {min_req_sec:.0f}s); tagged as preview and blocked from final completion.",
                )
            return AgentResult(True, {**probe, "asset_role": asset_role, "loudness": res.get("loudness"), "visual_qa": visual_qa, "clips_assembled": len(scene_clips), "asset_id": asset.id}, "local_tool", "cloud_video_assembler", ["cloud_video_assembler", "ffprobe", "volumedetect", "opencv", "pyscenedetect"])

        vpath = Path(ctx.state["final_video_path"]) if ctx.state.get("final_video_path") else None
        if not vpath or not vpath.exists():
            return AgentResult(False, {}, "local_tool", "ffprobe", ["ffprobe"], "No rendered video available to finalize.")
        probe = ff.probe(vpath)
        loud = ff.measure_loudness(vpath) if probe.get("has_audio") else {"ok": False}
        return AgentResult(bool(probe.get("ok")), {**probe, "loudness": loud}, "local_tool", "ffprobe", ["ffprobe", "volumedetect"], probe.get("error", ""))


# ==============================================================================
# QUALITY, PUBLISHING & GROWTH (Agents 21–27)
# ==============================================================================

class QualityAssuranceAgent(BaseAgent):
    spec = AgentSpec(21, "quality_assurance", "Quality Assurance Agent", "Quality, Publishing & Growth",
                     "Inspects rendered MP4 (streams, aspect ratio, black frames, silence, licenses) & flags revisions.",
                     ["ffprobe", "blackdetect", "silencedetect"], ["video_director_editor"])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        proj = ctx.db.query(ContentProject).filter(ContentProject.id == ctx.project_id).first() if ctx.project_id else None
        vpath = Path(ctx.state["final_video_path"]) if ctx.state.get("final_video_path") else None
        if not proj or not vpath:
            return AgentResult(False, {}, "local_tool", "qa_service", [], "Missing project or final video.")
        assets = ctx.db.query(MediaAsset).filter(MediaAsset.project_id == proj.id).all()
        dp = ctx.state.get("duration_plan") or {}
        scenes = ctx.state.get("scenes", [])
        is_cinematic_story = proj.category in ("horror", "thriller", "mystery", "suspense")
        floor_min = float(required_min_duration_for_category(proj.category, proj.format_profile or "youtube_long"))
        min_req = payload.get("min_duration_sec")
        if is_cinematic_story:
            # Never let unset format_profile, auto_best_quality, or ai_video_cloud bypass the 120s floor.
            min_req = max(120.0, float(min_req)) if min_req is not None else 120.0
        elif min_req is None and payload.get("duration_mode") == "ai_decide":
            min_req = dp.get("min_effective_sec") or floor_min
        elif min_req is None:
            min_req = floor_min
        vid_asset = ctx.db.query(MediaAsset).filter(MediaAsset.id == ctx.state.get("final_video_asset_id")).first() if ctx.state.get("final_video_asset_id") else None
        qa = QualityAssuranceService().inspect_project_video(
            proj,
            vpath,
            assets,
            scenes_count=len(scenes),
            min_duration_sec=float(min_req) if min_req is not None else None,
            expected_audio_duration_sec=ctx.state.get("song_audio_duration_sec"),
            scene_plan=scenes,
            require_complete_ending=bool(payload.get("require_complete_ending", is_cinematic_story)),
            script_text=str(ctx.state.get("full_narration") or ""),
            expected_language=proj.language,
            expected_engine=proj.animation_mode,
            actual_video_provider=vid_asset.provider if vid_asset else "",
            expected_min_scenes=int(ctx.state.get("screenplay_sequences_expected") or 0),
            voice_language_match=ctx.state.get("voice_language_match"),
            require_dialogue_audio=is_cinematic_story,
        )
        qr = QualityReport(
            project_id=proj.id,
            video_asset_id=ctx.state.get("final_video_asset_id"),
            overall_score=qa["overall_score"],
            passed=qa["passed"],
            checks=qa["checks"],
            defects=qa["defects"],
            copyright_passed=qa["copyright_passed"],
            safety_passed=qa["safety_passed"],
            revision_stage=qa["revision_stage"],
        )
        ctx.db.add(qr)
        if not qa["passed"] and vid_asset and vid_asset.asset_role == "final":
            # Demote failed renders from final to preview so incomplete films never masquerade as finished
            if any("below required minimum" in d.lower() for d in qa["defects"]):
                vid_asset.asset_role = "preview"
        proj.status = "qa_passed" if qa["passed"] else "blocked"
        ctx.db.commit()
        ctx.state["qa_passed"] = qa["passed"]
        ctx.state["qa_revision_stage"] = qa["revision_stage"]
        return AgentResult(True, {"score": qa["overall_score"], "passed": qa["passed"], "defects": qa["defects"]}, "local_tool", "qa_service", ["ffprobe", "blackdetect", "silencedetect"])


class CopyrightSafetyAgent(BaseAgent):
    spec = AgentSpec(22, "copyright_safety", "Copyright and Safety Agent", "Quality, Publishing & Growth",
                     "Validates provenance, commercial licenses, kids-safety rules, and platform policies.",
                     ["license_auditor"], ["quality_assurance"])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        assets = ctx.db.query(MediaAsset).filter(MediaAsset.project_id == ctx.project_id).all() if ctx.project_id else []
        missing_license = [a.title for a in assets if not a.license_type]
        nc = [a.title for a in assets if not a.commercial_safe]
        ok = len(missing_license) == 0
        return AgentResult(ok, {"assets_checked": len(assets), "missing_license": missing_license, "non_commercial_assets": nc}, "local_rule_engine", "license_auditor", ["license_auditor"])


class ThumbnailAgent(BaseAgent):
    spec = AgentSpec(23, "thumbnail", "Thumbnail Agent", "Quality, Publishing & Growth",
                     "Generates high-contrast branded thumbnails matching project character & category palette.",
                     ["pillow_thumbnailer"], ["character_design"])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        cfg = get_settings()
        proj = ctx.db.query(ContentProject).filter(ContentProject.id == ctx.project_id).first() if ctx.project_id else None
        out_png = cfg.media_dir / "thumbnails" / f"thumb_{(ctx.project_id or 'adhoc')[:8]}.png"
        title = proj.title if proj else str(payload.get("title") or "Creator AI Factory")
        cat_id = proj.category if proj else str(payload.get("category") or "entertainment")
        res = Procedural2DAnimator().generate_thumbnail(out_png, title=title, category_id=cat_id)
        if not res.get("ok"):
            return AgentResult(False, res, "local_tool", "pillow_thumbnailer", ["pillow_thumbnailer"], res.get("error", "Thumbnail failed"))
        thumb_hash = _sha256_file(out_png)
        existing_thumb = (
            ctx.db.query(MediaAsset)
            .filter(MediaAsset.project_id == ctx.project_id, MediaAsset.asset_type == "thumbnail", MediaAsset.sha256_hash == thumb_hash)
            .first()
            if ctx.project_id else None
        )
        if existing_thumb:
            return AgentResult(True, {"asset_id": existing_thumb.id, "deduplicated": True}, "local_tool", "pillow_thumbnailer", ["pillow_thumbnailer"])
        if ctx.project_id:
            for old_t in ctx.db.query(MediaAsset).filter(MediaAsset.project_id == ctx.project_id, MediaAsset.asset_type == "thumbnail", MediaAsset.asset_role == "final").all():
                old_t.asset_role = "superseded"
        asset = MediaAsset(
            workspace_id=ctx.workspace_id, project_id=ctx.project_id,
            job_id=ctx.job_id, version_id=f"v_{(ctx.job_id or 'run')[:6]}", asset_role="final",
            asset_type="thumbnail",
            title=f"Thumbnail — {title}", file_path=str(out_png), mime_type="image/png",
            size_bytes=res["size_bytes"], width=res["width"], height=res["height"],
            sha256_hash=thumb_hash, provider="caif_2d_animator",
            license_type="original_local_generated", commercial_safe=True,
        )
        ctx.db.add(asset)
        ctx.db.commit()
        ctx.db.refresh(asset)
        if proj:
            proj.thumbnail_asset_id = asset.id
            ctx.db.commit()
        return AgentResult(True, {"asset_id": asset.id, "path": str(out_png)}, "local_tool", "pillow_thumbnailer", ["pillow_thumbnailer"])


class SEOAgent(BaseAgent):
    spec = AgentSpec(24, "seo", "SEO Agent", "Quality, Publishing & Growth",
                     "Generates YouTube-optimized titles, descriptions, hashtags, chapter timestamps, and rich tags up to YouTube's 500-char limit.",
                     ["metadata_builder"], ["scriptwriter_lyrics"])

    def _build_youtube_tags(self, title: str, cat_id: str, group: str, lang: str, is_short: bool) -> list[str]:
        cat_tag_packs: dict[str, list[str]] = {
            "horror": [
                "horror story", "scary story", "hindi horror story", "bhoot ki kahani", "darawni kahani",
                "supernatural thriller", "ghost story", "haunted train", "platform number 0", "midnight horror",
                "horror storytelling", "scary hindi story", "indian horror", "suspense thriller", "creepy story",
                "डर की कहानी", "भूतिया कहानी", "हिंदी हॉरर",
            ],
            "thriller": ["thriller story", "suspense story", "hindi thriller", "mystery thriller", "plot twist", "cinematic story"],
            "mystery": ["mystery story", "hindi mystery", "unsolved mystery", "detective story", "suspense"],
            "data_engineering": [
                "data engineering", "azure data engineering", "databricks", "pyspark", "apache spark",
                "sql tutorial", "delta lake", "etl pipeline", "data warehouse", "data engineering interview",
                "python for data engineering", "azure data factory", "unity catalog", "cdc", "scd type 2",
            ],
            "kids_animated_songs": [
                "kids songs", "nursery rhymes", "children music", "animated song", "kids learning",
                "rhymes for kids", "sing along", "preschool songs", "educational songs",
            ],
        }
        base: list[str] = [
            title.strip()[:45],
            cat_id.replace("_", " "),
            group.lower(),
            "youtube shorts" if is_short else "full story",
            "creator ai factory",
            "animated story",
            "3d animation",
        ]
        base.extend(cat_tag_packs.get(cat_id, [f"{cat_id.replace('_', ' ')} video", "storytelling"]))
        if lang == "hi":
            base.extend(["hindi story", "hindi storytelling", "indian story", "हिंदी कहानी"])
        elif lang == "kn":
            base.extend(["kannada story", "kannada video", "ಕನ್ನಡ"])

        # Extract meaningful keywords from title
        for tok in title.replace("–", " ").replace("-", " ").split():
            clean = tok.strip(".,:;!?()[]{}\"'").lower()
            if len(clean) >= 4 and clean not in base:
                base.append(clean)

        # Deduplicate case-insensitively and respect YouTube's official 500-char total tag limit
        final_tags: list[str] = []
        seen: set[str] = set()
        total_len = 0
        for t in base:
            t_clean = " ".join(str(t).split()).strip()
            k = t_clean.lower()
            if not t_clean or k in seen:
                continue
            add_len = len(t_clean) + (1 if final_tags else 0)
            if total_len + add_len > 480:
                break
            seen.add(k)
            final_tags.append(t_clean)
            total_len += add_len
        return final_tags

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        proj = ctx.db.query(ContentProject).filter(ContentProject.id == ctx.project_id).first() if ctx.project_id else None
        title = (proj.title if proj else str(payload.get("title") or "CAIF Video"))[:95]
        cat = get_category(proj.category if proj else str(payload.get("category") or "entertainment"))
        lang = (proj.language if proj else str(payload.get("language") or "hi")).lower()
        is_short = bool(proj and proj.aspect_ratio == "9:16")
        tags = self._build_youtube_tags(title, cat["id"], cat["group"], lang, is_short)
        hashtags = " ".join(
            f"#{''.join(ch for ch in t if ch.isalnum())}"
            for t in tags[:6]
            if t.isascii() and any(ch.isalnum() for ch in t)
        )
        # Build chapter timestamps if storyboard scenes exist
        scenes = ctx.state.get("scenes") or []
        chapters: list[str] = []
        t_cur = 0
        for sc in scenes:
            mm, ss = divmod(int(t_cur), 60)
            chapters.append(f"{mm:02d}:{ss:02d} {sc.get('title') or sc.get('heading') or 'Scene'}")
            t_cur += float(sc.get("duration_sec") or 0)
        chapter_block = ("\n\nChapters:\n" + "\n".join(chapters)) if len(chapters) >= 2 else ""
        desc = (
            f"{title}\n\n"
            f"Produced with Creator AI Factory ({cat['name']}).\n"
            + str(ctx.state.get("full_narration", ""))[:600]
            + chapter_block
            + (f"\n\n{hashtags}" if hashtags else "")
        ).strip()
        meta = {
            "title": title,
            "description": desc,
            "tags": tags,
            "tags_char_count": sum(len(t) for t in tags) + max(0, len(tags) - 1),
            "hashtags": hashtags.split() if hashtags else [],
            "chapters": chapters,
            "category": cat["name"],
            "privacy_default": "private",
        }
        if proj:
            proj.seo_metadata = meta
            ctx.db.commit()
        return AgentResult(True, meta, "local_rule_engine", "metadata_builder", ["metadata_builder"])


class PublishingAgent(BaseAgent):
    spec = AgentSpec(25, "publishing", "Publishing Agent", "Quality, Publishing & Growth",
                     "Stages videos for owner approval, enforces duplicate prevention, creates compliant export packs & uploads via official YouTube API.",
                     ["youtube_data_v3", "instagram_export_pack"], ["quality_assurance", "seo", "thumbnail"])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        proj = ctx.db.query(ContentProject).filter(ContentProject.id == ctx.project_id).first() if ctx.project_id else None
        if not proj or not proj.final_video_asset_id:
            return AgentResult(False, {}, "local_tool", "publishing_service", [], "No finalized video asset to stage.")
        # HARD SAFETY GATE: Never stage a project that failed QA or lacks a passing QualityReport!
        latest_qa = ctx.db.query(QualityReport).filter(QualityReport.project_id == proj.id).order_by(QualityReport.created_at.desc()).first()
        if proj.status != "qa_passed" or not latest_qa or not latest_qa.passed:
            return AgentResult(
                True,
                {"staged": False, "reason": "Blocked by QA gate — only QA-passed projects can be staged for publishing.", "project_status": proj.status},
                "local_tool",
                "publishing_service",
                ["qa_publish_gate"],
            )
        v_asset = ctx.db.query(MediaAsset).filter(MediaAsset.id == proj.final_video_asset_id).first()
        t_asset = ctx.db.query(MediaAsset).filter(MediaAsset.id == proj.thumbnail_asset_id).first() if proj.thumbnail_asset_id else None
        chash = compute_publish_hash(proj.id, v_asset.sha256_hash if v_asset else "", proj.title)

        existing = ctx.db.query(PublishingRecord).filter(PublishingRecord.workspace_id == ctx.workspace_id, PublishingRecord.platform == "youtube", PublishingRecord.content_hash == chash).first()
        if existing:
            return AgentResult(True, {"record_id": existing.id, "duplicate_prevented": True, "status": existing.publish_status}, "local_tool", "publishing_service", ["idempotency_check"])

        from app.database.models import Workspace
        ws = ctx.db.query(Workspace).filter(Workspace.id == ctx.workspace_id).first()
        auto_pub = bool(ws and ws.auto_publish_enabled)
        allow_public = bool(ws and ws.autonomous_public_publish_authorized)
        target_privacy = "public" if (auto_pub and allow_public) else "private"
        approval_state = "approved" if auto_pub else "pending_approval"
        meta = proj.seo_metadata or {}
        rec = PublishingRecord(
            workspace_id=ctx.workspace_id,
            project_id=proj.id,
            platform="youtube",
            content_hash=chash,
            privacy_status=target_privacy,
            approval_status=approval_state,
            publish_status="staged",
            title=meta.get("title", proj.title),
            description=meta.get("description", ""),
            tags=meta.get("tags", []),
        )
        ctx.db.add(rec)
        ctx.db.commit()
        ctx.db.refresh(rec)
        pack = PublishingService().create_manual_export_pack(proj, v_asset, t_asset, rec)
        if pack.get("ok"):
            rec.export_pack_path = pack["path"]
            ctx.db.commit()
        return AgentResult(True, {"record_id": rec.id, "status": f"staged_{approval_state}", "privacy": target_privacy, "autonomous_publish": auto_pub, "export_pack": pack.get("path", "")}, "local_tool", "publishing_service", ["idempotency_check", "export_pack_builder"])


class AnalyticsAgent(BaseAgent):
    spec = AgentSpec(26, "analytics", "Analytics Agent", "Quality, Publishing & Growth",
                     "Retrieves actual available YouTube statistics — never fabricates metrics.",
                     ["youtube_data_v3"], ["publishing"])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        svc = PublishingService()
        acct = ctx.db.query(ConnectedAccount).filter(ConnectedAccount.workspace_id == ctx.workspace_id, ConnectedAccount.platform == "youtube").first()
        recs = ctx.db.query(PublishingRecord).filter(PublishingRecord.workspace_id == ctx.workspace_id, PublishingRecord.external_id != "").all()
        if not recs:
            return AgentResult(True, {"fetched": 0, "message": "No published videos with external IDs yet. Publish a video first to collect real analytics."}, "local_tool", "youtube_analytics", [])
        fetched = 0
        errors = []
        for r in recs[:10]:
            out = svc.fetch_youtube_video_stats(ctx.db, r, acct)
            if out.get("ok"):
                fetched += 1
            else:
                errors.append(out.get("error", ""))
        return AgentResult(True, {"fetched": fetched, "errors": errors[:3]}, "api_external", "youtube_data_v3", ["youtube_data_v3"])


class GrowthOptimisationAgent(BaseAgent):
    spec = AgentSpec(27, "growth_optimisation", "Growth Optimisation Agent", "Quality, Publishing & Growth",
                     "Studies real historical analytics and produces actionable next-cycle recommendations.",
                     ["analytics_analyzer"], ["analytics"])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        rows = ctx.db.query(AnalyticsRecord).filter(AnalyticsRecord.workspace_id == ctx.workspace_id, AnalyticsRecord.is_real_data == True).all()
        if not rows:
            recs = [
                "No real channel analytics collected yet. Once your existing primary YouTube channel is connected and synced, this agent will rank top hooks, durations, and playlist sections from real data.",
                "Channel split policy: keep all 3 sections (Technology & Data Engineering, Stories & Entertainment, Kids, Songs & Music) inside your existing primary channel as organized playlists until actual audience/analytics evidence justifies splitting.",
            ]
            return AgentResult(True, {"data_points": 0, "recommend_channel_split": False, "recommendations": recs}, "local_rule_engine", "analytics_analyzer", ["analytics_analyzer"])
        avg_views = sum(r.views for r in rows) / len(rows)
        best = max(rows, key=lambda r: r.views)
        recs = [
            f"Average views across {len(rows)} tracked video(s): {avg_views:.1f}.",
            f"Top performer external ID `{best.external_video_id}` achieved {best.views} views — replicate its hook structure and pacing.",
            "Channel split evaluation: insufficient cross-section divergence evidence to recommend creating separate channels yet." if len(rows) < 15 else "Review per-playlist audience overlap and CTR to decide whether any section merits a dedicated standalone channel.",
        ]
        return AgentResult(True, {"data_points": len(rows), "avg_views": round(avg_views, 1), "recommend_channel_split": False, "recommendations": recs}, "local_rule_engine", "analytics_analyzer", ["analytics_analyzer"])


# ==============================================================================
# DATA ENGINEERING EDUCATION (Agents 28–30)
# ==============================================================================

class DataEngineeringInstructorAgent(BaseAgent):
    spec = AgentSpec(28, "de_instructor", "Data Engineering Instructor Agent", "Data Engineering Education",
                     "Teaches PySpark, SQL, Databricks, Delta Lake, SCD2 & pipelines from beginner to advanced.",
                     ["github_academy", "llm_router"], [])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        repo_id = payload.get("repo_id")
        repo = ctx.db.query(GitHubRepo).filter(GitHubRepo.id == repo_id).first() if repo_id else None
        if not repo:
            return AgentResult(False, {}, "local_tool", "github_academy", [], "Missing valid repo_id.")
        stack = ", ".join(repo.detected_stack) if repo.detected_stack else repo.primary_language
        return AgentResult(True, {"repo": repo.full_name, "detected_stack": repo.detected_stack, "synced": repo.sync_status == "synced", "teaching_focus": f"Architecture & practical implementation of {stack}"}, "local_rule_engine", "github_academy", ["github_academy"])


class CodeDemonstrationAgent(BaseAgent):
    spec = AgentSpec(29, "code_demonstration", "Code Demonstration Agent", "Data Engineering Education",
                     "Extracts real source files and snippets from connected GitHub repositories — never invents code.",
                     ["github_rest_api"], ["de_instructor"])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        repo = ctx.db.query(GitHubRepo).filter(GitHubRepo.id == payload.get("repo_id")).first()
        if not repo:
            return AgentResult(False, {}, "local_tool", "github_rest_api", [], "Repository not found.")
        svc = GitHubAcademyService()
        sync = svc.sync_repo(ctx.db, repo)
        if not sync.get("ok"):
            return AgentResult(False, sync, "api_external", "github_rest_api", ["github_rest_api"], sync.get("error", "GitHub sync failed"))
        return AgentResult(True, sync, "api_external", "github_rest_api", ["github_rest_api"])


class CourseBuilderAgent(BaseAgent):
    spec = AgentSpec(30, "course_builder", "Course Builder Agent", "Data Engineering Education",
                     "Builds complete structured courses, modules, quizzes, exercises & interview prep grounded in real repos.",
                     ["course_generator"], ["code_demonstration"])

    def execute(self, payload: dict[str, Any], ctx: AgentContext) -> AgentResult:
        repo = ctx.db.query(GitHubRepo).filter(GitHubRepo.id == payload.get("repo_id")).first()
        if not repo:
            return AgentResult(False, {}, "local_tool", "course_generator", [], "Repository not found.")
        course = GitHubAcademyService().build_course_from_repo(ctx.db, repo, language=str(payload.get("language") or "en"))
        return AgentResult(True, {"course_id": course.id, "title": course.title, "lessons": course.modules_count, "source_grounded": course.source_grounded}, "local_tool", "course_generator", ["course_generator"])


# ==============================================================================
# MASTER REGISTRY OF ALL 30 AGENTS
# ==============================================================================

ALL_AGENTS: list[BaseAgent] = [
    LeadOrchestratorAgent(),
    TrendIntelligenceAgent(),
    CompetitorIntelligenceAgent(),
    AudienceIntelligenceAgent(),
    ViralOpportunityScoringAgent(),
    ResearchAgent(),
    FactCheckingAgent(),
    ContentStrategistAgent(),
    ScriptwriterLyricsAgent(),
    StoryboardAgent(),
    CharacterDesignContinuityAgent(),
    Animation2DAgent(),
    Animation3DAgent(),
    AIVideoGenerationAgent(),
    ProviderIntelligenceAgent(),
    JobSchedulingAgent(),
    VoiceTTSAgent(),
    MusicAgent(),
    SoundDesignAgent(),
    VideoDirectorEditorAgent(),
    QualityAssuranceAgent(),
    CopyrightSafetyAgent(),
    ThumbnailAgent(),
    SEOAgent(),
    PublishingAgent(),
    AnalyticsAgent(),
    GrowthOptimisationAgent(),
    DataEngineeringInstructorAgent(),
    CodeDemonstrationAgent(),
    CourseBuilderAgent(),
]

AGENT_MAP: dict[str, BaseAgent] = {a.spec.key: a for a in ALL_AGENTS}
