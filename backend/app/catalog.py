from __future__ import annotations

from typing import Dict, List

LANGUAGES: Dict[str, dict] = {
    "en": {"code": "en", "name": "English", "native_name": "English", "tts_lang": "en-US", "script_dir": "ltr"},
    "hi": {"code": "hi", "name": "Hindi", "native_name": "हिन्दी", "tts_lang": "hi-IN", "script_dir": "ltr"},
    "kn": {"code": "kn", "name": "Kannada", "native_name": "ಕನ್ನಡ", "tts_lang": "kn-IN", "script_dir": "ltr"},
}

FORMAT_PROFILES: Dict[str, dict] = {
    "youtube_short": {"id": "youtube_short", "name": "YouTube Short", "aspect_ratio": "9:16", "resolution": "720x1280", "default_duration_sec": 24, "max_duration_sec": 180, "fps": 24},
    "instagram_reel": {"id": "instagram_reel", "name": "Instagram Reel", "aspect_ratio": "9:16", "resolution": "720x1280", "default_duration_sec": 24, "max_duration_sec": 90, "fps": 24},
    "youtube_long": {"id": "youtube_long", "name": "YouTube Long-Form", "aspect_ratio": "16:9", "resolution": "1280x720", "default_duration_sec": 60, "max_duration_sec": 1800, "fps": 24},
    "square_post": {"id": "square_post", "name": "Square Social Video", "aspect_ratio": "1:1", "resolution": "720x720", "default_duration_sec": 20, "max_duration_sec": 120, "fps": 24},
}

DEFAULT_GITHUB_REPOS: List[dict] = [
    {"full_name": "Gourishshiragur/increment_batch_pipeline", "url": "https://github.com/Gourishshiragur/increment_batch_pipeline"},
    {"full_name": "Gourishshiragur/banking-streaming-scd2-pipeline", "url": "https://github.com/Gourishshiragur/banking-streaming-scd2-pipeline"},
    {"full_name": "Gourishshiragur/micro-batch-pipeline", "url": "https://github.com/Gourishshiragur/micro-batch-pipeline"},
    {"full_name": "Gourishshiragur/DataDoctor-AI", "url": "https://github.com/Gourishshiragur/DataDoctor-AI"},
]

# EXACTLY THREE INITIAL YOUTUBE CHANNELS
THREE_CHANNELS: List[dict] = [
    {
        "channel_key": "tech_data_eng",
        "slot_number": 1,
        "name": "PipelineCraft AI",
        "name_suggestions": ["PipelineCraft AI", "DataStack Forge", "Lakehouse & Agents Lab", "CoreData Academy"],
        "tagline": "Data Engineering, Databricks, PySpark & Agentic AI — Real Code.",
        "description": "Hands-on tutorials, animated architecture walkthroughs, Azure Data Engineering, Databricks, PySpark, Delta Lake, SCD Type 2, Agentic AI, MCP, RAG, interview prep, and real GitHub repository deep dives.",
        "about_section": "Welcome to Channel 1 of Creator AI Factory. Every technical lecture is grounded in real production code and open repositories across Data Engineering and AI Engineering.",
        "brand_colors": ["#0B1220", "#38BDF8", "#34D399", "#F59E0B"],
        "typography": "Segoe UI Bold / Consolas Mono",
        "seo_keywords": ["data engineering", "azure databricks", "pyspark", "delta lake", "scd type 2", "agentic ai", "mcp", "rag", "sql interview", "etl pipeline"],
        "made_for_kids_default": False,
        "categories": [
            "data_engineering", "technology", "artificial_intelligence", "science_education",
            "career_guidance", "interview_preparation", "trending_subjects", "discovered_trends",
        ],
    },
    {
        "channel_key": "stories_entertainment",
        "slot_number": 2,
        "name": "Midnight Frame Stories",
        "name_suggestions": ["Midnight Frame Stories", "ShadowReel Originals", "Pulse & Echo Tales", "CinemaSpark Animated"],
        "tagline": "Original Animated Horror, Thrillers, Mysteries & Emotional Stories.",
        "description": "Original animated short films and episodic series spanning psychological horror, thriller, mystery, suspense, supernatural fiction, emotional dramas, and motivational tales in English, Hindi, and Kannada.",
        "about_section": "Channel 2 delivers original, recurring-character animated storytelling with atmospheric lighting, cinematic pacing, and original sound design.",
        "brand_colors": ["#090D16", "#F43F5E", "#6366F1", "#F59E0B"],
        "typography": "Segoe UI Semibold / Georgia Display",
        "seo_keywords": ["animated horror", "thriller short story", "mystery animation", "suspense", "emotional story", "motivational story", "kannada stories", "hindi stories"],
        "made_for_kids_default": False,
        "categories": [
            "horror", "thriller", "mystery", "suspense", "emotional_stories",
            "motivational_stories", "entertainment",
        ],
    },
    {
        "channel_key": "kids_songs_music",
        "slot_number": 3,
        "name": "SunnyBeat Kids & Music",
        "name_suggestions": ["SunnyBeat Kids & Music", "MelodySprout Studio", "JoyNote Rhymes", "RainbowRhythm Originals"],
        "tagline": "Original Kids' Songs, Nursery Rhymes & Joyful Animated Music Videos.",
        "description": "Original, catchy, family-friendly children's songs, alphabet & counting rhymes, colours & shapes music, animal dances, and animated stories in English, Hindi, and Kannada.",
        "about_section": "Channel 3 focuses on original compositions, positive learning messages, vibrant animated characters, and child-safe family content. Genuine sung vocals are required — ordinary spoken narration is never substituted for singing.",
        "brand_colors": ["#1E1B4B", "#FF7043", "#FFD54F", "#38BDF8"],
        "typography": "Segoe UI Bold Rounded",
        "seo_keywords": ["kids songs", "nursery rhymes", "alphabet song", "counting song", "kannada kids songs", "hindi nursery rhymes", "animated music video", "kids learning"],
        "made_for_kids_default": True,
        "categories": [
            "kids_animated_songs", "nursery_rhymes", "kids_animated_stories",
            "music_videos", "animated_songs",
        ],
    },
]

CHANNEL_MAP: Dict[str, dict] = {c["channel_key"]: c for c in THREE_CHANNELS}

# All 20 extensible content categories mapped explicitly to the 3 channels
CONTENT_CATEGORIES: List[dict] = [
    {"id": "kids_animated_songs", "channel_key": "kids_songs_music", "name": "Kids' Animated Songs", "group": "Kids & Family", "default_style": "bright_playful", "default_animation": "blender_bpy", "tone": "cheerful, musical, rhythmic", "default_character": "Sunny Cub", "palette": ["#FF7043", "#FFD54F", "#4FC3F7", "#81C784"], "made_for_kids": True, "requires_singing": True},
    {"id": "nursery_rhymes", "channel_key": "kids_songs_music", "name": "Nursery Rhymes", "group": "Kids & Family", "default_style": "pastel_storybook", "default_animation": "blender_bpy", "tone": "warm, sing-along, educational", "default_character": "Pip the Bunny", "palette": ["#F48FB1", "#FFF176", "#80DEEA", "#A5D6A7"], "made_for_kids": True, "requires_singing": True},
    {"id": "kids_animated_stories", "channel_key": "kids_songs_music", "name": "Kids' Animated Stories", "group": "Kids & Family", "default_style": "bright_playful", "default_animation": "blender_bpy", "tone": "adventurous, kind, imaginative", "default_character": "Milo & Spark", "palette": ["#42A5F5", "#FFCA28", "#66BB6A", "#FF8A65"], "made_for_kids": True, "requires_singing": False},
    {"id": "horror", "channel_key": "stories_entertainment", "name": "Horror", "group": "Fiction & Drama", "default_style": "dark_cinematic", "default_animation": "blender_bpy", "tone": "eerie, tense, atmospheric", "default_character": "The Watchman", "palette": ["#0F172A", "#4C1D95", "#DC2626", "#94A3B8"], "made_for_kids": False, "requires_singing": False},
    {"id": "thriller", "channel_key": "stories_entertainment", "name": "Thriller", "group": "Fiction & Drama", "default_style": "noir_neon", "default_animation": "blender_bpy", "tone": "fast-paced, gripping, sharp", "default_character": "Agent K", "palette": ["#090D16", "#06B6D4", "#F43F5E", "#E2E8F0"], "made_for_kids": False, "requires_singing": False},
    {"id": "mystery", "channel_key": "stories_entertainment", "name": "Mystery", "group": "Fiction & Drama", "default_style": "noir_amber", "default_animation": "blender_bpy", "tone": "curious, investigative, clever", "default_character": "Detective Vera", "palette": ["#1E1B2E", "#F59E0B", "#6366F1", "#E5E7EB"], "made_for_kids": False, "requires_singing": False},
    {"id": "suspense", "channel_key": "stories_entertainment", "name": "Suspense", "group": "Fiction & Drama", "default_style": "dark_cinematic", "default_animation": "blender_bpy", "tone": "slow-burn, dramatic, twisting", "default_character": "Elena", "palette": ["#111827", "#38BDF8", "#F97316", "#CBD5E1"], "made_for_kids": False, "requires_singing": False},
    {"id": "emotional_stories", "channel_key": "stories_entertainment", "name": "Emotional Stories", "group": "Fiction & Drama", "default_style": "warm_sunset", "default_animation": "blender_bpy", "tone": "heartfelt, reflective, human", "default_character": "Aarav", "palette": ["#3B1D38", "#FB7185", "#FBBF24", "#FDE68A"], "made_for_kids": False, "requires_singing": False},
    {"id": "motivational_stories", "channel_key": "stories_entertainment", "name": "Motivational Stories", "group": "Fiction & Drama", "default_style": "bold_sunrise", "default_animation": "blender_bpy", "tone": "uplifting, determined, inspiring", "default_character": "Nova", "palette": ["#0F172A", "#F97316", "#FACC15", "#38BDF8"], "made_for_kids": False, "requires_singing": False},
    {"id": "music_videos", "channel_key": "kids_songs_music", "name": "Music Videos", "group": "Music & Entertainment", "default_style": "synthwave_stage", "default_animation": "blender_bpy", "tone": "rhythmic, expressive, dynamic", "default_character": "Lyric Bot", "palette": ["#1A103C", "#EC4899", "#22D3EE", "#A78BFA"], "made_for_kids": False, "requires_singing": True},
    {"id": "animated_songs", "channel_key": "kids_songs_music", "name": "Animated Songs", "group": "Music & Entertainment", "default_style": "synthwave_stage", "default_animation": "blender_bpy", "tone": "lyrical, vibrant, choreographed", "default_character": "Melody", "palette": ["#172554", "#F472B6", "#34D399", "#FBBF24"], "made_for_kids": False, "requires_singing": True},
    {"id": "entertainment", "channel_key": "stories_entertainment", "name": "Entertainment", "group": "Music & Entertainment", "default_style": "vibrant_studio", "default_animation": "blender_bpy", "tone": "funny, punchy, engaging", "default_character": "Buzzy", "palette": ["#18181B", "#A855F7", "#22D3EE", "#FACC15"], "made_for_kids": False, "requires_singing": False},
    {"id": "trending_subjects", "channel_key": "tech_data_eng", "name": "Trending Subjects", "group": "News & Trends", "default_style": "editorial_motion", "default_animation": "blender_bpy", "tone": "timely, analytical, clear", "default_character": "Briefing Host", "palette": ["#0F172A", "#3B82F6", "#10B981", "#F8FAFC"], "made_for_kids": False, "requires_singing": False},
    {"id": "science_education", "channel_key": "tech_data_eng", "name": "Science & Education", "group": "Education", "default_style": "clean_lab", "default_animation": "blender_bpy", "tone": "curious, accurate, visual", "default_character": "Prof. Atom", "palette": ["#0C1929", "#38BDF8", "#34D399", "#FDE047"], "made_for_kids": False, "requires_singing": False},
    {"id": "technology", "channel_key": "tech_data_eng", "name": "Technology", "group": "Tech & Engineering", "default_style": "tech_blueprint", "default_animation": "blender_bpy", "tone": "sharp, practical, forward-looking", "default_character": "Byte", "palette": ["#0B1120", "#22D3EE", "#6366F1", "#E2E8F0"], "made_for_kids": False, "requires_singing": False},
    {"id": "artificial_intelligence", "channel_key": "tech_data_eng", "name": "Artificial Intelligence", "group": "Tech & Engineering", "default_style": "neural_dark", "default_animation": "blender_bpy", "tone": "insightful, grounded, clear", "default_character": "Atlas AI", "palette": ["#090D1A", "#818CF8", "#2DD4BF", "#F472B6"], "made_for_kids": False, "requires_singing": False},
    {"id": "data_engineering", "channel_key": "tech_data_eng", "name": "Data Engineering", "group": "Tech & Engineering", "default_style": "data_blueprint", "default_animation": "blender_bpy", "tone": "architectural, code-grounded, practical", "default_character": "Pipeline Mentor", "palette": ["#0B1220", "#38BDF8", "#34D399", "#F59E0B"], "made_for_kids": False, "requires_singing": False},
    {"id": "career_guidance", "channel_key": "tech_data_eng", "name": "Career Guidance", "group": "Education", "default_style": "modern_studio", "default_animation": "blender_bpy", "tone": "encouraging, structured, actionable", "default_character": "Coach Ray", "palette": ["#111827", "#60A5FA", "#FBBF24", "#34D399"], "made_for_kids": False, "requires_singing": False},
    {"id": "interview_preparation", "channel_key": "tech_data_eng", "name": "Interview Preparation", "group": "Education", "default_style": "tech_blueprint", "default_animation": "blender_bpy", "tone": "crisp, scenario-based, confident", "default_character": "Interviewer Pro", "palette": ["#0F172A", "#A78BFA", "#38BDF8", "#10B981"], "made_for_kids": False, "requires_singing": False},
    {"id": "discovered_trends", "channel_key": "tech_data_eng", "name": "Discovered Trend Topics", "group": "News & Trends", "default_style": "editorial_motion", "default_animation": "blender_bpy", "tone": "adaptive, evidence-based", "default_character": "Scout", "palette": ["#0F172A", "#14B8A6", "#F59E0B", "#E2E8F0"], "made_for_kids": False, "requires_singing": False},
]

CATEGORY_MAP: Dict[str, dict] = {c["id"]: c for c in CONTENT_CATEGORIES}


def get_category(category_id: str) -> dict:
    return CATEGORY_MAP.get(category_id, CATEGORY_MAP["entertainment"])


def route_category_to_channel(category_id: str) -> str:
    return get_category(category_id).get("channel_key", "tech_data_eng")
