"""Baseline: a plain ChatOpenAI call with all skill instructions inlined
into the system prompt. Every prompt pays for the FULL instruction block,
even if only one capability is needed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from langchain_openai import ChatOpenAI

from src.shared.bootstrap import load_env_or_exit, model_name
from src.shared.instructions import build_inline_system_prompt
from src.shared.prompts import PROMPTS


@dataclass
class RunRecord:
    skill: str
    prompt: str
    answer: str
    input_tokens: int
    output_tokens: int
    total_tokens: int


def build_baseline_runner() -> Callable[[str, str], RunRecord]:
    """Returns a function (prompt, label) -> RunRecord. Builds the LLM once."""
    load_env_or_exit()
    llm = ChatOpenAI(model=model_name(), temperature=0)
    system_prompt = build_inline_system_prompt()

    def run_one(prompt: str, label: str = "custom") -> RunRecord:
        response = llm.invoke(
            [
                ("system", system_prompt),
                ("human", prompt),
            ]
        )
        usage = getattr(response, "usage_metadata", {}) or {}
        return RunRecord(
            skill=label,
            prompt=prompt,
            answer=str(response.content),
            input_tokens=int(usage.get("input_tokens", 0) or 0),
            output_tokens=int(usage.get("output_tokens", 0) or 0),
            total_tokens=int(usage.get("total_tokens", 0) or 0),
        )

    return run_one


def run_without_skills() -> list[RunRecord]:
    runner = build_baseline_runner()
    return [runner(prompt, skill) for skill, prompt in PROMPTS]


if __name__ == "__main__":
    for r in run_without_skills():
        print(f"\n=== {r.skill} ===")
        print(f"prompt: {r.prompt}")
        print(f"tokens: in={r.input_tokens} out={r.output_tokens} total={r.total_tokens}")
        print("---")
        print(r.answer[:600])
