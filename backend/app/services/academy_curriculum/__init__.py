"""Structured Lessons A–G curriculum package for CAIF Enterprise Architect Academy."""

from .schema import build_lesson, validate_lesson_dict

__all__ = ["build_lesson", "validate_lesson_dict", "get_all_lessons"]


def get_all_lessons() -> list[dict]:
    from .modules_de_1_4 import LESSONS_DE_1_4
    from .modules_de_5_9 import LESSONS_DE_5_9
    from .modules_de_10_13 import LESSONS_DE_10_13
    from .modules_genai_14_17 import LESSONS_GENAI_14_17
    from .modules_agentic_18_24 import LESSONS_AGENTIC_18_24
    from .modules_prod_configs import LESSONS_PROD_CONFIGS
    from .modules_de_depth_m11_m13 import LESSONS_DE_DEPTH_M11_M13
    from .modules_genai_agentic_depth_m14_m24 import LESSONS_GENAI_AGENTIC_DEPTH_M14_M24

    lessons = [
        *LESSONS_DE_1_4,
        *LESSONS_DE_5_9,
        *LESSONS_DE_10_13,
        *LESSONS_GENAI_14_17,
        *LESSONS_AGENTIC_18_24,
        *LESSONS_PROD_CONFIGS,
        *LESSONS_DE_DEPTH_M11_M13,
        *LESSONS_GENAI_AGENTIC_DEPTH_M14_M24,
    ]
    return sorted(lessons, key=lambda x: (x["module_number"], x["lesson_number"]))
