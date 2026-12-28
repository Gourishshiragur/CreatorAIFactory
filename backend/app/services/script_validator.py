from __future__ import annotations

import re
from typing import Any

# Common LLM meta-chatter / preamble patterns that must NEVER leak into spoken scripts
_LLM_CHATTER_RE = re.compile(
    r"^\s*(here\s+is\s+(the|a|your)\b.*?:|script\s*[:*]+|narration\s*script\s*[:*]*|\[\s*\d+\s*s\s*\]|\(\s*\d+\s*s\s*-\s*\d+\s*s\s*\)|sure[,!].*?:|certainly[,!].*?:)\s*$",
    re.IGNORECASE,
)
_INLINE_PREFIX_RE = re.compile(
    r"^(here\s+is\s+(the|a|your)[^:\n]{0,80}:\s*|script\s*[:*]+\s*|\[\s*\d+s?\s*\]\s*|\(\s*\d+s?\s*-\s*\d+s?\s*\)\s*)",
    re.IGNORECASE,
)


def strip_llm_chatter(text: str) -> str:
    """Remove LLM preambles, markdown headers, and empty timestamp markers from generated scripts."""
    cleaned_lines: list[str] = []
    for raw in (text or "").splitlines():
        ln = raw.strip().strip("*").strip()
        if not ln:
            continue
        if _LLM_CHATTER_RE.match(ln):
            continue
        ln = _INLINE_PREFIX_RE.sub("", ln).strip()
        if not ln or re.fullmatch(r"[\[\(\]\)\d\s\-s:.,*]+", ln):
            continue
        cleaned_lines.append(ln)
    return "\n".join(cleaned_lines)


def count_scripts(text: str) -> dict[str, int]:
    devanagari = sum(1 for ch in text if "\u0900" <= ch <= "\u097F")
    kannada = sum(1 for ch in text if "\u0C80" <= ch <= "\u0CFF")
    latin = sum(1 for ch in text if ("a" <= ch <= "z") or ("A" <= ch <= "Z"))
    return {"devanagari": devanagari, "kannada": kannada, "latin": latin}


def validate_language_script(text: str, expected_language: str) -> dict[str, Any]:
    """Verify the actual script content matches the requested language without English narration leaks."""
    clean = strip_llm_chatter(text)
    counts = count_scripts(clean)
    alpha_total = counts["devanagari"] + counts["kannada"] + counts["latin"]
    has_chatter = any(_LLM_CHATTER_RE.match(ln.strip()) or "language code '" in ln.lower() for ln in (text or "").splitlines())

    if expected_language == "hi":
        ratio = (counts["devanagari"] / alpha_total) if alpha_total > 0 else 0.0
        # Allow small Latin usage only for proper nouns/digits (e.g. "000"), require >= 65% Devanagari letters
        valid = counts["devanagari"] >= 40 and ratio >= 0.65 and not has_chatter
        reason = (
            "Hindi Devanagari script verified."
            if valid
            else (
                "LLM meta-chatter leaked into Hindi script."
                if has_chatter
                else f"Hindi language mismatch: Devanagari ratio {ratio:.2f} ({counts['devanagari']} Devanagari vs {counts['latin']} Latin chars)."
            )
        )
        return {
            "valid": valid,
            "expected_language": "hi",
            "devanagari_ratio": round(ratio, 3),
            "counts": counts,
            "has_llm_chatter": has_chatter,
            "reason": reason,
        }

    if expected_language == "kn":
        ratio = (counts["kannada"] / alpha_total) if alpha_total > 0 else 0.0
        valid = counts["kannada"] >= 30 and ratio >= 0.60 and not has_chatter
        return {
            "valid": valid,
            "expected_language": "kn",
            "kannada_ratio": round(ratio, 3),
            "counts": counts,
            "has_llm_chatter": has_chatter,
            "reason": "Kannada script verified." if valid else f"Kannada language mismatch: ratio {ratio:.2f}.",
        }

    valid = counts["latin"] >= 20 and not has_chatter
    return {
        "valid": valid,
        "expected_language": expected_language,
        "counts": counts,
        "has_llm_chatter": has_chatter,
        "reason": "Script language verified." if valid else "Script too short or contains LLM preamble chatter.",
    }


def parse_screenplay_sequences(screenplay_text: str, topic: str = "") -> list[dict[str, Any]]:
    """Extract ordered scenes/sequences from a detailed screenplay or multi-sequence creative brief.

    NEVER drops or silently shortens user-provided sequences.
    """
    source = (screenplay_text or "").strip() or (topic or "").strip()
    if not source:
        return []

    # 1. Explicit "Scene N:" / "Sequence N:" / "दृश्य N:" blocks
    scene_splits = re.split(r"(?im)(?=(?:^|\n)\s*(?:scene|sequence|seq|दृश्य)\s*\d+\s*[:.\-])", source)
    blocks = [b.strip() for b in scene_splits if b.strip()]
    if len(blocks) >= 3:
        return [{"index": i + 1, "heading": b.splitlines()[0][:70], "text": b} for i, b in enumerate(blocks)]

    # 2. Semicolon-separated sequence lists (e.g. "Continue the story through seven sequences: ...; ...; ...")
    colon_match = re.search(r"(?i)(?:sequences?|scenes?|beats?)\s*:\s*(.+)", source)
    if colon_match:
        seq_part = colon_match.group(1)
        # Stop at paragraph break if present
        seq_part = seq_part.split("\n\n")[0]
        parts = [p.strip(" .") for p in seq_part.split(";") if len(p.strip()) >= 8]
        if len(parts) >= 3:
            return [{"index": i + 1, "heading": f"Sequence {i + 1}", "text": p} for i, p in enumerate(parts)]

    # 3. Blank-line separated paragraphs
    paras = [p.strip() for p in re.split(r"\n\s*\n", source) if len(p.strip()) >= 15]
    if len(paras) >= 3:
        return [{"index": i + 1, "heading": f"Scene {i + 1}", "text": p} for i, p in enumerate(paras)]

    # 4. Single block fallback
    return [{"index": 1, "heading": "Scene 1", "text": source}]
