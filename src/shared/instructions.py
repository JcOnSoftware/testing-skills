"""Build the inline system prompt for the no-skills baseline.

This concatenates every SKILL.md body so the agent has all instructions
available upfront. This is the "naive" approach we are comparing against.
"""

from .paths import SKILLS_DIR, SKILL_NAMES


def _strip_frontmatter(text: str) -> str:
    if not text.startswith("---"):
        return text
    end = text.find("\n---", 3)
    if end == -1:
        return text
    return text[end + 4 :].lstrip("\n")


def build_inline_system_prompt() -> str:
    parts: list[str] = [
        "You are a helpful assistant with three areas of expertise.",
        "Read the sections below carefully — they contain rules you MUST follow when the user asks for the relevant kind of task.",
        "",
    ]

    for name in SKILL_NAMES:
        skill_path = SKILLS_DIR / name / "SKILL.md"
        body = _strip_frontmatter(skill_path.read_text(encoding="utf-8"))
        parts.append(f"=== Capability: {name} ===")
        parts.append(body.strip())
        parts.append("")

    parts.append(
        "When responding, identify which capability applies and follow ITS rules. "
        "If no capability applies, answer normally."
    )
    return "\n".join(parts)
