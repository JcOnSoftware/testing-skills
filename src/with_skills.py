"""Skills-enabled agent: each SKILL.md is loaded ON DEMAND when its
description matches the user's request (progressive disclosure).
The system prompt stays small; capability content arrives only when needed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend

from src.shared.bootstrap import load_env_or_exit, model_name
from src.shared.paths import PROJECT_ROOT, SKILLS_DIR
from src.shared.prompts import PROMPTS
from src.shared.token_tracker import extract_usage, final_text


SHORT_SYSTEM_PROMPT = """\
You are a helpful assistant. The runtime exposes a set of "skills" — capability documents under /skills/<name>/SKILL.md — that are surfaced to you with their descriptions.

HOW TO USE A SKILL
1. Identify which skill matches the user's request based on its description.
2. Call the `task` tool with subagent_type="general-purpose" and a description that includes the skill name and the user's request verbatim. The subagent will load the SKILL.md and follow its rules.
3. Return the subagent's final answer to the user as-is. Do not summarize or rewrite it.

If no skill matches, answer the user directly without calling `task`.

STRICT RULES
- The ONLY valid value for `subagent_type` is "general-purpose". Never pass a skill name there.
- Do NOT call `write_file`, `edit_file`, or any file-writing tool. The user wants the answer in chat, never on disk.
- Do NOT use `read_file` to peek at SKILL.md yourself — go through `task`.
- Do NOT browse the filesystem with `ls` or `glob`. You don't need to."""


@dataclass
class RunRecord:
    skill: str
    prompt: str
    answer: str
    input_tokens: int
    output_tokens: int
    total_tokens: int
    ai_messages: int


def build_skills_runner() -> Callable[[str, str], RunRecord]:
    """Returns a function (prompt, label) -> RunRecord. Builds the agent once."""
    load_env_or_exit()
    agent = create_deep_agent(
        model=f"openai:{model_name()}",
        system_prompt=SHORT_SYSTEM_PROMPT,
        skills=[str(SKILLS_DIR)],
        backend=FilesystemBackend(root_dir=str(PROJECT_ROOT), virtual_mode=True),
    )

    def run_one(prompt: str, label: str = "custom") -> RunRecord:
        result = agent.invoke({"messages": [("user", prompt)]})
        usage = extract_usage(result)
        return RunRecord(
            skill=label,
            prompt=prompt,
            answer=final_text(result),
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            total_tokens=usage.total_tokens,
            ai_messages=usage.ai_messages,
        )

    return run_one


def run_with_skills() -> list[RunRecord]:
    runner = build_skills_runner()
    return [runner(prompt, skill) for skill, prompt in PROMPTS]


if __name__ == "__main__":
    for r in run_with_skills():
        print(f"\n=== {r.skill} ===")
        print(f"prompt: {r.prompt}")
        print(
            f"tokens: in={r.input_tokens} out={r.output_tokens} "
            f"total={r.total_tokens} ai_messages={r.ai_messages}"
        )
        print("---")
        print(r.answer[:600])
